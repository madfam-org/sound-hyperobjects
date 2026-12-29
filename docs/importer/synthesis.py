"""Fit a bounded bank of moving sinusoids, a stochastic field and dynamics.

Only the importer sees audio. Each exported control is an integer in documented
physical units. The forward pass hears the quantized oscillators before fitting
the next layer. No samples, difference signal or inverse transform is exported.
"""
import numpy as np

from analysis import decode

RATE = 44100
DIGITS = np.frombuffer(b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_', 'u1')
BINS = [*range(1, 27), 29, 33, 38, 43, 49, 56, 64, 73, 83, 95, 108, 123, 140,
        159, 181, 206, 235, 267, 304, 347, 395, 450, 512]
METHOD = 'sinusoidal-noise-v1'
PASSES = 7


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


def oscillators(x, n, limit, modes, hz, reference, minimum, *, passes=PASSES):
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
    power_at = np.take_along_axis(peaks, choices, axis=1)
    keep = (power_at > threshold[:, None]) & (
        (np.arange(limit) < minimum) | (power_at > floor[:, None]))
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
    # One quarter dB of attenuation, one 512th of a cycle. 511 is hard silence.
    level = np.rint(-80*np.log10(np.maximum(np.abs(coeff)/color, 1e-10))).clip(0, 511)
    phase = np.rint(np.angle(coeff)*(512/(2*np.pi))) % 512
    controls = fields(np.column_stack([f10, 512*level+phase]), 3)
    offsets = np.r_[0, np.bincount(row, minlength=len(s)).cumsum()]
    rows = [controls[i:j].tobytes().decode('ascii') for i, j in zip(offsets, offsets[1:])]

    # Pass only the quantized prediction on to the next, shorter layer.
    z = np.where(level < 511, color*10**(-level/80), 0) * np.exp((2j*np.pi/512)*phase)
    if n == 128:
        indices = fields(np.arange(len(rows)), 3)
        events = [i.tobytes().decode('ascii')+r for i, r in zip(indices, rows) if r]
        controls = dict(gain_db=0, events=events)
    else:
        controls = dict(window=n, gain_db=0, rows=rows)
    return controls, predict(z)


def noise(x):
    """Discard noise phase. Preserve energy and real stereo coherence per band."""
    s = analyze(x, 1024)
    power = np.add.reduceat(np.abs(s)**2, BINS, axis=-1)[:, :, :-1]
    mean = power/np.diff(BINS)
    level = np.rint(-10/1.5*np.log10(np.maximum(mean, 1e-14))).clip(0, 63)
    if x.shape[1] == 2:
        cross = np.add.reduceat((s[:, 0]*s[:, 1].conj()).real, BINS, axis=-1)[:, :-1]
        corr = cross/np.sqrt(power[:, 0]*power[:, 1]+1e-34)
        level = np.column_stack((level, np.rint(corr.clip(-1, 1)*31+31)[:, None, :]))
    rows = [r.tobytes().decode('ascii') for r in fields(level, 1)]
    return dict(seed=9374, gain_db=0, rows=rows)


def contour(x, attack):
    # Shared RMS, never an instantaneous sample or a pair of signed channel traces.
    starts = np.arange(0, len(x), 32)
    durations = np.minimum(32, len(x)-starts)
    rms = np.sqrt(np.add.reduceat(np.mean(x*x, axis=1), starts)/durations)
    u = np.minimum(1, (starts+durations/2)*1000/(attack*RATE))
    target = rms/(.3+.7*u)
    db = np.rint(-80*np.log10(np.maximum(1e-10, target))).clip(0, 511)
    return dict(samples=len(x), channels=x.shape[1], levels=fields(db, 2).tobytes().decode('ascii'))


def fit(raw, analysis, modes, hz, attack):
    channels, rate = decode(raw)
    x = channels[analysis['start_frame']:analysis['end_frame']]
    if rate != RATE or x.shape[1] not in (1, 2) or not 64 <= len(x) <= 4*rate:
        raise ValueError('expected up to four seconds at 44100 Hz, mono or stereo')
    x = x-x.mean(axis=0)
    peak = np.max(abs(x))
    if not peak > 1e-7:
        raise ValueError('no usable signal')
    x *= .8/peak
    steady, y = oscillators(x, 2048, 40, modes, hz, x, 18)
    detail, z = oscillators(x-y, 512, 20, [], hz, x, 8)
    attacks, w = oscillators(x-y-z, 128, 7, [], hz, x, 0)
    return [
        dict(id='steady', type='sinusoids', params=steady),
        dict(id='detail', type='sinusoids', params=detail),
        dict(id='attacks', type='transients', params=attacks),
        dict(id='texture', type='noise_bands', params=noise(x-y-z-w)),
        dict(id='motion', type='contour', params=contour(x, attack)),
        dict(id='voice', type='resynthesize', params=dict(reference_hz=hz),
             inputs=dict(model='output', steady='steady', detail='detail',
                         attacks='attacks', texture='texture', motion='motion')),
    ]
