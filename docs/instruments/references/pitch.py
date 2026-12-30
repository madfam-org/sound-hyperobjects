"""Refine a coarse spectral candidate using stretched strings and inlier weights."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

# Inharmonicity of strings. This law does not describe tensioned skins,
# impact bars, plates, or standing waves in a bore.
STRINGS = frozenset(
    [
        "piano",
        "harpsichord",
        "harp",
        "psaltery",
        "electric-guitar",
        "bass-guitar",
        "guitar",
        "lyre",
        "ukulele",
        "violin",
        "viola",
        "cello",
        "double-bass",
        "sitar",
        "qanun",
        "zither",
        "dan-tranh",
        "ganjo",
    ]
)


class Fit(NamedTuple):
    f0: float
    dispersion: float
    confidence: float
    count: int


def stretch(f, b, n):
    return f * n * np.sqrt(1 + b * (n * n - 1))


def ordinal(f, b, p):
    """Invert (p/f)² = B n⁴ + (1-B) n² without subtractive cancellation."""
    z = (p / f) ** 2
    n2 = 2 * z / (1 - b + np.sqrt((1 - b) ** 2 + 4 * b * z))
    return np.maximum(1, np.rint(np.sqrt(n2)))


def refine(frequency, amplitude, first, *, stiff=True):
    """Refit the fundamental locally. Never read a filename or snap to a scale.

    Grid the dispersion parameter only, then use a robust regression in log Hz
    with local order reassignment. Peaks below the fit bandwidth or above
    order 38 carry no leverage. Start from the strongest peaks in each trial.
    """
    if not np.isfinite(first) or first <= 0:
        return Fit(0.0, 0.0, 0.0, 0)
    p, a = np.asarray(frequency, dtype=float), np.asarray(amplitude, dtype=float)
    active = (p > 0.92 * first) & (p < 95 * first) & (a > 1e-10)
    p, a = p[active][:72], a[active][:72]
    if not len(p):
        return Fit(float(first), 0.0, 0.0, 0)
    w = (a / a.max()) ** 0.76
    # Approximate scatter includes frequency resolution and slight movement.
    tol = np.sqrt((0.80 / p) ** 2 + 0.0027**2)

    def score(f, b):
        n = ordinal(f, b, p)
        x = n * n - 1
        local = np.log(p / stretch(1.0, b, n))
        z = (local - np.log(f)) / tol
        gain = w / n**0.24 * (n <= 38)
        return n, x, local, z, gain

    grid = np.r_[0.0, np.geomspace(6e-7, 0.012, 82)] if stiff else np.array([0.0])
    f = np.full((len(grid), 1), float(first))
    b = grid[:, None]
    # Iteratively reweight the per-peak estimates of log f for each B.
    for spread in (5.5, 2.6, 1.6):
        _, _, obs, z, g = score(f, b)
        wg = g / (1 + (z / spread) ** 2) ** 1.5
        val = np.sum(obs * wg, axis=1) / np.maximum(1e-16, np.sum(wg, axis=1))
        f = np.clip(np.exp(val), 0.941 * first, 1.062 * first)[:, None]
    n, x, _, z, g = score(f, b)
    quality = np.sum(g / (1 + z**2 / 4), axis=1)
    base = float(quality[0])
    i = int(np.argmax(quality))
    if quality[i] < base * 1.02 or len(np.unique(n[i][abs(z[i]) < 3])) < 3:
        i = 0
    f, b = float(f[i, 0]), float(grid[i])
    joint = i > 0
    for _ in range(7):
        n, x, obs, z, g = score(f, b)
        # Preserve the absolute importance of the bottom partials. The
        # derivative of the dispersion term otherwise favors remote peaks.
        weight = (1 + (z / 1.6) ** 2) ** -2 * g
        if weight.sum() < 1e-7:
            break
        weight /= weight.sum()
        delta = obs - np.log(f)
        db = 0.0
        derivative = 0.5 * x / (1 + b * x)
        mean = weight @ derivative
        if joint:
            centered = derivative - mean
            db = (
                (weight * centered) @ delta / max((weight * centered) @ centered, 1e-12)
            )
            db = float(np.clip(db, -b, 0.014 - b))
        f = float(
            np.clip(
                f * np.exp(weight @ delta - mean * db), 0.941 * first, 1.062 * first
            )
        )
        b += db
    n, _, _, z, g = score(f, b)
    count = len(np.unique(n[(abs(z) < 3) & (g > 0.004)]))
    confidence = np.sum(g / (1 + z**2 / 4)) / max(g.sum(), 1e-8)
    return Fit(float(f), float(b), float(confidence), int(count))


def estimate(data, instrument):
    """Independent second-stage fit from the locked peak inventory."""
    return refine(
        data["frequency"],
        data["amplitude"],
        float(data["f0"]),
        stiff=instrument in STRINGS,
    )
