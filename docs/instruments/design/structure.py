"""Spatial reduction of bridge loads, body residues and soundboard motion."""

from __future__ import annotations

import math

import numpy as np

from .enclosure import report
from .field import CUTOFF, path


def array(a, places=5):
    return np.round(a, places).tolist()


def field(solution, indices):
    """Signed fields with an explicit material mask and local millimetre axes.

    Mode indices refer to the ordered radiation rows. Normalisation factors
    carry the original scale, so a small physical contribution is still small.
    """
    g = solution.front.plate.space.grid
    size = np.maximum(25, np.rint(g.span / g.span.max() * 61).astype(int))
    size += 1 - size % 2
    ii, jj = [
        np.rint(np.linspace(0, n - 1, q)).astype(int) for n, q in zip(g.size, size)
    ]
    mask, q = solution.profile(size)
    scales = np.amax(abs(q[:, indices]), axis=0)
    data = q[:, indices] / np.maximum(scales, 1e-14)
    z = g.layer.centre[np.ix_(ii, jj)]
    return {
        "node": g.part.name,
        "rows": int(size[0]),
        "columns": int(size[1]),
        "x_mm": array(g.axes[0][ii] * 1000, 4),
        "y_mm": array(g.axes[1][jj] * 1000, 4),
        "z_mm": array(z.ravel() * 1000, 4),
        "axes": array(g.frame, 8),
        "solid": mask.astype(int).ravel().tolist(),
        "order": indices.tolist(),
        "scale": array(scales, 7),
        "shapes": np.rint(data.T * 32767).astype(int).tolist(),
    }


def bridge_weights(m, solution, w):
    """Radiating contact at the saddle, with a separate anti-symmetric load.

    A classical bridge spreads the load each side of the string. A high
    bridge converts transverse motion to equal and opposite foot pressures.
    A string on a table can transmit motion at both ends.
    """
    p = w.end
    if m.by_type("bowed-bridge"):
        (b,) = m.by_type("bowed-bridge")
        half = b.values["spacing"] / 2
        world = b.world([[0, -half, 0], [0, half, 0]])
        a, c = solution.at(world)
        t = np.clip(0.5 + 0.5 * b.local(p)[1] / half, 0, 1)
        normal = (1 - t) * a + t * c
        lateral = (c - a) * b.local(p)[2] / (2 * half)
        return normal, lateral, None
    if m.slug in ("piano", "harpsichord", "cimbalom"):
        x, y = solution.at([w.start, p])
        return y, np.zeros_like(y), x
    if m.slug == "qanun":
        skins = m.by_type("bridge-skin")
        if skins:
            # Loads cross the skin windows on the two longitudinal lands.
            near = min(skins, key=lambda q: abs(p[1] - q.centre[1]))
            a, b = solution.at([near.centre + [dx, 0, 0] for dx in [-24, 24]])
            return (a + b) / 2, (b - a) / 2, None
    if m.slug == "banjo" or m.slug == "lyre":
        (bridge,) = m.by_type("banjo-bridge")
        dx = bridge.values["width"] * 0.38
        lands = bridge.world([[0, -dx, 0], [0, 0, 0], [0, dx, 0]])
        a, b, c = solution.at(lands)
        t = np.clip(bridge.local(p)[1] / dx, -1.0, 1.0)
        return (
            (1 - abs(t)) * b + max(0.0, -t) * a + max(0.0, t) * c,
            (c - a) * bridge.values["height"] / (2 * dx),
            None,
        )
    k = solution.front.plate.space.grid
    delta = k.frame[1] * min(8.0, k.span[1] * 21)
    a, b, c = solution.at([p - delta, p, p + delta])
    return (a + 4 * b + c) / 6, (c - a) * 0.32, None


def jawari(m, w):
    """Real clearance of the extended contact relative to the open wire."""
    plate = m[w.name.replace("string_", "contact_")]
    start, end = plate.local(w.start), plate.local(w.end)
    r = w.diameter * 500
    points = plate.surface.points
    X = np.unique(np.round(points[:, 0], 5))
    rows = []
    for x in X:
        if x > end[0] + 0.001:
            continue
        height = max(points[abs(points[:, 0] - x) < 1e-5, 2])
        level = end[2] + (x - end[0]) * (start[2] - end[2]) / (start[0] - end[0]) - r
        rows.append([max(0, end[0] - x), max(0, level - height)])
    curve = np.asarray(rows)[::-1]
    if len(rows) < 5 or curve[-1, 1] <= 0 or curve[0, 1] > 0.003:
        raise ValueError("Missing or reversed bridge curve")
    return {"node": plate.name, "gap_mm": array(curve, 6)}


def pickups(m, w):
    """Each physical blade has its own centre, sensed width and clearance."""
    result = []
    for p in m.by_type("magnetic-pickup"):
        points = p.world(p.surface.points)
        top = points[:, 2].max()
        x = np.unique(points[points[:, 2] > top - 0.05, 0])
        split = np.argmax(np.diff(x)) + 1
        for blade in (x[:split], x[split:]):
            mean = (blade.min() + blade.max()) / 2
            u = w.position(mean)
            gap = w.start[2] + u * (w.end[2] - w.start[2]) - w.diameter * 500 - top
            if gap <= 0 or not 0 < u < 1 or np.ptp(blade) < 0.1:
                raise ValueError("Pickups miss the string")
            result.append([w.length * 1000 * (1 - u), np.ptp(blade), gap])
    return array(result, 5)


def link(net, solution, bank):
    m = net.model
    take = np.flatnonzero((solution.hz >= 1) & (solution.hz <= CUTOFF))
    profile = []
    for j in take:
        a = solution.emission[j]
        profile.append(
            path(
                solution.hz[j],
                solution.t60[j],
                abs(a),
                phase=math.atan2(a.imag, a.real),
            )
        )
    net.body = profile
    contacts = []
    weights = []
    for j, w in enumerate(bank):
        normal, cross, second = bridge_weights(m, solution, w)
        record = {
            "node": w.name,
            "ends_mm": array([w.start, w.end], 5),
            "normal": array(normal[take], 7),
        }
        strength = abs(normal)
        if np.any(cross):
            record["lateral"] = array(cross[take], 7)
            strength += abs(cross)
        if second is not None:
            record["other"] = array(second[take], 7)
            strength += abs(second)
        if m.slug in ("sitar", "veena"):
            record["bridge"] = jawari(m, w)
        if m.by_type("magnetic-pickup"):
            record["blades_mm"] = pickups(m, w)
        if not np.any(strength[take] > 1e-5):
            raise ValueError(f"Isolated string {w.name}")
        contacts.append(record)
        weights.append(strength)
    power = (
        np.max(weights, axis=0)
        * np.abs(solution.emission)
        * np.minimum(solution.t60, 0.75)
    )
    n = min(56, len(take))
    selected = set(take[: min(24, n)])
    for i in take[np.argsort(-power[take])]:
        if len(selected) == n:
            break
        selected.add(i)
    indices = np.array(sorted(selected))
    surface = field(solution, indices)
    surface["order"] = np.searchsorted(take, indices).tolist()
    net.structure = {
        "contacts": contacts,
        "surface": surface,
        "airflow": array(solution.airflow[take], 7),
    }
    net.properties.update(report(solution))
    return {w.name: i for i, w in enumerate(bank)}


def rolling_contact(wheel, wire, start):
    """Fit the bearing surface, excluding the hub and exposed crank shaft."""
    delta = wheel.world(wheel.surface.points) - wheel.offset
    r = np.linalg.norm(delta[:, 1:], axis=1)
    radius = r.max()
    rim = delta[r > radius - 0.016, 0] + wheel.offset[0]
    u, v = float(rim.min()), float(rim.max())
    length = wire.end[0] - start[0]
    if not start[0] < u < v < wire.end[0]:
        raise ValueError("Bowing wheel outside the speaking span")
    x = ((u + v) * 0.5 - start[0]) / length
    on_rim = start + x * (wire.end - start) - wheel.offset
    error = np.linalg.norm(on_rim[1:]) - wire.diameter * 500 - radius
    if abs(error) > 0.025:
        raise ValueError("Bowing wheel misses the string")
    return {
        "strike": x,
        "wheel_mm": 2 * radius,
        "wheel_width_mm": v - u,
        "tangent_error_mm": error,
    }
