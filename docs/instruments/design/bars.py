"""Bar and cavity interaction, finite strike locations and suspension losses."""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from .beam import MATERIAL, flex, profile
from .beam import twist as twisting
from .field import AIR, CUTOFF, RHO_AIR, Network, cents, hz, path

# Q of the lowest isolated bar near 440 Hz, mallet hardness, nominal contact in ms.
# These drive the uncalibrated model. Air and support damping are added separately.
SETTINGS = {
    "marimba": (540, 0.39, 2.6),
    "xylophone": (355, 0.82, 1.05),
    "vibraphone": (2500, 0.46, 2.2),
    "glockenspiel": (3250, 0.88, 0.61),
    "celesta": (2160, 0.36, 1.9),
}
LOG = math.log(1000)


def resonator(cell):
    """Fundamental, effective inertial mass referred to the opening, Q and size data."""
    s = cell.surface
    p = cell.values
    low, high = s.bounds
    gap = high[2] * 0.001
    if cell.slug == "celesta-cell":
        # Recover the closed air volume by subtracting the actual solid from its
        # gross envelopes, including the two support pads. No bounding-box x
        # depth is treated as the internal volume.
        w, d = s.size[:2]
        a = p["opening"] + 2 * p["wall"]
        b = p["channel"] + 2 * p["wall"]
        panel = w * d * p["stock"]
        box = a * b * (-low[2] - p["stock"])
        pad = 2 * w * 0.62 * 2.3 * high[2]
        face = s.points[abs(s.points[:, 2]) < 0.0001, :2]
        r = np.min(np.linalg.norm(face, axis=1)) * 0.001
        area = math.pi * r * r
        volume = (panel + box + pad - s.volume) * 1e-9 - area * p["stock"] * 0.001
        check = p["opening"] * p["channel"] * p["hollow"] * 1e-9
        if abs(volume / check - 1) > 0.002:
            raise ValueError(f"{cell.name}: internal volume disagrees with the walls")
        length = p["stock"] * 0.001 + 1.65 * r
        fundamental = AIR / (2 * math.pi) * math.sqrt(area / (volume * length))
        weight = RHO_AIR * area * length
        extra = {"air_cm3": volume * 1e6}
    else:
        length = (-low[2] - p["wall"]) * 0.001
        if cell.slug == "bar-return":
            length *= 2
            area = (p["width"] * p["aperture"] * 0.001) ** 2
            r = math.sqrt(area / math.pi)
        else:
            face = s.points[abs(s.points[:, 2]) < 0.0001, :2]
            r = np.min(np.linalg.norm(face, axis=1)) * 0.001
            area = math.pi * r * r
        if abs(length * 1000 - p["column"]) > 0.001:
            raise ValueError("The blind end disagrees with the cut length")
        length += 0.60 * r
        fundamental = AIR / (4 * length)
        weight = RHO_AIR * area * length * 0.5
        extra = {"air_path_mm": length * 1000}
    k = 2 * np.pi * fundamental / AIR
    penetration = math.sqrt(1.51e-5 / (math.pi * fundamental))
    # Lumped loss due to boundary layers, radiation and material leakage.
    q = 1 / (1.47 * penetration / r + 0.25 * min(k * r, 1) ** 2 + 0.005)
    params = {
        "air_hz": fundamental,
        "air_q": q,
        "gap_mm": gap * 1000,
        "radius_mm": r * 1000,
        **extra,
    }
    return params, weight


@lru_cache(maxsize=12)
def _gauss(n):
    x, w = np.polynomial.legendre.leggauss(n)
    return (x + 1) * 0.5, w * 0.5


def mutual_mass(column, section, width, bend, resolution=12):
    """Reactive loading of the fundamental by the mouth, in kg.

    Integrate the real Helmholtz kernel over the circular aperture and
    the signed bending field. The air path includes the relief cut under
    the bar. An opposing image one bar width away approximates the
    pressure equalisation around the long edges of a finite bar.
    """
    r = column["radius_mm"] * 0.001
    gap = column["gap_mm"] * 0.001
    k = 2 * math.pi * column["air_hz"] / AIR
    stations = section[:, 0]
    # Split into centre and outer regions without assuming symmetric relief.
    half = min(0.5 * width, -stations[0] * 0.65, stations[-1] * 0.65)
    edges = np.array([stations[0], -half, half, stations[-1]])
    q, g = _gauss(resolution)
    x = (edges[:-1, None] + np.diff(edges)[:, None] * q).ravel()
    y = (q - 0.5) * width
    z = gap + np.max(section[:, 1]) - np.interp(x, stations, section[:, 1])
    phi = bend.shape(x)[:, 0] / bend.shape(0)[0]
    measure = np.outer((np.diff(edges)[:, None] * g).ravel() * phi, g * width)
    # Ring area is uniform in radius squared. Opposite azimuths sample
    # both sides of the aperture.
    rho, radial = _gauss(max(5, resolution // 2))
    theta = np.arange(resolution * 2) * math.pi / resolution
    u, v = [
        np.outer(np.sqrt(rho) * r, t).ravel() for t in (np.cos(theta), np.sin(theta))
    ]
    weights = np.repeat(radial, len(theta)) * (math.pi * r * r / len(theta))
    separation = (x[:, None, None] - u) ** 2 + (y[None, :, None] - v) ** 2

    def kernel(h):
        d = np.sqrt(separation + h[:, None, None] ** 2)
        return np.cos(k * d) / d

    pressure = (kernel(z) - kernel(z + width)) @ weights
    return float(RHO_AIR / (2 * math.pi) * np.sum(pressure * measure))


def coupled(f, t, air, q, g):
    """Passive complex two-mode approximation for a struck bar over an open port.

    In energy-normalized velocity coordinates the diagonal losses are positive
    and the exchange terms are imaginary and symmetric. Split a unit impulse
    applied to the bar between the two poles. Keep complex residues for beats.
    """
    operator = 1j * 2 * math.pi * np.array([[f, g], [g, air]], complex)
    operator[0, 0] -= LOG / t
    operator[1, 1] -= math.pi * air / q
    freq, vec = np.linalg.eig(operator)
    weights = np.linalg.solve(vec, [1.0, 0.0])
    # Radiation from air at the mouth is in quadrature in this approximation.
    amplitude = (vec[0] - 1.4j * vec[1]) * weights
    if (
        np.any(freq.real >= 0)
        or np.any(freq.imag <= 0)
        or abs(amplitude.sum() - 1) > 1e-6
    ):
        raise ValueError("Unstable coupled response")
    return [
        (v.imag / (2 * math.pi), -LOG / v.real, gain)
        for v, gain in zip(freq, amplitude, strict=True)
    ]


def _emit(branch, j, gain, t60, axis, rows, poles=None):
    n = np.clip((j + 2) * 8 + 1, 41, 129)
    u = branch.shape.x
    shape = branch.shape(np.linspace(u[0], u[-1], n))[:, j]
    for f, t, z in poles or [(branch.hz[j], t60, 1)]:
        if abs(z * gain) < 0.0001 or f > CUTOFF:
            continue
        rows.append(path(f, t, abs(z) * gain, j, axis, shape, np.angle(z)))


def calculate(bar, cell, slug, *, resolution=36):
    section = profile(bar.surface)
    material = MATERIAL[slug]
    width, length, height = bar.surface.size * 0.001
    mass = bar.surface.volume * 1e-9 * material[1]
    nominal = bar.values["note_number"]
    count = min(25, max(5, math.ceil(1.9 * math.sqrt(CUTOFF / hz(nominal))) + 1))
    bend = flex(section, width, material, resolution=resolution, modes=count)
    twist = twisting(section, width, material, resolution=resolution, modes=12)
    side = flex(section, width, material, resolution=resolution, modes=9, lateral=True)
    column, air_mass = resonator(cell)
    f0 = bend.hz[0]
    node = bend.root()
    # Independently recover pad coordinates relative to the bar from the assembled mesh.
    top = cell.surface.points
    pads = bar.local(cell.world(top[abs(top[:, 2] - cell.surface.bounds[1, 2]) < 1e-5]))
    xy = pads[:, 1] * 0.001
    supports = np.array([xy[xy < 0].mean(), xy[xy > 0].mean()])
    if abs(np.max(abs(pads[:, 2]))) > 0.001 or abs(sum(supports)) > 0.00001:
        raise ValueError("Bar does not rest symmetrically on pads")
    attributes = {
        "mass_g": mass * 1000,
        "length_mm": length * 1000,
        "thickness_mm": height * 1000,
        "width_mm": width * 1000,
        "minimum_mm": min(section[:, 1]) * 1000,
        "node_mm": node * 1000,
        "support_mm": supports[1] * 1000,
        "effective_g": bend.modal_kg[0] * 1000,
        "torsion_hz": twist.hz[0],
        "lateral_hz": side.hz[0],
        **column,
    }
    rows = []
    for branch, axis, level in ((bend, 1, 1.0), (twist, 2, 0.19), (side, 4, 0.14)):
        amp0 = branch.shape(supports)
        for j, f in enumerate(branch.hz):
            if f > CUTOFF:
                break
            base = SETTINGS[slug][0]
            # Support and internal losses add as inverse Q. Twist and lateral
            # motion radiate less efficiently for a mallet travelling vertically.
            loss = (
                (f / 440) ** 0.13 / base
                + np.mean(amp0[:, j] ** 2) * 0.027
                + 0.00021 * (f / 5000) ** 0.65
            )
            t60 = LOG / (math.pi * f * loss)
            gain = (
                level
                * math.sqrt(bend.modal_kg[0] / branch.modal_kg[j])
                * (1 + j) ** (-0.34)
            )
            poles = None
            if not j and axis == 1:
                effective = bend.modal_kg[0] / bend.shape(0)[0] ** 2
                cross = mutual_mass(column, section, width, bend)
                participation = abs(cross) / math.sqrt(air_mass * effective)
                if participation >= 1:
                    raise ValueError("Non-positive coupled mass")
                g = 0.5 * participation * math.sqrt(column["air_hz"] * f)
                attributes["mutual_mg"] = cross * 1e6
                attributes["air_mass_g"] = air_mass * 1000
                attributes["coupling_hz"] = g
                poles = coupled(f, t60, column["air_hz"], column["air_q"], g)
            _emit(branch, j, gain, t60, axis, rows, poles)
    check = {
        "note": nominal,
        "f0": f0,
        "offset_cents": cents(f0, hz(nominal)),
        "air_cents": cents(column["air_hz"], hz(nominal)),
        "support_error_mm": 1000 * (node - supports[1]),
        "r2": bend.hz[1] / f0,
        "r3": bend.hz[2] / f0,
        "modes": len(rows),
    }
    return f0, attributes, rows, check


def build(model):
    k = model.slug
    _, hard, ms = SETTINGS[k]
    keys = k == "celesta"
    net = Network(
        model,
        "beam",
        "hammer" if keys else "mallet",
        0.5 if keys else 0.449,
        hard,
        ms,
        0.12,
        edge=0.035 if keys else 0.22,
    )
    e, rho, g = MATERIAL[k]
    net.properties.update(
        young_gpa=e / 1e9,
        density_kg_m3=rho,
        shear_gpa=g / 1e9,
        rotor_hz=4.2 if k == "vibraphone" else 0,
    )
    for t in model.play("bar"):
        n = t["sound"]["note"]
        tag = f"{n:03}"
        bar = model[t["node"]]
        cell = model["cell_" + tag]
        f, attributes, rows, check = calculate(bar, cell, k)
        target = bar.name
        contacts = [cell.name]
        if keys:
            hammer = model["hammer_" + tag]
            z0 = bar.local(hammer.world([0, 0, hammer.surface.bounds[1, 2]]))[2]
            gap = z0 - bar.surface.bounds[1, 2]
            attributes.update(
                hammer_gap_mm=gap, hammer_diameter_mm=hammer.values["head"]
            )
            if abs(gap - 5.5) > 0.03:
                raise ValueError(f"{tag} hammer rest clearance {gap}")
            target = "key_" + tag
            contacts += [hammer.name, bar.name]
        ix = net.system(bar.name, "beam", n, f, attributes, rows)
        net.route(n, target, [ix], also=contacts)
        net.checks.append(check)
    return net
