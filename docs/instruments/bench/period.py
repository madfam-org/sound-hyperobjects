"""A second, target-free check of periodicity on isolated notes.

McLeod & Wyvill (ICMC 2005), A Smarter Way to Find Pitch, equations
for the Type II normalised square difference function. The window
schedule, amplitude gate, clarity floor and aggregation are ours.
Read this beside the spectral estimate. Neither is a listening test.
"""

import math
from typing import NamedTuple

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft

from references.measure import RATE

# 96 ms gives more than two complete periods even at 24 Hz. Five
# overlapping windows span the same 320 ms as the spectral check.
SIZE = round(RATE * 0.096)
HOP = round(RATE * 0.056)
MIN_HZ, MAX_HZ = 24, 6200


class Period(NamedTuple):
    hz: float | None
    clarity: float
    windows: int
    spread_cents: float | None


def normalised(samples, last):
    """Compare overlapping pairs only, with a separate energy for each lag."""
    y = np.asarray(samples, dtype=float)
    n = len(y)
    if not 0 < last < n:
        raise ValueError("Expected a positive lag shorter than the window")
    y = y - y.mean()
    # Pad beyond the largest requested lag to avoid circular overlap.
    width = next_fast_len(n + last, real=True)
    spectrum = rfft(y, width)
    correlation = irfft(spectrum.real**2 + spectrum.imag**2, width)[: last + 1]
    sums = np.r_[0.0, np.cumsum(y * y)]
    shifts = np.arange(last + 1)
    power = sums[n - shifts] + (sums[n] - sums[shifts])
    out = np.zeros_like(power)
    np.divide(2 * correlation, power, out=out, where=power > 1e-18)
    return np.clip(out, -1, 1)


def candidate(x):
    """Strongest peak per positive lobe, ignoring the lobe at zero lag."""
    curve = normalised(x, math.ceil(RATE / MIN_HZ) + 1)
    above = curve > 0
    starts = np.flatnonzero(above[1:] & ~above[:-1]) + 1
    ends = np.flatnonzero(~above[1:] & above[:-1]) + 1
    peaks = []
    for start, end in zip(starts, np.r_[ends[1:], len(curve)]):
        i = int(start + np.argmax(curve[start:end]))
        if i + 1 >= len(curve):
            continue
        a, b, c = curve[i - 1 : i + 2]
        bend = a - 2 * b + c
        if bend >= 0:
            continue
        delta = 0.5 * (a - c) / bend
        hz = RATE / (i + delta)
        height = min(1.0, b + 0.25 * (c - a) * delta)
        peaks.append((hz, height))
    threshold = max(0.65, 0.9 * max((v for _, v in peaks), default=0.0))
    # Test the range after selection. Otherwise a pure tone above the
    # passband would appear to be an in-range note an octave below.
    first = next((pair for pair in peaks if pair[1] >= threshold), None)
    return first if first and MIN_HZ <= first[0] <= MAX_HZ else None


def periodicity(mid):
    """Report the most consistent observed period without picking a target."""
    windows = [
        np.asarray(mid[start : start + SIZE], float)
        for start in range(0, 5 * HOP, HOP)
        if start + SIZE <= len(mid)
    ]
    if not windows:
        return Period(None, 0.0, 0, None)
    energy = np.asarray([np.var(x) for x in windows])
    gate = max(1e-16, float(energy.max()) * 1e-4)
    votes = []
    for x, power in zip(windows, energy):
        if power >= gate and (result := candidate(x)) is not None:
            votes.append(result)
    if not votes:
        return Period(None, 0.0, 0, None)
    # Use an actual candidate, avoiding a phantom midway pitch if the
    # windows disagree by an octave. Break medoid ties using clarity.
    values = np.array([h for h, _ in votes])
    weights = np.array([v for _, v in votes])
    distance = 1200 * np.abs(np.log2(values[:, None] / values))
    index = int(np.argmin(distance @ weights))
    spread = float(np.max(distance[index])) if len(votes) > 1 else None
    return Period(float(values[index]), float(weights[index]), len(votes), spread)
