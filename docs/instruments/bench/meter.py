"""Compare one unmodified recording and one preassigned synthetic gesture.

Only the compiler output and the playing instruction enter the player.
The meter compares relative digital levels. It does not infer an SPL,
a material property, the identity of an instrument or a licence.
"""

import io
import math
import struct
import warnings

import numpy as np
from scipy.io import wavfile

from design.compare import metrics
from design.field import cents
from references import measure, pitch

from .period import periodicity
from .plan import EVENTS, digest, points

MAX_BYTES = 40 * 1024 * 1024
MIN_SECONDS = 0.90
MAX_SECONDS = 30
WINDOW = 0.74
PERIOD = 1.60


class Unsuitable(ValueError):
    """A diagnosed problem with the take, not with compilation or playback."""


def decode(data, *, mp3=False):
    if not data or len(data) > MAX_BYTES:
        raise Unsuitable("size")
    if mp3:
        # Only the externally pinned CC0 study uses a lossy source.
        import soundfile

        with soundfile.SoundFile(io.BytesIO(data)) as source:
            if (
                source.format != "MP3"
                or source.channels > 2
                or source.frames > 192000 * MAX_SECONDS
            ):
                raise Unsuitable("format")
            return source.samplerate, source.read(dtype="float64", always_2d=True)
    if (
        data[:4] not in (b"RIFF", b"RIFX")
        or data[8:12] != b"WAVE"
        or int.from_bytes(data[4:8], "little" if data[:4] == b"RIFF" else "big") + 8
        > len(data)
    ):
        raise Unsuitable("invalid-wav")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", wavfile.WavFileWarning)
            warnings.filterwarnings(
                "ignore", "Chunk .* not understood", wavfile.WavFileWarning
            )
            rate, pcm = wavfile.read(io.BytesIO(data))
    except (
        EOFError,
        ValueError,
        IndexError,
        ArithmeticError,
        OSError,
        struct.error,
        wavfile.WavFileWarning,
    ) as exc:
        raise Unsuitable("invalid-wav") from exc
    if pcm.ndim == 1:
        pcm = pcm[:, None]
    if pcm.dtype.kind == "i" and pcm.dtype.itemsize in (2, 4):
        # scipy places 24-bit PCM in the most significant bits of int32.
        x = pcm.astype(float) / (1 << (8 * pcm.dtype.itemsize - 1))
    elif pcm.dtype.kind == "f":
        x = pcm.astype(float)
    else:
        raise Unsuitable("resolution")
    return rate, x


def acquire(data, *, mp3=False):
    rate, x = decode(data, mp3=mp3)
    if not 24000 <= rate <= 192000:
        raise Unsuitable("rate")
    if x.ndim != 2 or x.shape[1] not in (1, 2):
        raise Unsuitable("channels")
    if not MIN_SECONDS <= len(x) / rate <= MAX_SECONDS:
        raise Unsuitable("duration")
    if not np.isfinite(x).all():
        raise Unsuitable("non-finite")
    peak = float(np.max(np.abs(x)))
    if peak < 1e-5 or np.max(np.std(x, axis=0)) < 1e-6:
        raise Unsuitable("silent-or-dc")
    if peak > 1 or (np.abs(x) >= 0.99996).sum() >= 3:
        raise Unsuitable("clipped")
    try:
        mid, meta = measure.prepare(rate, x)
    except IndexError as exc:
        raise Unsuitable("no-onset") from exc
    if meta["rms"] < 1e-6 or len(mid) < int(0.82 * measure.RATE):
        raise Unsuitable("insufficient-signal")
    flags = []
    if rate < 44100:
        flags.append("limited-bandwidth")
    if mp3:
        flags.append("lossy")
    if peak >= 0.999:
        flags.append("near-full-scale")
    if meta["side"] > 1.28:
        flags.append("left-channel")
    if meta["onset"] < 0.005:
        flags.append("short-preroll")
    if meta["peak_t"] > 0.74:
        flags.append("late-peak")
    if len(x) > 11 * rate:
        flags.append("first-11s")
    typ = np.asarray([rate, x.shape[1]], dtype="<i8").tobytes()
    signature = digest(typ + x.astype("<f4").tobytes())
    details = {
        "sha256": digest(data),
        "pcm_sha256": signature,
        "frames": len(x),
        "rate": rate,
        "channels": x.shape[1],
        "peak_dbfs": round(20 * math.log10(peak), 4),
        "onset_ms": round(meta["onset"] * 1000, 3),
        "flags": " ".join(flags),
    }
    return details, mid


def spectra(mid):
    # Reuse the frozen comparison grid without estimating 160 unused harmonics.
    times = measure.TIMES[measure.TIMES <= WINDOW]
    windows = [measure.section(mid, t, np.clip(t * 0.68, 0.006, 0.16)) for t in times]
    return {
        "time": times,
        "bands": np.array([measure.bands(x) for x in windows]),
        "rms_track": np.array([np.sqrt(np.mean(x**2)) for x in windows]),
        "f0": 0,
    }


def rise(mid, blocks):
    """5 ms non-overlapping RMS from detected onset. Preserve any room noise."""
    x = mid[: blocks * 240].reshape(-1, 240)
    energy = np.sqrt(np.mean(x * x, axis=1))
    peak = np.max(energy)
    if peak < 1e-8:
        raise Unsuitable("silent-window")
    return {
        "t10_ms": int(np.argmax(energy >= 0.1 * peak)) * 5 + 2.5,
        "t90_ms": int(np.argmax(energy >= 0.9 * peak)) * 5 + 2.5,
        "peak_at_ms": int(np.argmax(energy)) * 5 + 2.5,
    }


def tone(mid, targets, law):
    """First estimate without any note labels. Keep the local check separate."""
    hz, amp = measure.peaks(measure.section(mid, 0.16, 0.32))
    if not len(hz):
        raise Unsuitable("no-resolved-spectrum")
    prior, _, _ = measure.fundamental(hz, amp)
    fit = pitch.refine(
        hz, amp, prior, stiff=law in ("wire", "friction", "magnetic", "curved")
    )
    period = periodicity(mid)
    out = {
        "strongest_hz": hz[0],
        "period_hz": period.hz,
        "period_clarity": period.clarity,
        "period_windows": period.windows,
        "period_spread_cents": period.spread_cents,
        "period_delta_cents": None,
        "period_vs_blind_cents": (
            cents(period.hz, fit.f0) if period.hz and fit.f0 else None
        ),
        "blind_hz": fit.f0 or None,
        "blind_confidence": fit.confidence,
        "blind_delta_cents": None,
        "near_hz": None,
        "near_delta_cents": None,
        "near_level_db": None,
    }
    if targets and period.hz:
        out["period_delta_cents"] = min((cents(period.hz, f) for f in targets), key=abs)
    if targets and fit.f0 > 0:
        out["blind_delta_cents"] = min((cents(fit.f0, f) for f in targets), key=abs)
    if targets:
        # Only one target guides the second measurement. Do not select
        # a different octave to make a measurement appear more accurate.
        close = np.flatnonzero(np.abs(1200 * np.log2(hz / targets[0])) <= 100)
        if len(close):
            k = close[np.argmax(amp[close])]
            out.update(
                near_hz=hz[k],
                near_delta_cents=cents(hz[k], targets[0]),
                near_level_db=20 * np.log10(amp[k] / max(amp)),
            )
    return {k: round(float(v), 5) if v is not None else None for k, v in out.items()}


def targets(net, i):
    slug = net["origin"]["slug"]
    if slug in EVENTS:
        return []
    # Default settings. Pull reeds are inactive. Separate drones should
    # not be used to accept a different note on the melody pipe.
    parts = points(net, i)
    return [
        s["hz"]
        for s in parts
        if s["colour"] != "pull" and (s["colour"] != "drone" or len(parts) == 1)
    ]


def assess(send, net, index, effort, mid, *, primary=0, air_rise_ms=0):
    """Return fixed-window errors plus independent pitch diagnostics."""
    slug = net["origin"]["slug"]
    port = net["ports"][index]
    frequencies = targets(net, index)
    if primary:
        frequencies.insert(0, frequencies.pop(primary))
    law = points(net, index)[0]["law"]
    ref = tone(mid, frequencies, law)
    settings = {
        "seconds": PERIOD,
        "rate": measure.RATE,
        "velocity": effort,
        "live": False,
        "calibration": 1,
    }
    if air_rise_ms:
        settings["airRiseMs"] = air_rise_ms
    made = send({"port": index, "settings": settings})
    synthetic, _ = measure.prepare(measure.RATE, made)
    estimate = tone(synthetic, frequencies, law)
    blocks = min(280, len(mid) // 240, len(synthetic) // 240)
    ref.update(rise(mid, blocks))
    estimate.update(rise(synthetic, blocks))
    record = {"instrument": slug, "group": -1, "member": "", "midi_hint": port["note"]}
    shape = metrics(made, record, spectra(mid), duration=WINDOW)
    errors = {
        k: shape[k]
        for k in ("bands_db", "level_db", "overlap", "centroid_octaves", "crest_ms")
    }
    flags = []
    if frequencies:
        for label, values in [("source", ref), ("model", estimate)]:
            for method in ("blind", "near"):
                error = values[method + "_delta_cents"]
                if error is None or abs(error) > 50:
                    flags.append(label + "-" + method)
        if abs(ref["near_level_db"] or 0) > 35:
            flags.append("source-weak")
    return {
        "guide_hz": frequencies[0] if frequencies else None,
        "rise_window_ms": blocks * 5,
        **{"source_" + k: v for k, v in ref.items()},
        **{"model_" + k: v for k, v in estimate.items()},
        **errors,
        "review": " ".join(flags),
    }
