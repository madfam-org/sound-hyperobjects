"""Measure isolated CC0 notes. Keep spectral observations, never samples.

Usage: python -m references.measure CACHE [--fetch] [--only ID ...]
The cache contains coarse time, band,
peak and harmonic measurements. All source bytes are checked before decoding.
"""

import argparse
import concurrent.futures
import hashlib
import io
import math
import os
import re
import subprocess
import urllib.parse
import warnings
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d

from .cache import read_features
from .catalog import JAW, JAW_DIGEST, REPOS, read, require
from .clip import shot
from .groups import anchor

RATE = 48000
BANDS = np.geomspace(32.7, 19340, 46)
TIMES = np.array(
    [
        0.0015,
        0.004,
        0.008,
        0.014,
        0.022,
        0.035,
        0.052,
        0.075,
        0.105,
        0.15,
        0.21,
        0.29,
        0.4,
        0.54,
        0.74,
        0.99,
        1.32,
        1.75,
        2.3,
        3.1,
        4.2,
        5.5,
        7.25,
        9.5,
    ]
)
_JAW = None


def jaw_stop(path):
    import tarfile

    global _JAW
    if _JAW is None:
        asset = os.environ.get("JAW_ARCHIVE")
        raw = (
            Path(asset).read_bytes()
            if asset
            else subprocess.check_output(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--proto",
                    "=https",
                    "--retry",
                    "2",
                    "--max-filesize",
                    "4000000",
                    "--max-time",
                    "45",
                    JAW,
                ]
            )
        )
        if hashlib.sha256(raw).hexdigest() != JAW_DIGEST:
            raise ValueError("Jaw harp archive mismatch")
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:bz2") as tf:
            _JAW = {
                item.name: tf.extractfile(item).read()
                for item in tf
                if item.isfile()
                and re.fullmatch(
                    r"JawHarp-SFZ-20200606/samples/jaw_harp[0-9]+\.wav", item.name
                )
            }
    return _JAW[path]


def source(record):
    lib = record["library"]
    if record["licence"] != "CC0-1.0" or (
        lib not in REPOS and lib not in ("FSD50K", "FreePats/jaw-harp")
    ):
        raise ValueError("unexpected library or licence")
    ref = record["revision"]
    if lib == "FSD50K":
        if ref != "4060432":
            raise ValueError("unexpected FSD50K reference")
    elif lib == "FreePats/jaw-harp":
        if ref != JAW_DIGEST:
            raise ValueError("invalid archive identity")
    elif not re.fullmatch("[0-9a-f]{40}", ref):
        raise ValueError("expected immutable revision")
    path = record["member"]
    if (
        not path.lower().endswith((".wav", ".flac", ".m4a"))
        or ".." in path.split("/")
        or path.startswith("/")
    ):
        raise ValueError("expected an isolated WAV or FLAC member")
    data = None
    if lib == "FSD50K":
        data = shot(record)
    if lib == "FreePats/jaw-harp":
        data = jaw_stop(path)
    if lib == "SFZ/Discord-SFZ-GM-Bank" and not re.fullmatch(
        r"Discord GM/Melodic/105-Sitar/Str[0-9]+\.flac", path
    ):
        raise ValueError("outside the individually dedicated sitar set")
    if (
        lib == "VSCO 2 CE"
        and os.environ.get("RCF")
        and re.fullmatch(r"vsco-[a-z0-9-]+", record.get("slug", ""))
    ):
        candidate = Path(os.environ["RCF"]) / (record["slug"] + ".wav")
        if candidate.is_file():
            data = candidate.read_bytes()
    if data is None:
        url = (
            "https://raw.githubusercontent.com/"
            + REPOS[lib]
            + "/"
            + ref
            + "/"
            + urllib.parse.quote(path, safe="/")
        )
        data = subprocess.check_output(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--proto",
                "=https",
                "--retry",
                "2",
                "--max-filesize",
                str(record["size"]),
                "--max-time",
                "55",
                url,
            ]
        )
    dig = hashlib.sha256(data).hexdigest()
    obj = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if obj != record["id"] or dig != record["sha256"] or len(data) != record["size"]:
        raise ValueError("reference identity mismatch")
    if path.lower().endswith(".m4a"):
        import av

        if lib != "Kanun" or not re.fullmatch(
            r"public/samples/qanun/qanun-[A-G]s?[3-6]\.m4a", path
        ):
            raise ValueError("unexpected AAC clip")
        with av.open(io.BytesIO(data)) as media:
            stream = media.streams.audio[0]
            sr = stream.rate
            if stream.channels != 1 or stream.name != "aac":
                raise ValueError("expected mono AAC")
            x = np.concatenate(
                [frame.to_ndarray().ravel() for frame in media.decode(stream)]
            )
    elif path.lower().endswith(".flac"):
        import soundfile

        x, sr = soundfile.read(io.BytesIO(data), dtype="float64")
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", wavfile.WavFileWarning)
            sr, x = wavfile.read(io.BytesIO(data))
    if (
        not 8000 <= sr <= 192000
        or len(x) < sr * 0.025
        or x.ndim > 2
        or (x.ndim == 2 and x.shape[1] not in (1, 2))
    ):
        raise ValueError("unexpected sample format")
    dtype = x.dtype
    x = x.astype(float)
    if dtype.kind == "i":
        x /= 2 ** (dtype.itemsize * 8 - 1)
    elif dtype.kind == "u":
        x = x / 128 - 1
    if not np.isfinite(x).all() or np.max(np.abs(x)) < 0.00001:
        raise ValueError("invalid sample data")
    return dig, sr, x


def prepare(sr, x):
    x = x[: round(sr * 11)]
    stereo = x.ndim == 2 and x.shape[1] == 2
    if stereo:
        mid = (x[:, 0] + x[:, 1]) * 0.5
        side = (x[:, 0] - x[:, 1]) * 0.5
        side_ratio = np.std(side) / max(1e-10, np.std(mid))
        if side_ratio > 1.28:
            mid = x[:, 0]
    else:
        side_ratio = 0.0
        mid = x.reshape(-1)
    if sr != RATE:
        g = math.gcd(int(sr), RATE)
        mid = signal.resample_poly(mid, RATE // g, sr // g)
    mid = signal.sosfilt(
        signal.butter(2, 16, btype="highpass", output="sos", fs=RATE), mid
    )
    running = uniform_filter1d(mid**2, int(0.003 * RATE))
    peak = np.argmax(running[: int(1.4 * RATE)])
    start = max(0, int(np.flatnonzero(running > running[peak] * 0.00055)[0]) - 24)
    end = int(np.flatnonzero(running > running[peak] * 0.000025)[-1])
    x = mid[start:]
    rms = math.sqrt(running[peak])
    return x / (rms + 1e-10), {
        "onset": start / RATE,
        "duration": max(0.01, (end - start) / RATE),
        "rms": rms,
        "side": side_ratio,
        "peak_t": (peak - start) / RATE,
    }


def spectrum(x, n=None):
    win = np.hanning(len(x))
    n = n or 2 ** max(10, math.ceil(math.log2(2 * len(x))))
    amp = np.abs(np.fft.rfft(x * win, n)) * 2 / win.sum()
    return amp, RATE / n


def peaks(x, count=144):
    amp, step = spectrum(x)
    ind = signal.find_peaks(
        amp,
        height=max(1e-7, np.max(amp) * 0.0002),
        distance=max(2, 1.25 * len(amp) / len(x)),
    )[0]
    ind = ind[(ind * step >= 23) & (ind * step < 20350)]
    ind = ind[np.argsort(-amp[ind])[:count]]
    left, mid, right = np.log(
        np.maximum(1e-10, amp[ind[None, :] + np.array([[-1], [0], [1]])])
    )
    off = np.clip(
        0.5 * (left - right) / np.minimum(-1e-12, left - 2 * mid + right), -0.5, 0.5
    )
    return (ind + off) * step, np.exp(mid - 0.25 * (left - right) * off)


def fundamental(freq, amp, hint=None, octave_locked=False):
    if len(freq) < 1:
        return 0.0, 0.0, 0.0
    # Compare candidates independently. Several libraries name middle C differently.
    limit = min(22, len(freq))
    f = (freq[:limit, None] / np.arange(1, 10)).ravel()
    f = f[(f >= 24) & (f <= 6200)]
    if hint is not None:
        f = np.r_[f, 440 * 2 ** ((hint - 69) / 12 + np.arange(-2, 3))]
    if not len(f):
        return 0.0, 0.0, 0.0
    if octave_locked:
        center = 440 * 2 ** ((hint - 69) / 12)
        f = f[np.abs(12 * np.log2(f / center)) < 1.25]
    p = freq[:48]
    w = (amp[:48] / amp[0]) ** 0.67
    n = np.maximum(1, np.rint(p / f[:, None]))
    delta = (p - n * f[:, None]) / (1.65 + p * 0.011)
    fit = np.exp(-0.5 * delta**2)
    scores = ((fit * w) / (1 + (n - 1) * 0.085)).sum(1)
    if hint is not None:
        diff = 12 * np.log2(f / 440) + 69 - hint
        offsets = np.abs((diff + 6) % 12 - 6)
        scores *= (0.58 + 0.42 * np.exp(-0.5 * (offsets / 0.45) ** 2)) * (
            0.91 + 0.09 * np.exp(-0.5 * (diff / 8) ** 2)
        )
    i = int(np.argmax(scores))
    # Estimate the low-ordinal dispersion f_n / (n f1) ~ sqrt(1 + B (n² - 1)).
    best = float(f[i])
    b = 0.0
    for _ in range(4):
        ordinal = np.maximum(1, np.rint(p / best / np.sqrt(1 + b * (p / best) ** 2)))
        q = ordinal**2 - 1
        predicted = best * ordinal * np.sqrt(1 + b * q)
        good = (np.abs(predicted - p) < 0.014 * p + 1.7) & (ordinal <= 25)
        if not good.any():
            break
        gain = good * w**0.8 / (1 + ordinal * 0.16)
        val = (p / ordinal) ** 2
        if np.count_nonzero(good) >= 4:
            x0 = (gain * q).sum() / gain.sum()
            slope = (gain * (q - x0) * val).sum() / max(
                1e-15, (gain * (q - x0) ** 2).sum()
            )
            b = float(np.clip(slope / (best**2), 0, 0.0046))
        best = np.sqrt((gain * val / (1 + b * q)).sum() / gain.sum())
    return float(best), b, float((fit[i] * w).sum() / w.sum())


def bands(x, targets=BANDS):
    # Parseval-normalised power with overlapping triangular log-frequency bands.
    n = 2 ** max(12, math.ceil(math.log2(len(x))))
    win = np.hanning(len(x))
    power = np.abs(np.fft.rfft(x * win, n)) ** 2 * 2 / (n * np.sum(win**2))
    hz = RATE / n * np.arange(len(power))
    idx = np.log2(np.maximum(hz, 1) / targets[0]) / np.log2(targets[1] / targets[0])
    idx = np.clip(idx, 0, len(targets) - 1)
    j = idx.astype(int)
    out = np.bincount(j, power * (1 - idx + j), minlength=len(targets))
    out += np.bincount(j + 1, power * (idx - j), minlength=len(targets) + 1)[:-1]
    return np.sqrt(out)


def section(x, t, width):
    span = min(len(x), int(width * RATE))
    l = max(0, min(len(x) - span, round(t * RATE) - span // 2))
    return x[l : l + span]


def measure(sr, raw, hint=None, expected=None):
    x, meta = prepare(sr, raw)
    peak = meta["peak_t"]
    t = min(0.29, max(0.10, peak + 0.06))
    h, a = peaks(section(x, t, 0.37))
    h2, a2 = peaks(section(x, max(0.19, peak), 0.63))
    f0, b, conf = fundamental(h2, a2, hint)
    if expected is not None and (
        not f0 or abs(69 + 12 * math.log2(f0 / 440) - expected) > 0.8
    ):
        f0, b, conf = fundamental(h2, a2, expected, True)
    meta.update(f0=f0, dispersion=b, confidence=conf)
    # Inharmonic/metal resonances and stretched partials use the same tracking step.
    ordinals = np.arange(1, 161)
    harmonics = f0 * ordinals * np.sqrt(1 + b * (ordinals**2 - 1))
    harmonics = harmonics[(harmonics > 18) & (harmonics < 19900)]
    freq = np.r_[harmonics, h]
    ts = TIMES[TIMES < max(0.024, len(x) / RATE)]
    bank = []
    partials = []
    detune = []
    envelope = []
    for stamp in ts:
        seg = section(x, stamp, np.clip(stamp * 0.68, 0.006, 0.16))
        bank.append(bands(seg))
        envelope.append(np.sqrt(np.mean(seg**2)))
        tr = section(
            x,
            stamp,
            np.clip(stamp * 0.9, max(0.022, min(0.14, 4.2 / max(30, f0))), 0.46),
        )
        amp, df = spectrum(tr)
        offsets = freq / df
        span = np.minimum(88, np.ceil((freq * 0.018 + 1.0) / df)).astype(int)
        bins = np.arange(0, max(2, 2 * max(span, default=1) + 1))
        at = np.clip(
            np.round(offsets).astype(int)[:, None] + bins[None, :] - span[:, None],
            1,
            len(amp) - 2,
        )
        power = np.where(bins[None, :] <= span[:, None] * 2, amp[at], -1)
        maximum = at[np.arange(len(at)), np.argmax(power, axis=1)]
        left, mid, right = np.log(
            np.maximum(1e-10, amp[maximum[None, :] + np.array([[-1], [0], [1]])])
        )
        shift = np.clip(
            0.5 * (left - right) / np.minimum(-1e-12, left - 2 * mid + right), -0.5, 0.5
        )
        partials.append(np.exp(mid - 0.25 * (left - right) * shift))
        detune.append(1200 * np.log2((maximum + shift) / offsets))
    out = {
        k: np.asarray(v, dtype="float32")
        for k, v in dict(
            time=ts,
            bands=bank,
            rms_track=envelope,
            frequency=h,
            amplitude=a,
            harmonics=harmonics,
            partial=partials,
            offset=detune,
            **meta,
        ).items()
    }
    if not all(np.isfinite(v).all() for v in out.values()):
        raise ValueError("invalid estimate")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument(
        "--only", nargs="+", help="One or more instrument labels or blob IDs"
    )
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="Fetch missing pinned notes for remeasurement",
    )
    ap.add_argument(
        "--review",
        action="store_true",
        help="Report differences from canonical features",
    )
    args = ap.parse_args()
    rows, stats = read()
    path = args.cache.resolve()
    if Path(__file__).resolve().parents[3] in (path, *path.parents):
        ap.error("Use an external measurement directory.")
    if args.only:
        choices = {v for r in rows for v in (r["id"], r["instrument"])}
        require(set(args.only) <= choices, "Unknown instrument or ID")
        rows = [r for r in rows if r["id"] in args.only or r["instrument"] in args.only]
    if args.fetch:
        path.mkdir(exist_ok=True, parents=True)

    def analyze(rec):
        stamp = path / (rec["id"] + ".npz")
        try:
            if args.fetch and not stamp.is_file():
                dig, sr, x = source(rec)
                data = measure(sr, x, rec["midi_hint"], anchor(rec))
                import tempfile

                with tempfile.NamedTemporaryFile(dir=path, delete=False) as file:
                    np.savez_compressed(file, **data, rate=sr, sha256=dig)
                Path(file.name).replace(stamp)
            with read_features(path, rec, review=args.review) as d:
                reference = stats[rec["id"]]
                if args.review:
                    return max(
                        abs(round(float(d[k]), 7) - v)
                        for k, v in reference.items()
                        if k != "id"
                    )
            return 0
        except (
            ValueError,
            ArithmeticError,
            RuntimeError,
            OSError,
            KeyError,
            subprocess.CalledProcessError,
        ) as exc:
            print(rec["id"], str(exc)[:200], flush=True)
            return None

    print(
        len(rows),
        "clips selected",
        sum(r["size"] for r in rows),
        "source bytes",
        flush=True,
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(analyze, rows))
    if args.review:
        print(
            "Largest absolute deviation in saved summary fields",
            max((v for v in results if v is not None), default=None),
        )
    errors = results.count(None)
    print(len(rows) - errors, "checked,", errors, "failed")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
