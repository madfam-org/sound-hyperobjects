"""Pressure-driven free reeds, from clamped strip to varying aperture.

Frequencies of the isolated strip include rotary inertia and shear. A small
entrained volume of air moves with the reed. The flow calculation integrates
the side and tip openings over a pressure cycle. Absolute air loading, damping,
reed lift under pressure and chamber partitioning require physical measurement.
"""

from __future__ import annotations

import math

import numpy as np

from .beam import flex
from .field import AIR, CUTOFF, RHO_AIR, Network, cents, hz, midi, note, path

STEEL = (202e9, 7850, 202e9 / 2.60)
BRASS = (104e9, 8500, 104e9 / 2.68)


def opening(
    length, width, thickness, set_height, plate, clearance, shape, drive, samples=1024
):
    """Effective open area in m² for a cycle. The reed can pass through its slot."""
    if min(length, width, thickness, plate, clearance) <= 0:
        raise ValueError("nonpositive reed dimension")
    angle = np.arange(samples) * 2 * np.pi / samples
    w = drive * set_height * np.cos(angle)

    # Positive motion opens the slot. If the strip passes fully through
    # the plate, the airflow path opens again on the opposite face.
    def throat(y):
        return np.hypot(
            clearance, np.maximum.reduce([y, -y - plate - thickness, np.zeros_like(y)])
        )

    u = np.linspace(0.0, 1.0, 49)
    position = u[:, None] * set_height + w * shape(u)[:, None]
    gap = throat(position)
    span = length / (len(u) - 1)
    aperture = span * (2 * gap.sum(axis=0) - gap[0] - gap[-1]) + width * gap[-1]
    area = (width + 2 * clearance) * (length + clearance)
    return 1 / np.sqrt(1 / aperture**2 + 1 / area**2)


def periodic(flow, f, corner):
    """Radiated volume acceleration, with a bounded high frequency response."""
    h = np.arange(1, min(len(flow) // 2, math.floor(CUTOFF / f)) + 1)
    coeff = np.fft.rfft(flow)[h] * 1j * h / (1 + 1j * h * f / corner)
    if not len(h) or abs(coeff[0]) < 1e-16:
        raise ValueError("silent reed")
    return coeff / abs(coeff[0])


def dimensions(reed, slot):
    p = reed.surface.points
    lo, hi = reed.surface.bounds
    grip = -2 * lo[1]
    start = grip / 2
    lift = np.min(p[p[:, 1] == hi[1], 2]) - lo[2]
    stock = hi[2] - lift - lo[2]
    length = hi[1] - start
    width = hi[0] - lo[0]
    # Reconstruct all four internal slot edges in the reed frame.
    s = slot.surface
    faces = reed.local(slot.world(s.points))
    inner = faces[abs(faces[:, 0]) < s.size[0] * 0.49]
    active = np.min(inner[:, 1])
    side = np.ptp(inner[:, 0]) * 0.5 - width * 0.5
    tip = np.max(inner[:, 1]) - hi[1]
    if (
        min(side, tip, lift) <= 0
        or abs(side - tip) > 0.001
        or abs(active - start) > 0.001
        or abs(inner[:, 2].max() - lo[2]) > 0.001
    ):
        raise ValueError(f"{reed.name}: plate does not support the root")
    # Slant length and true normal thickness preserve the mass of the solid.
    true = math.hypot(length, lift)
    return (
        np.array(
            [true, width, stock * length / true, lift, s.size[2], 0.5 * (side + tip)]
        )
        * 0.001
    )


def tongue(model, reed, slot, material):
    length, width, stock, lift, plate, gap = dimensions(reed, slot)
    branch = flex(
        [[0, stock], [length, stock]],
        width,
        material,
        fixed=True,
        resolution=12,
        modes=5,
    )
    bare = branch.hz[0]

    def shape(u):
        return branch.shape(u * length)[:, 0]

    # Ideal added mass for a strip of width b in unbounded potential flow.
    # The actual strip and air fields share the same displacement shape.
    air = math.pi / 4 * RHO_AIR * width / (stock * material[1])
    f = bare / math.sqrt(1 + air)
    drive = 2.65 if model.slug == "harmonica" else 2.18
    flow = opening(length, width, stock, lift, plate, gap, shape, drive)
    coeff = periodic(flow, f, min(14000, 1.1 * AIR / (2 * math.pi * width)))
    attack = max(0.008, 3.25 / f)
    attrs = {
        "length_mm": length * 1000,
        "stock_mm": stock * 1000,
        "width_mm": width * 1000,
        "active_mg": length * width * stock * material[1] * 1e6,
        "effective_mg": branch.modal_kg[0] * 1e6,
        "bare_hz": bare,
        "set_mm": lift * 1000,
        "clearance_mm": gap * 1000,
        "plate_mm": plate * 1000,
        "open_mm2": np.max(flow) * 1e6,
        "leak_mm2": np.min(flow) * 1e6,
        "air_mass_ratio": air,
        "attack_ms": attack * 1e3,
        "tip_ratio": drive,
        "second_hz": branch.hz[1] / math.sqrt(1 + air),
    }
    rows = [
        path(f * k, 1.2, abs(z), k, phase=np.angle(z))
        for k, z in enumerate(coeff, 1)
        if abs(z) > 0.00026
    ]
    # Initial impact transients and ring-down are distinct from the flow harmonics.
    for j, mode in enumerate(branch.hz[1:], 1):
        freq = mode / math.sqrt(1 + air)
        if freq <= CUTOFF:
            rows.append(path(freq, 0.135 / j, 0.078 * j ** (-1.8)))
    outline = shape(np.linspace(0.0, 1.0, 65))
    return (
        f,
        attrs,
        rows,
        np.rint(32767 * outline / max(abs(outline))).astype(int).tolist(),
    )


def _chest_volume(surface, wall):
    """Feed volume in mm³, excluding blind recesses in the outer (-Y) face."""
    width, depth, height = surface.size
    if not 0 < wall < depth:
        raise ValueError("reed chest wall")
    # The plenum starts at the inside of the front wall. The stem guides
    # open to the player. Integrate their depth against signed XZ area.
    # Outer faces have zero depth and straight pocket sides project to
    # zero area. Keep the rounded inner wall coordinates out of this sum.
    points = surface.points - surface.bounds[0]
    faces = surface.triangles
    outer = points[faces, 1].max(axis=1) < wall - 0.002
    a, b, c = points[faces[outer].T]
    area_y = np.cross(b - a, c - a)[:, 1] / 2
    recess = -area_y @ ((a[:, 1] + b[:, 1] + c[:, 1]) / 3)
    return width * depth * height - surface.volume - recess


def _enclosure(net):
    """Volume and first axial resonances of the actual feed passage."""
    model = net.model
    if model.slug == "harmonica":
        comb = model["comb"]
        s = comb.surface
        chamber = (np.prod(s.size) - s.volume) * 0.1
        width = comb.values["pitch"] - comb.values["web"]
        height = s.size[2]
        length = chamber / (width * height)
        f = AIR * 250 / (length + 0.61 * math.sqrt(width * height / math.pi))
        net.properties.update(
            channel_mm=length, channel_cm3=chamber * 0.001, channel_hz=f
        )
        net.body.extend(
            path(f * k, 0.008 / k, 0.16 / k) for k in (1, 3, 5, 7) if f * k <= CUTOFF
        )
        return
    (folds,) = model.by_type("accordion-bellows")
    width, length, height = folds.surface.size
    wall = folds.values["wall"]
    bottom = folds.surface.points
    # Use material behind the inner crests to resolve the unobstructed passage.
    h = min(np.abs(bottom[:, 2])) * 2
    if abs(h - (height - 2 * folds.values["fold"] - 2 * wall)) > 0.002:
        raise ValueError("bellows section")
    passage = (width - 2 * wall) * h
    chamber = passage * length
    run = length
    for p in model.by_type("reed-chest"):
        chamber += _chest_volume(p.surface, p.values["wall"])
        run += p.surface.size[1] - p.values["wall"]
    net.properties.update(
        reservoir_litre=chamber * 1e-6, passage_mm2=passage, feed_mm=run
    )
    for i, d in enumerate((width - 2 * wall, run, h)):
        f = AIR * 500 / d
        for n in range(1, 6):
            if f * n <= CUTOFF:
                net.body.append(path(f * n, 0.028 / (n**0.43), 0.052 / (n + 0.5 * i)))


def build(model):
    comb = model.slug == "harmonica"
    pump = model.slug == "reed-organ"
    material = BRASS if comb or pump else STEEL
    net = Network(
        model, "free-reed", "breath" if comb else "bellows", 0.88, 0.52, 0.8, 0.18, True
    )
    _enclosure(net)
    net.properties.update(
        young_gpa=material[0] * 1e-9,
        density_kg_m3=material[1],
        shear_gpa=material[2] * 1e-9,
    )
    pairs = {}
    keys = {t["sound"]["note"]: t for t in model.play("key", "button")}
    channels = {t["id"]: t for t in model.play("air_inlet")}
    for reed in model.by_type("free-reed"):
        _, _bank, way, tag = reed.name.split("_")
        slot = model["slot_" + reed.name.removeprefix("reed_")]
        direction = -1 if way in ("pull", "draw") else 1
        f, attrs, tones, shape = tongue(model, reed, slot, material)
        n = round(midi(attrs["bare_hz"]))
        if abs(cents(f, hz(n))) > 40:
            raise ValueError(f"{reed.name}: uncertain register")
        trigger = n + 12 if pump and direction < 0 else n
        attrs.update(rank=n - trigger, direction=direction if not pump else 0)
        kind = "low" if pump and direction < 0 else "main" if pump else way
        index = net.system(reed.name, "free-reed", n, f, attrs, tones, colour=kind)
        net.systems[index]["motion"] = {"kind": "reed", "shape": shape}
        net.checks.append(
            {
                "node": reed.name,
                "note": n,
                "bare_cents": cents(attrs["bare_hz"], hz(n)),
                "loaded_cents": cents(f, hz(n)),
                "aperture_mm2": attrs["open_mm2"],
            }
        )
        if comb:
            inlet = channels["hole_" + tag]
            station = inlet["contact"]["origin"][0]
            if abs(station - slot.centre[0]) > 0.01:
                raise ValueError("misaligned channel")
            verb = "Blow|Soplar" if direction > 0 else "Draw|Aspirar"
            label = "|".join(
                f"{v} {int(tag)} · {s}"
                for v, s in zip(verb.split("|"), note(n).split("|"), strict=True)
            )
            net.route(
                n,
                "comb",
                [index],
                label=label,
                also=[reed.name, slot.name],
                attrs={"direction": direction, "channel": int(tag)},
            )
        else:
            pairs.setdefault(trigger, []).append(
                (index, reed.name, slot.name, direction)
            )
    if comb:
        if len(net.ports) != 2 * len(channels):
            raise ValueError("missing blow/draw pair")
    elif set(pairs) != set(keys):
        raise ValueError("unrouted key")
    for n, group in sorted(pairs.items()):
        a, b = sorted(group, key=lambda x: -x[3])
        if a[-1] != 1 or b[-1] != -1:
            raise ValueError("wrong reed pairing")
        t = keys[n]
        net.route(
            n,
            t["node"],
            [a[0], b[0]],
            also=[a[1], a[2], b[1], b[2], "folds" if pump else "bellows"],
            attrs={
                "dip_mm": model[t["node"]].values.get("dip", 0),
                "octave_rank": int(pump),
            },
        )
    return net
