"""Coupled circular films in an area-normalized Fourier–Bessel basis.

Coordinates are outward displacements (m), mass entries kg/m² and
stiffness entries N/m³. Every dry basis function has unit mean square.
The internal fluid gets the measured volume and a rigid equivalent
cylinder. The exterior added mass uses the half-space Green function.
All loads are real, low-frequency approximations. Pressure loss and
radiation damping enter after solving for the modes.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from functools import lru_cache
from math import pi

import numpy as np
from scipy.linalg import block_diag, eigh
from scipy.special import jn_zeros, jnp_zeros, jv, roots_legendre

from .field import AIR, RHO_AIR


@dataclass(frozen=True)
class Film:
    density: float
    stock: float
    modulus: float
    poisson: float
    tension: float

    @property
    def rigidity(self):
        return self.modulus * self.stock**3 / (12 * (1 - self.poisson**2))

    @property
    def mass(self):
        return self.density * self.stock


@dataclass(frozen=True)
class Vessel:
    radius: float
    depth: float = 0.0
    aperture: float = 0.0
    neck: float = 0.0

    @property
    def volume(self):
        return self.depth * pi * self.radius**2


@dataclass
class Patch:
    density: float
    offset: float
    radius: np.ndarray
    thickness: np.ndarray

    @property
    def mass(self):
        r = self.radius
        h = self.thickness
        return (
            float(
                np.sum(
                    pi
                    * np.diff(r)
                    / 3
                    * ((2 * r[:-1] + r[1:]) * h[:-1] + (r[:-1] + 2 * r[1:]) * h[1:])
                )
            )
            * self.density
        )


@lru_cache(maxsize=256)
def roots(n, cut):
    a = jn_zeros(n, int(cut / pi) + 1)
    return a[a <= cut]


def radial(n, a, x):
    return jv(n, np.outer(x, a)) / jv(n + 1, a)


def hankel(n, a, q):
    """Integral of x J_n(q x) times the normalized displacement, 0 < x < 1."""
    q = np.asarray(q).reshape(-1, 1)
    divisor = a**2 - q**2
    return np.divide(
        a * jv(n, q),
        divisor,
        out=np.broadcast_to(0.5 * jv(n + 1, a), divisor.shape).copy(),
        where=np.abs(divisor) > 1.0e-8,
    )


def integrate(a, b, order):
    x, w = roots_legendre(order)
    return (a + b + (b - a) * x) / 2, w * (b - a) / 2


@lru_cache(maxsize=256)
def fluid(n, cut):
    """Inertial load divided by rho*radius. Include off-diagonal terms."""
    a = roots(n, cut)
    # Exterior: Hankel transform of a baffled disk continued by zero. The
    # Neumann-to-Dirichlet map for a Fourier component is 1/|q|.
    q, w = integrate(0.0, max(190, 4 * cut), max(256, int(5 * cut)))
    h = hankel(n, a, q)
    exterior = 2.0 * (h.T * w) @ h
    # Interior: the radial wall has zero normal velocity. Project the film
    # on to Neumann functions. Treat the uniform axial mode separately.
    beta = jnp_zeros(n, max(42, int(1.15 * cut)))
    denom = jv(n, beta) * np.sqrt(1 - (n / beta) ** 2)
    cross = 2 * hankel(n, a, beta) / denom[:, None]
    return exterior, beta, cross


@dataclass
class Block:
    n: int
    roots: np.ndarray
    mass: np.ndarray
    stiffness: np.ndarray
    wave_number: np.ndarray
    mean: np.ndarray


def disk(n, cut, vessel, films, air=RHO_AIR):
    """Assemble one angular sector for one or two heads and an optional vent."""
    if not 1 <= len(films) <= 2 or vessel.radius <= 0 or vessel.depth < 0:
        raise ValueError("Invalid cavity")
    if len(films) > 1 and vessel.depth <= 0:
        raise ValueError("Need a volume between two heads")
    a = roots(n, cut)
    r = vessel.radius
    k2 = (a / r) ** 2
    N = len(a)
    ext, beta, cross = fluid(n, cut)
    m = block_diag(*(np.eye(N) * p.mass + air * r * ext for p in films))
    stiffness = block_diag(
        *(np.diag(k2 * (p.tension + k2 * p.rigidity)) for p in films)
    )
    mean = np.tile(2 / a if n == 0 else np.zeros(N), len(films))
    if vessel.depth > 0:
        # Pressure field of each non-uniform evanescent cavity component.
        d = vessel.depth
        u = beta * (d / r)
        local = (cross.T * (air * r / (beta * np.tanh(u)))) @ cross
        for i in range(len(films)):
            m[i * N : (i + 1) * N, i * N : (i + 1) * N] += local
        if len(films) == 2:
            off = (cross.T * (air * r / (beta * np.sinh(np.minimum(u, 700))))) @ cross
            m[N:, :N] += off
            m[:N, N:] += off.T
        if n == 0:
            # Leading terms in the small axial wave-number expansion. An
            # outward motion of both heads compresses or expands the cavity.
            product = air * d * np.outer(mean, mean) / 6
            m += 2 * product
            if len(films) == 2:
                m[N:, :N] -= 3 * product[N:, :N]
                m[:N, N:] -= 3 * product[:N, N:]
            if vessel.aperture > 0:
                if air <= 0 or vessel.neck <= 0:
                    raise ValueError("A port needs air and a finite depth")
                mass = (
                    air
                    * (vessel.neck + 1.46 * vessel.aperture)
                    * (r / vessel.aperture) ** 2
                )
                m = block_diag(m, mass)
                stiffness = block_diag(stiffness, 0.0)
                mean = np.r_[mean, 1.0]
            stiffness += air * AIR**2 / d * np.outer(mean, mean)
    else:
        # A bare frame radiates on both sides.
        m += air * r * ext
    return Block(n, a, m, stiffness, np.tile(k2, len(films)), mean)


def mass_matrix(blocks, ring, patch, sine=False):
    """Integrate non-uniform paste directly, splitting each radial shoulder.

    The polar axis passes through the load centre. Reflection preserves
    independent sine and cosine spaces even on a displaced load. The mass
    matrix is dense within each space and includes mixtures of different
    nodal diameters.
    """
    orders = np.array([b.n for b in blocks])
    if patch.radius[-1] + patch.offset >= ring:
        raise ValueError("Load crosses the fixed edge")
    if sine and 0 in orders:
        raise ValueError("There is no sine partner for n=0")
    ratio = patch.radius / ring
    rho = patch.density
    if patch.offset == 0:
        cells = []
        for b in blocks:
            total = np.zeros((len(b.roots), len(b.roots)))
            for left, right in itertools.pairwise(ratio):
                x, w = integrate(left, right, max(46, 3 * len(b.roots) + 14))
                shape = radial(b.n, b.roots, x)
                h = np.interp(x, ratio, patch.thickness)
                total += (shape.T * (2 * w * rho * x * h)) @ shape
            cells.append(total)
        return block_diag(*cells)
    e = patch.offset / ring
    boundaries = np.unique(np.r_[abs(e - ratio), e + ratio, 0.0])
    cut = max(np.max(b.roots) for b in blocks)
    intervals = [
        integrate(a, b, max(14, int(1.4 * (b - a) * cut + 12)))
        for a, b in itertools.pairwise(boundaries)
        if b > a
    ]
    x, w = map(np.concatenate, zip(*intervals, strict=True))
    # Analytic angular breakpoints at each intersection with a shoulder.
    borders = np.arccos(
        np.clip((e**2 + x[:, None] ** 2 - ratio**2) / (2 * e * x[:, None]), -1, 1)
    )
    theta = np.column_stack([np.zeros(len(x)), borders])
    factor = np.where(orders == 0, 1, np.sqrt(2))
    trig = np.sin if sine else np.cos
    overlaps = np.zeros((len(x), len(orders), len(orders)))
    quad, weight = integrate(0, 1, max(26, int(orders.max() + 14)))
    for left, right in zip(theta.T[:-1], theta.T[1:], strict=True):
        width = right - left
        angle = left[:, None] + width[:, None] * quad
        basis = trig(angle[:, :, None] * orders) * factor
        gap = np.sqrt(
            np.maximum(0, e**2 + x[:, None] ** 2 - 2 * e * x[:, None] * np.cos(angle))
        )
        load = np.interp(gap, ratio, patch.thickness, right=0)
        scale = 2 * x * w * width * rho / pi
        overlaps += np.swapaxes(basis, 1, 2) @ (
            (load * weight * scale[:, None])[:, :, None] * basis
        )
    [len(b.roots) for b in blocks]
    R = [radial(b.n, b.roots, x) for b in blocks]
    cells = [
        [(r.T * overlaps[:, i, j]) @ q for j, q in enumerate(R)]
        for i, r in enumerate(R)
    ]
    return np.block(cells)


@dataclass
class Shape:
    frequency: float
    profile: np.ndarray
    n: int
    radial_index: int
    mass: float
    side: float
    radiation: float
    pressure: float
    outlet: float
    energy: float


def sources(blocks, mass, K, sine, radius, nfilms, number):
    """Solve the symmetric generalized eigenproblem for one reflection parity."""
    high = min(number, len(mass))
    w, q = eigh(K, mass, subset_by_index=(0, high - 1), driver="gvx", check_finite=True)
    if np.any(w <= 0):
        raise ValueError("Unstable drum")
    f = np.sqrt(w) / (2 * pi)
    count = q.shape[1]
    transverse = []
    orders = []
    radial_index = []
    driven = []
    idx = 0
    pressure = np.zeros(count)
    flow = np.zeros(count)
    outgoing = np.zeros(count)
    grid = np.linspace(0.0, 1.0, 65)
    angle, weight = integrate(0, pi / 2, 34)
    for b in blocks:
        N = len(b.roots)
        v = q[idx : idx + len(b.mass)]
        idx += len(b.mass)
        if b.n == 0:
            pressure += b.mean @ v
        if len(v) > nfilms * N:
            flow = v[-1]
        orders.extend([b.n] * N)
        radial_index.extend(range(1, N + 1))
        z = v[:N]
        driven.append(z)
        transverse.append(radial(b.n, b.roots, grid) @ z)
        # Rayleigh radiation resistance. Keep radial cancellation within
        # each azimuthal order. Integrate over a half sphere on each side.
        ka = 2 * pi * radius * f / AIR
        u = ka[:, None] * np.sin(angle)
        point = hankel(b.n, b.roots, u).reshape(count, len(angle), N)
        for side in range(nfilms):
            projection = np.einsum("cqn,nc->cq", point, v[side * N : (side + 1) * N])
            outgoing += (
                2 * ka**2 * np.sum(projection**2 * (weight * np.sin(angle)), axis=1)
            )
    output = []
    drive = np.vstack(driven)
    norm = np.linalg.norm(drive, axis=0)
    for j in range(count):
        if norm[j] < 1.0e-12:
            continue
        pos = np.argmax(abs(drive[:, j]))
        flip = np.sign(drive[pos, j])
        # Pressure/flow carry relative sign for the air modes.
        top_energy = norm[j] ** 2
        output.append(
            Shape(
                float(f[j]),
                np.array([t[:, j] for t in transverse]) * flip / norm[j],
                int(orders[pos]),
                int(radial_index[pos]),
                1 / top_energy,
                top_energy / np.sum(q[:, j] ** 2),
                float(outgoing[j]),
                pressure[j] * flip / norm[j],
                flow[j] * flip / norm[j],
                top_energy,
            )
        )
    return output


def modes(vessel, films, *, patch=None, cut=38, air=RHO_AIR, number=350):
    """Return (mode, angular orders, sine parity) for each significant excitation."""
    if patch and (len(films) != 1 or vessel.aperture):
        raise ValueError("Loaded membranes need their own sealed or open shell")
    sectors = [
        disk(n, cut, vessel, films, air) for n in range(int(cut)) if len(roots(n, cut))
    ]
    coupled = patch is not None and patch.offset > 1.0e-9
    groups = (
        [(sectors, False), (sectors[1:], True)]
        if coupled
        else [([b], False) for b in sectors]
    )
    solved = []
    for blocks, sine in groups:
        if not blocks:
            continue
        M = block_diag(*(s.mass for s in blocks))
        K = block_diag(*(s.stiffness for s in blocks))
        if patch:
            M += mass_matrix(blocks, vessel.radius, patch, sine)
        items = sources(blocks, M, K, sine, vessel.radius, len(films), number)
        orders = np.array([b.n for b in blocks])
        solved.extend((a, orders, sine) for a in items)
    return sorted(solved, key=lambda x: x[0].frequency)[:number]


def ray(entry, angle=0):
    """Trace a strike radius across the possibly non-axisymmetric head."""
    item, orders, sine = entry
    scale = np.where(orders == 0, 1, np.sqrt(2))
    m = np.sin if sine else np.cos
    return (m(angle * orders) * scale) @ item.profile
