"""Compile the string assemblies, connected soundboxes and playing actions.

Open, fixed, movable, continuous, split and pedal-controlled lengths use
their own placement rules. The resulting graphs do not need a waveform,
a fitted note sample or a CAD runtime in order to sound.
"""

from __future__ import annotations

import math

from . import enclosure, hammer, structure
from .field import Network, cents, hz
from .filament import common_tensions, stretch, wires
from .stops import grouped, placement, stop_positions, title


def driver(m):
    # Fraction from the nut, indentation hardness, contact duration, texture.
    # A jack, bow wheel, hammer or plectrum can override the contact per wire.
    if m.slug in ("piano", "cimbalom"):
        return Network(m, "hammered", "hammer", 0.117, 0.54, 1.7, 0.046)
    if m.slug in enclosure.ARCH or m.slug in ("morin-khuur", "hurdy-gurdy"):
        return Network(
            m,
            "bowed",
            "wheel" if m.slug == "hurdy-gurdy" else "bow",
            0.895,
            0.54,
            7.0,
            0.057,
            True,
            0.17,
        )
    if m.by_type("magnetic-pickup"):
        return Network(m, "electric", "pick", 0.828, 0.67, 0.48, 0.021)
    if m.slug in ("veena", "sitar", "shamisen"):
        return Network(m, "lute", "plectrum", 0.84, 0.81, 0.39, 0.041)
    if m.slug in ("mandolin", "banjo", "oud", "baglama", "zither", "qanun"):
        return Network(
            m,
            "lute" if m.slug not in ("zither", "qanun") else "board",
            "pick",
            0.795,
            0.72,
            0.46,
            0.032,
        )
    if m.slug == "harpsichord":
        return Network(m, "keyboard", "jack", 0.15, 0.79, 0.285, 0.028)
    if m.slug in ("harp", "lyre"):
        return Network(m, "frame", "pluck", 0.55, 0.42, 0.965, 0.018)
    return Network(m, "lute", "pluck", 0.791, 0.48, 0.84, 0.026)


def keyboard(m, wire):
    tag = f"{wire.pitch:03d}"
    part = m[("jack_" if m.slug == "harpsichord" else "hammer_") + tag]
    bearing = m["course_" + tag]
    v = wire.end - wire.start
    beta = float((part.offset - wire.start) @ v / (v @ v))
    if abs(beta - bearing.values["fraction"]) > 0.0001:
        raise ValueError(f"Off-axis strike for {tag}")
    return part, bearing, beta


def tuning(m, bank):
    if m.slug == "cimbalom":
        return common_tensions(bank)
    pitch = stretch({w.pitch: w for w in bank}) if m.slug == "piano" else {}
    return {w.name: w.tension(hz(w.pitch + pitch.get(w.pitch, 0) / 100)) for w in bank}


def role(m, wire):
    if m.slug == "sitar" and "taraf" in wire.name:
        return "sympathetic"
    if m.slug == "hurdy-gurdy":
        if any(key in wire.name for key in ("first", "second")):
            return "chanter"
        return "buzz" if "trompette" in wire.name else "drone"
    if m.slug in ("sitar", "veena") and (
        "main" not in wire.name or wire.name == "string_main_5"
    ):
        return "pulse"
    if m.slug == "banjo" and wire.name == "string_05":
        return "drone"
    return "main"


def parameters(m, wire, T, attr, size, rank, start):
    colour = role(m, wire)
    label = "wire"
    related = []
    law = "wire"
    if m.slug in enclosure.ARCH or m.slug == "morin-khuur":
        law = "friction"
        label = "bow"
        b = m["bridge"]
        i = int(wire.name.split("_")[-1])
        attr.update(
            bridge_height_mm=b.surface.size[2], foot_span_mm=b.values["spacing"]
        )
        related.append(b.name)
        if f"after_{i}" in m.parts:
            after = m[f"after_{i}"]
            length = after.surface.size[0] * 0.001
            attr.update(after_hz=wire.frequency(T, length), after_mm=length * 1000)
            related.append(after.name)
    elif m.slug == "hurdy-gurdy":
        law = "friction"
        label = "wheel"
        wheel = m["wheel"]
        attr.update(structure.rolling_contact(wheel, wire, start))
        related.extend(["wheel", "crank"])
        if colour == "buzz":
            related.append("dog")
    elif m.slug in ("sitar", "veena"):
        law = "curved"
        label = "jawari"
        related.append(wire.name.replace("string_", "contact_"))
    elif m.slug == "shamisen" and wire.pitch == 48:
        label = "sawari"
        p = m.by_type("sawari-contact")[0]
        attr.update(ridge_mm=p.surface.size[0], ridge_peak_mm=p.surface.size[2])
        related.append(p.name)
    elif m.slug in ("bass-guitar", "electric-guitar"):
        law = "magnetic"
        label = "blade"
        related.extend(p.name for p in m.by_type("magnetic-pickup", "indexed-dial"))
        attr.update(
            inductance_h=3.61 if m.slug == "bass-guitar" else 2.62,
            coil_ohm=8200 if m.slug == "bass-guitar" else 6670,
            capacitance_pf=530,
            load_kohm=250,
        )
    elif m.slug in ("piano", "harpsichord"):
        p, b, strike = keyboard(m, wire)
        attr.update(strike=strike)
        related.extend([p.name, b.name])
        if m.slug == "piano":
            label = "felt"
            attr.update(head_mm=p.values["head"])
        else:
            label = "quill"
            attr.update(quill_mm=p.values["height"])
    elif m.slug == "cimbalom":
        label = "mallet"
        attr.update(head_mm=8.0, strike=0.213)
        related.append("damper")
    else:
        label = "pluck"
    # Very small departures from exact unison at common tensions are
    # exposed as estimates. The outer pair beats symmetrically.
    if size > 1:
        spread = 0.46 if m.slug == "piano" else 0.37 if m.slug == "cimbalom" else 1.45
        attr["unison_cents"] = (rank - (size - 1) * 0.5) * spread
    return law, label, colour, related


def build(m):
    net = driver(m)
    bank = sorted(
        wires(m), key=lambda w: int(w.name.split("_")[-1]) if m.slug == "banjo" else 0
    )
    groups = grouped(m, bank)
    T = tuning(m, bank)
    solution = enclosure.solve(m, n=21, resolution=279, order=6)
    ids = structure.link(net, solution, bank)
    net.properties.update(
        spans=len(bank),
        groups=len(groups),
        total_tension_n=sum(T.values())
        if m.slug != "cimbalom"
        else sum(T[p.name] for p in bank if p.name.split("_")[2] == "1"),
    )
    for course, group in enumerate(groups, 1):
        lanes = [list(stop_positions(m, w, course)) for w in group]
        for row in zip(*lanes, strict=True):
            sources = []
            related = []
            anchor = row[0]
            target = anchor.key
            extra = {}
            for rank, (w, stop) in enumerate(zip(group, row, strict=True)):
                f, attr = placement(w, stop, T[w.name])
                attr.update(
                    course=course,
                    contact=ids[w.name],
                    open_note=w.pitch,
                    intended_hz=hz(stop.pitch),
                )
                attrs = parameters(m, w, T[w.name], attr, len(group), rank, stop.start)
                law, label, colour, also = attrs
                if net.drive == "hammer" and rank == 0:
                    physics, forces = hammer.layers(
                        f,
                        attr["dispersion"],
                        attr["impedance_ns_m"],
                        attr["strike"],
                        attr["head_mm"],
                        w.pitch,
                        len(group),
                        m.slug == "cimbalom",
                    )
                    extra.update(physics)
                    net.structure["contacts"][ids[w.name]]["impulse"] = forces
                if m.slug in ("piano", "harpsichord"):
                    target = f"key_{w.pitch:03d}"
                attr.update(extra)
                pos = net.system(
                    w.name, law, math.floor(stop.pitch + 0.5), f, attr, colour=colour
                )
                contact = ids[w.name]
                net.systems[pos]["motion"] = {
                    "kind": "wire",
                    "start_mm": structure.array(stop.start, 5),
                    "contact": contact,
                    "action": label,
                }
                if net.drive == "hammer":
                    net.systems[pos]["motion"]["hammer"] = ids[group[0].name]
                related.extend(also)
                sources.append(pos)
                net.checks.append(
                    {
                        "node": w.name,
                        "course": course,
                        "stop": stop.index,
                        "motion": stop.mode,
                        "pitch": stop.pitch,
                        "f0": float(f),
                        "tension_n": attr["tension_n"],
                        "dispersion": attr["dispersion"],
                        "passive_cents": float(attr["passive_cents"]),
                        "playing_cents": cents(f, hz(stop.pitch)),
                    }
                )
            n, name = title(anchor.pitch, course, anchor, m.slug)
            net.route(
                n,
                target,
                sources,
                label=name,
                also=related,
                attrs={
                    "course": course,
                    "position": anchor.index,
                    "interval_cents": round((anchor.pitch - group[0].pitch) * 100, 4),
                },
            )
    return net
