"""Bind a soundboard, its supports, the rear face and the enclosed air."""

from __future__ import annotations

import math

import numpy as np
from scipy import ndimage

from .cavity import coupled, reduce, room
from .field import AIR
from .plate import (
    CEDAR,
    FILM,
    HARDWOOD,
    MAPLE,
    NORWAY,
    SITKA,
    SKIN,
    Stock,
    panel,
    stiffen,
)
from .projection import Grid, holes

FRONTS = (
    "bowed-belly",
    "pear-plate",
    "delta-plate",
    "waist-plate",
    "gourd-plate",
    "morin-plate",
    "wheel-soundboard",
    "guitar-plate",
    "harp-table",
    "wing-soundboard",
    "cimbalom-table",
    "zither-table",
    "qanun-table",
    "shamisen-skin",
    "banjo-film",
    "solidbody-slab",
)
CASES = (
    "guitar-rim",
    "bowed-ribs",
    "pear-chamber",
    "gourd-chamber",
    "waist-chamber",
    "delta-chamber",
    "table-zither-rim",
    "wheel-case",
    "morin-box",
    "harp-case",
    "wing-rim",
    "shamisen-box",
    "lyre-bowl",
    "open-pot",
)
BRIDGES = (
    "guitar-bridge",
    "saddle-rail",
    "long-bridge",
    "bowed-bridge",
    "banjo-bridge",
    "qanun-bridge",
    "skin-bridge",
    "buzzing-bridge",
    "guitar-saddle",
)
SKINS = {"banjo", "lyre", "shamisen"}
ARCH = {"violin", "viola", "cello", "double-bass"}


def material(m, back):
    if m.slug == "classical-guitar":
        wood = (
            Stock(15.5e9, 2.2e9, 1.45e9, 0.34, 740)
            if back
            else Stock(13e9, 0.70e9, 0.54e9, 0.35, 405)
        )
        return wood, 0, 0.014
    if m.slug == "shamisen":
        return SKIN, 6400 if not back else 5770, 0.027
    if m.slug == "banjo":
        return FILM, 4530, 0.012
    if m.slug == "lyre":
        return SKIN, 2900, 0.027
    if back:
        return (MAPLE if m.slug in ARCH else HARDWOOD), 0, 0.014
    if m.by_type("solidbody-slab"):
        return MAPLE, 0, 0.019
    if m.slug in ("lute", "oud", "charango"):
        return CEDAR, 0, 0.015
    if m.slug in ARCH or m.slug in (
        "harp",
        "harpsichord",
        "piano",
        "morin-khuur",
        "cimbalom",
    ):
        return NORWAY, 0, 0.013
    return SITKA, 0, 0.014


def bearings(m, plate):
    """Mass of the web and end bearings. Do not extend the crown height over
    the length of the web. Only the web stiffens the plate along the grain.
    """
    grid = plate.space.grid
    anchors = []
    loads = []
    for p in m.by_type("course-bearing"):
        h = p.values["base"] * 0.001
        w = p.values["width"] * 0.001
        L = p.values["length"] * 0.001
        n = 51
        s = (np.arange(n) + 0.5) * L / n
        xyz = p.world(np.column_stack((np.zeros(n), 1000 * s, np.zeros(n))))
        xy = grid.local(xyz)[:, :2]
        vector = xy[-1] - xy[0]
        direction = vector / np.linalg.norm(vector)
        H = plate.space.at(xy, direction)
        d = plate.stock_m
        k = (
            MAPLE.long
            * w
            * h
            * (
                h**2 / 12
                + (0.5 * (h + d)) ** 2 / (1 + MAPLE.long * h / (plate.stock.long * d))
            )
        )
        plate.stiffness += k * L / n * (H.T @ H)
        mu = MAPLE.density * w * h * L
        extra = MAPLE.density * p.surface.volume * 1e-9 - mu
        mass = np.full(n, mu / n)
        mass[[0, -1]] += extra * 0.5
        anchors.extend(xy)
        loads.extend(mass)
    if anchors:
        for i in range(0, len(anchors), 350):
            plate.point(anchors[i : i + 350], loads[i : i + 350])


def attach(m, plate, back):
    grid = plate.space.grid
    for p in m.by_type("guitar-brace", "bass-bar"):
        if ("back" in p.name) != back:
            continue
        stiffen(plate, p, NORWAY)
    if back:
        return
    for p in m.by_type(*BRIDGES):
        if p.slug == "bowed-bridge":
            d = p.values["spacing"] * 0.5
            feet = grid.local(p.world([[0, -d, 0], [0, d, 0]]))[:, :2]
            plate.point(feet, p.surface.volume * 1e-9 * MAPLE.density * 0.5)
        elif p.slug == "guitar-saddle":
            stiffen(plate, p, Stock(16e9, 16e9, 6.4e9, 0.25, 1800), transfer=0.24)
        elif p.slug == "banjo-bridge":
            stiffen(plate, p, MAPLE, transfer=0.018)
        elif p.slug == "qanun-bridge":
            # A tall rail resting on individual patches of skin.
            stiffen(plate, p, MAPLE, transfer=0.027)
        else:
            stiffen(
                plate,
                p,
                HARDWOOD,
                transfer=0.78 if p.slug in ("guitar-bridge", "saddle-rail") else 0.18,
            )
    for p in m.by_type(
        "course-block",
        "mandal-bed",
        "harp-eye",
        "jawari-face",
        "end-rider",
        "magnetic-pickup",
        "bridge-skin",
    ):
        xy = grid.local(p.centre)[:2]
        if np.all(xy >= grid.lo) and np.all(xy <= grid.lo + grid.span):
            rho = {"magnetic-pickup": 1940, "harp-eye": 2030, "bridge-skin": 950}.get(
                p.slug, 762.0
            )
            plate.point(xy, p.surface.volume * 1e-9 * rho)
    for p in m.by_type("guitar-rosette"):
        a = np.arange(72) * math.pi / 36
        r = (p.surface.size[0] + p.values.get("hole_diameter", 87)) * 0.25
        xy = grid.local(
            p.world(np.column_stack([r * np.cos(a), r * np.sin(a), 0 * a]))
        )[:, :2]
        plate.point(xy, HARDWOOD.density * p.surface.volume * 1e-9 / len(xy))
    bearings(m, plate)


def board(m, p, width, n, resolution, back=False):
    grid = Grid(p, resolution)
    work = grid.layer
    if m.slug in ("lyre", "banjo"):
        # The vertical folded skin is clamped over the pot. Its mass is
        # supported by the shell, not part of the freely vibrating membrane.
        stock = p.values["stock"] * 0.001
        centre = np.median(work.centre[work.present])
        work.thickness[work.present] = stock
        work.moment[work.present] = stock * centre
    stock, tension, loss = material(m, back)
    intervals = np.maximum(9, np.rint(n * np.sqrt(grid.span / max(grid.span)))).astype(
        int
    )
    if p.slug == "wing-soundboard":
        intervals += 4
    if p.slug == "solidbody-slab":
        # Two compliant supports on the player. The slab can move bodily.
        piece = panel(grid, stock, intervals)
        for a, b, k in ((0.18, 0.5, 1.5e6), (0.81, 0.8, 7.1e5), (0.73, 0.28, 6.4e5)):
            piece.point(grid.lo + grid.span * [a, b], 0, k)
    else:
        piece = panel(
            grid,
            stock,
            intervals,
            width=width,
            curved=m.slug in ARCH,
            tension=tension,
            slip=2.2 if m.slug in ARCH else 0 if tension else 42,
            restraint=4e3 if m.slug in ARCH else 2.6e4 if tension else 1.15e6,
        )
    attach(m, piece, back)
    return reduce(piece, 68 if back else 112, loss, -1 if back else 1)


def chamber(m, first, second, rim, brace):
    grid = first.plate.space.grid
    ports = grid.openings.copy()
    if m.slug == "qanun":
        # Four closed skin windows do not act as open ports.
        labels, num = ndimage.label(ports)
        for j in range(1, num + 1):
            region = labels == j
            if np.mean(grid.xy[region, 0]) > -0.1:
                ports[region] = False
    if m.slug == "harp":
        shell = grid.project(rim)
        rear = ndimage.binary_fill_holes(shell.present) & ~shell.present & grid.cover
        conductance = holes(grid, rear, rim.values["wall"] * 0.001)
    elif m.slug == "lyre":
        conductance = 0.0
    else:
        conductance = holes(grid, ports, first.plate.stock_m)
    return room(grid, rim, second, brace, conductance, ports, m.slug == "harp")


def post_load(m, first, second):
    if not m.by_type("sound-post"):
        return None
    (p,) = m.by_type("sound-post")
    g = first.plate.space.grid
    L = p.surface.size[2] * 0.001
    # Longitudinal compression with finite transverse bearing compliance
    # at each end. A backed post has a separate dynamic rear displacement.
    A = p.surface.volume * 1e-9 / L
    c = L / NORWAY.long + first.plate.stock_m / first.plate.stock.cross
    if second:
        c += second.plate.stock_m / second.plate.stock.cross
    else:
        c += m.by_type("morin-box")[0].values["back"] * 0.001 / MAPLE.cross
    return g.local(p.centre)[:2], A / c, NORWAY.density * A * L


def solve(m, n=15, resolution=201, order=5):
    (front,) = [p for p in m.by_type(*FRONTS) if p.name != "back"]
    back = m.parts.get("back")
    rims = m.by_type(*CASES)
    rim = rims[0] if rims else None
    width = 0.0
    if rim:
        v = rim.values
        width = 0.001 * (
            v.get("wall", 0.0) + v.get("lining", v.get("lining_width", 0.0))
        )
        if front.slug == "banjo-film":
            width += 0.0005 * (front.surface.size[0] - front.values["diameter"])
    first = board(m, front, width, n, resolution)
    second = board(m, back, width, n, resolution, True) if back else None
    interior = None
    if rim and rim.slug not in ("open-pot", "wing-rim"):
        brace = m.by_type("guitar-brace", "bass-bar", "sound-post")
        interior = chamber(m, first, back, rim, brace)
    post = post_load(m, first, second)
    return coupled(first, second, interior, post=post, order=order, count=144)


def report(body):
    a = body.front.plate
    b = body.back.plate if body.back else None
    r = body.interior
    f = body.front.freq
    props = {
        "front_kg": a.weight,
        "front_m2": a.space.grid.layer.present.sum() * a.space.grid.area,
        "stock_mm": a.stock_m * 1000,
        "front_first_hz": f[0],
        "back_kg": b.weight if b else 0,
        "back_first_hz": body.back.freq[0] if b else 0,
        "body_hz": body.hz[0],
        "port_mm2": r.area * 1e6 if r else 0,
        "cavity_litres": r.volume * 1000 if r else 0,
        "conductance_mm": r.vent * 1000 if r else 0,
        "rigid_air_hz": AIR / (2 * math.pi) * math.sqrt(r.vent / r.volume) if r else 0,
    }
    return props
