"""Solve lengths, reliefs and suspension locations from a trial bar (mm).

This inverse design helper is separate from the forward model in bars.py.
Do not use it to alter the pitch read back from a finished assembly.
"""

from __future__ import annotations

import numpy as np

from .beam import MATERIAL, flex
from .field import hz

RATIOS = {
    "marimba": (1, 4, 10),
    "vibraphone": (1, 4, 10),
    "xylophone": (1, 3),
    "celesta": (1,),
    "glockenspiel": (1,),
}


def tune(instrument, bar):
    """Return the article dimensions for a trial within the regular design range."""
    length, width, depth, cut, span, n = [
        bar[k]
        for k in [
            "length",
            "width",
            "thickness",
            "cut_depth",
            "cut_span",
            "note_number",
        ]
    ]
    if instrument == "marimba":
        span = 0.281 - 0.045 * ((n - 36) / 60) ** 1.8
    if not 0 < span < 0.5 or min(length, width, depth) <= 0:
        raise ValueError("invalid blank")
    x = np.r_[-0.5, np.arange(-12, 13) * span / 12, 0.5]
    v = np.minimum(1, (abs(x) / span) ** 3)
    target = hz(n) * np.array(RATIOS[instrument])
    count = len(target)
    z = np.array([1.0, cut, bar.get("shoulder", 0.0)])
    lower = np.array([0.58, 0.003, -0.96])
    upper = np.array([1.12, 0.776, 0.96])

    def modes(parameters, resolution):
        size, d, r = parameters
        t = depth * (1 - d * (1 - v) * (1 + r * v))
        y = np.column_stack((length * size * x, t)) * 0.001
        return flex(
            y, width * 0.001, MATERIAL[instrument], resolution=resolution, modes=count
        )

    def residual(parameters, resolution):
        return 1200 * np.log2(modes(parameters, resolution).hz / target)

    for step in range(12):
        resolution = 22 if step < 5 else 36
        e = residual(z, resolution)
        if max(abs(e)) < (0.00012 if step >= 5 else 0.001):
            if step >= 5:
                break
            continue
        # Absolute steps keep the zero-shoulder Jacobian above eigensolver noise.
        j = np.array(
            [
                (residual(z + dz, resolution) - e) / 0.00015
                for dz in np.eye(3)[:count] * 0.00015
            ]
        ).T
        z[:count] -= np.linalg.solve(j, e)
        z[:count] = np.clip(z[:count], lower[:count], upper[:count])
    if max(abs(residual(z, 36))) > 0.01:
        raise ValueError("unresolved mode target")
    size, d, r = z
    rest = modes(z, 36).root() * 1000 / (size * length)
    if rest <= span:
        raise ValueError("suspension above the relief")
    return {
        k: round(float(v), 7)
        for k, v in zip(
            ("length", "cut_depth", "cut_span", "shoulder", "rest"),
            (size * length, d, span, r, rest),
            strict=True,
        )
    }
