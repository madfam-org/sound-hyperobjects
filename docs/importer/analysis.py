"""Decode PCM and derive the compact modal projection for frequency probes."""
import io
import math
import wave

import numpy as np

METHOD = "modal-sketch-v1"


def decode(raw):
    """Decode little-endian PCM, including 24-bit recordings, at native sample rate."""
    with wave.open(io.BytesIO(raw)) as wav:
        channels, width, rate, count = wav.getparams()[:4]
        if not (1 <= channels <= 8 and 8000 <= rate <= 192000 and 64 <= count <= rate * 60):
            raise ValueError("unsupported channel count, sample rate or duration")
        buf = wav.readframes(count)
    if len(buf) != count * channels * width:
        raise ValueError("incomplete PCM")
    if width == 3:
        b = np.frombuffer(buf, np.uint8).reshape(-1, 3).astype(np.int32)
        samples = b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16
        samples = (samples ^ 0x800000) - 0x800000
    elif width == 1:
        samples = np.frombuffer(buf, np.uint8).astype(np.int16) - 128
    elif width in (2, 4):
        samples = np.frombuffer(buf, '<i' + str(width))
    else:
        raise ValueError("expected 8, 16, 24 or 32 bit PCM")
    audio = samples.astype(np.float64).reshape(-1, channels) / (1 << (width * 8 - 1))
    return audio, rate


def pcm(raw):
    audio, rate = decode(raw)
    return audio.mean(axis=1), rate, audio.shape[1]


def bound(n, low, high, digits=4):
    return round(min(high, max(low, float(n))), digits)


def extract(raw):
    x, rate, channels = pcm(raw)
    x -= x.mean()
    # Choose the loudest 10 ms frame and include some of its approach.
    hop = rate // 100
    energy = np.add.reduceat(x*x, np.arange(0, len(x), hop))
    peak = int(energy.argmax()) * hop
    start = max(0, min(peak - rate // 4, len(x) - rate * 4))
    end = min(len(x), start + 4 * rate)
    y = x[start:end]
    if np.max(np.abs(y)) < 1e-6:
        raise ValueError("silent source")
    # Centered Hann frames, ~80 ms. Zero-padding includes endpoints even on short hits.
    n = 1 << round(math.log2(rate * .08))
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, n//2), n)[::hop]
    power = np.abs(np.fft.rfft(frames * np.hanning(n), axis=1)) ** 2
    freq = np.fft.rfftfreq(n, 1/rate)
    band = (freq >= 40) & (freq <= min(16000, rate*.45))
    profile = np.sqrt(power.mean(axis=0))
    profile[~band] = 0
    # Use local maxima and keep adjacent FFT lobes out of the same model.
    peaks = np.flatnonzero((profile[1:-1] > profile[:-2]) &
                           (profile[1:-1] >= profile[2:])) + 1
    if not len(peaks):
        raise ValueError("no in-band energy")
    order = sorted(peaks, key=lambda k: -profile[k])
    top = profile[order[0]]
    base_candidates = [k for k in order if freq[k] <= 6000 and profile[k] >= .035*top]
    if not base_candidates:
        raise ValueError("no supported reference peak")
    chosen = [base_candidates[0]]
    for k in order:
        # Retain a weak second resonance down to -60 dB for very narrow
        # spectra. Higher modes must contribute at least 1.4% of peak level.
        floor = .001 if len(chosen) == 1 else .014
        if len(chosen) == 12 or profile[k] < floor*top:
            break
        if any(abs(k-j) < max(3, .025*j) for j in chosen):
            continue
        if max([k]+chosen) <= 127 * min([k]+chosen):
            chosen.append(k)
    chosen.sort()
    levels = np.sqrt(np.add.reduceat(y*y, np.arange(0, len(y), max(1, rate//1000))))
    active = np.flatnonzero(levels > .055*levels.max())
    duration = bound((active[-1]-active[0]+1) * max(1, rate//1000) / rate, .2, 4, 3)
    first = int(active[0])
    rise = int(np.argmax(levels[first:] > .7*levels.max()))
    attack = bound((rise + .5) * max(1, rate//1000) * 1000 / rate, .5, min(50, duration*100))
    # Interpolate log-magnitude peaks for low notes between bins. Do not
    # interpolate across the analysis passband boundary.
    centers = []
    for k in chosen:
        delta = 0
        if min(profile[k-1], profile[k+1]) > 0:
            left, middle, right = np.log(profile[k-1:k+2])
            curvature = left - 2*middle + right
            if curvature < -1e-12:
                delta = .5*(left-right)/curvature
        centers.append(bound((k+delta)*rate/n, 40, 16000, 3))
    base = min(6000, centers[0])
    modes = []
    for k, hz in zip(chosen, centers):
        if hz > 128*base:
            break
        # Duration of the central 80% of each peak's energy. Convert to the
        # time constant of a single exponential, capped to the pack's limits.
        energy = power[:, k-1:k+2].sum(axis=1).cumsum()
        lo, hi = np.searchsorted(energy, energy[-1]*np.array([.1, .9]))
        t60 = (hi-lo+1) * hop/rate * math.log(1e6)/math.log(9)
        modes.append(dict(ratio=round(hz/base, 7) if modes else 1,
                          gain=round(float(profile[k]/top), 6), t60_s=bound(t60, .06, 8)))
    # Spectral flatness of the time-averaged amplitudes controls noise in the
    # audition. Keep a fixed pitch and no added pulses, even on voice sounds.
    mag = profile[band]
    flatness = math.exp(float(np.log(np.maximum(mag, top*1e-9)).mean()))/mag.mean()
    settings = dict(hz=base, duration_s=duration,
                    end_ratio=1, noise=bound(flatness, 0, 1), pulse_hz=0, depth=0)
    evidence = dict(method=METHOD, rate_hz=rate, channels=channels, source_frames=len(x),
                    start_frame=start, end_frame=end, fft_size=n, hop_frames=hop,
                    peak_bins=[int(k) for k in chosen[:len(modes)]])
    return modes, attack, settings, evidence
