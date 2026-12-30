"""Axisymmetric solid elasticity for profiled metal percussion.

Each mode uses cos(n θ) for radial and axial motion and sin(n θ) for
circumferential motion. A meridian of high-order quadrilaterals retains
the complete three-dimensional strain tensor. No fitted harmonic series
or prescribed mode frequencies enter this problem.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import eigsh
from scipy.special import roots_legendre


def seam(part):
    """Recover ordered corners from the positive X half of the local XZ plane."""
    p = part.surface.points
    t = part.surface.triangles
    selected = (p[:, 0] > -1.0e-5) & (abs(p[:, 1]) < 1.0e-5)
    lines = t[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    data = lines[np.all(selected[lines], axis=1)]
    # Mesh seams may duplicate vertices along every facet.
    adjacency = {}
    for a, b in p[data][:, :, [0, 2]].round(4):
        u, v = tuple(a), tuple(b)
        if u == v:
            continue
        adjacency.setdefault(u, set()).add(v)
        adjacency.setdefault(v, set()).add(u)
    if not adjacency or any(len(v) > 2 for v in adjacency.values()):
        raise ValueError(f"{part.name}: ambiguous meridian")
    ends = [k for k in adjacency if len(adjacency[k]) == 1]
    closed = not ends
    start = min(ends or adjacency, key=lambda k: (k[0], -k[1]))
    path = [start]
    while len(path) < len(adjacency):
        candidates = adjacency[path[-1]] - set(path)
        if not candidates:
            raise ValueError("Broken meridian")
        path.append(max(candidates))
    # The central plane of a disk ends at a ring in a triangulation. Fill
    # across the rotation axis, but never fill the through hole of a cymbal.
    if not closed:
        if len(ends) != 2:
            raise ValueError("Multiple contours")
        path = [(0.0, path[0][1]), *path, (0.0, path[-1][1])]
    poly = np.asarray(path, dtype=float)
    keep = np.ones(len(poly), bool)
    for i in range(1, len(poly) - 1):
        a, b, c = poly[i - 1 : i + 2]
        v = c - a
        if abs((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) < 0.00028 * np.linalg.norm(
            v
        ):
            keep[i] = False
    return poly[keep]


def strip(part):
    """Pair both faces into a sequence of solid quadrilaterals (metres)."""
    poly = seam(part)
    if part.slug == "jingle-pair":
        # Keep both wall faces of one dish, stopping at the pivot.
        if len(poly) != 24:
            raise ValueError("Unresolved jingle pin")
        poly = poly[2:12]
    if len(poly) % 2:
        raise ValueError("Inner and outer wall counts disagree")
    n = len(poly) // 2
    pair = np.stack([poly[:n], poly[n:][::-1]], axis=1)
    if pair[0, 0, 1] < pair[0, 1, 1]:
        pair = pair[:, ::-1]
    if (
        np.max(abs(pair[-1, :, 0] - part.values["diameter"] / 2))
        > 0.15 * part.values["diameter"]
    ):
        raise ValueError("Incorrect seam orientation")
    return pair * 0.001


def refine(sheet, step):
    """Limit the longest edge without moving a corner of either face."""
    steps = np.max(np.linalg.norm(np.diff(sheet, axis=0), axis=-1), axis=1)
    count = np.ceil(steps / step).astype(int)
    return np.concatenate(
        [
            np.linspace(a, b, k, endpoint=False)
            for a, b, k in zip(sheet[:-1], sheet[1:], count, strict=True)
        ]
        + [sheet[-1:]]
    )


@lru_cache(maxsize=12)
def basis(degree):
    """Lagrange interpolation and quadrature for one coordinate."""
    nodes = -np.cos(np.linspace(0, math.pi, degree + 1))
    x, w = roots_legendre(degree + 2)
    p = []
    dp = []
    for i, t in enumerate(nodes):
        phi = np.poly1d(np.poly(np.delete(nodes, i)))
        phi /= phi(t)
        p.append(phi(x))
        dp.append(np.polyder(phi)(x))
    return nodes, w, np.array(p).T, np.array(dp).T


def kinematics(sheet, degree=3, layers=2):
    """Isoparametric mapping and strains B = B0 + n B1."""
    t, w, p, d = basis(degree)
    b, v, q, s = basis(layers)
    vtx = sheet[:, 0, None, :] * (0.5 - 0.5 * b[:, None]) + sheet[:, 1, None, :] * (
        0.5 + 0.5 * b[:, None]
    )
    mesh = vtx[:-1, None, :, :] * (0.5 - 0.5 * t[:, None, None]) + vtx[
        1:, None, :, :
    ] * (0.5 + 0.5 * t[:, None, None])
    size = (degree + 1) * (layers + 1)
    coords = mesh.reshape(len(mesh), size, 2)
    phi = np.kron(p, q)
    jac = np.array([np.kron(d, q), np.kron(p, s)]).transpose(1, 0, 2)
    mapped = jac[None, :, :, :] @ coords[:, None, :, :]
    z = np.linalg.det(mapped)
    if np.any(abs(z) < 1.0e-15) or np.sign(z).min() != np.sign(z).max():
        raise ValueError("Folded meridian element")
    spatial = np.linalg.inv(mapped) @ jac
    dr = spatial[:, :, 0]
    dz = spatial[:, :, 1]
    radius = (phi @ coords)[:, :, 0]
    weight = np.abs(z) * radius * np.kron(w, v)
    H = phi / radius[:, :, None]
    B = np.zeros((*H.shape[:2], 6, size * 3))
    C = np.zeros_like(B)
    B[:, :, 0, 0::3] = dr
    B[:, :, 1, 0::3] = H
    C[:, :, 1, 1::3] = H
    B[:, :, 2, 2::3] = dz
    B[:, :, 3, 0::3] = dz
    B[:, :, 3, 2::3] = dr
    B[:, :, 4, 1::3] = dr - H
    C[:, :, 4, 0::3] = -H
    B[:, :, 5, 1::3] = dz
    C[:, :, 5, 2::3] = -H
    index = (
        np.arange(size * 3)[None, :]
        + np.arange(len(mesh))[:, None] * (layers + 1) * degree * 3
    )
    points = np.concatenate([mesh[:, :degree].reshape(-1, layers + 1, 2), vtx[-1:]])
    return points, index, weight, phi, B, C


@dataclass(frozen=True)
class Alloy:
    density: float = 8750.0
    young: float = 1.10e11
    poisson: float = 0.34

    def elasticity(self):
        nu = self.poisson
        mu = self.young / (2 * (1 + nu))
        D = np.diag([2.0, 2.0, 2.0, 1.0, 1.0, 1.0]) * mu
        D[:3, :3] += 2 * mu * nu / (1 - 2 * nu)
        return D


@dataclass
class Mode:
    order: int
    frequency: float
    displacement: np.ndarray
    axial: np.ndarray
    radial: np.ndarray
    width: float
    mass: float


def energy(U, D, V, weights):
    count, _, _, n = U.shape
    u = U.reshape(count, -1, n)
    weighted = (weights[:, :, None, None] * (D @ V)).reshape(count, -1, n)
    return u.swapaxes(1, 2) @ weighted


class Solid:
    def __init__(
        self, sheet, material=None, *, step=0.009, degree=3, layers=2, clamp=0
    ):
        mesh = refine(sheet, step)
        material = material or Alloy()
        self.material = material
        self.degree = degree
        self.clamp = clamp
        points, I, w, h, B, C = kinematics(mesh, degree, layers)
        self.points = points
        self.trace = points[:, layers // 2, :]
        self.s = np.r_[
            0, np.cumsum(np.linalg.norm(np.diff(self.trace, axis=0), axis=1))
        ]
        tangent = np.gradient(self.trace, self.s, axis=0)
        self.normal = (
            np.column_stack([-tangent[:, 1], tangent[:, 0]])
            / np.linalg.norm(tangent, axis=1)[:, None]
        )
        self.volume = 2 * math.pi * np.sum(w)
        self.mass = material.density * self.volume
        self.size = points.size // 2 * 3
        D = material.elasticity()
        i = np.broadcast_to(I[:, :, None], (len(I), I.shape[1], I.shape[1]))

        def assemble(blocks):
            matrix = coo_matrix(
                (blocks.ravel(), (i.ravel(), i.swapaxes(1, 2).ravel())),
                shape=(self.size, self.size),
            ).tocsc()
            matrix.eliminate_zeros()
            return matrix

        self.K = assemble(energy(B, D, B, w))
        linear = energy(B, D, C, w)
        self.L = assemble(linear + linear.swapaxes(1, 2))
        self.Q = assemble(energy(C, D, C, w))
        self.M = assemble(
            np.kron((h.T * w[:, None, :]) @ h, np.eye(3) * material.density)
        )

    def constrain(self, n):
        """Regularity on the symmetry axis and optional finite support."""
        index = np.arange(self.size).reshape(-1, 3)
        coords = self.points.reshape(-1, 2)
        spoke = coords[:, 0] < 1.0e-11
        keep = np.ones(index.shape, bool)
        if n == 0:
            keep[:, 1] = False
            keep[spoke, 0] = False
        elif n == 1:
            # A translation in x has u_r = cos θ and u_theta = -sin θ.
            keep[spoke, 1:] = False
        else:
            keep[spoke] = False
        if self.clamp > 0:
            keep[coords[:, 0] <= self.clamp] = False
        ids = index[keep]
        rows, cols, values = ids, np.arange(len(ids)), np.ones(len(ids))
        if n == 1:
            line = spoke & keep[:, 0]
            target = np.searchsorted(ids, index[line, 0])
            rows = np.r_[ids, index[line, 1]]
            cols = np.r_[cols, target]
            values = np.r_[values, -np.ones(len(target))]
        return coo_matrix((values, (rows, cols)), shape=(self.size, len(ids))).tocsc()

    def solve(self, n, number=12):
        mask = self.constrain(n)
        K = mask.T @ (self.K + n * self.L + n**2 * self.Q) @ mask
        M = mask.T @ self.M @ mask
        # A small negative shift keeps free rigid motions well-conditioned.
        # Specify the start vector so independent builds see the same basis.
        v = np.sin(np.sqrt(3) * np.arange(1, K.shape[0] + 1))
        w, p = eigsh(
            K,
            M=M,
            k=min(len(v) - 2, number + 3),
            sigma=-((2 * math.pi * 8) ** 2),
            which="LM",
            tol=3.0e-11,
            v0=v,
        )
        q = mask @ p
        shape = q.reshape((*self.points.shape[:2], 3, len(w)))[
            :, self.points.shape[1] // 2, :, :
        ]
        result = []
        factor = 2 * math.pi if n == 0 else math.pi
        for j in np.argsort(w):
            if w[j] < (2 * math.pi * 8.0) ** 2:
                continue
            a = shape[:, [0, 2], j]
            y = np.sum(a * self.normal, axis=1)
            k = np.argmax(abs(y))
            peak = abs(y[k])
            overall = np.max(abs(shape[:, :, j]))
            if peak < overall * 0.05:
                continue
            speed = math.sqrt(w[j]) / (2 * math.pi)
            modal_mass = factor / peak**2
            result.append(
                Mode(
                    n,
                    speed,
                    y / y[k],
                    a[:, 1] / y[k],
                    a[:, 0] / y[k],
                    self.s[-1],
                    modal_mass,
                )
            )
            if len(result) == number:
                break
        return result
