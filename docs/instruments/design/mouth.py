"""A bent elastic jaw harp tongue, paired jaws and an adjustable oral resonator."""

from __future__ import annotations

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import eigsh

from .field import CUTOFF, Network, path
from .shell import basis

E = 202e9
DENSITY = 7850.0


def tongue(length, width, stock, tip, *, step=0.0015, count=13):
    """Plane-stress cubic elements on straight legs and a collapsed corner.

    The corner triangle has three physical vertices. Its two coincident
    interpolation edges are tied. All points of the fixed cut are clamped.
    """
    if min(length, width, stock, tip - stock) <= 0:
        raise ValueError("Invalid tongue")
    t, weight, p, d = basis(3)
    h = np.kron(p, p)
    ref = np.array([np.kron(d, p), np.kron(p, d)]).transpose(1, 0, 2)
    # Paired edges follow both sides of the sheet.
    # Grade the mesh at the clamp and at both sides of the re-entrant corner.
    # Equal spacing resolves the low voice well before the upper partials.
    u = np.linspace(0, math.pi, 1 + max(22, math.ceil(1.5 * length / step)))
    a = length * (0.5 - 0.5 * np.cos(u))
    q = np.linspace(0, 1, 1 + max(18, math.ceil(1.5 * (tip - stock) / step)))
    z = stock + (tip - stock) * q**1.65
    pairs = np.array(
        [[[x, 0], [x, stock]] for x in a]
        + [[[length + stock, y], [length, y]] for y in z]
    )
    sides = pairs[:, 0, None, :] * (0.5 - 0.5 * t[:, None]) + pairs[:, 1, None, :] * (
        0.5 + 0.5 * t[:, None]
    )
    points = sides[:-1, None, :, :] * (0.5 - 0.5 * t[:, None, None]) + sides[
        1:, None, :, :
    ] * (0.5 + 0.5 * t[:, None, None])
    uv = points.reshape(-1, len(h[0]), 2)
    xy, index = np.unique(uv.reshape(-1, 2).round(12), axis=0, return_inverse=True)
    index = index.reshape(len(uv), -1)
    J = ref[None, :, :, :] @ uv[:, None, :, :]
    w = np.linalg.det(J) * np.kron(weight, weight) * width
    if not np.all(w > 0):
        raise ValueError("Invalid spring mesh")
    grad = np.linalg.inv(J) @ ref
    nu = 0.295
    elastic = (
        E
        / (1 - nu**2)
        * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1 - nu) / 2]])
    )
    B = np.zeros((*grad.shape[:2], 3, len(h[0]) * 2))
    B[:, :, 0, 0::2] = grad[:, :, 0]
    B[:, :, 1, 1::2] = grad[:, :, 1]
    B[:, :, 2, 0::2] = grad[:, :, 1]
    B[:, :, 2, 1::2] = grad[:, :, 0]
    width_local = B.shape[-1]
    flat = B.reshape(len(uv), -1, width_local)
    stiffness = flat.swapaxes(1, 2) @ ((elastic @ B) * w[:, :, None, None]).reshape(
        flat.shape
    )
    mass = np.kron((h.T * w[:, None, :]) @ h, np.eye(2) * DENSITY)
    live = np.repeat(xy[:, 0] > 0, 2)
    map_idx = (2 * index[:, :, None] + np.arange(2)).reshape(len(uv), width_local)
    i = np.broadcast_to(map_idx[:, :, None], stiffness.shape)

    def matrix(A):
        m = coo_matrix(
            (A.ravel(), (i.ravel(), i.swapaxes(1, 2).ravel())),
            shape=(live.size, live.size),
        ).tocsc()
        return m[live][:, live]

    K = matrix(stiffness)
    M = matrix(mass)
    w2, ev = eigsh(
        K,
        M=M,
        k=count,
        sigma=0.0,
        v0=np.cos(np.arange(K.shape[0]) * 1.129),
        tol=1.0e-11,
    )
    q = np.zeros((len(live), count))
    q[live] = ev
    # Trace motion in the direction normal to the fork. Retain both legs.
    contour = pairs.mean(axis=1)
    fields = q.reshape(-1, 2, count)[index.reshape(len(uv), 4, 4)][:, [0, -1]].mean(
        axis=2
    )
    dof = np.concatenate([fields[:, 0], fields[-1:, 1]])
    sign = np.where(dof[-1, 1] < 0, -1, 1)
    return np.sqrt(w2) / (2 * math.pi), contour, dof * sign, float(w.sum() * DENSITY)


def buzz(f, contour, field, run, gap, thickness, drive):
    """Radiated pulse train generated as the blade sweeps through the gap."""
    step = np.arange(4096) * 2 * math.pi / 4096
    s = np.linspace(0.0001, run, 61)
    # Only the straight leg passes through the jaws.
    trace = np.interp(s, contour[:, 0], field[:, 1]) / max(abs(field[:, 1]))
    z = drive * trace[:, None] * np.sin(step)
    speed = drive * trace[:, None] * 2 * math.pi * f * np.cos(step)
    # The slot's admittance rises as the edges separate. Finite lateral
    # clearance rounds each reversal, giving a band-limited pressure pulse.
    aperture = gap + np.maximum(0, abs(z) - thickness * 0.45)
    jet = speed * gap / aperture
    pressure = np.mean(jet * (1 + 0.19 * np.tanh(z / thickness)), axis=0)
    orders = np.arange(1, min(len(step) // 2 - 1, int(CUTOFF / f)) + 1)
    wave = np.fft.rfft(pressure)[orders]
    return f * orders, wave / (abs(wave[0]) + 1.0e-12)


def mouth_response(axis, formant):
    """Two passive filters representing positions of the player's mouth."""

    def mode(f, q):
        return 1 / (1 + 1j * q * (axis / f - f / axis))

    return 0.058 + 1.97 * mode(formant, 8.1) + 0.58 * mode(2900 - 0.49 * formant, 5.8)


def build(model):
    blade = model["blade"]
    fork = model["fork"]
    v = blade.values
    w = fork.values
    length = (blade.surface.size[0] - v["stock"] - v["root"]) * 0.001
    tip = blade.surface.size[2] * 0.001
    width = blade.surface.size[1] * 0.001
    stock = 0.001 * v["stock"]
    run = 0.001 * w["run"]
    gap = (w["gap"] * 0.001 - width) / 2
    f, contour, shape, mass = tongue(length, width, stock, tip)
    solid = blade.surface.volume * 1.0e-9 * DENSITY
    if (
        abs((mass + width * stock * v["root"] * 0.001 * DENSITY) / solid - 1) > 0.0002
        or gap <= 0
    ):
        raise ValueError("Blade cross section or clearance mismatch")
    f0 = f[0]
    attrs = {
        "length_mm": 1000 * length,
        "tip_mm": 1000 * tip,
        "stock_mm": 1000 * stock,
        "width_mm": 1000 * width,
        "vibrating_g": 1000 * mass,
        "clearance_mm": 1000 * gap,
        "free_hz": f0,
        "run_mm": 1000 * run,
    }
    net = Network(model, "idiophone", "pluck", 0.96, 0.59, 1.52, 0.051)
    net.checks.append(dict(f0=f0, spectrum=f.tolist(), **attrs))
    axis, small = buzz(f0, contour, shape[:, :, 0], run, gap, stock, 0.0014)
    _, large = buzz(f0, contour, shape[:, :, 0], run, gap, stock, 0.0046)
    slope = np.clip(
        np.log((abs(large) + 1.0e-4) / (abs(small) + 1.0e-4)) / math.log(4.6 / 1.4),
        -0.4,
        1.8,
    )
    for k in range(2, 17):
        n = v["note_number"]
        centre = f0 * k
        sound = large * mouth_response(axis, centre)
        sound /= np.linalg.norm(sound)
        modes = [
            path(h, 2.93 / (j**0.376), abs(a), j, phase=np.angle(a), response=b)
            for j, (h, a, b) in enumerate(zip(axis, sound, slope, strict=True), 1)
            if abs(a) > 2.0e-5
        ]
        for h, mode in zip(f, shape.transpose(2, 0, 1), strict=True):
            if h > CUTOFF:
                break
            modes.append(
                path(
                    h,
                    1.68 * (f0 / h) ** 0.64,
                    0.075 * np.sqrt(f0 / h),
                    0,
                    1,
                    mode[:, 1],
                )
            )
        idx = net.system(
            "blade",
            "jaw-spring",
            n,
            f0,
            dict(attrs, formant_hz=centre, partial=k),
            modes,
            pan=0,
        )
        net.systems[idx]["motion"] = {
            "kind": "reed",
            "profile_mm": (contour * 1000).round(5).tolist(),
            "shape": np.rint(32767 * shape[:, 1, 0] / max(abs(shape[:, 1, 0])))
            .astype(int)
            .tolist(),
        }
        net.route(
            n,
            "blade",
            [idx],
            also=["fork"],
            label=f"Partial {k}|Parcial {k}",
            attrs={"partial": k, "formant_hz": centre},
        )
    return net
