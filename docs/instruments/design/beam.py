"""Variable-section beam modes on the exported meridian. SI units throughout.

The two transverse degrees of freedom at a node are displacement and
section rotation. flex() uses continuous fifth and fourth degree fields.
The independent bending() interpolant is exact under end loads for a prismatic
Timoshenko span. This avoids locking in the thin-beam limit. Section properties
are integrated at seven points in each span, including rotary inertia. A
separate Saint-Venant solve predicts twist. No frequency table is fitted here.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.interpolate import CubicSpline
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import eigsh

GAUSS, WEIGHTS = (v * 0.5 for v in leggauss(7))
GAUSS = GAUSS + 0.5
# E longitudinal, density, shear modulus across the depth, Pa or kg/m³.
# Wood is orthotropic. Shear moduli are modelling assumptions, not measurements.
MATERIAL = {
    "celesta": (198e9, 7820.0, 198e9 / 2.6),
    "glockenspiel": (198e9, 7820.0, 198e9 / 2.6),
    "vibraphone": (69e9, 2700.0, 69e9 / 2.66),
    "marimba": (17e9, 880.0, 1.47e9),
    "xylophone": (18e9, 910.0, 1.52e9),
}


@dataclass
class Branch:
    hz: np.ndarray
    shape: CubicSpline
    modal_kg: np.ndarray

    def nodes(self, n=0):
        x = self.shape.x
        y = self.shape(x)[:, n]
        return x[:-1][y[:-1] * y[1:] < 0]

    def root(self, n=0):
        """Rightmost zero of the selected mode."""
        from scipy.optimize import brentq

        x = self.shape.x
        indices = np.flatnonzero(np.diff(np.signbit(self.shape(x)[:, n])))
        if not len(indices):
            raise ValueError("No internal node")
        i = indices[-1]
        return brentq(lambda t: self.shape(t)[n], x[i], x[i + 1])


def profile(surface):
    """Return axial coordinate and depth in metres, keeping each relief facet."""
    _, length, thickness = surface.size
    roof = surface.bounds[1, 2]
    xy = np.unique(surface.points[:, 1:], axis=0)
    stations = np.unique(xy[:, 0])
    h = np.array([roof - min(xy[xy[:, 0] == y, 1]) for y in stations])
    if min(h) <= 0 or length <= 0 or max(h) > thickness + 1e-5:
        raise ValueError("Expected a flat roof and nonzero depth at each section")
    return np.column_stack((stations, h)) * 0.001


@lru_cache(maxsize=64)
def _layout(count, per):
    ids = per * np.arange(count)[:, None] + np.arange(2 * per)
    return tuple(
        u.ravel() for u in np.broadcast_arrays(ids[:, :, None], ids[:, None, :])
    )


def _solve(x, M, K, per, modes, fixed=False):
    grid = _layout(len(x) - 1, per)
    n = len(x) * per

    def assemble(values):
        a = coo_matrix((values.ravel(), grid), shape=(n, n)).tocsc()
        return a[per:, per:] if fixed else a

    mass, stiffness = assemble(M), assemble(K)
    # Make the shift proportional to structural frequency squared, not mesh size.
    scale = stiffness.diagonal().max() / mass.diagonal().max() / len(x) ** (2 * per)
    exclude = 0 if fixed else per
    initial = np.cos(np.arange(mass.shape[0]) * 0.317 + 0.37)
    eig, vec = eigsh(
        stiffness,
        modes + exclude,
        M=mass,
        sigma=-max(1.0, scale),
        v0=initial,
        tol=2e-10,
    )
    i = np.argsort(eig)[exclude:]
    if np.any(eig[i] <= 0):
        raise ValueError("Non-positive elastic eigenvalue")
    amp = vec[::per, i]
    if fixed:
        amp = np.vstack((np.zeros(modes), amp))
    peak = amp[np.argmax(abs(amp), axis=0), np.arange(modes)]
    # Fix the sign at the free end to permit interpolation across a register.
    peak = np.copysign(np.abs(peak), amp[-1, :])
    return Branch(
        np.sqrt(eig[i]) / (2 * np.pi), CubicSpline(x, amp / peak), 1 / peak**2
    )


def _stations(shape, resolution):
    u = np.asarray(shape)
    if not np.all(np.diff(u[:, 0]) > 0) or not np.all(u[:, 1] > 0):
        raise ValueError("Section stations must increase and depths must be positive")
    n = np.maximum(
        1, np.ceil(np.diff(u[:, 0]) * resolution / np.ptp(u[:, 0]) - 1e-9)
    ).astype(int)
    x = np.r_[
        np.concatenate(
            [
                np.linspace(a, b, k, endpoint=False)
                for a, b, k in zip(u[:-1, 0], u[1:, 0], n, strict=True)
            ]
        ),
        u[-1, 0],
    ]
    d = np.diff(x)[:, None]
    h = np.interp(x[:-1, None] + d * GAUSS, u[:, 0], u[:, 1])
    return x, d, h


def bending(
    shape,
    width,
    material,
    *,
    resolution=160,
    modes=12,
    fixed=False,
    classical=False,
    lateral=False,
):
    """Elastic frequencies and mode shapes. `classical` removes shear and rotary inertia."""
    E, rho, G = material
    x, d, h = _stations(shape, resolution)
    w = np.broadcast_to(width, h.shape)
    if lateral:
        w, h = h, w
    area = w * h
    inertia = area * h**2 / 12
    ei = E * inertia
    shear = 5 / 6 * area * G
    # Compliance at mid-span defines an end-load interpolation. The assembled
    # integrals below use the actual section at every quadrature point.
    mid = len(GAUSS) // 2
    s = np.zeros_like(d) if classical else 1 / shear[:, mid : mid + 1]
    c = d**2 / (2 * ei[:, mid : mid + 1])
    v = 1 / (s + c / 6)
    r = GAUSS
    e0, t0, e1, t1 = np.eye(4)
    gamma = (e1 - e0) / d[:, :, None] - (t1 + t0) * 0.5
    V = gamma * v[:, :, None]
    theta = (1 - r[:, None]) * t0 + r[:, None] * t1 + V * (c * (r - r * r))[:, :, None]
    curvature = (t1 - t0 + V * (c * (1 - 2 * r))[:, :, None]) / d[:, :, None]
    disp = e0 + d[:, :, None] * (
        (r - r**2 / 2)[:, None] * t0
        + (r**2 / 2)[:, None] * t1
        + V * (c * (r**2 / 2 - r**3 / 3) + s * r)[:, :, None]
    )

    def integrate(A, weight):
        return A.transpose(0, 2, 1) @ (A * (d * WEIGHTS * weight)[:, :, None])

    M = integrate(disp, rho * area)
    K = integrate(curvature, ei)
    if not classical:
        M += integrate(theta, rho * inertia)
        K += integrate(np.broadcast_to(V * s[:, :, None], theta.shape), shear)
    return _solve(x, M, K, 2, modes, fixed)


def torsion(shape, width, material, *, resolution=240, modes=8):
    """Saint-Venant torsion. Rectangular constant from the convergent odd series."""
    _, rho, G = material
    x, d, h = _stations(shape, resolution)
    b = np.minimum(h, width)
    a = np.maximum(h, width)
    j = sum(np.tanh(np.pi * i * a / (2 * b)) / i**5 for i in range(1, 22, 2))
    stiffness = G * a * b**3 / 3 * (1 - 192 * b / (np.pi**5 * a) * j)
    rotary = rho * width * h * (width**2 + h * h) / 12
    N = np.column_stack((1 - GAUSS, GAUSS))
    M = N.T @ (N * (d * rotary * WEIGHTS)[:, :, None])
    K = (
        (stiffness @ WEIGHTS)[:, None, None]
        / d[:, :, None]
        * np.array([[1.0, -1.0], [-1.0, 1.0]])
    )
    # Express each generalized mass at the edge in equivalent kg.
    return _solve(x, M / (width * 0.5) ** 2, K / (width * 0.5) ** 2, 1, modes)


@lru_cache(maxsize=8)
def _polynomial(degree):
    """Values and derivatives of each Lagrange basis at the common Gauss points."""
    from numpy.polynomial import Polynomial

    u = np.linspace(0.0, 1.0, degree + 1)
    funcs = []
    for i, s in enumerate(u):
        f = Polynomial.fromroots(np.delete(u, i))
        funcs.append(f / f(s))
    return np.array([f(GAUSS) for f in funcs]).T, np.array(
        [f.deriv()(GAUSS) for f in funcs]
    ).T


def _higher(x, M, K, stride, shared, columns, modes, fixed):
    """Assemble internal DOFs in each cell and share end displacement and rotation."""
    count = len(x) - 1
    grid = stride * np.arange(count)[:, None] + np.arange(stride + shared)
    rows, cols = np.broadcast_arrays(grid[:, :, None], grid[:, None, :])
    n = stride * count + shared

    def assemble(data):
        a = coo_matrix(
            (data.ravel(), (rows.ravel(), cols.ravel())), shape=(n, n)
        ).tocsc()
        return a[shared:, shared:] if fixed else a

    k, m = assemble(K), assemble(M)
    skip = 0 if fixed else shared
    vec0 = np.cos(0.08 + np.arange(len(k.indptr) - 1) * 0.743)
    # A shift just below the rigid modes. An energy scale based on the
    # lowest polynomial avoids dependence on the number of cells.
    scale = np.median(K[:, 0, 0] / M[:, 0, 0]) / (count * stride) ** (2 * shared)
    values, basis = eigsh(
        k, skip + modes, M=m, v0=vec0, sigma=-max(10.0, scale), tol=1e-11
    )
    order = np.argsort(values)[skip:]
    if not np.all(values[order] > 0):
        raise ValueError("Elastic mode below zero")
    if fixed:
        basis = np.pad(basis, ((shared, 0), (0, 0)))
    where = np.r_[grid[:, columns].ravel(), count * stride]
    y = basis[where][:, order]
    phases = np.sign(y[-1])
    peak = np.max(abs(y), axis=0) * phases
    coords = np.r_[
        (
            x[:-1, None] + np.diff(x)[:, None] * np.arange(len(columns)) / len(columns)
        ).ravel(),
        x[-1],
    ]
    return Branch(
        np.sqrt(values[order]) / (2 * np.pi), CubicSpline(coords, y / peak), 1 / peak**2
    )


def flex(
    shape,
    width,
    material,
    *,
    resolution=44,
    modes=12,
    fixed=False,
    lateral=False,
    degree=4,
):
    """Conforming Timoshenko element, with matching polynomial spaces for slope and rotation.

    The transverse field uses degree p+1, and rotation degree p. The zero
    shear limit is representable without reduced quadrature. Each facet
    boundary remains an element boundary. `resolution` counts cells before
    facet subdivision. The end-load solution in bending() is an independent
    lower-order check on these frequencies.
    """
    if degree not in (2, 3, 4):
        raise ValueError("expected order 2, 3 or 4")
    E, rho, G = material
    x, d, h = _stations(shape, resolution)
    w = np.broadcast_to(width, h.shape)
    if lateral:
        w, h = h, w
    area = w * h
    I = area * h * h / 12
    p = degree
    stride = 2 * p + 1
    size = (len(GAUSS), stride + 2)
    V, D, T, R = (np.zeros(size) for _ in range(4))
    vertical = [0, *range(2, p + 2), stride]
    angular = [1, *range(p + 2, stride), stride + 1]
    V[:, vertical], D[:, vertical] = _polynomial(p + 1)
    T[:, angular], R[:, angular] = _polynomial(p)

    def integral(field, weight):
        return np.swapaxes(field, -1, -2) @ (field * (d * WEIGHTS * weight)[:, :, None])

    M = integral(V, rho * area) + integral(T, rho * I)
    K = integral(R / d[:, :, None], E * I) + integral(
        D / d[:, :, None] - T, 5 / 6 * G * area
    )
    return _higher(x, M, K, stride, 2, vertical[:-1], modes, fixed)


def twist(shape, width, material, *, resolution=44, modes=8, degree=4):
    """Higher-order Saint-Venant torsion, referred to the moving edge."""
    _, rho, G = material
    x, d, h = _stations(shape, resolution)
    b = np.minimum(h, width)
    a = np.maximum(h, width)
    j = sum(np.tanh(np.pi * i * a / (2 * b)) / i**5 for i in range(1, 42, 2))
    stiffness = G * a * b**3 / 3 * (1 - 192 * b / (np.pi**5 * a) * j)
    inertia = rho * width * h * (width**2 + h * h) / 12
    V, D = _polynomial(degree)
    M = V.T @ (V * (d * inertia * WEIGHTS)[:, :, None])
    K = D.T @ (D * (stiffness * WEIGHTS / d)[:, :, None])
    return _higher(
        x,
        M / (width * 0.5) ** 2,
        K / (width * 0.5) ** 2,
        degree,
        1,
        list(range(degree)),
        modes,
        False,
    )
