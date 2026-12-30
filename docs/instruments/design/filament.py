"""Length, tension, dispersion, damping and tuning of individual speaking spans.

All wire properties are modelling priors. The diameter in the CAD assembly
is always the outside gauge. A winding usually loads the string much more
than it stiffens it. The effective core controls axial and bending rigidity.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import log2, pi, sqrt

import numpy as np

from .field import cents, hz


@dataclass(frozen=True)
class Cord:
    density: float
    young: float
    core: float
    flex: float
    loss: float
    absorption: float
    slip: float


# Envelope density, E, core diameter fraction, effective bending rigidity
# relative to a solid core, structural loss, low-frequency loss rate,
# amplitude of the velocity-dependent change in frictional pitch.
NYLON = Cord(1140, 4.65e9, 1, 1, 0.038, 0.53, 0.00036)
WRAP = Cord(5020, 5.2e9, 0.72, 0.55, 0.053, 0.44, 0.00041)
GUT = Cord(1300, 6.8e9, 1, 0.8, 0.034, 0.65, 0.00041)
BRASS = Cord(8470, 103e9, 1, 1, 0.0012, 0.24, 0.00011)
STEEL = Cord(7820, 201e9, 1, 1, 0.00058, 0.14, 0.00011)
WIRE = Cord(6880, 201e9, 0.51, 0.85, 0.0024, 0.16, 0.00018)
SILK = Cord(1190, 5.5e9, 0.94, 0.19, 0.042, 1.44, 0.00055)
HAIR = Cord(505, 4.2e9, 0.95, 0.04, 0.043, 0.83, 0.00064)


def stock(slug, pitch, gauge):
    """Select an equivalent stock by register. Gauge in mm."""
    if slug == "classical-guitar":
        if pitch >= 55:
            return NYLON
        return Cord(
            {50: 4480, 45: 5440, 40: 5900}[pitch],
            5.2e9,
            0.71,
            0.55,
            0.048,
            0.44,
            0.00041,
        )
    if slug == "shamisen":
        return SILK
    if slug == "morin-khuur":
        return HAIR
    if slug in ("violin", "viola", "cello", "double-bass"):
        if gauge < 0.34:
            return STEEL
        # Composite strings, synthetic or stranded core.
        density = {"violin": 4000, "viola": 3870, "cello": 3850, "double-bass": 3880}[
            slug
        ]
        return Cord(density, 29e9, 0.66, 0.47, 0.014, 0.57, 0.00019)
    if slug in ("dombra", "ukulele", "charango"):
        return NYLON
    if slug in ("lute", "lyre", "hurdy-gurdy"):
        return (
            GUT if gauge < 1.3 else Cord(2050, 6.8e9, 0.82, 0.41, 0.031, 0.61, 0.00035)
        )
    if slug == "oud":
        return WRAP if pitch < 55 else NYLON
    if slug == "qanun":
        return (
            Cord(2530, 5.4e9, 0.8, 0.45, 0.032, 0.57, 0.00028) if pitch < 49 else NYLON
        )
    if slug == "harp":
        if pitch >= 81:
            return NYLON
        if pitch >= 44:
            return GUT
        return Cord(5960, 185e9, 0.37, 0.36, 0.0032, 0.22, 0.00017)
    if slug == "harpsichord":
        return BRASS if pitch <= 54 else STEEL
    if slug == "balalaika" and gauge > 0.55:
        return NYLON
    if slug in ("sitar", "veena") and gauge >= 0.52:
        return BRASS
    if slug in ("piano", "cimbalom"):
        d = 0.91 if slug == "piano" else 0.565
        if gauge <= d * 1.035:
            return STEEL
        # Larger cores in the bass. Their exterior metal windings carry
        # inertia but the helical lay slips relative to the axial strand.
        ratio = min(1, (d / gauge) ** (0.625 if slug == "piano" else 0.76))
        return Cord(5610 + 2210 * ratio**2, 201e9, ratio, 0.91, 0.0024, 0.19, 0.00014)
    if slug == "bass-guitar":
        return Cord(6380, 200e9, 0.36, 0.48, 0.0042, 0.23, 0.00019)
    if slug == "zither" and gauge > 0.43:
        # A wound melody course keeps roughly the same core diameter while
        # the exterior wraps change its pitch. The independently observed
        # Hungarian melody strings guide the order of magnitude of rigidity.
        return Cord(6720, 198e9, min(0.62, 0.326 / gauge), 0.82, 0.0025, 0.21, 0.00016)
    if slug in ("mandolin", "banjo", "baglama", "electric-guitar") and gauge >= 0.46:
        return WIRE
    return STEEL


@dataclass(frozen=True)
class Wire:
    name: str
    pitch: int
    start: np.ndarray
    end: np.ndarray
    diameter: float
    material: Cord

    @property
    def length(self):
        return float(np.linalg.norm(self.end - self.start)) * 0.001

    @property
    def area(self):
        return pi / 4 * self.diameter**2

    @property
    def mu(self):
        return self.material.density * self.area

    @property
    def EA(self):
        return self.material.young * self.area * self.material.core**2

    @property
    def EI(self):
        m = self.material
        return m.flex * m.young * pi * (self.diameter * m.core) ** 4 / 64

    def tension(self, f):
        value = self.mu * (2 * self.length * f) ** 2 - self.EI * (pi / self.length) ** 2
        if value <= 0:
            raise ValueError(f"No feasible tension on {self.name}")
        return value

    def dispersion(self, T, L=None):
        return self.EI / T * (pi / (L or self.length)) ** 2

    def frequency(self, T, L=None, order=1):
        L = L or self.length
        return (
            order / (2 * L) * np.sqrt((T + self.EI * (order * pi / L) ** 2) / self.mu)
        )

    def position(self, x):
        return (x - self.start[0]) / (self.end[0] - self.start[0])

    def stamp(self, x, z):
        """Press at x against a crown whose upper edge is z, in mm."""
        u = self.position(x)
        if not 0 < u < 1:
            raise ValueError("The stop must lie between the bearings")
        p = self.start + u * (self.end - self.start)
        p[2] = min(p[2], z + 500 * self.diameter)
        tail = np.linalg.norm(p - self.start) * 0.001
        free = np.linalg.norm(p - self.end) * 0.001
        strain = max(0, (tail + free) / self.length - 1)
        return p, float(free), float(self.EA * strain)

    def span(self, T, start=None):
        if start is None:
            start = self.start
        L = float(np.linalg.norm(self.end - start)) * 0.001
        f = float(self.frequency(T, L))
        b = self.dispersion(T, L)
        a = self.material
        return f, {
            "length_mm": 1000 * L,
            "gauge_mm": self.diameter * 1000,
            "linear_kg_m": self.mu,
            "tension_n": T,
            "axial_n": self.EA,
            "bending_nm2": self.EI,
            "dispersion": b,
            "loss_factor": a.loss,
            "absorption_s": a.absorption,
            "glide": a.slip,
            "impedance_ns_m": sqrt(self.mu * T),
        }


def wires(m):
    physical = {t["node"]: t for t in m.play("string")}
    result = []
    for part in m.by_type("instrument-string"):
        if part.name.startswith("after_"):
            continue
        if part.name in physical:
            t = physical[part.name]
            L, d = m.wire(t)
            n = t["sound"]["open_note"]
        elif m.slug in ("piano", "harpsichord"):
            n = int(part.name.split("_")[1])
            L = part.surface.size[0]
            d = 2 * np.linalg.norm(part.surface.points[:, 1:], axis=1).max()
            support = m[f"course_{n:03d}"]
            if (
                abs(L - support.values["length"]) > 0.002
                or abs(d - support.values["gauge"]) > 0.002
            ):
                raise ValueError(f"{part.name} does not fit its bearings")
        else:
            raise ValueError(f"{part.name} is not attached to a known playing contact")
        start, end = part.world(
            np.column_stack((part.surface.bounds[:, 0], np.zeros((2, 2))))
        )
        wire = Wire(part.name, n, start, end, d * 0.001, stock(m.slug, n, d))
        if abs(wire.length * 1000 - L) > 0.002:
            raise ValueError("Placement changed the length")
        result.append(wire)
    return result


def stretch(bank):
    """Find one piano tuning from smoothness and coincident octave partials.

    Minimise weighted beating in 2:1, 4:2 and 6:3 octaves. Give progressively
    less weight to high partials in the treble and hold A4 fixed.
    """
    notes = sorted(bank)
    i = {n: j for j, n in enumerate(notes)}
    if 69 not in i:
        raise ValueError("No A4 reference")
    d = np.eye(len(notes))
    terms = []
    rhs = []
    tune = {n: 0.0 for n in notes}
    for _ in range(3):
        terms.clear()
        rhs.clear()
        B = {}
        for n, w in bank.items():
            T = w.tension(hz(n) * 2 ** (tune[n] / 1200))
            B[n] = w.dispersion(T)
        for n in notes:
            if n + 12 in bank:
                for k, w in enumerate((1, 0.62, 0.32), 1):
                    if k * hz(n + 12) > 10000:
                        continue
                    s = w / (1 + (k - 1) * hz(n + 12) / 280)
                    b1, b2 = B[n], B[n + 12]
                    offset = 600 * log2(
                        (1 + b1 * (2 * k) ** 2)
                        * (1 + b2)
                        / ((1 + b2 * k * k) * (1 + b1))
                    )
                    terms.append(s * (d[i[n + 12]] - d[i[n]]))
                    rhs.append(s * offset)
            if n - 1 in bank and n + 1 in bank:
                terms.append(2.3 * (d[i[n - 1]] + d[i[n + 1]] - 2 * d[i[n]]))
                rhs.append(0)
            if n + 1 in bank:
                terms.append(0.27 * (d[i[n + 1]] - d[i[n]]))
                rhs.append(0)
        terms.append(30 * d[i[69]])
        rhs.append(0)
        x = np.linalg.lstsq(terms, rhs, rcond=None)[0]
        tune = {n: float(x[i[n]] - x[i[69]]) for n in notes}
    return tune


def common_tensions(bank):
    """Balance the inharmonicity error across every span of one cimbalom wire."""
    by_wire = {}
    for w in bank:
        _, course, _, string = w.name.split("_")
        by_wire.setdefault((course, string), []).append(w)
    result = {}
    for group in by_wire.values():
        T = np.mean([p.tension(hz(p.pitch)) for p in group])
        for _ in range(3):
            err = np.mean([cents(p.frequency(T), hz(p.pitch)) for p in group])
            T *= 2 ** (-err / 600)
        for p in group:
            result[p.name] = T
    return result
