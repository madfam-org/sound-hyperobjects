"""Capacitive control and electronic oscillators.

A field changes *control* capacitance. A keyboard sets oscillator voltage.
Neither instrument takes a musical pitch from a resonating cabinet.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from .field import CUTOFF, Network, hz, path

EPS0 = 8.8541878128e-12


class Aerial:
    """Constant-potential thin wires coupled to a grounded conducting ball.

    Solve one piecewise-constant line-charge system per hand position.
    The free-space self term integrates a straight segment analytically.
    Image charges on a sphere approximate the hand, with no room, performer
    torso, second hand or cabinet ground plane in this approximation.
    """

    def __init__(self, points, lengths, radius, aim, direction):
        self.point = np.asarray(points)
        self.aim = np.asarray(aim)
        self.direction = np.asarray(direction)
        self.radius = radius
        L = np.asarray(lengths)
        x = self.point[:, None] - self.point
        r = np.sqrt((x * x).sum(axis=-1) + radius**2)
        direct = 1 / r
        np.fill_diagonal(direct, 2 * np.arcsinh(0.5 * L / radius) / L)
        self.direct = direct
        self.length = L.sum()

    def pf(self, gap, hand=0.074):
        if gap <= 0 or hand <= 0:
            raise ValueError("Keep the sphere outside the aerial")
        centre = self.aim + self.direction * (gap + hand + self.radius)
        v = self.point - centre
        a = v @ v.T
        radius_sq = a.diagonal()
        # Kelvin image of a point charge exterior to the conducting sphere.
        q = hand / np.sqrt(radius_sq[:, None] * radius_sq + hand**4 - 2 * hand**2 * a)
        charges = np.linalg.solve(self.direct - q, np.ones(len(v)))
        return 1.0e12 * 4 * np.pi * EPS0 * float(np.sum(charges))

    @classmethod
    def rod(cls, length, radius, n=77):
        u = (np.arange(n) + 0.5) * length / n
        return cls(
            np.column_stack([0 * u, 0 * u, u]),
            np.full(n, length / n),
            radius,
            [0.0, 0.0, 0.68 * length],
            [1.0, 0.0, 0.0],
        )

    @classmethod
    def ring(cls, r, wire, n=85):
        t = 2 * np.pi * np.arange(n) / n
        return cls(
            np.column_stack([r * np.cos(t), r * np.sin(t), 0 * t]),
            np.full(n, 2 * np.pi * r / n),
            wire,
            [0, r, 0],
            [0, 0, 1],
        )


def beat(aerial, near=0.015, far=0.66, carrier=270000, span=2300):
    """Adjust the fixed tank once. Pitch between the two calibration points is free."""
    delta = aerial.pf(near) - aerial.pf(far)
    total = delta / ((carrier / (carrier - span)) ** 2 - 1)
    fixed = total - aerial.pf(far)
    if fixed <= 0:
        raise ValueError("No passive tank covers this span")
    inductance = 1 / (total * 1.0e-12 * (2 * np.pi * carrier) ** 2)

    def sweep(gap):
        return carrier - 1 / (
            2 * np.pi * np.sqrt(inductance * (fixed + aerial.pf(gap)) * 1.0e-12)
        )

    return fixed, inductance, sweep


def mixer(f):
    # Multiplication of the two nonlinear RF waveforms retains matching
    # harmonic numbers in the audio band. Reject RF and sum frequencies.
    t = np.arange(2048) * (2 * np.pi / 2048)

    def series(x, bias):
        return np.fft.rfft(np.tanh(x * np.sin(t) + bias))[1:31]

    h = np.arange(1, 31)
    product = np.conj(series(1.46, 0.22)) * series(1.85, 0.38)
    am = product / (1 + 1j * f * h / 6300) ** 2
    am /= abs(am[0])
    return [
        path(i * f, 1.75, abs(y), i, phase=np.angle(y))
        for i, y in zip(h, am, strict=True)
        if i * f < CUTOFF and abs(y) > 0.000012
    ]


def theremin(m):
    rod = m["pitch"]
    loop = m["volume"]
    length = rod.surface.size[2] * 0.001
    radius = rod.values["rod"] * 0.0005
    wire = loop.values["wire"] * 0.0005
    r = loop.surface.size[0] * 0.0005 - wire
    pick = Aerial.rod(length, radius)
    gain = Aerial.ring(r, wire)
    fixed, L, sweep = beat(pick)
    net = Network(m, "electronic", "field", 0.5, 0.47, 20, 0.003, True)
    net.properties.update(
        aerial_mm=length * 1000,
        rod_mm=radius * 2000,
        loop_mm=r * 1000,
        reach_mm=loop.values["arm"],
        loop_wire_mm=wire * 2000,
        capacitance_pf=fixed,
        inductance_mh=L * 1000,
        oscillator_hz=270000,
    )
    # Sample the gain antenna independently. Increasing distance opens the sound.
    distances = np.geomspace(0.009, 0.42, 49)
    cap = np.array([gain.pf(d) for d in distances])
    level = 1 - (cap - cap[-1]) / (cap[0] - cap[-1])
    for n in range(36, 97):
        goal = hz(n)
        x = brentq(lambda u, goal=goal: sweep(u) - goal, 0.015, 0.66, xtol=1.0e-12)
        f = sweep(x)
        moving = pick.pf(x)
        derivative = (sweep(x + 0.00005) - sweep(x - 0.00005)) / 0.1
        attrs = {
            "distance_mm": x * 1000,
            "capacitance_pf": moving,
            "beat_hz": f,
            "gradient_hz_mm": derivative,
        }
        i = net.system("pitch", "heterodyne", n, f, attrs, mixer(f), pan=0)
        net.checks.append(dict(f0=f, frequency_error=abs(f - goal), **attrs))
        net.route(n, "pitch", [i], also=["volume"], attrs={"distance_mm": x * 1000})
    if not np.all(np.diff(level) > 0):
        raise ValueError("Loop response is not monotone")
    net.systems[0]["motion"] = {
        "kind": "aerial",
        "profile_mm": np.column_stack((1000 * distances, level)).round(6).tolist(),
    }
    return net


DIALS = {
    "attack_ms": 8,
    "decay_ms": 328,
    "sustain": 0.55,
    "release_ms": 318,
    "cutoff_hz": 1850,
    "emphasis": 0.43,
    "envelope": 0.65,
    "level": 0.78,
    "pitch_b": 0,
    "fine_b_cents": 5.5,
    "shape_b": 1,
    "width_b": 0.39,
    "mix_b": 0.49,
    "noise": 0.009,
    "glide_ms": 0,
    "drive": 1.38,
    "pitch_a": 0,
    "fine_a_cents": 0,
    "shape_a": 0,
    "width_a": 0.5,
    "mix_a": 0.71,
    "lfo_hz": 4.6,
    "vibrato_cents": 1.55,
    "tremolo": 0.023,
}


def ladder(f, cutoff, emphasis, shape, width, drive):
    """Spectral solution of a four-pole feedback filter at a stable periodic drive."""
    x = np.arange(4096) / 4096
    if shape == 0:
        wave = 2 * x - 1
    elif shape == 1:
        wave = np.where(x < width, 1.0, -1.0)
    elif shape == 2:
        wave = 4 * abs(x - 0.5) - 1
    else:
        wave = np.sin(2 * np.pi * x)
    harmonic = np.arange(1, int(CUTOFF / f) + 1)
    a = harmonic * f

    def spectrum(fc):
        z = (1 + 1j * a / fc) ** (-4)
        y = np.fft.rfft(np.tanh(drive * wave))[harmonic]
        coeff = y * (1 + 3.55 * emphasis) * z / (1 + 3.55 * emphasis * z)
        return coeff / max(abs(coeff[0]), 1.0e-9)

    soft = spectrum(0.56 * cutoff)
    loud = spectrum(cutoff * 1.67)
    slope = np.clip(
        np.log((abs(loud) + 0.00004) / (abs(soft) + 0.00004)) / math.log(4), -0.6, 2.7
    )
    # The two normalised fundamentals have unit magnitude. Round at the
    # stored precision before path() decides whether to include a slope.
    # An FFT rounding residual must not add an optional zero to the graph.
    return [
        path(i * f, 1.7, abs(y), i, phase=np.angle(y), response=round(float(z), 6))
        for i, y, z in zip(harmonic, loud, slope, strict=True)
        if abs(y) > 0.000019
    ]


def synth(m):
    net = Network(m, "electronic", "oscillator", 0.5, 0.52, 8, 0.009, True)
    d = DIALS
    knobs = sorted(m.by_type("indexed-dial"), key=lambda k: k.name)
    if len(knobs) != len(d):
        raise ValueError("Expected one dial per control")
    net.properties.update(d)
    for part, (param, value) in zip(knobs, d.items(), strict=True):
        net.checks.append({"node": part.name, "parameter": param, "default": value})
    for key in m.play("key"):
        n = key["sound"]["note"]
        indices = []
        for row in ("a", "b"):
            f = hz(n + d["pitch_" + row] + d["fine_" + row + "_cents"] / 100)
            cutoff = d["cutoff_hz"] * (f / 440) ** 0.46
            width = d["width_" + row]
            voice = ladder(
                f, cutoff, d["emphasis"], d["shape_" + row], width, d["drive"]
            )
            attrs = {
                "cutoff_hz": cutoff,
                "width": width,
                "mix": d["mix_" + row],
                "volts": (n - 60) / 12,
            }
            idx = net.system(
                "panel",
                "oscillator",
                n,
                f,
                attrs,
                voice,
                colour=row,
                pan=-0.24 if row == "a" else 0.24,
            )
            indices.append(idx)
        net.route(
            n,
            key["node"],
            indices,
            also=["panel", *(p.name for p in knobs)],
            attrs={"dip_mm": key["movement"]["depth"]},
        )
    return net


def build(m):
    if m.slug == "theremin":
        return theremin(m)
    if m.slug == "synthesizer":
        return synth(m)
    raise ValueError(m.slug)
