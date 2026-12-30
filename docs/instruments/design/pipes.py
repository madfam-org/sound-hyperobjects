"""Independent open flues, stopped canes and coupled vessel ports.

All lengths inside the acoustics functions are in metres. The low-frequency
end corrections follow the individual assembly dossiers. Pole losses,
foot pressure, jet speed and nonlinear flow are modelling choices.
"""

from __future__ import annotations

import math

import numpy as np

from .field import AIR, CUTOFF, Network, cents, hz, midi, path


def column(length, r, mouth, *, stopped=False):
    """Standing wave series with decreasing end corrections at higher ka.

    A stopped tube admits the odd orders. The radiating ends reflect less
    efficiently as the wavelength falls. Viscous and thermal boundary layers
    dissipate energy even below the first longitudinal resonance.
    """
    if length <= 0 or r <= 0 or mouth < 0:
        raise ValueError("invalid pipe")
    equivalent = length + mouth + r * (0.61 if stopped else 0.6)
    base = AIR / ((4 if stopped else 2) * equivalent)
    order = np.arange(1, math.floor(CUTOFF / base) + 1, 2 if stopped else 1)
    free = base * order
    pole = free.copy()
    for _ in range(6):
        kh = 2 * np.pi * r * pole / AIR
        end = (0.61 if stopped else 0.6) * r / (1 + 0.28 * kh**2)
        # A flue's cut-up and width set a much larger correction than the rim.
        inlet = mouth / np.sqrt(1 + (0.60 * kh) ** 2)
        pole = free * equivalent / (length + end + inlet)
    # A low-frequency boundary-layer approximation and a radiation load.
    kh = 2 * np.pi * r * pole / AIR
    viscous = 1.47 / r * np.sqrt(1.52e-5 / (np.pi * pole))
    radiation = (
        (0.42 if stopped else 0.81) * kh**2 / ((2 * np.pi * pole / AIR) * equivalent)
    )
    quality = 1 / (0.005 + viscous + radiation)
    return base, order, pole, quality


def jet(length, r, width, height, slit, speed, stopped=False):
    """Periodic jet and separately decaying air-column resonances."""
    mouth = 0 if stopped else 0.60 * (2 * r) ** 2 / math.sqrt(width * height)
    base, orders, poles, q = column(length, r, mouth, stopped=stopped)
    # A finite-amplitude jet crossing a labium approximated by a displaced
    # tanh profile. A little static bias admits even pressure harmonics.
    t = np.arange(2048) * 2 * math.pi / 2048
    steep = np.clip(height / (slit * 2.1), 1.2, 6.5)
    bias = 0.092 if stopped else 0.23
    waveform = np.tanh(steep * (np.sin(t) - bias))
    h = np.arange(1, min(1023, math.floor(CUTOFF / base)) + 1)
    drive = np.fft.rfft(waveform)[h]
    drive = drive * h**0.53 / abs(drive[0])
    ratio = h[:, None] * base / poles
    # Geometric mean of the resonant path and prompt radiation at the mouth.
    pressure = 1 / (1 + 1j * q * (ratio - 1 / ratio))
    best = np.argmax(abs(pressure), axis=1)
    response = pressure[np.arange(len(h)), best]
    coeff = drive * (0.16 + 0.84 * response) / (1 + 1j * h * base * slit / speed)
    rows = [
        path(k * base, 1.5, abs(c), k, phase=np.angle(c))
        for k, c in zip(h, coeff, strict=True)
        if abs(c) > 0.00006
    ]
    for i, (v, f) in enumerate(zip(orders, poles, strict=True)):
        if f > CUTOFF or v > 24:
            break
        rows.append(path(f, math.log(1000) * q[i] / (math.pi * f), 0.089 / v**0.6))
    attr = {
        "length_mm": length * 1000,
        "bore_mm": 2 * r * 1000,
        "jet_ms": 1000 * height / (0.4 * speed),
        "gap_mm": slit * 1000,
        "mouth_mm": mouth * 1000,
        "passive_hz": poles[0],
        "passive_q": q[0],
        "stopped": int(stopped),
    }
    return base, rows, attr


def organ(pipe):
    low, high = pipe.surface.bounds
    p = pipe.surface.points
    top = p[p[:, 2] == high[2]]
    radius = np.min(np.linalg.norm(top[:, :2], axis=1))
    # Negative Y faces the player. Reconstruct the straight opening
    # using its cut edges. Ignore the even smaller slit in the block below.
    corners = p[
        (abs(p[:, 0]) < radius * 0.96)
        & (p[:, 1] < -0.52 * radius)
        & (p[:, 2] < high[2] - 0.5)
        & (p[:, 2] > low[2] + 0.5)
    ]
    span = 2 * radius * pipe.values["width"]
    edges = corners[abs(abs(corners[:, 0]) - span * 0.5) < 0.002]
    if len(edges) < 4:
        raise ValueError(f"{pipe.name}: unresolved mouth")
    width = np.ptp(edges[:, 0])
    height = np.ptp(edges[:, 2])
    length = high[2] - (edges[:, 2].max() + edges[:, 2].min()) / 2
    if abs(length - pipe.values["length"]) > 0.005:
        raise ValueError(f"{pipe.name}: inconsistent length {length}")
    slit = 2 * radius * pipe.values["slit"]
    return jet(
        length * 0.001, radius * 0.001, width * 0.001, height * 0.001, slit * 0.001, 28
    )


def cane(pipe, stop):
    p = pipe.surface.points
    rim = pipe.surface.bounds[1, 2]
    radius = np.min(np.linalg.norm(p[p[:, 2] == rim, :2], axis=1))
    plug = pipe.local(stop.world(stop.surface.points))
    rise = np.max(plug[:, 2]) - pipe.surface.bounds[0, 2]
    if abs(rise - stop.values["rise"]) > 0.01:
        raise ValueError("stop height")
    length = rim - np.max(plug[:, 2])
    r = radius * 0.001
    f, rows, attr = jet(length * 0.001, r, r * 1.25, r * 1.44, r * 0.23, 22, True)
    attr.update(rise_mm=rise)
    return f, rows, attr


def build(model):
    if model.slug == "ocarina":
        return vessel(model)
    keys = model.slug == "pipe-organ"
    net = Network(
        model, "pipe", "flue" if keys else "breath", 0.5, 0.31, 1.8, 0.26, True
    )
    net.properties.update(speed_m_s=AIR)
    for t in model.play("key" if keys else "air_inlet"):
        if keys:
            n = t["sound"]["note"]
            pipe = model[f"pipe_{n:03}"]
            f, rows, attrs = organ(pipe)
            other = [pipe.name, "chest"]
            pan = 0.6 * pipe.centre[0] / model["chest"].surface.size[0]
        else:
            pipe = model[t["node"]]
            stop = model[pipe.name.replace("pipe_", "stop_")]
            f, rows, attrs = cane(pipe, stop)
            n = round(midi(f))
            other = [stop.name]
            pan = None
        i = net.system(pipe.name, "jet", n, f, attrs, rows, pan=pan)
        x = np.linspace(0.0, attrs["length_mm"], 65)
        r = attrs["bore_mm"] * 0.5
        orders = [row[3] for row in rows if row[3]][:9]
        k = np.array(orders) * f * 2 * np.pi / AIR
        # Positive x goes away from the open end of the cane and away
        # from the mouth of a flue. Apply the measured end correction.
        distance = (x[-1] - x) * 0.001
        if attrs["stopped"]:
            y = np.cos(k[:, None] * distance)
        else:
            y = np.sin(k[:, None] * (distance + 0.0006 * r))
        q = np.stack((y, np.zeros_like(y)), axis=-1)
        net.systems[i]["motion"] = {
            "kind": "bore",
            "profile_mm": np.column_stack((x, x * 0 + r)).round(4).tolist(),
            "orders": list(map(int, orders)),
            "pressure": np.rint(q * 127).astype(int).reshape(len(k), -1).tolist(),
        }
        net.route(n, t["node"], [i], also=other)
        net.checks.append(
            {
                "node": pipe.name,
                "note": n,
                "offset_cents": cents(f, hz(n)),
                "passive_cents": cents(attrs["passive_hz"], f),
            }
        )
    return net


def conductance(radius, wall):
    """Parallel neck conductance in metres for a port with two end corrections."""
    return np.pi * radius**2 / (wall + 1.57 * radius)


def chamber(item, centres):
    """Cross-check analytic frustum integration against the exported solid.

    Reconstruct the exterior loft from ellipses at the two rims. The
    displacement outside the cavity includes the pierced portions of the roof.
    """
    from scipy.spatial import ConvexHull

    p = item.surface.points
    top = item.surface.bounds[1, 2]
    # Select the lower rim of each actual drill. Interior vertices on a
    # curved outer wall can lie above that plane.
    thickness = []
    roof = p[abs(p[:, 2] - top) < 1e-4]
    radii = []
    for x in centres:
        dist = np.linalg.norm(roof[:, :2] - x, axis=1)
        radius = np.min(dist)
        if radius < 1 or (abs(dist - radius) < 0.006).sum() < 24:
            raise ValueError(f"{item.name}: missing port at {x}")
        radii.append(np.median(dist[abs(dist - radius) < 0.006]))
        ring = p[abs(np.linalg.norm(p[:, :2] - x, axis=1) - radii[-1]) < 0.003, 2]
        thickness.append(top - ring.min())
    wall = np.median(thickness)
    if np.ptp(thickness) > 0.002:
        raise ValueError("ports do not traverse a common roof")
    full = ConvexHull(p[(abs(p[:, 2]) < 1e-5) | (abs(p[:, 2] - top) < 1e-5)]).volume
    volume = full - item.surface.volume - math.pi * np.dot(radii, radii) * wall
    a, b = item.values["length"] * 0.5, item.values["depth"] * 0.5
    lo, hi = (a - wall, b - wall), (0.84 * a - wall, 0.82 * b - wall)
    truth = (
        np.pi
        * (top - wall)
        / 6
        * sum(
            np.prod(q) * m for q, m in [(lo, 1), ((np.array(lo) + hi) / 2, 4), (hi, 1)]
        )
    )
    if abs(volume / truth - 1) > 0.004 or abs(wall - item.values["wall"]) > 0.002:
        raise ValueError(f"{item.name}: volume discrepancy {volume / truth}")
    return float(volume) * 1e-9, np.array(radii) * 0.001, wall * 0.001


def vessel(model):
    inlet = model["duct"]
    net = Network(model, "pipe", "breath", 0.43, 0.28, 1.6, 0.21, True)
    volume = 0.0
    conduct = []
    window = None
    for k in ("top", "back"):
        face = model[k]
        controls = [t for t in model.play("tone_hole") if t["node"] == k]
        centres = [face.local(t["contact"]["origin"])[:2] for t in controls]
        if k == "top":
            edge = face.local(inlet.world([0, 0, 0]))[:2]
            centres.append(edge + np.array([0, face.values["window"] * 0.5]))
        v, r, w = chamber(face, centres)
        volume += v
        if k == "top":
            window = conductance(r[-1], w)
            net.properties.update(window_mm=2000 * r[-1])
            r = r[:-1]
        for j, s in enumerate(r):
            net.properties[f"{k}_{j + 1}_mm"] = s * 2000
            conduct.append(conductance(s, w))
    if not window or len(conduct) != 10:
        raise ValueError("expected a ten-hole vessel")
    holes = np.array(conduct)
    masks = np.arange(1 << len(holes))
    opened = (masks[:, None] >> np.arange(len(holes))) & 1
    area = window + opened @ holes
    # Low-frequency, common-pressure regime. Hand shading varies the
    # effective conductance of one aperture between its closed and open values.
    freq = AIR / (2 * np.pi) * np.sqrt(area / volume)
    base, ceiling = freq.min(), freq.max()
    net.properties.update(
        volume_cm3=volume * 1e6,
        closed_hz=base,
        open_hz=ceiling,
        window_conductance_mm=window * 1000,
        jet_mm=inlet.values["gap"],
        patterns=len(masks),
    )
    for j, c in enumerate(holes):
        net.properties[f"conductance_{j + 1}_mm"] = c * 1000
    old = 0
    for n in range(round(midi(base)), round(midi(ceiling)) + 1):
        target = np.clip(
            volume * (2 * math.pi * hz(n) / AIR) ** 2, area.min(), area.max()
        )
        # Penalize excessive finger changes and multi-hole shades. Among
        # feasible solutions prefer whole holes, then one consistent sequence.
        nearest = np.abs(1200 * np.log2(freq / hz(n)))
        candidates = []
        for j, c in enumerate(holes):
            depth = (target - area) / c
            ok = np.flatnonzero(
                (opened[:, j] == 0) & (depth >= -1e-7) & (depth <= 1 + 1e-7)
            )
            for i in ok:
                a = float(np.clip(depth[i], 0, 1))
                mask = int(masks[i])
                active = mask | (1 << j) if a > 0.5 else mask
                score = (
                    2.5 * min(a, 1 - a)
                    + 0.13 * (old ^ active).bit_count()
                    + 0.03 * int(mask).bit_count()
                )
                candidates.append((score, mask, j, a, active))
        if nearest.min() <= 6:
            # Prefer a discrete, reproducible solution over fractional
            # opening. Keep the physical pitch error for the player.
            admissible = np.flatnonzero(nearest <= min(nearest.min() + 1.6, 6))
            mask = min(
                (int(i) for i in admissible),
                key=lambda i: nearest[i] + 0.46 * (old ^ i).bit_count(),
            )
            old, j, shade = mask, 0, 0.0
        else:
            _, mask, j, shade, old = min(candidates)
        if shade > 0.999999:
            mask |= 1 << j
            shade = 0
        ctrl = {
            "holes": mask,
            "shade_hole": (j + 1 if shade > 1e-6 else 0),
            "shade": shade,
        }
        f = AIR / (2 * np.pi) * math.sqrt((area[mask] + shade * holes[j]) / volume)
        q = 24 / (1 + 0.6 * (f / base - 1))
        rows = [
            path(f * j, 1.6, (1 if j == 1 else 0.24 / j**1.84), j)
            for j in range(1, 28)
            if f * j <= CUTOFF
        ]
        rows.append(path(f, math.log(1000) * q / (math.pi * f), 0.15))
        attrs = dict(
            conductance_mm=1000 * (area[mask] + shade * holes[j]),
            passive_q=q,
            volume_cm3=volume * 1e6,
            **ctrl,
        )
        i = net.system("top", "vessel", n, f, attrs, rows)
        net.route(n, "duct", [i], also=["top", "back"], attrs=ctrl)
        net.checks.append(
            dict(
                note=n,
                offset_cents=cents(f, hz(n)),
                unshaded_cents=nearest.min(),
                **ctrl,
            )
        )
    return net
