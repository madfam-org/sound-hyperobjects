"""Orthotropic plates with cut-outs, arching and line stiffeners.

The Ritz space is a tensor product of cubic B-splines. A separate pair
of in-plane fields is statically condensed for curved shells. Supports
act over the edge lands. No constraint is attached to a sound hole.
SI units, including the line sections recovered from the mesh.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import linalg, ndimage, sparse
from scipy.interpolate import BSpline

from .projection import extend, moments


@dataclass(frozen=True)
class Stock:
    long: float
    cross: float
    shear: float
    poisson: float
    density: float

    @property
    def c(self):
        a = 1 - self.poisson**2 * self.cross / self.long
        return np.array(
            [self.long / a, self.cross / a, self.poisson * self.cross / a, self.shear]
        )

    def along(self, direction):
        x, y = direction
        return 1 / (
            x**4 / self.long
            + y**4 / self.cross
            + x * x * y * y * (1 / self.shear - 2 * self.poisson / self.long)
        )


# Published board values in Boutillon & Ege (2013), table 1.
SITKA = Stock(11.5e9, 0.47e9, 0.5e9, 0.3, 392)
NORWAY = Stock(15.8e9, 0.85e9, 0.84e9, 0.3, 440)
MAPLE = Stock(10e9, 2.2e9, 2e9, 0.3, 660)
# Engineering estimates for the remaining stocks.
CEDAR = Stock(9.4e9, 0.73e9, 0.68e9, 0.32, 360)
HARDWOOD = Stock(16.1e9, 1.76e9, 1.43e9, 0.33, 824)
SKIN = Stock(0.53e9, 0.53e9, 0.2e9, 0.325, 906)
FILM = Stock(3.6e9, 3.6e9, 1.32e9, 0.36, 1380)


def axis(n, t, step, ends="free"):
    knots = np.arange(-3, n + 4)
    # A unit knot interval in the interior and three exterior knots
    # avoid repeated end knots. Apply any ideal constraints analytically.
    transform = np.eye(n + 3)
    if ends == "pinned":
        transform = transform[:, 1:-1]
        transform[0, :2] = [-4, -1]
        transform[-1, -2:] = [-1, -4]
    elif ends == "fixed":
        transform = transform[:, 2:-2]
        transform[[0, 1], 0] = [1, -0.5]
        transform[[-1, -2], -1] = [1, -0.5]
    elif ends != "free":
        raise ValueError("Unexpected edge condition")
    f = BSpline(knots, transform, 3)
    return [sparse.csr_matrix(f(t, d) / step**d) for d in range(3)]


def product(a, b):
    return sparse.kron(a, b, format="csr")


def point_product(a, b):
    # Evaluations along individual lines need row-by-row tensor products.
    return (a.toarray()[:, :, None] * b.toarray()[:, None, :]).reshape(a.shape[0], -1)


class Basis:
    def __init__(self, grid, subdivisions, ends=("free", "free")):
        self.grid = grid
        self.intervals = np.broadcast_to(subdivisions, 2).astype(int)
        self.ends = ends
        x, y = self.curves(grid.axes)
        keep = grid.layer.present.ravel()
        self.q = product(x[0], y[0])[keep]
        # Remove exterior functions, retaining small edge supports.
        self.columns = np.asarray(self.q.power(2).sum(axis=0)).ravel() > 2e-6
        self.q = self.q[:, self.columns]
        self.n = self.q.shape[1]
        self.ij = np.flatnonzero(keep)
        self.x = x
        self.y = y

    def curves(self, axes):
        result = []
        for j, s in enumerate(axes):
            n = self.intervals[j]
            step = self.grid.span[j] / n
            t = np.clip((s - self.grid.lo[j]) / step, 0, n)
            result.append(axis(n, t, step, self.ends[j]))
        return result

    def derivative(self, i, j):
        return product(self.x[i], self.y[j])[self.ij][:, self.columns]

    def at(self, xy, direction=None):
        x, y = self.curves(np.atleast_2d(xy).T)
        if direction is None:
            return point_product(x[0], y[0])[:, self.columns]
        a, b = direction
        return (
            a * a * point_product(x[2], y[0])
            + 2 * a * b * point_product(x[1], y[1])
            + b * b * point_product(x[0], y[2])
        )[:, self.columns]


def gram(A, P, B=None):
    if B is None:
        B = A
    if sparse.issparse(A):
        return (A.T @ B.multiply(np.asarray(P)[:, None]).tocsr()).toarray()
    return (A.T * P) @ B


def strain(q, h, d):
    u, v, w = q
    a, b, c, g = d
    mixed = gram(u, c * h, v)
    return gram(u, a * h) + gram(v, b * h) + gram(w, g * h) + mixed + mixed.T


def arch(S, h, stock, gx, gy):
    """Minimise the change in metric over free tangential displacements.

    Gradients of the original surface couple transverse motion to extension.
    The three null fields are translations and an in-plane rigid rotation.
    """
    slope = np.gradient(extend(S.grid.layer.centre, S.grid.layer.present), *S.grid.step)
    sx, sy = (r.ravel()[S.ij, None] for r in slope)
    fx = gx.multiply(sx)
    fy = gy.multiply(sy)
    fxy = gx.multiply(sy) + gy.multiply(sx)
    zero = sparse.csr_matrix(gx.shape)
    q = [
        sparse.hstack(x, format="csr")
        for x in [(gx, zero, fx), (zero, gy, fy), (gy, gx, fxy)]
    ]
    E = strain(q, h, stock.c)
    k = 2 * S.n
    # Use a symmetric pseudoinverse since edge cut cells can be tiny.
    scale = np.sqrt(np.maximum(np.diag(E[:k, :k]), 1e-12))
    r = E[:k, :k] / scale[:, None] / scale
    coupling = E[:k, k:] / scale[:, None]
    condensed = E[k:, k:] - coupling.T @ linalg.pinvh(r, rtol=1e-11) @ coupling
    return (condensed + condensed.T) * 0.5


def edge(grid, width):
    """Distance to the outer contour. Include fractional cells at the lining."""
    distance = ndimage.distance_transform_edt(
        np.pad(grid.cover, 1), sampling=grid.step
    )[1:-1, 1:-1]
    size = math.sqrt(grid.area)
    return np.clip((width + size - distance) / size, 0, 1)


@dataclass
class Plate:
    space: Basis
    stock: Stock
    mass: np.ndarray
    stiffness: np.ndarray
    weight: float
    stock_m: float

    def point(self, xy, mass, k=0):
        b = self.space.at(xy)
        self.mass += gram(b, mass)
        self.stiffness += gram(b, k)
        self.weight += np.broadcast_to(mass, len(b)).sum()

    def spectrum(self, count):
        return eig(self.stiffness, self.mass, count)


def panel(
    grid,
    stock,
    intervals,
    *,
    width=0.0,
    tension=0.0,
    curved=False,
    slip=5.0,
    restraint=2e4,
    ends=("free", "free"),
):
    S = Basis(grid, intervals, ends)
    h = grid.layer.thickness.ravel()[S.ij]
    # Area quadrature is normalised to the exact volume of the shell.
    if grid.part.slug != "banjo-film":
        h = h * grid.part.surface.volume * 1e-9 / (grid.area * h.sum())
    mass = h * stock.density * grid.area
    M = gram(S.q, mass)
    gx = S.derivative(1, 0)
    gy = S.derivative(0, 1)
    rotary = mass * h * h / 12
    M += gram(gx, rotary) + gram(gy, rotary)
    bend = [S.derivative(2, 0), S.derivative(0, 2), S.derivative(1, 1) * 2]
    K = strain(bend, grid.area * h**3 / 12, stock.c)
    if tension:
        load = np.full_like(h, tension * grid.area)
        K += gram(gx, load) + gram(gy, load)
    if curved:
        K += arch(S, grid.area * h, stock, gx, gy)
    typical = float(np.median(h))
    if width > 0:
        shore = edge(grid, width).ravel()[S.ij] * grid.area / width
        L = grid.span.min()
        D = math.sqrt(np.prod(stock.c[:2])) * typical**3 / 12
        K += gram(S.q, (D / L**3 + 0.02 * tension / L) * restraint * shore)
        if slip:
            Ks = slip * D / L * shore
            K += gram(gx, Ks) + gram(gy, Ks)
    return Plate(S, stock, M, K, float(mass.sum()), typical)


def eig(K, M, n):
    if not np.isfinite(K).all() or not np.isfinite(M).all():
        raise ValueError("Nonfinite energy")
    s = np.sqrt(np.diag(M))

    def unit(a):
        return 0.5 * (a + a.T) / s[:, None] / s

    count = min(n, len(M))
    square, U = linalg.eigh(unit(K), unit(M), subset_by_index=(0, count - 1))
    if square.min() <= 0:
        raise ValueError(f"Unstable boundary conditions ({square.min()})")
    return np.sqrt(square) / (2 * np.pi), U / s[:, None]


def cross_sections(grid, part, steps=111, vertical=49):
    """Project in the narrow direction. Return line mass and second moments
    of area, preserving the total volume of the three-dimensional component.
    """
    xyz = grid.local(part.world(part.surface.points))
    axes = grid.frame @ part.rotation
    basis = axes[:2, np.argmax(np.linalg.norm(axes[:2, :] * part.surface.size, axis=0))]
    a, b = basis / np.linalg.norm(basis)
    # X × Z points towards −Y.
    transform = np.array([[a, b, 0], [0, 0, 1], [b, -a, 0]])
    flat = xyz @ transform.T
    lo = flat.min(axis=0)
    span = np.ptp(flat, axis=0)
    step = span[:2] / np.array([steps, vertical])
    pivot = lo[:2] + step * np.array([0.50062, 0.4917])
    flat[:, :2] = (flat[:, :2] - pivot) / step
    sec = moments(flat, part.surface.triangles, (steps, vertical))
    weight = sec.thickness
    factor = part.surface.volume * 1e-9 / np.prod(step) / weight.sum()
    weight *= factor
    x, z = (pivot[i] + np.arange(n) * step[i] for i, n in enumerate((steps, vertical)))
    sums = weight.sum(axis=1)
    valid = sums > 0
    y = sec.moment.sum(axis=1)[valid] * factor / sums[valid]
    offset = np.stack([a * x[valid] + b * y, b * x[valid] - a * y], axis=1)
    ht = weight[valid]
    mu = (ht @ z) / sums[valid]
    area = sums[valid] * step[1]
    I = (ht * ((z - mu[:, None]) ** 2 + step[1] ** 2 / 12)).sum(axis=1) * step[1]
    return offset, area, I, step[0], np.array([a, b]), mu


def stiffen(plate, part, stock, *, transfer=1.0, spread=2.6):
    grid = plate.space.grid
    points, A, I, dx, direction, z = cross_sections(grid, part)
    B = plate.space.at(points)
    H = plate.space.at(points, direction)
    # Parallel-axis term for a composite T-section of bar and adjacent skin.
    # A finite effective width admits shear lag in the wood and glue.
    r = np.rint((points - grid.pivot) / grid.step).astype(int)
    ii, jj = np.clip(r, 0, np.asarray(grid.size) - 1).T
    z0 = extend(grid.layer.centre, grid.layer.present)[ii, jj]
    h = plate.stock_m
    width = spread * np.sqrt(A)
    skin = width * h * plate.stock.along(direction)
    rib = A * stock.long
    k = stock.long * I + (z - z0) ** 2 * (skin * rib) / (skin + rib)
    plate.mass += gram(B, A * stock.density * dx)
    plate.weight += float(A.sum() * stock.density * dx)
    plate.stiffness += gram(H, transfer * k * dx)
