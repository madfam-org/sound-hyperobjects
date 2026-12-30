"""Resolve playable courses, split spans and stopping positions on the assembly."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .field import cents, hz, note
from .filament import Wire


@dataclass
class Stop:
    key: str
    index: int
    pitch: float
    start: np.ndarray
    extra: float
    mode: str


def crown(part, y):
    if part.slug == "arched-stop":
        # Sample the upper envelope of the actual arched crown at this string.
        v = part.surface.points
        edges = part.surface.triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
        y0 = y - part.offset[1]
        a, b = v[edges.T]
        keep = (a[:, 1] < y0) & (b[:, 1] >= y0)
        a, b = a[keep], b[keep]
        if not len(a):
            return None
        z = a[:, 2] + (b[:, 2] - a[:, 2]) * (y0 - a[:, 1]) / (b[:, 1] - a[:, 1])
        return float(z.max() + part.offset[2])
    return float(part.world(part.surface.points)[:, 2].max())


def grouped(m, bank):
    sizes = {
        "baglama": [2, 2, 3],
        "charango": [2] * 5,
        "lute": [2, 2, 2, 2, 2, 1],
        "mandolin": [2] * 4,
        "oud": [1, 2, 2, 2, 2, 2],
        "qanun": [3] * 26,
        "hurdy-gurdy": [1, 1, 2, 1, 1],
    }
    if m.slug in ("piano", "harpsichord", "cimbalom"):
        by_note = {}
        for w in bank:
            by_note.setdefault(w.pitch, []).append(w)
        return [by_note[n] for n in sorted(by_note)]
    if m.slug not in sizes:
        return [[w] for w in bank]
    groups = []
    i = 0
    for length in sizes[m.slug]:
        group = bank[i : i + length]
        if any((w.pitch - group[0].pitch) % 12 for w in group):
            raise ValueError(f"A course contains unmatched notes at {m.slug} {i}")
        groups.append(group)
        i += length
    if i != len(bank):
        raise ValueError("Incomplete string inventory")
    return groups


def stop_positions(m, w: Wire, course):
    """Actual node and crown positions. Fretless contacts follow the played pitch."""
    yield Stop(w.name, 0, w.pitch, w.start, 0, "open")
    if m.slug in ("piano", "harpsichord", "cimbalom", "lyre"):
        return
    if m.slug == "harp":
        if course < 3:
            return
        letter = {0: "c", 2: "d", 4: "e", 5: "f", 7: "g", 9: "a", 11: "b"}[w.pitch % 12]
        # The rod and disc mechanisms are absent. The three control states
        # supply tension targets, without inventing physical contacts.
        for i in (-1, 1):
            yield Stop("pedal_" + letter, i, w.pitch + i, w.start, 0, "pedal")
        return
    if m.slug == "qanun":
        for i, p in enumerate(m.by_type("mandal")):
            if not p.name.startswith(f"lever_{course}_"):
                continue
            u = w.position(p.offset[0])
            step = -12 * math.log2(1 - u)
            yield Stop(
                p.name,
                int(p.name.split("_")[-1]),
                w.pitch + step,
                w.start + u * (w.end - w.start),
                0,
                "lever",
            )
        return
    if m.slug == "hurdy-gurdy" and course != 3:
        return
    if m.slug == "zither" and course > 5:
        return
    if m.slug in ("veena", "sitar") and course > 4:
        return
    stops = m.by_type("fret-wire", "tied-crown", "arched-stop", "tangent-key")
    if stops:
        for j, p in enumerate(sorted(stops, key=lambda q: q.offset[0]), 1):
            x = p.offset[0]
            u = w.position(x)
            if not 0.0001 < u < 0.99:
                continue
            step = -12 * math.log2(1 - u)
            if p.slug == "tangent-key":
                yield Stop(
                    p.name, j, w.pitch + step, w.start + u * (w.end - w.start), 0, "key"
                )
                continue
            top = crown(p, w.start[1] + u * (w.end[1] - w.start[1]))
            if top is None:
                raise ValueError("A stop does not cross this course")
            start, _, delta = w.stamp(x, top)
            yield Stop(p.name, j, w.pitch + step, start, delta, "fret")
        return
    span = {
        "violin": 36,
        "viola": 31,
        "cello": 31,
        "double-bass": 24,
        "morin-khuur": 24,
        "oud": 24,
        "shamisen": 26,
    }
    if m.slug not in span:
        return
    for j in range(1, span[m.slug] + 1):
        # These are anchor gestures on a continuous string. The player
        # can slide between them. There is no virtual row of metal frets.
        u = 1 - 2 ** (-j / 12)
        yield Stop(w.name, j, w.pitch + j, w.start + u * (w.end - w.start), 0, "slide")


def placement(w, stop, open_tension):
    """Keep both the passive and player-adjusted frequency.

    Tension is shared between divided spans. A pedal changes the tension
    aim. A player can intonate a stopped note by ear. For a fret retain
    the actual speaking length and pressure on the crown.
    """
    T = open_tension + stop.extra
    f, attrs = w.span(T, stop.start)
    target = hz(stop.pitch)
    raw = f
    if stop.mode == "pedal":
        T = w.tension(target)
        f, attrs = w.span(T, stop.start)
    elif stop.mode == "slide":
        ideal = math.sqrt(
            (T + math.sqrt(T * T + 16 * w.mu * w.EI * (math.pi * target) ** 2))
            / (8 * w.mu * target**2)
        )
        stop.start = w.end - (w.end - w.start) * (ideal / w.length)
        f, attrs = w.span(T, stop.start)
    attrs.update(
        start_ratio=1 - attrs["length_mm"] / (w.length * 1000),
        stop=stop.index,
        offset_cents=cents(f, hz(round(stop.pitch))),
        passive_cents=cents(raw, target),
        pressure_n=stop.extra,
    )
    return f, attrs


def title(pitch, course, stop, lane):
    n = math.floor(pitch + 0.5)
    cent = round(100 * (pitch - n))
    eng, spa = note(n).split("|")
    if cent:
        eng += f" {cent:+} ct"
        spa += f" {cent:+} ct"
    if lane in ("piano", "harpsichord", "cimbalom"):
        return n, f"{eng}|{spa}"
    if stop.mode == "pedal":
        en, es = ("flat", "bemol") if stop.index < 0 else ("sharp", "sostenido")
    elif stop.mode == "lever":
        en, es = f"lever {stop.index}", f"mandal {stop.index}"
    elif stop.mode == "fret":
        en, es = f"fret {stop.index}", f"traste {stop.index}"
    elif stop.mode == "slide":
        en, es = f"position {stop.index}", f"posición {stop.index}"
    elif stop.mode == "key":
        en, es = f"key {stop.index}", f"tecla {stop.index}"
    elif lane == "harp":
        en, es = "natural", "natural"
    elif lane == "hurdy-gurdy":
        en = es = {1: "trompette", 2: "mouche", 3: "chanters", 4: "tenor", 5: "bass"}[
            course
        ]
        es = {3: "cantoras", 5: "bajo"}.get(course, en)
    elif lane == "sitar" and course > 7:
        en, es = "sympathetic", "simpática"
    else:
        en, es = "open", "al aire"
    return n, f"{eng} · {course} · {en}|{spa} · {course} · {es}"
