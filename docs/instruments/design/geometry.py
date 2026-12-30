"""Resolve the declared dimensions and actual triangular surface in mm, Z up.

The glTF root carries a separate rotation to Y up for presentation. This
reader stays in the instrument frame and does not run any cartridge code.
"""

from __future__ import annotations

import gzip
import hashlib
import math
import tempfile
from collections import Counter
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import hyperobjects_standard_parts
import numpy as np
from hyperobjects_sound.twin import load_twin, read_object
from scipy.spatial.transform import Rotation
from y4d_spec.assembly.resolvers import CompositeResolver
from y4d_spec.assembly.validate import validate_assembly
from y4d_spec.twin import glb, read_preset

MAX_MODEL = 128 * 1024**2


def _open(folder: Path):
    """Allow lossless local storage. Hash the decoded GLB."""
    cert = folder / "PROVENANCE.json"
    if folder.is_symlink() or cert.is_symlink():
        raise ValueError("Unexpected link to provenance")
    manifest = cert.read_bytes()
    data = read_object(manifest)
    for key in ("model", "twin"):
        name = data[key]["file"]
        if (
            not isinstance(name, str)
            or Path(name).name != name
            or name in ("", ".", "..")
        ):
            raise ValueError("Expected a single file name")
    model = folder / data["model"]["file"]
    size = data["model"]["bytes"]
    if type(size) is not int or not 0 < size <= MAX_MODEL:
        raise ValueError("Unsupported model size")
    if model.is_file() and not model.is_symlink():
        twin, doc = load_twin(folder)
        raw = model.read_bytes()
    else:
        packed = model.with_suffix(".glb.gz")
        twinfile = folder / data["twin"]["file"]
        if model.is_symlink() or packed.is_symlink() or twinfile.is_symlink():
            raise ValueError("Unexpected link in compressed pack")
        with gzip.open(packed, "rb") as stream:
            raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError("Uncompressed size differs from the record")
        with tempfile.TemporaryDirectory() as td:
            temp = Path(td)
            (temp / cert.name).write_bytes(manifest)
            (temp / model.name).write_bytes(raw)
            (temp / twinfile.name).write_bytes(twinfile.read_bytes())
            twin, doc = load_twin(temp)
    if hashlib.sha256(raw).hexdigest() != doc["model"]["sha256"]:
        raise ValueError("The model changed during verification")
    if (
        doc["source"]["type"] != "assembly"
        or doc["tessellation"].get("profile") != "analysis"
    ):
        raise ValueError(
            "An assembly pack with absolute deflection and float positions is required"
        )
    return twin, doc, glb.read_glb(raw)


def _declarations(root: Path, slug: str, cert):
    path = root / "assemblies" / slug
    asm = read_object((path / "assembly.json").read_bytes())
    tag = cert["preset"]["id"]
    preset = read_preset(None if tag == "defaults" else path / f"{tag}.preset.json")
    if preset.get("sha256") != cert["preset"].get("sha256"):
        raise ValueError("Preset digest mismatch")
    source = {c["id"]: c["source"] for c in asm["components"]}
    for name, override in preset["components"].items():
        source[name].setdefault("parameters", {}).update(override)
    std = Path(hyperobjects_standard_parts.__file__).parent / "parts"
    report = validate_assembly(
        asm,
        CompositeResolver.for_directories(root, [std]),
        collision=False,
        pose_samples=0,
    )
    if report.errors or report.digest != cert["assembly_digest"] or asm["slug"] != slug:
        raise ValueError(
            f"{slug}: assembly digest or mating mismatch {report.errors[:2]}"
        )
    cards = {c["slug"]: c["tree_sha256"] for c in cert["cartridges"]}
    purchase = {c["key"]: c["catalog_sha256"] for c in cert["standard_parts"]}
    for name, comp in report.components.items():
        spec = source[name]
        if spec["type"] == "cartridge":
            if comp.details["tree_sha256"] != cards[spec["slug"]]:
                raise ValueError(f"{name}: stale cartridge")
        elif spec["type"] == "standard":
            if comp.details["catalog_sha256"] != purchase[spec["key"]]:
                raise ValueError(f"{name}: stale catalogue")
        else:
            raise ValueError(f"{name}: unknown part supplier")
    return asm, source, report


@dataclass
class Surface:
    points: np.ndarray
    triangles: np.ndarray

    @cached_property
    def bounds(self):
        return np.array([self.points.min(axis=0), self.points.max(axis=0)])

    @cached_property
    def size(self):
        return np.ptp(self.bounds, axis=0)

    @cached_property
    def volume(self):
        """Signed volume in mm³. Shift the reference for thin distant parts."""
        a, b, c = (self.points - self.points.mean(axis=0))[self.triangles.T]
        return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6)

    @cached_property
    def area(self):
        a, b, c = self.points[self.triangles.T]
        return float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())

    def section(self, axis: int, value: float):
        """Edge crossings with a plane, in local coordinates."""
        edges = self.triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
        a, b = self.points[edges.T]
        keep = (a[:, axis] < value) & (b[:, axis] >= value)
        a, b = a[keep], b[keep]
        if len(a) == 0:
            raise ValueError(f"Empty section on axis {axis} at {value}")
        return a + (b - a) * ((value - a[:, axis]) / (b[:, axis] - a[:, axis]))[:, None]


@dataclass
class Part:
    name: str
    slug: str
    values: dict
    surface: Surface
    rotation: np.ndarray
    offset: np.ndarray

    def world(self, local):
        return np.asarray(local) @ self.rotation.T + self.offset

    def local(self, world):
        return (np.asarray(world) - self.offset) @ self.rotation

    @cached_property
    def centre(self):
        return self.world(self.surface.bounds.mean(axis=0))


def _surface(scene, raw, mesh):
    (item,) = scene["meshes"][mesh]["primitives"]
    position = item["attributes"]["POSITION"]
    if scene["accessors"][position]["componentType"] != 5126:
        raise ValueError("Expected float32 positions")
    points = np.asarray(glb._accessor(scene, raw, position), float)
    indices = np.asarray(glb._accessor(scene, raw, item["indices"]), int).reshape(-1, 3)
    if (
        not np.isfinite(points).all()
        or points.shape[1:] != (3,)
        or indices.min() < 0
        or indices.max() >= len(points)
    ):
        raise ValueError("Bad vertex or triangle outside geometry")
    return Surface(points, indices)


class Instrument:
    def __init__(self, folder, commons):
        self.twin, self.cert, (scene, raw) = _open(Path(folder))
        self.slug = self.twin["slug"]
        self.assembly, source, report = _declarations(
            Path(commons), self.slug, self.cert
        )
        self.targets = self.twin["playables"]
        self.parts = {}
        self.meshes = {}
        declaration = {n["name"]: n["source"] for n in self.twin["nodes"]}
        for n in scene["nodes"][1:]:
            name = n["name"]
            if name not in source:
                raise ValueError(f"{name}: expected one node per assembly component")
            c = source[name]
            spec = declaration[name]
            key = "key" if c["type"] == "standard" else "slug"
            if c[key] != spec[key] or c["type"] != spec["type"]:
                raise ValueError(f"{name}: source does not match the assembly")
            i = n["mesh"]
            if i not in self.meshes:
                self.meshes[i] = _surface(scene, raw, i)
            obj = report.components[name]
            params = obj.geometry.get("parameters", c.get("parameters", {}))
            rotation = Rotation.from_quat(n.get("rotation", [0, 0, 0, 1])).as_matrix()
            offset = np.array(n.get("translation", [0, 0, 0]), float)
            matrix = np.asarray(report.placements[name])
            if (
                np.max(abs(matrix[:3, :3] - rotation)) > 4e-9
                or np.max(abs(matrix[:3, 3] - offset)) > 1e-6
                or list(n["scale"]) != [1, 1, 1]
            ):
                raise ValueError(f"{name}: placement mismatch")
            self.parts[name] = Part(
                name, c[key], params, self.meshes[i], rotation, offset
            )
        if self.parts.keys() != source.keys():
            raise ValueError(f"{self.slug}: component inventory mismatch")

    def __getitem__(self, name):
        return self.parts[name]

    def by_type(self, *slugs):
        return [p for p in self.parts.values() if p.slug in slugs]

    def play(self, *roles):
        return [p for p in self.targets if p["role"] in roles]

    def wire(self, target):
        """Between the cut planes, including lateral and vertical bridge offsets."""
        p = self[target["node"]]
        bounds = p.surface.bounds
        ends = p.world(np.column_stack((bounds[:, 0], np.zeros((2, 2)))))
        declared = np.asarray([target["contact"]["origin"], target["saddle"]])
        discrepancy = np.linalg.norm(ends - declared, axis=1)
        if max(discrepancy) > 0.002:
            raise ValueError(
                f"{p.name}: string contact differs from the physical endpoint by {max(discrepancy):.6f} mm"
            )
        length = np.linalg.norm(ends[1] - ends[0])
        radii = np.linalg.norm(p.surface.points[:, 1:], axis=1)
        return float(length), 2 * float(np.max(radii))

    def verify(self):
        roles = Counter(p["role"] for p in self.targets)
        if not roles or not self.meshes:
            raise ValueError("An instrument needs a playable surface")
        wires = []
        for t in self.play("string"):
            length, dia = self.wire(t)
            params = self[t["node"]].values
            wires.extend(
                [
                    abs(length / params["length_mm"] - 1),
                    abs(dia / params["diameter_mm"] - 1),
                ]
            )
        sizes = [p.size for p in self.meshes.values()]
        if any(
            not math.isfinite(p.volume) or p.volume <= 0 or p.area <= 0
            for p in self.meshes.values()
        ):
            bad = [a.name for a in self.parts.values() if a.surface.volume <= 0]
            raise ValueError(f"{self.slug}: invalid volume {bad[:5]}")
        return {
            "slug": self.slug,
            "roles": dict(roles),
            "targets": len(self.targets),
            "components": len(self.parts),
            "unique_meshes": len(sizes),
            "triangles": sum(len(p.surface.triangles) for p in self.parts.values()),
            "smallest_span_mm": float(np.min(sizes)),
            "wire_error_ppm": 1e6 * max(wires, default=0),
            "status": self.twin["status"],
            "assembly_digest": self.cert["assembly_digest"],
            "model_sha256": self.cert["model"]["sha256"],
        }
