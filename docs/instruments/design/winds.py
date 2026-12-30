"""Driven steady states and free decays of mouth-blown instruments.

The periodic calculation prescribes one fundamental component of the
performer's oscillation, then returns the higher harmonics of the reflected
field to the nonlinear flow. This is a reduced model of a player maintaining
a note. It cannot predict thresholds or which register a beginner will find.
"""

from __future__ import annotations

import math

import numpy as np

from .duct import read_path
from .field import CUTOFF, Network, cents, hz, midi, path
from .fingering import LADDERS, Stop, plan
from .transmission import display, peaks, response

# Vocal-tract boundary approximations. The chanter's reed is inside the bag.
SOURCES = {
    "brass-mouthpiece": "lip",
    "lip-ring": "lip",
    "reed-mouthpiece": "single-reed",
    "double-reed": "double-reed",
    "drone-reed": "drone-reed",
    "transverse-head": "jet",
    "duct-flute-head": "jet",
    "bore-section": "double-reed",
}


def smooth(x, width):
    """A compliant contact tends to a rectifier as width approaches zero."""
    return 0.5 * (x + np.hypot(x, width))


def geometry(d, part):
    """Return the opening, source impedance scale and response corner."""
    kind = SOURCES[part.slug]
    v = part.values
    if kind == "jet":
        windway = v.get("window", v.get("span"))
        slit = v.get("gap", v["across"] * 0.102 if "across" in v else 1)
        corner = 1000 * 19.5 / (2 * math.pi * slit)
        aperture = 1e-6 * slit * v.get("lip", v.get("across"))
        distance = windway
    elif kind == "lip":
        # A small fraction of the cup remains open at the centre of a cycle.
        cup = v.get("cup", v["bore"])
        slit = 0.083 * cup
        aperture = 1.0e-6 * 0.52 * cup * slit
        distance = v.get("depth", v["length"] * 0.72)
        corner = 6100 * (16 / cup) ** 0.66
    else:
        slit = v.get("gap", 0.93)
        span = v.get("lip", v["bore"] * 0.78)
        aperture = span * slit * 1e-6 * (0.82 if kind == "single-reed" else 0.76)
        distance = v.get(
            "span", (0.29 if kind == "single-reed" else 0.36) * v["length"]
        )
        thickness = v.get("stock", v.get("skin", 0.58))
        # Loaded cantilever frequency from width-independent I/A. The effective
        # free length is a fraction of the blade under the lip or binding.
        flex = 0.55 * distance
        corner = (
            (1.875104**2 / (2 * math.pi))
            * (thickness / 1000)
            / (flex / 1000) ** 2
            * math.sqrt(6.8e9 / (12 * 650))
        )
        corner = min(10700, max(1450, corner))
    ratio = aperture / (math.pi * d.sections[0].inlet ** 2)
    return kind, {
        "gap_mm": slit,
        "aperture_mm2": aperture * 1.0e6,
        "area_ratio": ratio,
        "corner_hz": corner,
        "source_length_mm": distance,
    }


def drive(kind, attrs, freq, z, effort):
    """Flow harmonics with a bounded pressure feedback iteration.

    Oscillation at the inlet is expressed in fractions of a closure pressure.
    Jet drive uses pressure rather than volume as the independent variable.
    """
    m = len(freq)
    n = max(2048, 1 << (4 * m).bit_length())
    t = np.arange(n) * (2 * math.pi / n)
    u = np.cos(t)
    ratio = freq / attrs["corner_hz"]
    reflection = (z - 1) / (z + 1)
    coupling = 0.12 + 0.22 * math.tanh(attrs["area_ratio"])
    influence = np.zeros(n)
    # Linear propagation is exact at the retained harmonics. Iterate only
    # the much smaller returning components above the controlled fundamental.
    for _ in range(8):
        if kind == "jet":
            sweep = np.clip(
                attrs["source_length_mm"] / (4.1 * attrs["gap_mm"]), 0.9, 4.0
            )
            signal = np.tanh(sweep * ((0.48 + 0.72 * effort) * u + influence - 0.178))
            impedance = -reflection
        elif kind == "lip":
            # Opening lips. Forward flow narrows into a pulse near contact.
            pressure = 0.67 + 0.46 * effort - 0.31 * np.cos(t + 1.1) - influence
            opening = smooth(
                (0.36 - 0.46 * effort) + (0.57 + 0.48 * effort) * u + 0.58 * influence,
                0.12 - 0.103 * effort,
            )
            signal = opening * np.sqrt(smooth(pressure, 0.035))
            impedance = reflection
        else:
            double = kind == "double-reed"
            # Bernoulli flow under a closing reed. Two arched blades also
            # contract at the sides. Reverse flow remains possible.
            pressure = 0.49 + 0.27 * effort - (0.35 + 0.34 * effort) * u - influence
            opening = smooth(1 - pressure, 0.14 - 0.109 * effort)
            if double:
                opening = opening**1.43
            signal = opening * pressure / np.sqrt(np.hypot(pressure, 0.017))
            impedance = reflection
        harmonic = np.fft.rfft(signal)[1 : m + 1] * (2 / n)
        if kind == "jet":
            harmonic *= (1j * freq / freq[0]) ** 0.68 / (1 + 1j * ratio) ** 1.8
        elif kind == "lip":
            harmonic *= (1 + 1j * freq / (1.15 * freq[0])) ** 0.44 / (
                1 + 1j * ratio
            ) ** 1.38
        else:
            harmonic /= 1 - ratio**2 + 1.17j * ratio
        returned = harmonic * impedance
        returned[0] = 0
        candidate = np.fft.irfft(np.r_[0, returned], n=n) * (n / 2)
        influence = 0.42 * influence + 0.58 * coupling * np.tanh(candidate / 0.4)
    return harmonic


def forced(d, speed, s, kind, attrs):
    """Preserve independent bore pitch, playing pitch, phase and pressure sensitivity."""
    args = s.args()
    passive = s.frequency
    # Estimate the local bandwidth via the curvature of the log magnitude.
    width = 0.00029
    sample = response(
        d, passive * np.exp(np.array([-width, 0, width])), speed=speed, **args
    )
    a, b, c = np.log(sample.peak)
    quality = math.sqrt(max(1, (2 * b - a - c) / width**2)) / 2
    # Predict a sustained pitch under a player's active control. Emission is
    # evaluated at that frequency. Leave large discrepancies audible in Vibes.
    pull = min(72, 34 + 1300 / max(8, quality)) if kind == "lip" else 19
    error = s.error
    f = passive * 2 ** (-float(np.clip(error, -pull, pull)) / 1200)
    if kind == "drone-reed" or (kind == "lip" and not d.slide and not d.valves):
        f = passive
    h = np.arange(1, min(650, int(CUTOFF / f)) + 1)
    freq = f * h
    field = response(d, freq, speed=speed, **args)
    spectrum = []
    for level in (0.32, 0.62, 1.0):
        flow = drive(kind, attrs, freq, field.impedance, level)
        emitted = flow * field.emission
        if kind == "jet":
            # The mouth is a second, local radiator.
            kr = 2 * math.pi * freq * d.window / speed
            emitted += 0.26j * kr / (1 + 1j * kr) * flow / field.impedance
        spectrum.append(emitted / max(1.0e-12, np.linalg.norm(emitted)))
    soft, middle, loud = spectrum
    base = np.sqrt(
        0.70 * abs(loud) ** 2 + 0.25 * abs(middle) ** 2 + 0.05 * abs(soft) ** 2
    )
    response_slope = np.log((base + 0.00003) / (abs(soft) + 0.00003)) / math.log(
        1 / 0.32
    )
    slope = np.clip(response_slope, -0.65, 2.7)
    modes = [
        path(fi, 2.4, amp, i, phase=np.angle(y), response=eff)
        for i, fi, amp, y, eff in zip(h, freq, base, loud, slope, strict=True)
        if amp > 0.000023
    ]
    # Passive modes at a breath onset/release are distinct from the sustained ones.
    poles = peaks(
        d,
        low=max(9, min(50, passive * 0.42)),
        high=min(4900, max(1600, passive * 6)),
        step=max(0.8, min(3.25, f / 95)),
        speed=speed,
        **args,
    )
    reference = max((p.emission for p in poles), default=1)
    for p in poles[:32]:
        amp = (
            0.064
            * (p.emission / reference) ** 0.72
            / (1 + (p.frequency / f) ** 1.1 * 0.17)
        )
        modes.append(path(p.frequency, p.t60, amp))
    properties = dict(
        attrs,
        passive_hz=passive,
        passive_q=quality,
        playing_hz=f,
        input_peak=s.height,
        frequency_pull_cents=cents(f, passive),
        radiation=abs(field.emission[0]),
        register=s.order,
        speed_m_s=speed,
        response_at_pitch=field.peak[0] / s.height,
        passive_modes=min(32, len(poles)),
    )
    return f, modes, properties


def add(net, d, s, speed, colour="main", pan=0):
    kind, attrs = geometry(d, net.model[d.source])
    f, modes, attrs = forced(d, speed, s, kind, attrs)
    extent = (
        d.mm
        + sum(length for k, length in d.valves.items() if s.valves & (1 << k))
        + 2 * s.travel * d.slide
    )
    attrs.update(
        length_mm=extent,
        inlet_mm=2000 * d.sections[0].inlet,
        outlet_mm=2000 * d.sections[-1].outlet,
    )
    net.checks.append(
        dict(
            source=d.source,
            note=s.note,
            f0=f,
            passive_cents=s.error,
            playing_cents=cents(f, hz(s.note)),
            **attrs,
        )
    )
    index = net.system(d.source, kind, s.note, f, attrs, modes, colour=colour, pan=pan)
    orders = [a[3] for a in sorted(modes, key=lambda a: -abs(a[2])) if a[3]]
    net.systems[index]["motion"] = display(d, f, speed, s, orders)
    return index


def drones(net, speed):
    ranks = []
    for i, (n, pan) in enumerate(((58, -0.48), (58.024, 0.48), (46, -0.08)), 1):
        d = read_path(net.model, f"drone_{i}_")
        r = peaks(d, low=40, high=310, step=0.125, speed=speed)[0]
        if abs(cents(r.frequency, hz(n))) > 0.1:
            raise ValueError(
                f"Drone {i} misses target by {cents(r.frequency, hz(n)):.3f} cents"
            )
        s = Stop(round(n), r.frequency, r.height, 1)
        ranks.append(add(net, d, s, speed, colour="drone", pan=pan))
    return ranks


def build(model):
    bag = model.slug == "bagpipe"
    d = read_path(model, "chanter_" if bag else "")
    kind = SOURCES[model[d.source].slug]
    speed = 347 if d.holes or model.slug == "didgeridoo" else 348.4
    family = "brass" if d.slide or d.valves else "woodwind"
    net = Network(
        model,
        family,
        kind,
        0.34,
        0.62,
        24 if kind == "jet" else 17,
        0.116 if kind == "jet" else 0.053,
        True,
        edge=0.24,
    )
    net.properties.update(
        bore_mm=d.mm,
        sections=len(d.sections),
        speed_m_s=speed,
        holes=len(d.holes),
        valves=len(d.valves),
        slide_mm=d.slide,
        aperture_mm=2000 * d.window,
        crown_mm=1000 * d.crown,
    )
    extra = drones(net, speed) if bag else []
    if model.slug == "didgeridoo":
        positions = [
            Stop(round(midi(r.frequency)), r.frequency, r.height, i + 1)
            for i, r in enumerate(
                peaks(d, low=25, high=490, step=0.25, speed=speed)[:3]
            )
        ]
    else:
        positions = plan(d, model.slug, speed)
    (inlet,) = model.play("air_inlet")
    keys = {v["component"]: v["node"] for v in model.play("tone_hole")}
    if set(keys) != {a.node for a in d.holes}:
        raise ValueError("Playable vents disagree with the air path")
    if len(model.play("valve")) != len(d.valves):
        raise ValueError("Playable valves disagree with the air path")
    for s in positions:
        if s.note in LADDERS.get(model.slug, ()) and abs(s.error) > 0.1:
            raise ValueError(f"Nominal vent misses target by {s.error:.3f} cents")
        i = add(net, d, s, speed)
        closed = [
            keys[a.node]
            for a in d.holes
            if not (s.holes & (1 << a.index)) or a.index == s.shade
        ]
        pushed = [
            v["node"]
            for v in model.play("valve")
            if s.valves & (1 << (int(v["node"].split("_")[-1]) - 1))
        ]
        moved = [t["node"] for t in model.play("slide")]
        controls = {
            "holes": s.holes,
            "valves": s.valves,
            "slide_mm": s.travel * d.slide,
            "vent": s.shade + 1,
            "opening": s.opening,
            "register": s.order,
        }
        net.route(
            s.note,
            inlet["node"],
            [i, *extra],
            also=closed + pushed + moved + ([d.source] if bag else []),
            attrs=controls,
        )
    return net
