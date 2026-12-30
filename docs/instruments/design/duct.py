"""Air-path extraction from a signed assembly and its local mesh sections.

Lengths, radii and bore areas enter the solver in metres. A folded return is
part of the air path only when its valve is engaged. A pad at rest changes
the enclosed volume even when it transmits no external volume flow.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from .geometry import Instrument


@dataclass(frozen=True)
class Span:
    node: str
    length: float
    inlet: float
    outlet: float
    extra: float = 0.0
    switch: int = -1


@dataclass(frozen=True)
class Branch:
    node: str
    radius: float
    wall: float
    bore: float
    index: int


@dataclass
class Duct:
    sections: list[Span | Branch] = field(default_factory=list)
    holes: list[Branch] = field(default_factory=list)
    valves: dict[int, float] = field(default_factory=dict)
    slide: float = 0
    window: float = 0
    chimney: float = 0
    crown: float = 0
    source: str = ""
    path: list[str] = field(default_factory=list)

    @property
    def mm(self):
        return 1000 * sum(s.length for s in self.sections if isinstance(s, Span))

    def segment(self, name, mm, r0, r1=None, extra=0, switch=-1):
        if r1 is None:
            r1 = r0
        if min(mm, r0, r1) <= 0 or extra < 0:
            raise ValueError(f"Invalid air section in {name}")
        if self.sections and abs(self.sections[-1].outlet * 1000 - r0) > 0.001:
            raise ValueError(f"Open bore at {name}")
        self.sections.append(
            Span(name, mm * 0.001, r0 * 0.001, r1 * 0.001, extra * 0.001, switch)
        )
        if not self.path or self.path[-1] != name:
            self.path.append(name)


def radial_profile(part):
    """Read turned air boundaries, omitting extra stations on the outer wall."""
    p = part.surface.points
    z = p[:, 2]
    radius = np.hypot(p[:, 0], p[:, 1])
    # A ring around the axis spans the same local z across the full revolution.
    # Keep the inside contour even when the outside has more sections.
    order = np.argsort(z)
    rings = np.split(order, np.nonzero(np.diff(z[order]) > 0.0002)[0] + 1)
    sections = []
    for ids in rings:
        if len(ids) < 8:
            continue
        r = np.min(radius[ids])
        matched = ids[np.abs(radius[ids] - r) < 0.0002]
        if len(matched) < 8:
            continue
        sections.append((float(np.mean(z[matched])), float(np.mean(radius[matched]))))
    if part.slug == "brass-mouthpiece":
        # Three extra z levels belong solely to the external stem and rolled lip.
        v = part.values
        L, d = v["length"], v["depth"]
        step = d + L * 0.08
        expected = [
            0,
            d * 0.19,
            d * 0.4,
            d * 0.6,
            d * 0.82,
            d * 0.943,
            d,
            step,
            step + (L - step) * 0.48,
            L,
        ]
        sections = [p for p in sections if min(abs(p[0] - z) for z in expected) < 0.001]
        if len(sections) != len(expected):
            raise ValueError(f"Missing cup transition on {part.name}")
    else:
        # Meshers may insert arbitrary intermediate rings, especially on long cones.
        stations = [
            part.values["length"] * round(1 - (1 - j / 20) ** 1.45, 8)
            for j in range(21)
        ]
        rings = sections
        sections = []
        for level in stations:
            nearest = min(rings, key=lambda p: abs(p[0] - level))
            if abs(nearest[0] - level) > 0.001:
                raise ValueError(f"Missing bell section on {part.name}")
            sections.append(nearest)
    return sections


def length_added(body, branch):
    """Two socket depths and straight legs plus the return arcs."""
    v = branch.values
    total = 2 * (body.values["reach"] + v["leg"])
    if branch.slug == "folded-loop":
        return total + 2 * v["run"] + math.pi * (v["offset"] + 2 * v["radius"])
    if branch.slug != "tuning-loop":
        raise ValueError("Unrecognized tuning branch")
    return total + math.pi * v["radius"]


def connectivity(assembly):
    """Resolve the two physical ends of every mate, independent of JSON order."""
    edges = {}
    for mate in assembly["mates"]:
        a, b = (
            (mate[side]["component"], mate[side]["interface"]) for side in ("a", "b")
        )
        if a in edges or b in edges:
            raise ValueError("Duplicate air-path contact")
        edges[a], edges[b] = b, a
    return edges


def trace(assembly, prefix=""):
    """Walk from the head or a bag port. Returns are branches, not bore extensions at rest."""
    edges = connectivity(assembly)
    current = assembly["root"]
    if prefix:
        port = {
            "drone_1_": "tenor_l",
            "drone_2_": "tenor_r",
            "drone_3_": "bass",
            "chanter_": "chanter",
        }[prefix]
        current, side = edges[current, port]
        if side != "inlet":
            raise ValueError("Reservoir port misses its air column")
    path = []
    while current:
        if current in path:
            raise ValueError("Primary air path contains a loop")
        path.append(current)
        current, side = edges.get((current, "outlet"), (None, "inlet"))
        if side != "inlet":
            raise ValueError("Disconnected air path")
    return path, edges


def read_path(model: Instrument, prefix=""):
    """Resolve the complete air path through the native assembly graph."""
    sequence, edges = trace(model.assembly, prefix)
    items = [model[name] for name in sequence]
    expected = {
        p.name
        for p in model.parts.values()
        if p.name.startswith(prefix)
        and p.slug not in ("wind-pad", "valve-button", "folded-loop", "tuning-loop")
    }
    if set(sequence) != expected:
        raise ValueError("Unreachable component in air path")
    duct = Duct(source=items[0].name)
    for p in items:
        v = p.values
        name, kind = p.name, p.slug
        if kind in ("wind-pad", "valve-button", "folded-loop", "tuning-loop"):
            continue
        r = v["bore"] / 2
        end = v.get("exit_diameter", 2 * r) / 2
        L = v.get("length", 0)
        if kind == "bore-bend":
            duct.segment(name, v["radius"] * math.radians(v["turn"]), r)
        elif kind == "brass-valve":
            i = int(name.rsplit("_", 1)[1]) - 1
            branch_id, seat = edges[name, "send"]
            if seat != "inlet" or edges.get((name, "return")) != (branch_id, "outlet"):
                raise ValueError("Open valve return")
            branch = model[branch_id]
            extension = length_added(p, branch)
            duct.valves[i] = extension
            duct.segment(name, L, r, extra=extension, switch=i)
        elif kind == "trombone-slide":
            duct.slide = v["extension"]
            duct.segment(
                name, 2 * v["leg"] + math.pi * v["radius"], r, extra=2 * v["extension"]
            )
        elif kind == "tone-vent":
            mid = (r + end) / 2
            duct.segment(name, L / 2, r, mid)
            hole = Branch(
                name,
                v["hole"] * 0.0005,
                (v["wall"] + v["chimney"]) * 0.001,
                mid * 0.001,
                len(duct.holes),
            )
            duct.holes.append(hole)
            duct.sections.append(hole)
            # The branch returns to the same bore at the centre of the tone hole.
            duct.sections.append(Span(name, L * 0.0005, mid * 0.001, end * 0.001))
        elif kind == "transverse-head":
            duct.window = math.sqrt(v["across"] * v["span"]) * 0.0005
            duct.chimney = (v["wall"] + v["lift"]) * 0.001
            duct.crown = v["setback"] * 0.001
            duct.segment(name, L - v["plug"] - v["setback"], r)
        elif kind == "duct-flute-head":
            duct.window = math.sqrt(v["lip"] * v["window"] / math.pi) * 0.001
            duct.chimney = 0.001 * v["wall"] * 0.48
            duct.crown = 0.0005 * v["window"]
            duct.segment(name, L - v["windway"] - 0.5 * v["window"], r)
        elif kind in ("brass-mouthpiece", "flared-bell"):
            vertices = radial_profile(p)
            for (x0, r0), (x1, r1) in itertools.pairwise(vertices):
                duct.segment(name, x1 - x0, r0, r1)
        elif kind in ("reed-mouthpiece", "double-reed"):
            # The tip ellipse and the circular socket bound a ruled loft.
            # A series of equal-area frusta shares the loft's area profile.
            a = v["lip"] * (0.41 if kind == "reed-mouthpiece" else 0.5)
            b = v["gap"] / 2
            cut = 0.57 if kind == "reed-mouthpiece" else 1.0
            last = math.sqrt(a * b)
            for i in range(1, 13):
                u = i / 12
                here = math.sqrt((a + u * (r - a)) * (b + u * (r - b)))
                duct.segment(name, L * cut / 12, last, here)
                last = here
            if cut < 1:
                duct.segment(name, L * (1 - cut), r)
        elif kind == "drone-reed":
            duct.segment(name, L - 0.5 * v["span"], r)
        elif kind in ("lip-ring", "bore-section"):
            duct.segment(name, L, r, end)
        else:
            raise ValueError(f"Unresolved passage through {kind}")
    return duct
