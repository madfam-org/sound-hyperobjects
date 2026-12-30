"""Contact of a felt hammer with a dispersive course of strings.

The strike is at the actual fraction between the two bearing surfaces.
The modal solver includes both reflected waves and their dispersion during
contact. The separate ideal delay line is a check at negligible stiffness.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.fft import rfft


def collision(
    velocity,
    frequency,
    impedance,
    beta,
    mass,
    resistance,
    power,
    rate=192000,
    duration=0.012,
):
    """Implicit midpoint on indentation. Unilateral contact, no adhesive tension.

    Resistance in N at one millimetre of compression. Linear fractional
    delays interpolate incoming velocities. Positive velocities compress
    the felt. The outgoing characteristic includes the load once on each side.
    """
    length = int(rate * duration)
    dt = 1 / rate
    near = beta * rate / frequency
    far = (1 - beta) * rate / frequency
    if (
        min(near, far) < 1
        or min(velocity, impedance, mass, resistance) <= 0
        or power <= 1
    ):
        raise ValueError("Unresolved strike or invalid hammer")
    n = int(near)
    m = int(far)
    x = near - n
    y = far - m
    v = velocity
    gap = 0.0
    u = 1 / (2 * impedance)
    a = dt / mass
    compliance = dt * 0.5 * (u + 0.5 * a)
    scale = 1000 * compliance * resistance
    left = [0.0] * (length + max(n, m) + 2)
    right = left.copy()
    force = np.zeros(length)
    dead = 0
    for i in range(length):
        from_nut = -0.997 * ((1 - x) * left[i - n] + x * left[i - n - 1])
        from_bridge = -0.992 * ((1 - y) * right[i - m] + y * right[i - m - 1])
        speed = v - from_nut - from_bridge
        d = 1000 * (gap + 0.5 * dt * speed)
        load = 0.0
        if d > 0:
            # h + scale h^p = d. Newton from above keeps h nonnegative.
            h = d
            for _ in range(7):
                r = scale * h ** (power - 1)
                step = (h * (1 + r) - d) / (1 + power * r)
                h -= step
                if step < 1e-10:
                    break
            load = resistance * h**power
            dead = 0
        else:
            dead += 1
        force[i] = load
        left[i] = from_bridge + u * load
        right[i] = from_nut + u * load
        v -= a * load
        gap += dt * (speed - (u + 0.5 * a) * load)
        if dead > rate * 0.001 and gap < -0.0005 and v < 0:
            break
    return force, v


def spectrum(force, rate, frequencies):
    """Complex response per unit of momentum change."""
    if force.sum() <= 0:
        raise ValueError("Hammer missed")
    n = 2 ** math.ceil(math.log2(12 * len(force)))
    response = rfft(force, n=n) / force.sum()
    return np.interp(frequencies, np.arange(len(response)) * rate / n, response)


def struck(
    velocity,
    frequency,
    dispersion,
    impedance,
    beta,
    mass,
    resistance,
    power,
    rate=192000,
    duration=0.018,
    loss_factor=0.001,
):
    """Piecewise constant force with an implicit unilateral felt reaction.

    q stores displacement *at the strike*. The reciprocal modal mass includes
    the input and output projections as well as the parallel courses. Update
    each damped oscillator in closed form. Integrate the force against the
    indentation change to conserve energy for an ideal spring (loss_factor=0).
    Positive velocities point from the hammer into the string.
    """
    if (
        min(velocity, frequency, impedance, mass, resistance) <= 0
        or not 0 < beta < 1
        or power <= 1
        or dispersion < 0
    ):
        raise ValueError("Invalid strike")
    dt = 1 / rate
    axis = np.arange(1, int(0.39 * rate / frequency) + 1)
    f = frequency * axis * np.sqrt((1 + dispersion * axis**2) / (1 + dispersion))
    keep = f < rate * 0.39
    w = 2 * np.pi * f[keep]
    if len(w) < 2:
        raise ValueError("Contact sample rate too low")
    n = axis[keep]
    m = impedance * math.sqrt(1 + dispersion) / (2 * frequency)
    project = 2 * np.sin(beta * np.pi * n) ** 2 / m
    alpha = w * loss_factor * 0.5 * dispersion * n**2 / (1 + dispersion * n**2)
    freq = np.sqrt(w * w - alpha * alpha)
    decay = np.exp(-alpha * dt)
    c = decay * np.cos(dt * freq)
    b = decay * np.sin(dt * freq) / freq
    a = c + alpha * b
    d = c - alpha * b
    e = -(w * w) * b
    g = project * (1 - a) / (w * w)
    h = project * b
    q = np.zeros(len(n))
    u = q.copy()
    step = 0.5 * dt * dt / mass
    compliance = 1000 * (float(g.sum()) + step)
    pos = 0.0
    vel = velocity
    old = 0.0
    force = np.zeros(int(duration * rate))
    power1 = power + 1
    weight = resistance / power1
    for i in range(len(force)):
        free = a * q + b * u
        speed = d * u + e * q
        pos += vel * dt
        end = 1000 * (pos - float(free.sum()))
        depth = end
        load = 0.0
        if old > 0 or end > 0:
            energy = weight * max(0.0, old) ** power1
            for _ in range(12):
                jump = depth - old
                if abs(jump) < 1.0e-7:
                    x = max(0.0, (depth + old) * 0.5)
                    load = resistance * x**power
                    grad = 0.5 * resistance * power * x ** (power - 1)
                else:
                    value = resistance * max(0.0, depth) ** power
                    load = (value * depth / power1 - energy) / jump
                    grad = (value - load) / jump
                diff = (depth + compliance * load - end) / (1 + compliance * grad)
                depth -= diff
                if abs(diff) < 1.0e-10:
                    break
            load = max(0.0, (end - depth) / compliance)
        q = free + load * g
        u = speed + load * h
        pos -= step * load
        vel -= dt * load / mass
        force[i] = load
        old = depth
        if vel < 0 and pos < -float(np.sum(np.hypot(q, u / w))) - 0.00001:
            break
    return force, vel


def felt(head, note, mallet=False):
    """Equivalent mass at the strike and power law in N at 1 mm indentation.

    The register envelope is chosen against rigid-target shock peaks at
    A0 and F7, Russell & Rossing (sound graphs design notes). Interpolate
    stiffness logarithmically. No claim is made about a particular action.
    """
    if mallet:
        return 0.013, 27.0, 1.82
    v = max(0.0, (note - 21) / 80)
    return 0.0029 + 0.0086 * (head / 12.3) ** 2, 300 * 6.2**v, 2.38 + 1.46 * v


def layers(f, dispersion, Z, beta, head, note, count=1, mallet=False):
    """Soft, medium and hard attacks at the same geometrical contact."""
    mass, resistance, power = felt(head, note, mallet)
    rate = 192000
    m = np.arange(1, min(350, int(21800 / f)) + 1)
    values = f * m * np.sqrt((1 + dispersion * m * m) / (1 + dispersion))
    values = values[values < 21800]
    output = []
    durations = []
    peaks = []
    for v in (0.67, 2.1, 4.7):
        F, _ = struck(v, f, dispersion, Z * count, beta, mass, resistance, power, rate)
        q = spectrum(F, rate, values)
        output.append(
            np.rint(np.column_stack([q.real, q.imag]).ravel() * 32767)
            .astype(int)
            .tolist()
        )
        times = np.where(F > 0.005 * np.max(F))[0]
        durations.append((1 + times[-1] - times[0]) * 1000 / rate)
        peaks.append(F.max())
    return {
        "hammer_g": 1000 * mass,
        "felt_n": resistance,
        "exponent": power,
        "contact_ms": durations[1],
        "peak_n": peaks[1],
        "strike": beta,
    }, output
