"""Metal percussion driven by the meridian in each particular twin."""

from __future__ import annotations

from math import pi

import numpy as np
from scipy.special import jv

from .drums import NAMES
from .field import AIR, CUTOFF, RHO_AIR, Network, path
from .membrane import integrate
from .shell import Alloy, Solid, strip


def radiation(obj, rows):
    """Far-field projection of the vibrating surface, including cancellations.

    Above the first travelling-wave band this is an estimate. An open sheet
    radiates as a dipole at long wavelengths. The floor approximates losses
    at attached parts and imperfections that break circular symmetry.
    """
    if not rows:
        return []
    r, z = obj.trace.T
    a = np.gradient(obj.s) * r
    u, w = integrate(-1, 1, 16)
    k = np.array([m.frequency for m in rows]) * (2 * pi / AIR)
    disp = np.array([m.displacement for m in rows])
    m = rows[0].order
    arg = k[:, None, None]
    b = jv(m, arg * r * np.sqrt(1 - u[:, None] ** 2))
    projection = np.einsum(
        "ijk,ik->ij", b * np.exp(1j * arg * z * u[:, None]), a * disp
    )
    # Express the integrated squared projection relative to a plane-wave load.
    weight = np.sum(disp**2 * a, axis=1)
    result = k**2 * np.sum(abs(projection) ** 2 * w, axis=1) / weight
    return np.minimum(1.65, result) * weight * (pi if m else 2 * pi)


def gather(obj, tag, *, orders, number):
    rows = []
    for n in range(orders):
        candidates = [a for a in obj.solve(n, number) if 22 <= a.frequency < CUTOFF]
        if not candidates:
            continue
        values = radiation(obj, candidates)
        for m, radiated in zip(candidates, values, strict=True):
            f = m.frequency
            # Power carried off by the air removes energy from the ringing shell.
            damping = 0.5 * RHO_AIR * AIR * radiated / m.mass
            support = {
                "bell": 0.87,
                "gong": 0.78,
                "jingle": 21.0,
                "hat": 13.0,
                "bottom": 12.0,
            }.get(tag, 1.86)
            loss = pi * f * (0.000113 if tag == "bell" else 0.00026)
            leak = 0.044 * (f / 1200) ** 0.75
            t60 = np.log(1000) / (support + loss + leak + damping)
            output = np.sqrt((damping + leak) / m.mass)
            # Modal energy from an impulse falls with the contact width.
            width = {"bell": 0.034, "gong": 0.052, "jingle": 0.084}.get(tag, 0.012)
            output *= np.exp(-0.5 * (m.order * width) ** 2)
            # Symmetric deformation couples little to a free lateral force
            # on the handbell's shoulder.
            if tag == "bell":
                output *= 0.039 if n <= 1 else 1.0
            rows.append((m, t60, output))
    return sorted(rows, key=lambda a: a[0].frequency)


def shape(obj, tag, rows, limit):
    def project(item):
        m, t60, amp = item
        radius = 0.94 if tag in ("bell", "jingle") else 0.79
        u = np.interp(radius * obj.s[-1], obj.s, m.displacement)
        return (
            amp
            * np.sqrt(t60)
            * (0.38 + abs(u))
            / (1 + (m.frequency / 13200) ** 2) ** 0.4
        )

    keep = sorted(rows, key=project, reverse=True)[:limit]
    # Retain the lowest member of the leading sectors even if it radiates weakly.
    for n in range(7):
        candidate = next((t for t in rows if t[0].order == n), None)
        if candidate is not None and all(t is not candidate for t in keep):
            keep.append(candidate)
    maximum = max(g for _, _, g in keep)
    data = []
    for m, t60, amp in keep:
        x = np.linspace(0, obj.s[-1], 65 if tag != "jingle" else 25)
        y = np.interp(x, obj.s, m.displacement)
        data.append(path(m.frequency, t60, amp / maximum, m.order, 3, y))
    return data


def cast(net, part, n, tag, pan):
    tiny = tag == "jingle"
    bell = tag == "bell"
    gong = tag == "gong"
    material = Alloy(8540, 1.02e11, 0.35) if tiny else Alloy()
    sheet = strip(part)
    # Resolve the centre constraint of the turned grip. The suspended
    # cymbals and gong are free, without rigid translations or rotations.
    support = net.model["handle"].values["radius"] * 0.0007 if bell else 0
    step = 0.00195 if tiny else (0.005 if bell else 0.006)
    obj = Solid(sheet, material, step=step, clamp=support)
    v = part.values
    if tiny:
        pivot = pi * (v["pin"] * 0.001) ** 2 * v["height"] * 0.001
        predicted = 2 * obj.volume + pivot
    else:
        predicted = obj.volume
    volume = part.surface.volume * 1.0e-9
    if abs(predicted / volume - 1) > 0.002:
        raise ValueError(
            f"{tag} cross-section volume disagreement {predicted / volume}"
        )
    order, count, limit = (
        (12, 5, 35) if tiny else ((18, 19, 120) if bell else (49, 23, 386))
    )
    rows = gather(obj, tag, orders=order, number=count)
    data = shape(obj, tag, rows, limit)
    anchor = 0 if gong else 2
    f0 = next(m.frequency for m, _, _ in rows if m.order == anchor)
    params = {
        "diameter_mm": v["diameter"],
        "mass_g": obj.mass * 1000,
        "depth_mm": 1000 * np.ptp(sheet[:, :, 1]),
        "length_mm": obj.s[-1] * 1.0e3,
        "density_kg_m3": material.density,
        "young_gpa": material.young * 1.0e-9,
        "grip_mm": support * 1.0e3,
        "modes_solved": len(rows),
        "assumed_alloy": 1,
        "wall_mm": v.get("stock", v.get("wall")),
    }
    if tiny:
        params.update(gap_mm=v["gap"], pin_mm=v["pin"], pair=1)
    if bell:
        bob = net.model["clapper"]
        params.update(
            clapper_arm_mm=bob.values["length"], clapper_radius_mm=bob.values["radius"]
        )
    net.checks.append(
        dict(name=part.name, f0=f0, volume_error=abs(predicted / volume - 1), **params)
    )
    idx = net.system(part.name, "metal-shell", n, f0, params, data, colour=tag, pan=pan)
    x = np.linspace(0, 1, 65)
    outline = (
        np.column_stack(
            [np.interp(x * obj.s[-1], obj.s, obj.trace[:, i]) for i in range(2)]
        )
        * 1.0e3
    )
    net.systems[idx]["motion"] = {
        "kind": "meridian",
        "profile_mm": outline.round(4).tolist(),
    }
    return idx


def build(model):
    if model.slug in ("drum-kit", "tambourine"):
        from .drums import build as drum

        net = drum(model)
    else:
        net = Network(model, "percussion", "mallet", 0.82, 0.46, 1.84, 0.034)
    if model.slug == "tambourine":
        indices = []
        parts = model.by_type("jingle-pair")
        for p in parts:
            indices.append(cast(net, p, 54, "jingle", p.offset[0] / 285.0))
        net.ports[0]["sources"].extend(indices)
        net.ports[0]["also"].extend(p.name for p in parts)
        net.route(
            55,
            "frame",
            indices,
            also=[p.name for p in parts],
            label="Shake|Agitar",
            attrs={"radius": 0.93, "shake": 1},
        )
    elif model.slug == "drum-kit":
        for name, n, pan, x in (
            ("ride", 51, 0.52, 0.57),
            ("crash", 49, -0.32, 0.86),
            ("hat", 42, -0.54, 0.8),
        ):
            idx = cast(net, model[name], n, name, pan)
            if name == "hat":
                bottom = cast(net, model["bottom"], n, "bottom", pan)
                h = model["hat"]
                b = model["bottom"]
                # The lower cymbal faces upward, with an inverted placement.
                low = h.world(h.surface.points)[:, 2].min()
                high = b.world(b.surface.points)[:, 2].max()
                gap = low - high
                if not 0 < gap < 25:
                    raise ValueError(f"Check hi-hat orientation, {gap} mm")
                for note, title, opening in (
                    (42, "Closed hat|Charleston cerrado", 0.0),
                    (44, NAMES["hat_pedal"], 0.0),
                    (46, "Open hat|Charleston abierto", 1.0),
                ):
                    net.route(
                        note,
                        "hat_pedal" if note == 44 else name,
                        [idx, bottom],
                        label=title,
                        also=["hat", "bottom", "hat_rod"],
                        attrs={
                            "radius": x,
                            "opening": opening,
                            "gap_mm": gap,
                            "pedal": int(note == 44),
                        },
                    )
            else:
                net.route(n, name, [idx], label=NAMES[name], attrs={"radius": x})
        net.ports.sort(key=lambda p: p["note"])
    elif model.slug == "bell":
        idx = cast(net, model["casting"], 72, "bell", 0)
        net.drive = "clapper"
        net.duration_ms = 0.49
        net.route(
            72,
            "casting",
            [idx],
            label="Clapper|Badajo",
            also=["clapper", "handle"],
            attrs={"radius": 0.946},
        )
        net.route(
            73,
            "casting",
            [idx],
            label="Mallet|Mazo",
            attrs={"radius": 0.65, "mallet": 1},
        )
    elif model.slug == "cymbal":
        idx = cast(net, model["plate"], 49, "crash", 0)
        net.drive = "clash"
        net.duration_ms = 0.39
        net.route(
            49,
            "plate",
            [idx],
            label="Clash|Choque",
            also=["strap"],
            attrs={"radius": 0.996},
        )
        net.route(51, "plate", [idx], label="Bow|Cuerpo", attrs={"radius": 0.63})
    elif model.slug == "gong":
        idx = cast(net, model["plate"], 47, "gong", 0)
        net.duration_ms = 3.92
        for t in model.play("pad"):
            net.route(
                47,
                t["node"],
                [idx],
                label="|".join(t["label"][lang] for lang in ("en", "es")),
                attrs={"radius": 0.017 if t["id"] == "centre" else 0.902},
            )
    else:
        raise ValueError(model.slug)
    return net
