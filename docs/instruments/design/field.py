"""SI calculation helpers and the dimensioned records passed to the sound compiler."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .geometry import Instrument

AIR = 343.2
RHO_AIR = 1.204
RATE = 48000
CUTOFF = 21800
PITCHES = ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"]
SOLFEGE = ["do", "do♯", "re", "mi♭", "mi", "fa", "fa♯", "sol", "la♭", "la", "si♭", "si"]


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


def cents(f, ref):
    return 1200 * math.log2(f / ref)


def midi(f):
    return 69 + cents(f, 440) / 100


def note(n):
    octv = (n // 12) - 1
    return f"{PITCHES[n % 12]}{octv}|{SOLFEGE[n % 12]}{octv}"


def pair(s):
    a, b = s.split("|")
    return {"en": a, "es": b}


def numeric(p):
    """Commit numerical observations to nine significant figures in SI or named units."""
    return {k: float(f"{v:.9g}") for k, v in p.items()}


def path(hz, t60, gain=1, order=0, coordinate=0, shape=None, phase=0, response=0):
    """A signed mode with frequency, amplitude decay and contact response.

    Coordinate 0 uses the fixed contact. 1 follows the length, 2 follows the
    width-weighted rotation, 3 follows the radius, 4 follows a lateral load.
    Order is angular for round parts. A sampled displacement, when present,
    uses the full 16-bit signed range with independent scalar gain.
    Response is the change in log amplitude per log unit of effort.
    """
    if not 0 < hz <= CUTOFF or not math.isfinite(gain) or not t60 > 0:
        raise ValueError(f"Invalid mode {hz} {t60} {gain}")
    row = [
        round(float(hz), 6),
        round(float(np.clip(t60, 0.002, 180)), 6),
        round(float(gain), 8),
        int(order),
        int(coordinate),
    ]
    if shape is not None:
        y = np.asarray(shape)
        if not np.isfinite(y).all() or np.max(abs(y)) == 0:
            raise ValueError("Expected a nonzero mode")
        row.append(np.rint(32767 * y / np.max(abs(y))).astype(int).tolist())
    if phase or response:
        if shape is None:
            row.append([])
        row.append(round(float(phase), 8))
    if response:
        row.append(round(float(response), 6))
    return row


@dataclass
class Network:
    """One record per actual vibrating element or acoustic configuration.

    A gesture may reach several elements, as for the strings struck by one
    hammer. Elements are indexed once even if several stops reach them.
    """

    model: Instrument
    family: str
    drive: str
    contact: float
    hardness: float
    duration_ms: float
    texture: float
    sustain: bool = False
    edge: float = 0.2
    systems: list = field(default_factory=list)
    ports: list = field(default_factory=list)
    body: list = field(default_factory=list)
    structure: dict = field(default_factory=dict)
    properties: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)

    def system(self, node, law, n, f, attrs, modes=None, *, colour="main", pan=None):
        """Bind a propagated field to a physical node. Store an actual free frequency."""
        if node not in self.model.parts or not 1 <= f <= CUTOFF:
            raise ValueError(f"Invalid element {node} or reference {f}")
        a = {
            "node": node,
            "law": law,
            "note": int(n),
            "hz": round(float(f), 7),
            "attributes": numeric(attrs),
            "modes": [] if modes is None else sorted(modes, key=lambda x: x[0]),
            "colour": colour,
            "pan": round(
                float(np.clip(0.46 * (n - 63) / 43 if pan is None else pan, -0.8, 0.8)),
                4,
            ),
        }
        self.systems.append(a)
        return len(self.systems) - 1

    def route(self, n, target, sources, *, label=None, also=(), attrs=None):
        """Keyboard/hit key, primary facet, source element indices and other contacts."""
        parts = self.model.parts
        if not sources or any(i < 0 or i >= len(self.systems) for i in sources):
            raise ValueError("Route has no responding element")
        if target not in parts or any(p not in parts for p in also):
            raise ValueError(f"Unknown control on {self.model.slug} {target} {also}")
        record = {
            "note": int(n),
            "node": target,
            "label": pair(label or note(int(n))),
            "sources": list(sources),
            "also": list(dict.fromkeys(v for v in also if v != target)),
            "controls": numeric(attrs or {}),
        }
        self.ports.append(record)
        return record

    def actuator(self):
        return {
            "kind": self.drive,
            "contact": self.contact,
            "hardness": self.hardness,
            "duration_ms": self.duration_ms,
            "texture": self.texture,
            "edge": self.edge,
            "sustain": self.sustain,
        }

    def origin(self):
        c = self.model.cert
        return {
            "slug": self.model.slug,
            "preset": self.model.twin["preset"],
            "status": self.model.twin["status"],
            "repository": c["source"]["repository"],
            "commit": c["source"]["commit"],
            "assembly": c["assembly_digest"],
            "model": c["model"]["sha256"],
            "twin": c["twin"]["sha256"],
            "licences": sorted({x["licence"] for x in c["cartridges"]}),
        }

    def resolved(self):
        if {i for r in self.ports for i in r["sources"]} != set(
            range(len(self.systems))
        ):
            raise ValueError("Every vibrating element needs a performance route")
        return {
            "origin": self.origin(),
            "actuator": self.actuator(),
            "family": self.family,
            "systems": self.systems,
            "ports": self.ports,
            "radiation": sorted(self.body, key=lambda x: x[0]),
            **({"structure": self.structure} if self.structure else {}),
            "properties": numeric(self.properties),
        }
