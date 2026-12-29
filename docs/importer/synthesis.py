"""Fit a bounded bank of moving sinusoids, a stochastic field and dynamics.

Only the importer sees audio. Each exported control is an integer in documented
physical units. The forward pass hears the quantized oscillators before fitting
the next layer. No samples, difference signal or inverse transform is exported.
"""
from typing import Callable, NamedTuple

import numpy as np

from analysis import decode
from sources import CALIBRATIONS, TEXTURE_SEEDS

RATE = 44100
DIGITS = np.frombuffer(b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_', 'u1')
BINS = [*range(1, 27), 29, 33, 38, 43, 49, 56, 64, 73, 83, 95, 108, 123, 140,
        159, 181, 206, 235, 267, 304, 347, 395, 450, 512]
METHOD = 'sinusoidal-noise-v1'
PASSES = 7


class Layer(NamedTuple):
    """Temporary fitting operators. Only quantized controls leave the importer."""
    coeff: np.ndarray
    predict: Callable
    correction: Callable
    quantize: Callable


def fields(numbers, width):
    """Write adjacent unsigned radix-64 integer fields, most significant digit first."""
    v = np.asarray(numbers, dtype=np.int64)
    if np.any(v < 0) or np.any(v >= 64**width):
        raise ValueError('control outside field width')
    return DIGITS[(v[..., None] >> (6 * np.arange(width)[::-1])) & 63]


def analyze(x, n):
    """Peak-calibrated, center-referenced Hann frames. Hop = one quarter window."""
    padded = np.pad(x, ((3*n//4, n-1), (0, 0)))
    frames = np.lib.stride_tricks.sliding_window_view(padded, n, axis=0)[::n//4]
    spectrum = np.fft.rfft(frames*np.hanning(n+1)[:-1], axis=-1) * (4/n)
    spectrum[:, :, 1::2] *= -1
    return spectrum


def lobe(d):
    # Transform of a Hann-windowed oscillator at offsets in bins, including ±1.
    den = 1 - d*d
    return np.divide(np.sinc(d), den, out=np.full_like(d, .5), where=np.abs(den) > 1e-10)


def resonance(f, t, modes, hz):
    """The long layer drives the authored resonator. Compensate when fitting."""
    bias = np.zeros_like(f)
    for mode in modes:
        center = hz * mode['ratio']
        distance = (f-center)/max(22, .015*center)
        strength = mode['gain'] * 10**(-3*t/mode['t60_s'])
        bias = np.maximum(bias, strength/(1+distance*distance))
    return 1+bias


def predictor(shape, n, row, center, nearest, length):
    """Reuse the graph renderer's 11-bin Hann lobes throughout one layer fit."""
    bins = nearest[:, None]+np.arange(-5, 6)
    kernel = lobe(bins-center[:, None])
    index = (row[:, None], np.minimum(abs(bins), n//2))
    positive = bins > 0
    window = np.hanning(n+1)[:-1]
    spectrum = np.empty(shape, dtype=np.complex128)

    def predict(coeff):
        spectrum.fill(0)
        for c in range(shape[1]):
            lobes = coeff[:, c, None]*kernel
            np.add.at(spectrum[:, c], index, np.where(positive, lobes, lobes.conj()))
        spectrum[:, :, 0] = spectrum[:, :, -1] = 0
        spectrum[:, :, 1::2] *= -1
        frames = np.fft.irfft(spectrum, axis=-1) * (n/6) * window
        # Frames four hops apart are disjoint. Add each group in one operation.
        y = np.zeros((len(frames)*n//4+n, shape[1]))
        for group in range(4):
            block = frames[group::4].transpose(0, 2, 1).reshape(-1, shape[1])
            start = group*n//4
            y[start:start+len(block)] += block
        return y[3*n//4:3*n//4+length]
    return predict


def refine(x, n, coeff, predict, project, passes):
    """Correct amplitude and phase at fixed frequencies, across overlapping frames."""
    if not len(coeff) or not passes:
        return coeff
    best, loss = coeff, np.inf
    velocity = 0
    for step in range(passes+1):
        error = x-predict(coeff)
        energy = np.sum(error*error)
        if energy < loss:
            best, loss = coeff, energy
        if step < passes:
            velocity = .55*velocity + 1.2*project(analyze(error, n))
            coeff = coeff+velocity
    return best


def pursue(error, n, choices, keep, threshold, count):
    """Spend the remaining slots on frequencies missed by the strongest tones."""
    spectrum = analyze(error, n)
    spectrum[:, :, 0] = spectrum[:, :, -1] = 0
    residual = (np.abs(spectrum)**2).mean(axis=1)
    residual[:, 1:-1] *= ((residual[:, 1:-1] > residual[:, :-2]) &
                          (residual[:, 1:-1] >= residual[:, 2:]))
    # Exclude the retained bins and their immediate neighbours. Never increase
    # a frame's oscillator count or add a transient to an inactive frame.
    for offset in (-1, 0, 1):
        bins = (choices[:, :count]+offset).clip(0, n//2)
        np.put_along_axis(residual, bins, 0, axis=1)
    remaining = choices.shape[1]-count
    extra = np.argsort(-residual, axis=1, kind='stable')[:, :remaining]
    power = np.take_along_axis(residual, extra, axis=1)
    enough = ((power > threshold[:, None]) | ~keep[:, count:]).all(axis=1)
    choices[enough, count:] = extra[enough]


def estimate(x, n, limit, modes, hz, reference, minimum, *, passes=PASSES,
             short_floor=1, pursuit=False):
    """Select fixed frequencies and obtain the operators for one oscillator bank."""
    s = analyze(x, n)
    s[:, :, 0] = s[:, :, -1] = 0
    power = (np.abs(s)**2).mean(axis=1)
    peaks = power.copy()
    peaks[:, 1:-1] *= ((power[:, 1:-1] > power[:, :-2]) &
                       (power[:, 1:-1] >= power[:, 2:]))
    # Ties go to the lower frequency. Keep the strongest sparse local maxima.
    choices = np.argsort(-peaks, axis=1, kind='stable')[:, :limit]
    threshold = np.maximum(1e-11, peaks.max(axis=1)*10**(-4.8))
    # Keep extra peaks only where their power matters relative to the complete
    # sound in this frame. The shortest window can drop out altogether.
    signal = np.pad(np.mean(reference**2, axis=1), (3*n//4, n-1))
    windows = np.lib.stride_tricks.sliding_window_view(signal, n)[::n//4]
    total = (windows * np.hanning(n+1)[:-1]**2).sum(axis=1)*8/n
    floor = total*(.00099 if n == 128 else .00044)
    if n != 2048:
        # Let short layers keep quieter events. The per-window caps are unchanged.
        floor *= short_floor
    power_at = np.take_along_axis(peaks, choices, axis=1)
    keep = (power_at > threshold[:, None]) & (
        (np.arange(limit) < minimum) | (power_at > floor[:, None]))
    if pursuit:
        count = {2048: 24, 512: 12, 128: 4}[n]
        if keep[:, count:].any():
            first = estimate(x, n, count, modes, hz, reference, min(count, minimum),
                             passes=4, short_floor=short_floor)
            pursue(x-first.predict(first.coeff), n, choices, keep, threshold, count)
    row, rank = np.nonzero(keep)
    k = choices[row, rank]
    magnitude = np.sqrt(power)
    left, mid, right = (magnitude[row, k+j] for j in (-1, 0, 1))
    delta = (2*(right-left)/(left+right+2*mid)).clip(-.5, .5)
    f10 = np.rint((k+delta)*10*RATE/n).clip(100, 220000).astype(int)
    center = f10*n/(10*RATE)
    nearest = np.floor(center+.5).astype(int)
    bins = nearest[:, None]+np.arange(-2, 3)
    kernel = lobe(bins-center[:, None]) * ((bins > 0) & (bins < n//2))
    index = (row[:, None], bins.clip(0, n//2))
    weights = kernel/np.sum(kernel**2, axis=1)[:, None]

    def project(spectrum):
        values = spectrum.transpose(0, 2, 1)[index]
        return np.sum(values*weights[:, :, None], axis=1)

    predict = predictor(s.shape, n, row, center, nearest, len(x))
    coeff = refine(x, n, project(s), predict, project, passes)
    color = resonance(f10/10, np.maximum(0, (row-1)*n/(4*RATE)), modes, hz)[:, None]

    def correction(error):
        return project(analyze(error, n))

    def quantize(coeff):
        # One quarter dB of attenuation, one 512th of a cycle. 511 is hard silence.
        level = np.rint(-80*np.log10(np.maximum(np.abs(coeff)/color, 1e-10))).clip(0, 511)
        phase = np.rint(np.angle(coeff)*(512/(2*np.pi))) % 512
        controls = fields(np.column_stack([f10, 512*level+phase]), 3)
        offsets = np.r_[0, np.bincount(row, minlength=len(s)).cumsum()]
        rows = [controls[i:j].tobytes().decode('ascii') for i, j in zip(offsets, offsets[1:])]

        z = np.where(level < 511, color*10**(-level/80), 0) * np.exp((2j*np.pi/512)*phase)
        if n == 128:
            indices = fields(np.arange(len(rows)), 3)
            events = [i.tobytes().decode('ascii')+r for i, r in zip(indices, rows) if r]
            controls = dict(gain_db=0, events=events)
        else:
            controls = dict(window=n, gain_db=0, rows=rows)
        return controls, predict(z)

    return Layer(coeff, predict, correction, quantize)


def quantized_mix(x, layers, coeffs):
    """Predict exactly what the stored levels and phases will contribute."""
    residual = x.copy()
    params = []
    for layer, coeff in zip(layers, coeffs, strict=True):
        controls, wave = layer.quantize(coeff)
        residual -= wave
        params.append(controls)
    return params, residual


def refine_together(x, layers, settings):
    """Refine all time scales against one shared prediction at fixed frequencies."""
    coeffs = [layer.coeff for layer in layers]
    velocity = [0] * len(layers)
    best, loss = coeffs, np.inf
    for step in range(settings.passes + 1):
        error = x.copy()
        for layer, coeff in zip(layers, coeffs, strict=True):
            error -= layer.predict(coeff)
        energy = np.sum(error*error)
        if energy < loss:
            best, loss = coeffs, energy
        if step < settings.passes:
            velocity = [settings.momentum*v + .49*layer.correction(error)
                        for v, layer in zip(velocity, layers, strict=True)]
            coeffs = [c+v for c, v in zip(coeffs, velocity, strict=True)]
    return quantized_mix(x, layers, best)


def decompose(x, modes, hz, *, calibration=None):
    """The next bank always fits the remainder after quantizing the previous bank."""
    settings = CALIBRATIONS[calibration] if calibration is not None else None
    layers, params = [], []
    residual = x.copy()
    for n, limit, minimum in ((2048, 40, 18), (512, 20, 8), (128, 7, 0)):
        layer = estimate(residual, n, limit, modes if n == 2048 else [], hz, x, minimum,
                         short_floor=settings.short_floor if settings else 1,
                         pursuit=settings.pursuit if settings else False)
        controls, wave = layer.quantize(layer.coeff)
        params.append(controls)
        residual -= wave
        if settings:
            layers.append(layer)
    if settings:
        candidate, error = refine_together(x, layers, settings)
        # The best unquantized fit can round unfavorably. Compare stored predictions.
        if np.sum(error*error) < np.sum(residual*residual):
            return candidate, error
    return params, residual


def compensate_levels(levels):
    """Correct quiet upper bands after randomized overlap. Preserve hard silence."""
    # Bin 181 starts the first band whose center exceeds 8 kHz. The two
    # thresholds are -60 and -72 dB per bin in the normalized fit.
    upper = np.asarray(BINS[:-1]) >= 181
    change = (levels >= 40).astype(int) + (levels >= 48)
    return np.where(upper & (levels < 63), levels-change, levels)


def noise(x, seed=TEXTURE_SEEDS[0], *, high_band_compensation=False):
    """Discard noise phase. Preserve energy and real stereo coherence per band."""
    s = analyze(x, 1024)
    power = np.add.reduceat(np.abs(s)**2, BINS, axis=-1)[:, :, :-1]
    mean = power/np.diff(BINS)
    level = np.rint(-10/1.5*np.log10(np.maximum(mean, 1e-14))).clip(0, 63)
    if high_band_compensation:
        level = compensate_levels(level)
    if x.shape[1] == 2:
        cross = np.add.reduceat((s[:, 0]*s[:, 1].conj()).real, BINS, axis=-1)[:, :-1]
        corr = cross/np.sqrt(power[:, 0]*power[:, 1]+1e-34)
        level = np.column_stack((level, np.rint(corr.clip(-1, 1)*31+31)[:, None, :]))
    rows = [r.tobytes().decode('ascii') for r in fields(level, 1)]
    return dict(seed=seed, gain_db=0, rows=rows)


def contour(x, attack):
    # Shared RMS, never an instantaneous sample or a pair of signed channel traces.
    starts = np.arange(0, len(x), 32)
    durations = np.minimum(32, len(x)-starts)
    rms = np.sqrt(np.add.reduceat(np.mean(x*x, axis=1), starts)/durations)
    u = np.minimum(1, (starts+durations/2)*1000/(attack*RATE))
    target = rms/(.3+.7*u)
    db = np.rint(-80*np.log10(np.maximum(1e-10, target))).clip(0, 511)
    return dict(samples=len(x), channels=x.shape[1], levels=fields(db, 2).tobytes().decode('ascii'))


def fit(raw, analysis, modes, hz, attack, *, calibration=None, texture_seed=TEXTURE_SEEDS[0],
        high_band_compensation=False):
    if calibration is not None and calibration not in CALIBRATIONS:
        raise ValueError('unknown calibration')
    if type(texture_seed) is not int or texture_seed not in TEXTURE_SEEDS:
        raise ValueError('unknown texture seed')
    channels, rate = decode(raw)
    x = channels[analysis['start_frame']:analysis['end_frame']]
    if rate != RATE or x.shape[1] not in (1, 2) or not 64 <= len(x) <= 4*rate:
        raise ValueError('expected up to four seconds at 44100 Hz, mono or stereo')
    x = x-x.mean(axis=0)
    peak = np.max(abs(x))
    if not peak > 1e-7:
        raise ValueError('no usable signal')
    x *= .8/peak
    (steady, detail, attacks), residual = decompose(x, modes, hz, calibration=calibration)
    return [
        dict(id='steady', type='sinusoids', params=steady),
        dict(id='detail', type='sinusoids', params=detail),
        dict(id='attacks', type='transients', params=attacks),
        dict(id='texture', type='noise_bands',
             params=noise(residual, texture_seed, high_band_compensation=high_band_compensation)),
        dict(id='motion', type='contour', params=contour(x, attack)),
        dict(id='voice', type='resynthesize', params=dict(reference_hz=hz),
             inputs=dict(model='output', steady='steady', detail='detail',
                         attacks='attacks', texture='texture', motion='motion')),
    ]
