"""Heads, cavities and coupled drum resonances measured from a digital assembly."""

from __future__ import annotations

from dataclasses import replace
from math import atan2, pi

import numpy as np
from scipy.linalg import eigvalsh
from scipy.optimize import brentq

from .field import AIR, CUTOFF, RHO_AIR, Network, hz, path
from .membrane import Film, Patch, Vessel, disk, mass_matrix, modes, ray

# Chosen tuning of the free batter (Hz) and fraction of its tension on
# the resonant side. A percussion key number is a trigger, not a pitch.
KIT = {
    "kick": (69, 0.96, -0.02),
    "snare": (246, 1.34, 0.09),
    "floor": (103, 0.98, 0.39),
    "low": (135, 1.07, 0.13),
    "high": (164, 1.10, -0.19),
}


def rings(part):
    """All distinct profile corners of a turned solid in ascending z."""
    p = part.surface.points
    a = np.column_stack((np.hypot(p[:, 0], p[:, 1]), p[:, 2]))
    return np.unique(a.round(4), axis=0)


def volume(shell):
    """Trace the entire inner contour from the cylindrical seat down to the foot."""
    stations = rings(shell)
    v = shell.values
    z = v["foot"] + (v["depth"] - v["foot"]) * np.array(
        [0, 0.045, 0.08, 0.14, 0.245, 0.365, 0.49, 0.65, 0.79, 0.885, 0.965, 1.0]
    )
    r = []
    for level in z:
        p = stations[(abs(stations[:, 1] - level) < 0.0003) & (stations[:, 0] > 0.5)]
        if not len(p):
            raise ValueError("Missing cavity transition")
        r.append(np.min(p[:, 0]))
    a = np.array(r[:-1])
    b = np.array(r[1:])
    if abs(b[-1] - (v["diameter"] * 0.5 - v["wall"])) > 0.001:
        raise ValueError("Unexpected bearing")
    return float(np.sum(pi * np.diff(z) * (a * a + a * b + b * b) / 3)) * 1.0e-9


def load(film, patch):
    """Four rings including a thin step at the edge. Integrate actual thickness."""
    c = rings(patch)
    radii = np.array([patch.values["spot"] * r for r in (0, 0.81, 0.943, 1.0)])
    thickness = np.r_[
        c[:, 1].max(), [c[abs(c[:, 0] - r) < 0.0004, 1].max() for r in radii[1:]]
    ]
    shift = film.local(patch.offset)
    if abs(shift[2] - film.values["stock"]) > 0.0002:
        raise ValueError("Detached load")
    p = Patch(
        1980, float(np.linalg.norm(shift[:2])) / 1000, radii / 1000, thickness / 1000
    )
    if abs(p.mass / (1.0e-9 * patch.surface.volume * p.density) - 1) > 0.002:
        raise ValueError("Paste integral disagrees with the mesh")
    return p


def film(part, tension=1):
    t = part.surface.bounds[1, 2] * 0.001
    if abs(t - part.values["stock"] * 0.001) > 1.0e-8:
        raise ValueError("Film thickness mismatch")
    return (
        Film(1100, t, 2.65e8, 0.35, tension)
        if part.slug == "loaded-membrane"
        else Film(1395, t, 3.62e9, 0.38, tension)
    )


def rim(part, hoop):
    r = part.values["diameter"] / 2
    v = hoop.values
    if v["diameter"] != 2 * r:
        raise ValueError("Hoop and film out of register")
    # The loaded skin binds along the entire tie annulus. Plastic films
    # break over the centre line of the narrow lip at the bearing edge.
    return 0.001 * (
        r - (v["grip"] if part.slug == "loaded-membrane" else v["lip"] * 0.5)
    )


def force(vessel, head, pitch, patch=None, order=1, cut=65):
    """Tension needed for the selected lowest sector mode of a centred head.

    Offset loads use the same tension as the equivalent centred head. Their
    frequency splitting is an output, not something removed by retuning.
    """
    b = disk(order, cut, vessel, [head])
    if patch is not None:
        b.mass += mass_matrix([b], vessel.radius, replace(patch, offset=0))

    def error(t):
        stiffness = b.stiffness + np.diag(b.wave_number * (t - head.tension))
        return (
            eigvalsh(stiffness, b.mass, subset_by_index=(0, 0))[0]
            - (2 * pi * pitch) ** 2
        )

    return float(brentq(error, 0.0, 1.0e5))


def response(entry, name, angle, films):
    s = entry[0]
    f = s.frequency
    # The radiative decay follows the half-space resistance. A residual rim
    # loss and lossy bending damp poorly radiating, high-order modes.
    tissue = name in ("bayan", "dayan")
    loss = {
        "kick": 10.1,
        "snare": 8.3,
        "bayan": 5.7,
        "dayan": 5.3,
        "bowl": 1.81,
        "frame": 12.0,
    }.get(name, 6.6)
    material = films[0]
    bending = material.rigidity * material.mass * (2 * pi * f / material.tension) ** 2
    edge = pi * f * (0.00044 + (0.009 if tissue else 0.012) * bending / (1 + bending))
    rad = RHO_AIR * AIR * s.radiation * 0.5
    leak = 0.37 * (f / 440) ** 0.55
    if name == "snare":
        loss += 35 * (1 - min(1, s.side))
    if name == "kick":
        loss += 15 * f / 600
    t60 = np.log(1000) / (loss + edge + rad + leak)
    y = ray(entry, angle)
    level = np.max(abs(y))
    # An impulse deposits energy proportional to the inverse effective mass.
    # The sparse radiation floor accounts for noncircularity and shell pickup.
    strength = np.sqrt((rad + leak) / s.mass)
    if name in ("kick", "floor", "low", "high"):
        strength *= 0.36 + 0.64 * np.sqrt(s.side)
    if name == "bowl" and s.radial_index == 1 and s.n in (1, 2, 3, 4, 5):
        strength *= 1.24
    return t60, y, strength * level


def sample(voice, films, name, angle=0, limit=148):
    rows = []
    for entry in voice:
        s = entry[0]
        if not 20 < s.frequency < CUTOFF:
            continue
        t60, y, amp = response(entry, name, angle, films)
        # Keep short wavelengths. The mallet footprint is adjustable per hit.
        if amp < 1.0e-8:
            continue
        rows.append((s, amp, t60, y))
    selected = sorted(
        rows,
        key=lambda t: t[1] ** 2 * t[2] / (1 + (t[0].frequency / 2200) ** 2),
        reverse=True,
    )[:limit]
    weight = max(t[1] for t in selected)
    return [
        path(s.frequency, t60, amp / weight, s.n, 3, y) for s, amp, t60, y in selected
    ]


def props(vessel, head, solved, patch=None):
    attr = {
        "radius_mm": vessel.radius * 1000,
        "cavity_l": vessel.volume * 1000,
        "thickness_mm": 1000 * head.stock,
        "mass_g": 1000 * head.mass * pi * vessel.radius**2,
        "tension_n_m": head.tension,
        "density_kg_m3": head.density,
        "bending_nm": head.rigidity,
        "modes_solved": len(solved),
    }
    if patch:
        attr.update(
            load_g=1000 * patch.mass,
            load_radius_mm=1000 * patch.radius[-1],
            load_offset_mm=1000 * patch.offset,
            plateau=1 + patch.thickness[0] * patch.density / head.mass,
        )
    for n in range(6):
        sector = [
            q.frequency
            for q, _, _ in solved
            if q.n == n and q.radial_index == 1 and q.side > 0.1
        ]
        if sector:
            attr[f"mode_{n}_1_hz"] = sector[0]
    return attr


def kettle(net, cut=56):
    model = net.model
    head = film(model["head"])
    r = rim(model["head"], model["hoop"])
    bowl = model["bowl"]
    vessel = Vessel(r, volume(bowl) / (pi * r * r))
    n = model.play("pad")[0]["sound"]["note"]
    head = replace(head, tension=force(vessel, head, hz(n), cut=cut))
    solved = modes(vessel, [head], cut=cut, number=420)
    attr = props(vessel, head, solved)
    attr.update(shell_g=bowl.surface.volume * 0.00893)
    f = attr["mode_1_1_hz"]
    net.checks.append(dict(f0=f, **attr))
    i = net.system(
        "head", "kettle", n, f, attr, sample(solved, [head], "bowl", limit=202), pan=0
    )
    # Split the continuous tuning span into keyboard shortcuts. Preserve
    # changed tension, air resonance and mode ratios at each point.
    net.route(
        n,
        "head",
        [i],
        also=["bowl", "hoop"],
        attrs={"radius": 0.727, "tension_n_m": head.tension},
    )
    for key in range(n - 5, n + 5):
        if key == n:
            continue
        h = replace(head, tension=force(vessel, head, hz(key), cut=cut))
        variants = modes(vessel, [h], cut=cut, number=420)
        other = props(vessel, h, variants)
        f = other["mode_1_1_hz"]
        j = net.system(
            "head",
            "kettle",
            key,
            f,
            other,
            sample(variants, [h], "bowl", limit=202),
            pan=0,
        )
        net.route(
            key,
            "head",
            [j],
            also=["bowl", "hoop"],
            attrs={"radius": 0.727, "tension_n_m": h.tension},
        )
    net.ports.sort(key=lambda p: p["note"])


def tabla(net, name, cut=56):
    model = net.model
    head = model[name + "_skin"]
    spot = model[name + "_syahi"]
    hoop = model[name + "_rim"]
    patch = load(head, spot)
    r = rim(head, hoop)
    vessel = Vessel(r, volume(model[name]) / (pi * r * r))
    h = film(head)
    n = head.values["note_number"]
    h = replace(h, tension=force(vessel, h, hz(n), patch, cut=cut))
    solved = modes(vessel, [h], patch=patch, cut=cut, number=360)
    attr = props(vessel, h, solved, patch)
    f = attr["mode_1_1_hz"]
    net.checks.append(
        dict(name=name, f0=f, spectrum=[s.frequency for s, _, _ in solved[:14]], **attr)
    )
    for t in model.play("pad"):
        if t["node"] not in (head.name, spot.name):
            continue
        pos = head.local(t["contact"]["origin"])[:2]
        radius = float(np.linalg.norm(pos)) / (r * 1000)
        angle = atan2(pos[1], pos[0]) if patch.offset else 0
        group = sample(solved, [h], name, angle, 154)
        i = net.system(
            head.name,
            "loaded-skin",
            n,
            f,
            attr,
            group,
            colour=t["id"],
            pan=0.29 if name == "dayan" else -0.29,
        )
        target = "Treble|Agudo" if name == "dayan" else "Bass|Grave"
        label = "|".join(
            f"{a} · {t['label'][b]}"
            for a, b in zip(target.split("|"), ("en", "es"), strict=True)
        )
        net.route(
            n,
            t["node"],
            [i],
            label=label,
            also=[name, head.name, spot.name, hoop.name],
            attrs={"radius": radius, "angle_rad": angle},
        )


def build(model):
    touch = model.slug == "tabla"
    net = Network(
        model,
        "percussion",
        "finger" if touch else "mallet",
        0.69,
        0.42 if touch else 0.34,
        1.15 if touch else 1.9,
        0.064,
    )
    if touch:
        for name in ("dayan", "bayan"):
            tabla(net, name)
        # Reuse the two measured points on each head. The paired gesture
        # reaches both membranes independently, each at its own radius.
        bright, spot, bass, heavy = net.ports
        for t, u, label in (
            (bright, bass, "Paired rings|Dos aros"),
            (spot, bass, "Centre and bass|Centro y bajo"),
            (bright, heavy, "Treble and bass spot|Agudo y centro grave"),
        ):
            data = dict(t["controls"])
            data.update(
                bass_radius=u["controls"]["radius"],
                bass_angle_rad=u["controls"]["angle_rad"],
            )
            net.route(
                t["note"],
                t["node"],
                t["sources"] + u["sources"],
                label=label,
                also=[*t["also"], u["node"], *u["also"]],
                attrs=data,
            )
    elif model.slug == "timpani":
        kettle(net)
    elif model.slug == "drum-kit":
        net.drive = "stick"
        net.duration_ms = 0.64
        net.hardness = 0.68
        for name in KIT:
            cylinder(net, name)
    elif model.slug == "tambourine":
        net.drive = "finger"
        bare(net)
    else:
        raise ValueError(model.slug)
    return net


NAMES = {
    "kick": "Kick|Bombo",
    "snare": "Snare|Caja",
    "low": "Low tom|Tom medio",
    "floor": "Floor tom|Tom de piso",
    "high": "High tom|Tom agudo",
    "ride": "Ride|Platillo de ritmo",
    "crash": "Crash|Platillo de acento",
    "hat": "Hi-hat|Contratiempos",
    "hat_pedal": "Hi-hat pedal|Pedal de contratiempos",
    "kick_pedal": "Kick pedal|Pedal de bombo",
}


def strands(net, head, n, pan):
    """Elastic wire modes and geometry of the intermittent contact with the film."""
    p = net.model["snares"]
    v = p.values
    length = (v["diameter"] - 2 * v["inset"]) * 0.001
    a = v["wire"] * 0.001
    mu = 7850 * a * a
    ei = 1.93e11 * a**4 / 12
    target = p.world([0, -v["diameter"] / 2, -v["drop"] - v["wire"] / 2])
    gap = float(head.local(target)[2]) - head.values["stock"]
    if not 0 < gap < 1:
        raise ValueError(f"Unexpected snare clearance {gap:.2f} mm")
    modes = []
    pitch = []
    # Resolve the 16 separate square wires from their mid-span section.
    cut = p.surface.section(1, -v["diameter"] / 2)
    per = v["pitch"]
    centres = np.unique(np.rint(cut[:, 0] / per - 0.5)) * per + 0.5 * per
    if len(centres) != 16:
        raise ValueError("Incomplete wire set")
    for x in centres:
        load = 5.9 * (1 - 0.036 * (x / (8 * per)) ** 2 + 0.015 * np.sin(9 * x / per))
        k = np.arange(1, 23) * pi / length
        f = np.sqrt((load * k**2 + ei * k**4) / mu) / (2 * pi)
        pitch.append(f[0])
        for order, fr in enumerate(f, 1):
            # In the far field, each wire has a short, diffuse response.
            modes.append(
                path(
                    fr,
                    0.155 / (1 + 0.028 * order),
                    0.11 * order**0.28,
                    order,
                    phase=(order * x * 1.61) % (2 * pi),
                )
            )
    attrs = {
        "clearance_mm": gap,
        "wires": len(centres),
        "width_mm": v["wire"],
        "span_mm": length * 1000,
        "pitch_mm": per,
        "nominal_force_n": 5.9,
    }
    return net.system(
        p.name, "snares", n, np.median(pitch), attrs, modes, colour="rattle", pan=pan
    )


def cylinder(net, name, cut=38):
    m = net.model
    shell = m[name]
    v = shell.values
    batter = m[name + "_batter"]
    rear = m[name + "_resonant"]
    n = batter.values["note_number"]
    r = rim(batter, m[batter.name + "_hoop"])
    span = np.linalg.norm(batter.offset - rear.offset)
    if abs(span - v["depth"]) > 0.001:
        raise ValueError("Cylinder lost contact")
    depth = span * 0.001 * ((v["diameter"] / 2 - v["wall"]) * 0.001 / r) ** 2
    volume = Vessel(r, depth, v["vent"] * 0.0005, v["wall"] * 0.001)
    h = film(batter)
    f, ratio, pan = KIT[name]
    k = 2.4048255577 / r
    tension = h.mass * (2 * pi * f / k) ** 2 - h.rigidity * k * k
    heads = (replace(h, tension=tension), film(rear, tension * ratio))
    solved = modes(volume, heads, cut=cut, number=330)
    attrs = props(volume, heads[0], solved)
    attrs.update(
        dry_hz=f,
        vent_mm=v["vent"],
        back_mm=heads[1].stock * 1000,
        back_tension_n_m=heads[1].tension,
        port_hz=solved[0][0].frequency,
    )
    principal = next(
        s.frequency
        for s, _, _ in solved
        if s.side > 0.08 and s.n == 0 and s.frequency > 0.4 * f
    )
    net.checks.append(dict(name=name, f0=principal, **attrs))
    rows = sample(solved, heads, name, limit=172)
    i = net.system(
        batter.name, "coupled-heads", n, principal, attrs, rows, colour=name, pan=pan
    )
    also = [rear.name, shell.name]
    indices = [i]
    if name == "snare":
        indices.append(strands(net, rear, n, pan))
        also.append("snares")
    net.route(
        n,
        batter.name,
        indices,
        label=NAMES[name],
        also=also,
        attrs={"radius": 0.21 if name == "kick" else 0.33},
    )
    if name == "kick":
        pedal = m["kick_pedal"]
        net.route(
            n,
            pedal.name,
            indices,
            label=NAMES["kick_pedal"],
            also=[*also, batter.name],
            attrs={"radius": 0.074, "arm_mm": pedal.values["reach"]},
        )


def bare(net):
    m = net.model
    head = m["head"]
    r = rim(head, m["rim"])
    h = film(head, 850)
    vessel = Vessel(r)
    n = head.values["note_number"]
    solved = modes(vessel, [h], cut=38)
    f = solved[0][0].frequency
    attrs = props(vessel, h, solved)
    net.checks.append(dict(name="frame", f0=f, **attrs))
    idx = net.system(
        "head", "open-film", n, f, attrs, sample(solved, [h], "frame"), pan=0
    )
    net.route(
        n,
        "head",
        [idx],
        label="Strike|Golpear",
        also=["rim", "frame"],
        attrs={"radius": 0.51},
    )
