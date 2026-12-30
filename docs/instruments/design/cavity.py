"""Coupled air and structural modes of a musical soundbox.

Use outward-positive displacements on both plates. The air variables
are displaced volumes. A single reference pressure plus lateral standing
waves share one compressibility and a common aperture flux. Modal masses
are unity after the final eigensolve. These are small-signal estimates.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import pi

import numpy as np
from scipy import linalg, ndimage
from scipy.spatial.distance import cdist

from .field import AIR, RHO_AIR
from .plate import Plate, eig
from .projection import extend


def blocks(grid, keep, side):
    ii, jj = np.nonzero(keep)
    x, y = np.array(grid.size)
    rows = np.maximum(1, np.rint(np.asarray(grid.size) * side / max(grid.size))).astype(
        int
    )
    code = (ii * rows[0] // x) * rows[1] + jj * rows[1] // y
    _, index, counts = np.unique(code, return_inverse=True, return_counts=True)
    return index, counts


def average(index, counts, data):
    flat = np.zeros((len(counts), data.shape[1]))
    np.add.at(flat, index, data)
    return flat / counts[:, None]


@dataclass
class PlateModes:
    plate: Plate
    freq: np.ndarray
    basis: np.ndarray
    xy: np.ndarray
    area: np.ndarray
    values: np.ndarray
    height: np.ndarray
    loss: float
    side: int

    def weight(self, xy):
        return self.plate.space.at(xy) @ self.basis

    def exterior(self):
        """Added fluid inertia in an open half space at low ka."""
        d = cdist(self.xy, self.xy)
        np.fill_diagonal(d, 1)
        kernel = 1 / (2 * pi * d)
        np.fill_diagonal(kernel, 1 / np.sqrt(pi * self.area))
        surface = self.values * self.area[:, None]
        return RHO_AIR * (surface.T @ kernel @ surface)


def reduce(plate, count=84, loss=0.013, side=1, subdivisions=31):
    f, b = plate.spectrum(count)
    S = plate.space
    grid = S.grid
    active = grid.layer.present
    index, n = blocks(grid, active, subdivisions)
    xy = average(index, n, grid.xy[active])
    from scipy.sparse import csr_matrix

    sum_rows = csr_matrix(
        (np.ones(len(index)), (index, np.arange(len(index)))),
        shape=(len(n), len(index)),
    )
    shape = ((sum_rows @ S.q) @ b) / n[:, None]
    z = np.bincount(index, weights=grid.layer.centre[active]) / n
    return PlateModes(plate, f, b, xy, n * grid.area, shape, z, loss, side)


@dataclass
class Interior:
    depth: np.ndarray
    volume: float
    count: int
    area: float
    vent: float
    centre: np.ndarray
    points: np.ndarray


def room(grid, rim, other, parts, vent, openings=None, back_ports=False):
    """Integrate the space between the two interior faces or the inside of a shell."""
    if openings is None:
        openings = grid.openings
    inside = extend(grid.layer.bottom, grid.layer.present)
    outer = grid.project(rim)
    if other is not None:
        second = grid.project(other)
        base = extend(second.top, second.present)
        d = np.clip(inside - base - outer.thickness, 0, None)
    else:
        base = extend(outer.top, outer.present)
        d = np.maximum(0, inside - base)
    d *= grid.cover
    if back_ports:
        # Rear ports are visible through the gaps in the slanted enclosure.
        holes = ndimage.binary_fill_holes(outer.present) & ~outer.present
        openings = holes & grid.cover
    points = grid.xy[openings]
    centre = (
        np.mean(points, axis=0) if len(points) else grid.xy[grid.cover].mean(axis=0)
    )
    volume = grid.area * d.sum() - sum(p.surface.volume * 1e-9 for p in parts)
    if volume <= 0:
        raise ValueError("Empty or inverted cavity")
    d *= volume / (grid.area * d.sum())
    return Interior(
        d,
        float(volume),
        ndimage.label(openings)[1],
        float(openings.sum() * grid.area),
        vent,
        centre,
        points,
    )


def acoustic_basis(grid, depth, order):
    """Rigid cavity Ritz problem, depth-integrated over the actual irregular plan.

    The reference eigenfunction is one. Every higher eigenfunction has
    zero volume mean and unit volume mean square.
    """
    active = depth > 0
    xy = grid.xy[active]
    w = depth[active]
    w /= w.sum()
    orders = np.array(
        [
            (m, n)
            for m in range(order + 1)
            for n in range(order + 1)
            if 0 < m * m + n * n <= order * order
        ]
    )
    if len(orders) == 0:
        return np.zeros(0), lambda a: np.ones((len(a), 1))
    k = orders * pi / grid.span

    def cosines(p):
        z = (p - grid.lo)[:, None, :] * k[None, :, :]
        return np.cos(z[:, :, 0]) * np.cos(z[:, :, 1])

    c = cosines(xy)
    offset = w @ c
    c -= offset
    z = (xy - grid.lo)[:, None, :] * k[None, :, :]
    dx = -np.sin(z[:, :, 0]) * np.cos(z[:, :, 1]) * k[:, 0]
    dy = -np.cos(z[:, :, 0]) * np.sin(z[:, :, 1]) * k[:, 1]
    k2, T = linalg.eigh((dx.T * w) @ dx + (dy.T * w) @ dy, (c.T * w) @ c)

    def basis(points):
        return np.column_stack([np.ones(len(points)), (cosines(points) - offset) @ T])

    return k2, basis


@dataclass
class Solution:
    front: PlateModes
    back: PlateModes | None
    interior: Interior | None
    hz: np.ndarray
    t60: np.ndarray
    modes: np.ndarray
    emission: np.ndarray
    force: np.ndarray
    parts: int
    airflow: np.ndarray
    loss: np.ndarray

    def at(self, positions):
        """Normalised displacement per mode at each bridge contact in instrument mm."""
        xy = self.front.plate.space.grid.local(np.asarray(positions))[:, :2]
        return self.front.plate.space.at(xy) @ self.force

    def profile(self, shape):
        grid = self.front.plate.space.grid
        axes = [
            np.linspace(0, n - 1, m).round().astype(int)
            for n, m in zip(grid.size, shape)
        ]
        ix = np.ix_(*axes)
        xy = grid.xy[ix]
        value = self.front.plate.space.at(xy.reshape(-1, 2)) @ self.force
        value[~grid.layer.present[ix].ravel()] = 0
        return grid.layer.present[ix], value


def radiation(boards, coupled, freq, piston, interior):
    """Far field at a listening position and radiation losses over a hemisphere.

    Only shape and relative polarity are returned. No pressure calibration or room IR.
    """
    view = np.array(
        [
            [0.18, 0.29],
            [0, 0],
            [-0.38, 0.23],
            [0.31, -0.61],
            [-0.82, -0.28],
            [0.10, 0.82],
            [-0.47, -0.66],
            [0.72, 0.23],
        ]
    )
    rays = np.column_stack((view, np.sqrt(1 - np.sum(view**2, axis=1))))
    centre = boards[0].xy.mean(axis=0)
    pos = np.r_[centre, boards[0].height.mean()]
    k = 2 * pi * freq / AIR
    out = np.zeros((len(rays), len(k)), dtype=complex)
    start = 0
    for p in boards:
        r = np.column_stack([p.xy, p.height]) - pos
        projection = r @ rays.T
        shape = (p.area[:, None] * p.values) @ coupled[start : start + len(p.freq)]
        start += len(p.freq)
        for j, a in enumerate(projection.T):
            visible = 1 if p.side > 0 else 0.7 / (1 + 1j * k * 0.04)
            out[j] += visible * np.sum(shape * np.exp(-1j * a[:, None] * k), axis=0)
    if piston is not None:
        points = interior.points
        if len(points) == 0:
            points = interior.centre.reshape(1, 2)
        for j, a in enumerate(((points - centre) @ view.T).T):
            out[j] += piston * np.mean(np.exp(-1j * a[:, None] * k), axis=0)
    damping = RHO_AIR * AIR * k**2 / (2 * pi) * np.mean(abs(out) ** 2, axis=0)
    return out[0], damping


def coupled(
    front, back=None, interior=None, *, post=None, order=5, count=116, external=True
):
    boards = [front] + ([back] if back else [])
    grid = front.plate.space.grid
    lengths = [len(p.freq) for p in boards]
    dry = sum(lengths)
    n = dry
    if interior:
        k2, basis = acoustic_basis(grid, interior.depth, order)
        port = interior.vent > 0
        n += len(k2) + int(port)
    M = np.zeros((n, n))
    K = np.zeros((n, n))
    D = np.zeros((n, n))
    s = 0
    for p, num in zip(boards, lengths):
        box = np.s_[s : s + num, s : s + num]
        M[box] = np.eye(num)
        if external:
            M[box] += p.exterior()
        omega = 2 * pi * p.freq
        K[box] = np.diag(omega**2)
        D[box] = np.diag(omega * p.loss)
        s += num
    if post is not None:
        xy, stiffness, mass = post
        vector = np.zeros(n)
        s = 0
        for p, num in zip(boards, lengths):
            vector[s : s + num] = p.weight(xy)[0]
            M[s : s + num, s : s + num] += (mass / len(boards)) * np.outer(
                vector[s : s + num], vector[s : s + num]
            )
            s += num
        K += stiffness * np.outer(vector, vector)
    if interior:
        B = np.zeros((len(k2) + 1, n))
        s = 0
        for p, num in zip(boards, lengths):
            B[:, s : s + num] = (basis(p.xy).T * p.area) @ p.values
            s += num
        ratio = RHO_AIR / interior.volume
        nonuniform = np.arange(dry, dry + len(k2))
        B[1:, nonuniform] = np.eye(len(k2))
        M[nonuniform, nonuniform] = ratio / k2
        D[nonuniform, nonuniform] = ratio * 0.016 * AIR / np.sqrt(k2)
        if port:
            xy = (
                interior.points
                if len(interior.points)
                else interior.centre.reshape(1, 2)
            )
            B[:, -1] = basis(xy).mean(axis=0)
            M[-1, -1] = RHO_AIR / interior.vent
            D[-1, -1] = (
                M[-1, -1] * 0.034 * AIR * np.sqrt(interior.vent / interior.volume)
            )
        K += ratio * AIR**2 * (B.T @ B)
    f, U = eig(K, M, count)
    # Give each eigenvector a reproducible orientation. Physical residues
    # depend on the product of two projections, so signs cancel.
    anchor = U[np.argmax(np.abs(U[: len(front.freq)]), axis=0), np.arange(len(f))]
    U[:, anchor < 0] *= -1
    flow = U[-1] if interior and port else None
    volume, R = radiation(boards, U, f, flow, interior)
    C = np.sum(U * (D @ U), axis=0) + R
    # Bound the reduced damping in the presence of nearly pure acoustic modes.
    C = np.clip(C, 2 * pi * f * 0.004, 2 * pi * f * 0.25)
    t60 = 2 * np.log(1000) / C
    force = front.basis @ U[: len(front.freq)]
    return Solution(
        front,
        back,
        interior,
        f,
        t60,
        U,
        volume,
        force,
        dry,
        np.zeros(len(f)) if flow is None else flow,
        C,
    )
