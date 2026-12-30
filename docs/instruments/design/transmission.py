"""Complex travelling waves, bore discontinuities, side vents and radiation.

The phasor convention is exp(+i omega t). Each step propagates outlet pressure
and volume flow back to the inlet. The flow coordinate is rho*c*U/pi.
See the measurement notes for limitations of the one-dimensional approximation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import find_peaks, peak_widths

from .duct import Branch, Duct
from .field import AIR


def end_load(x, delta=0.6133):
    """Passive unflanged approximation matching the low-ka mass and resistance.

    The reflected amplitude rolls off at high ka. A positive mass under the
    stated phasor convention delays the reflected pressure wave.
    """
    reflection = -np.exp(-2j * x * delta / np.sqrt(1 + 0.8 * x * x)) / np.sqrt(
        1 + x * x
    )
    return (1 + reflection) / (1 - reflection)


def wave(k, r, loss):
    # First-order thin viscous and thermal layers. Keep attenuation and
    # the associated change in phase velocity together.
    skin = (1 - 1j) * loss * np.sqrt(1.51e-5 / (2 * AIR * k)) / r
    heat = 0.40 / np.sqrt(0.71)
    return k * (1 + (1 + heat) * skin), 1 + (1 - heat) * skin


def reverse(k, p, u, L, r0, r1, loss=1.0):
    """Solve y''+k² y=0 with y=r*p on a cone, carrying p and U across the junction."""
    if r0 is r1 or np.all(np.asarray(r0) == r1):
        h, eta = wave(k, r0, loss)
        x = h * L
        c, s = np.cos(x), 1j * np.sin(x)
        z = eta / (r0 * r0)
        return c * p + s * z * u, c * u + s * p / z
    # The equivalent radius is the logarithmic mean. This integrates
    # the leading 1/r loss exactly over a linear taper.
    rel = (r1 - r0) / r0
    r = r0 * np.divide(rel, np.log1p(rel), out=np.ones_like(rel), where=rel != 0)
    h, eta = wave(k, r, loss)
    slope = (r1 - r0) / L
    c, s = np.cos(h * L), np.sin(h * L)
    y = r1 * p
    dy = slope * p - 1j * h * eta * u / r1
    pin = (c * y - s * dy / h) / r0
    uin = 1j * r0 * (s * h * y + c * dy - slope * pin) / (h * eta)
    return pin, uin


def shunt(k, hole, openness, loss):
    """Parallel bore of a tone hole with cap volume or an external radiation load."""
    r = hole.radius
    ratio = r / hole.bore
    if np.ndim(openness) and np.all((openness == 0) | (openness == 1)):
        # Reuse the two passive terminations for a whole bank of fingerings.
        closed, _ = shunt(k, hole, 0, loss)
        vent, transfer = shunt(k, hole, 1, loss)
        return np.where(openness, vent, closed), np.where(openness, transfer, 0)
    # The equivalent matching volume accounts for the curvature of the bore wall.
    depth = hole.wall + r * ratio * (0.125 + 0.025 * ratio * ratio)
    if np.isscalar(openness) and not openness:
        p, u = reverse(k, 1, 0, depth, r, r, loss)
        return u / p, 0
    # The bore-side matching length falls as the opening widens.
    inner = 0.8216 * r * np.maximum(1 - 1.35 * ratio + 0.52 * ratio**3, 0)
    # Partial covering constricts the outlet, leaving the whole chimney volume.
    area = np.maximum(openness, 1.0e-12) * r * r
    # Place the finger's added mass on the outlet side. As the aperture
    # approaches zero, the full capped chimney must still store air.
    mass = 1j * k * 0.5 * r * (1 - np.sqrt(openness)) / area
    tip = end_load(k * np.sqrt(area)) / area + mass
    p, u = reverse(k, tip, 1, depth, r, r, loss)
    z = p / u + 1j * k * inner * np.sqrt(openness) / (r * r)
    y = 1 / z
    transmission = y / u
    if not np.isscalar(openness):
        cap, flow = reverse(k, 1, 0, depth, r, r, loss)
        y = np.where(openness > 0, y, flow / cap)
        transmission = np.where(openness > 0, transmission, 0)
    return y, transmission


@dataclass
class Response:
    impedance: np.ndarray
    emission: np.ndarray
    # The window and jet drive flow at an impedance minimum, reeds at a maximum.
    peak: np.ndarray


def response(
    duct: Duct,
    frequency,
    *,
    holes=0,
    valves=0,
    travel=0.0,
    shading=None,
    loss=1.0,
    speed=AIR,
    planes=None,
):
    """Pressure response and incoherent radiation from bell and side vents.

    holes and valves are bit fields in physical order and playing order respectively.
    Travel is a fraction of the slide's allowed excursion.
    """
    f = np.asarray(frequency, dtype=float)
    if not np.all((f > 0) & np.isfinite(f)) or speed <= 0 or loss < 0:
        raise ValueError("Invalid frequency or loss")
    if np.any((np.asarray(travel) < 0) | (np.asarray(travel) > 1)):
        raise ValueError("Slide travel outside its range")
    k = f * (2 * np.pi / speed)
    r = duct.sections[-1].outlet
    p = end_load(k * r) / (r * r)
    u = np.ones_like(p)
    power = np.real(p)
    for s in reversed(duct.sections):
        if isinstance(s, Branch):
            opening = (holes >> s.index) & 1
            if shading and s.index in shading:
                opening = shading[s.index]
            if np.any(np.asarray(opening) < 0) or np.any(np.asarray(opening) > 1):
                raise ValueError("Window fraction must be between zero and one")
            y, transfer = shunt(k, s, opening, loss)
            u = u + p * y
            if not (np.isscalar(transfer) and transfer == 0):
                area = np.maximum(opening, 1.0e-12) * s.radius**2
                power = (
                    power
                    + np.abs(transfer * p) ** 2
                    * np.real(end_load(k * np.sqrt(area)))
                    / area
                )
            continue
        length = s.length
        if s.extra:
            state = travel if s.switch < 0 else ((valves >> s.switch) & 1)
            length = length + state * s.extra
        if planes is not None:
            planes.append((s, length, p, u))
        p, u = reverse(k, p, u, length, s.inlet, s.outlet, loss)
    r = duct.sections[0].inlet
    if duct.window:
        # A closed crown is a shunt. The chimney and its baffled aperture
        # oppose the bore flow at the jet, so their impedances add.
        a, b = reverse(k, 1.0, 0.0, duct.crown, r, r, loss)
        u = u + p * b / a
        window = duct.window
        tip = end_load(k * window, 0.75) / window**2
        a, b = reverse(k, tip, 1, duct.chimney, window, window, loss)
        p = p + u * (a / b + 1j * k * 0.45 / window)
    zin = p / u * r**2
    # A drive at the jet or reed supplies a pressure or a volume-flow signal.
    # Normalize emitted power by that same drive. Keep outlet phase as a reference.
    amplitude = np.sqrt(power)
    if duct.window:
        return Response(zin, amplitude / (p * r), np.abs(1 / zin))
    return Response(zin, amplitude * r / u, np.abs(zin))


@dataclass(frozen=True)
class Resonance:
    frequency: float
    height: float
    width: float
    emission: float

    @property
    def t60(self):
        return np.log(1000) / (np.pi * self.width)


def peaks(duct, low=15, high=3300, step=2.0, **action):
    """Refine each peak and estimate its half-power bandwidth on the same branch."""
    x = np.arange(low, high + step * 0.5, step)
    res = response(duct, x, **action)
    z = np.asarray(res.peak)
    idx = find_peaks(np.log(np.maximum(z, 1.0e-14)), prominence=0.06)[0]
    if not len(idx):
        return []
    # Only refine distinct peaks. The initial left and right brackets each span one cell.
    centers = x[idx]
    offset = step
    for _ in range(5):
        samples = centers[:, None] + offset * np.array([-1, 0, 1])
        log = np.log(
            np.maximum(response(duct, samples.ravel(), **action).peak, 1.0e-15)
        ).reshape(-1, 3)
        a, b, c = log.T
        shift = 0.5 * (c - a) / np.maximum(2 * b - a - c, 1e-14)
        centers = centers + np.clip(shift, -1, 1) * offset
        offset *= 0.32
    result = response(duct, centers, **action)
    # Half-power widths on top of the local background. Resolve very narrow
    # peaks by inserting the fitted maxima back into the frequency sweep.
    f = np.r_[x, centers]
    order = np.argsort(f)
    y = np.r_[z, result.peak][order] ** 2
    refined = np.argsort(order)[len(x) :]
    valid = (y[refined] > y[refined - 1]) & (y[refined] > y[refined + 1])
    ids = refined[valid]
    widths = np.full(centers.shape, step)
    if ids.size:
        _, _, l, rpos = peak_widths(y, ids)
        axis = np.arange(len(f))
        widths[valid] = np.interp(rpos, axis, f[order]) - np.interp(l, axis, f[order])
    return [
        Resonance(
            float(center), float(height), float(max(width, 0.01)), float(abs(amp))
        )
        for center, height, width, amp in zip(
            centers, result.peak, widths, result.emission
        )
    ]


def longitudinal(duct, frequency, samples=81, *, speed=AIR, loss=1.0, **action):
    """Complex pressure sampled along the actual path from the inlet.

    Preserve both quadratures. A single displacement photograph cannot
    describe a traveling component. A branch changes volume velocity but
    the pressure along the main column is continuous at each junction.
    """
    planes = []
    field = response(duct, frequency, speed=speed, loss=loss, planes=planes, **action)
    planes.reverse()
    if any(np.ndim(p[1]) for p in planes) or np.ndim(frequency) != 1:
        raise ValueError("Sample one bore setting at a time")
    lengths = np.array([a[1] for a in planes])
    edges = np.r_[0, np.cumsum(lengths)]
    x = np.linspace(0, edges[-1], samples)
    idx = np.clip(np.searchsorted(edges[1:], x, side="left"), 0, len(planes) - 1)
    r0 = np.array([p[0].inlet for p in planes])[idx]
    r1 = np.array([p[0].outlet for p in planes])[idx]
    dist = edges[idx + 1] - x
    radius = r1 + (r0 - r1) * dist / lengths[idx]
    p = np.array([a[2] for a in planes])[idx]
    u = np.array([a[3] for a in planes])[idx]
    k = 2 * np.pi * np.asarray(frequency) / speed
    y, _ = reverse(
        k, p, u, np.maximum(1.0e-14, dist[:, None]), radius[:, None], r1[:, None], loss
    )
    y[dist == 0] = p[dist == 0]
    return x, radius, y, field


def display(duct, f, speed, stop, orders):
    """Quantize complex pressure pairs, relative to one bell-flow phasor."""
    if not orders:
        raise ValueError("Missing periodic coefficients")
    # Count the actual valve loops and slide path for this fingering.
    # Orders are sorted by strength. The highest frequency can be anywhere.
    x, _, _, _ = longitudinal(duct, np.array([f]), 2, speed=speed, **stop.args())
    limit = x[-1]
    bands = [i for i in orders if f * i * limit / speed <= 48][:12]
    if not bands:
        bands = [orders[0]]
    count = max(97, 1 + int(np.ceil(8 * f * max(bands) * limit / speed)))
    if count > 1024:
        raise ValueError("No resolved pressure field within the profile limit")
    x, r, p, _ = longitudinal(
        duct, f * np.array(bands), count, speed=speed, **stop.args()
    )
    # Independent spatial scale per harmonic, amplitude supplied by the audio voice.
    p = p / np.max(np.abs(p), axis=0)
    components = np.rint(np.stack((p.real, p.imag), axis=2) * 127).astype(int)
    return {
        "kind": "bore",
        "profile_mm": (np.column_stack((x, r)) * 1.0e3).round(4).tolist(),
        "orders": list(map(int, bands)),
        "pressure": components.transpose(1, 0, 2).reshape(len(bands), -1).tolist(),
    }
