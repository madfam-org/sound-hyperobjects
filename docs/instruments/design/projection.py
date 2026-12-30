"""Through-thickness integrals on a soundboard frame and aperture conductivity.

All geometry calculations here use metres. A signed scanline counts enclosed
material even when a projection passes through multiple solids or a recess.
Integer ranges are half open so a shared edge is counted only once.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import linalg, ndimage
from scipy.spatial.distance import cdist


def sequence(start, stop):
    lengths = np.maximum(0, stop - start)
    index = np.repeat(np.arange(len(start)), lengths)
    return index, np.arange(len(index)) + (start - np.cumsum(lengths) + lengths)[index]


@dataclass
class Layer:
    thickness: np.ndarray
    bottom: np.ndarray
    top: np.ndarray
    moment: np.ndarray

    @property
    def present(self):
        return self.thickness > 1e-7

    @property
    def centre(self):
        return np.divide(
            self.moment,
            self.thickness,
            out=np.zeros_like(self.moment),
            where=self.present,
        )


def scan(points, triangles, size):
    """Z at each crossing on the XY integer lattice. Origins follow the array index order."""
    faces = points[triangles]
    a, b, c = faces.transpose(1, 0, 2)
    determinant = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (
        c[:, 0] - a[:, 0]
    )
    keep = np.abs(determinant) > 1e-11
    faces = faces[keep]
    signs = np.sign(determinant[keep])
    ordered = np.take_along_axis(
        faces, np.argsort(faces[:, :, 0], axis=1)[:, :, None], axis=1
    )
    a, b, c = ordered.transpose(1, 0, 2)
    rows, ix = sequence(
        np.maximum(0, np.ceil(a[:, 0]).astype(int)),
        np.minimum(size[0], np.ceil(c[:, 0]).astype(int)),
    )
    a, b, c = a[rows], b[rows], c[rows]

    def at_x(p, q):
        t = (ix - p[:, 0]) / (q[:, 0] - p[:, 0])
        return p[:, 1:] + t[:, None] * (q[:, 1:] - p[:, 1:])

    split = (ix < b[:, 0])[:, None]
    u = at_x(a, c)
    v = at_x(np.where(split, a, b), np.where(split, b, c))
    lower = np.minimum(u[:, 0], v[:, 0])
    upper = np.maximum(u[:, 0], v[:, 0])
    hit, iy = sequence(
        np.maximum(0, np.ceil(lower).astype(int)),
        np.minimum(size[1], np.ceil(upper).astype(int)),
    )
    t = (iy - u[hit, 0]) / (v[hit, 0] - u[hit, 0])
    z = u[hit, 1] + t * (v[hit, 1] - u[hit, 1])
    sign = signs[rows[hit]]
    pixel = ix[hit] * size[1] + iy
    return pixel, z, sign


def moments(points, triangles, size):
    pixel, z, sign = scan(points, triangles, size)
    n = math.prod(size)
    low = np.full(n, np.inf)
    high = np.full(n, -np.inf)
    np.minimum.at(low, pixel, z)
    np.maximum.at(high, pixel, z)

    def accumulate(q):
        return np.bincount(pixel, weights=q, minlength=n).reshape(size)

    count = accumulate(sign)
    h = accumulate(sign * z)
    m = accumulate(sign * z * z * 0.5)
    if np.any(count) or np.min(h) < -1e-7:
        raise ValueError("The projected mesh is not closed or consistently oriented")
    return Layer(h, low.reshape(size), high.reshape(size), m)


def extend(values, keep):
    if not np.any(keep):
        raise ValueError("No material in the projection")
    if np.all(keep):
        return values
    nearest = ndimage.distance_transform_edt(
        ~keep, return_indices=True, return_distances=False
    )
    return values[tuple(nearest)]


def match_frame(part):
    if part.slug == "harp-table":
        slope = part.values["slope"]
        a = math.hypot(1, slope)
        return np.array([[-slope / a, 1 / a, 0], [0, 0, -1], [-1 / a, -slope / a, 0]])
    if part.slug == "wing-soundboard":
        return np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
    return np.eye(3)


class Grid:
    def __init__(self, part, count=176):
        self.part = part
        self.frame = match_frame(part)
        xyz = self.local(part.world(part.surface.points))
        self.lo = xyz.min(axis=0)[:2]
        self.span = np.ptp(xyz, axis=0)[:2]
        self.size = tuple(
            np.maximum(48, np.rint(count * self.span / self.span.max())).astype(int)
        )
        self.step = self.span / np.asarray(self.size)
        self.area = float(np.prod(self.step))
        # Subcell offsets avoid slicing precisely along a symmetry plane.
        self.pivot = self.lo + self.step * np.array([0.493781, 0.504229])
        self.axes = [
            self.pivot[j] + self.step[j] * np.arange(self.size[j]) for j in (0, 1)
        ]
        self.xy = np.stack(np.meshgrid(*self.axes, indexing="ij"), axis=-1)
        self.layer = self.project(part)
        self.cover = ndimage.binary_fill_holes(self.layer.present)
        self.openings = self.cover & ~self.layer.present

    def local(self, p):
        return (np.asarray(p) @ self.frame.T) * 0.001

    def project(self, part):
        xyz = self.local(part.world(part.surface.points))
        xyz[:, :2] = (xyz[:, :2] - self.pivot) / self.step
        return moments(xyz, part.surface.triangles, self.size)

    def coarsen(self, points, values):
        idx = np.rint((points - self.pivot) / self.step).astype(int)
        ii, jj = idx.T
        valid = (ii >= 0) & (ii < self.size[0]) & (jj >= 0) & (jj < self.size[1])
        out = np.zeros(self.size)
        np.add.at(out, (ii[valid], jj[valid]), values[valid])
        return out


def conductivity(points, areas, thickness):
    """Quasi-static plug flow with both half spaces, including mutual end loading.

    The single layer has kernel 1/(π r). A disk of equal area gives each
    collocation cell's self potential. The through-wall mass acts in series.
    A thin isolated circular aperture of radius a approaches 2a.
    """
    if len(points) == 0:
        return 0.0
    areas = np.broadcast_to(np.asarray(areas), len(points))
    if np.any(areas <= 0) or np.any(np.asarray(thickness) < 0):
        raise ValueError("Non-positive cell area or negative wall thickness")
    d = cdist(points, points)
    np.fill_diagonal(d, 1)
    z = 1 / (np.pi * d)
    np.fill_diagonal(z, (2 * np.sqrt(areas / np.pi) + thickness) / areas)
    q = linalg.solve(z, np.ones(len(areas)), assume_a="pos")
    return float(q.sum())


def holes(grid, mask, stock):
    """Keep openings in one pressure system. Coalesce neighbours only inside each hole."""
    label, n = ndimage.label(mask)
    if n == 0:
        return 0.0
    cells = np.column_stack(np.nonzero(mask))
    width = max(1, math.ceil(math.sqrt(len(cells) / 1300)))
    if width == 1:
        return conductivity(grid.xy[mask], grid.area, stock)
    blocks = np.column_stack((label[mask], cells // width))
    _, index, counts = np.unique(
        blocks, axis=0, return_inverse=True, return_counts=True
    )
    centres = (
        np.column_stack([np.bincount(index, weights=a) for a in grid.xy[mask].T])
        / counts[:, None]
    )
    return conductivity(centres, grid.area * counts, stock)
