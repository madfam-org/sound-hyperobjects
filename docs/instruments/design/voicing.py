"""Coarse response surfaces estimated from the fit partition only.

A surface describes a range of gestures. Measurements are reduced across
pitch, touch and articulation. It contains no PCM, phase, clips, URLs,
filenames or player code. The individual catalogue records and checksums
are the audit trail. Holdout measurements are never opened here.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from references import catalog, groups
from references.cache import read_features
from references.measure import BANDS, TIMES

from .field import hz

# These labels describe other instruments, so the receiving graph explicitly
# marks any such influence as a relative, never a direct measurement.
RELATIVES = {"banjo": "ganjo"}
DRUMS = {"kick", "snare", "hi-hat", "tom", "ride", "cymbal"}
DIRECT = {"classical-guitar": "guitar", "bell": "bell-hand"}
# Already represented by two observed effort levels. Keep both interpolation
# knots where pitch-omission checks supported them (bench/transfer/effort).
PAIRED_EFFORT = {
    "bassoon": {"main"},
    "electric-guitar": {"main", "clean"},
    "harmonica": {"main"},
    "saxophone": {"main"},
}
HARMONICS = 72
TRACKS = (2, 5, 7, 9, 11, 13, 15, 17, 19, 21)
N_BANDS = len(BANDS)
MAX_DB = 96


def mapping(slug):
    if slug == "drum-kit":
        return DRUMS, "components"
    if slug in RELATIVES:
        return {RELATIVES[slug]}, "related"
    if slug == "cymbal":
        return {"clash", "cymbal"}, "direct"
    return {DIRECT.get(slug, slug)}, "direct"


def eligible(slug, rec):
    """Use the handbell recordings for the hand-held casting.

    A generic bell tag includes chimes, jingles and much larger castings.
    These are available to study independently in the catalogue.
    """
    labels, _ = mapping(slug)
    return rec["instrument"] in labels


def gesture(slug, rec):
    # The same playing position is present both directly and through a clean
    # amplifier. Keep those paths apart, including when the pitch is omitted.
    if (
        slug == "electric-guitar"
        and rec.get("library") == "FreePats/electric-guitar-FSBS-clean"
    ):
        return "clean"
    i = rec["instrument"]
    term = ("/" + rec["member"]).lower()
    if slug == "drum-kit":
        if i == "hi-hat":
            if re.search(r"pedal|hat_close_", term):
                return "pedal"
            if re.search(r"_open|half|hito|loose", term):
                return "open"
            return "closed"
        if i == "tom":
            return "tom_high" if "htom" in term else "tom_low"
        return "crash" if i == "cymbal" else i
    if slug == "tabla":
        name = rec.get("gesture", "")
        if name == "ghe":
            return "bass"
        if name in ("da", "dhec"):
            return "pair"
        if name in ("tun", "te"):
            return "centre"
        return "ring"
    if slug == "tambourine" and "shake" in term:
        return "shake"
    if "pizz" in term:
        return "pizzicato"
    if "muted" in term or re.search(r"/(harmon|straight)m-", term):
        return "mute"
    if re.search(r"/(stac|spic|short)", term):
        return "short"
    if i == "lyre":
        if "/nail/" in term:
            return "nail"
        if "/sul_tasto/" in term:
            return "tasto"
    return "main"


@dataclass
class Measurement:
    uid: str
    pitch: float
    touch: float
    trajectory: np.ndarray
    power: np.ndarray
    partials: np.ndarray
    harmonic_mix: np.ndarray
    reliability: float


def db(a):
    return np.maximum(-MAX_DB, 20 * np.log10(np.maximum(np.asarray(a), 1.0e-7)))


def smooth_tail(x, present, sustained):
    """Fill censored intervals. A chopped sustain must not become a forced note-off."""
    y = np.full((len(TIMES), *x.shape[1:]), np.nan)
    y[: len(x)] = x
    if sustained:
        # The median of the core estimates a held sound. Ignore release/fade.
        cutoff = min(13, max(5, len(x) - 3))
        core = x[:cutoff]
        kept = (core.ndim == 1 and np.isfinite(core).any()) or core.ndim > 1
        start = max(0, cutoff - 4)
        if kept:
            y[cutoff:] = np.mean(core[start:cutoff], axis=0)
    elif len(x) < len(TIMES):
        # Only close a resolved decay. Do not extrapolate a clipped take
        # as a very short T60 throughout the neighbourhood.
        if present[-1] < -35 and len(present) > 2:
            slope = np.clip(
                (present[-3] - present[-1]) / (TIMES[len(x) - 1] - TIMES[len(x) - 3]),
                9,
                120,
            )
            t = TIMES[len(x) :] - TIMES[len(x) - 1]
            y[len(x) :] = np.maximum(
                -MAX_DB, x[-1] - slope * t.reshape((-1,) + (1,) * (x.ndim - 1))
            )
    return y


def feature(rec, data, sustain, tonal):
    if rec["split"] != "fit" or rec["exclude"]:
        raise ValueError("Expected an eligible fit record")
    pitch = groups.key(rec)
    f0 = float(data["f0"])
    if pitch is None or rec["instrument"] in groups.EVENTS:
        pitch = 60
    quality = float(data["confidence"])
    rms = np.asarray(data["rms_track"], float)
    top = max(1e-10, rms.max())
    trace = db(rms / top)
    envelope = smooth_tail(trace, trace, sustain)
    a = np.asarray(data["bands"], float)
    # Preserve absolute energy while suppressing sub-band fine structure.
    bands = np.sqrt(gaussian_filter1d((a / top) ** 2, 0.48, axis=1))
    power = smooth_tail(db(bands), trace, sustain)
    partial = np.full((len(TIMES), HARMONICS), np.nan)
    harmonic = np.full(len(TIMES), np.nan)
    if tonal and f0 > 0 and abs(1200 * math.log2(f0 / hz(pitch))) < 95:
        count = min(HARMONICS, len(data["harmonics"]))
        amplitude = np.asarray(data["partial"][:, :count], float)
        cents = np.asarray(data["offset"][:, :count], float)
        freq = np.maximum(32, np.asarray(data["harmonics"][:count], float))
        # Do not give distant local maxima or unresolved harmonics equal weight.
        radius = np.clip(6600 / freq + 13, 14, 58)
        power_ratio = np.exp(-0.5 * (cents / radius) ** 2)
        out = db(amplitude * np.sqrt(power_ratio) / top)
        partial[:, :count] = smooth_tail(out, trace, sustain)
        if count:
            mix = np.clip(
                np.sqrt(np.sum(amplitude**2 * power_ratio, axis=1) * 0.5)
                / np.maximum(rms, 1e-8),
                0,
                1,
            )
            harmonic[: len(mix)] = mix
            if len(mix) < len(TIMES):
                harmonic[len(mix) :] = np.median(mix[max(0, len(mix) - 4) :])
    return Measurement(
        rec["id"],
        float(pitch),
        float(rec["touch"]),
        envelope,
        power,
        partial[list(TRACKS)],
        harmonic[list(TRACKS)],
        0.55 + 0.45 * quality if tonal else 1.0,
    )


def robust(data, weights):
    """Local regression in dB with two bounded-influence updates."""
    finite = np.isfinite(data)
    y = np.where(finite, data, 0.0)
    w = weights.reshape((-1,) + (1,) * (data.ndim - 1)) * finite

    def mean(p):
        return np.sum(p * y, axis=0) / np.maximum(1.0e-19, p.sum(axis=0))

    z = mean(w)
    for _ in range(2):
        r = np.abs(y - z)
        z = mean(w * np.minimum(1.0, 7.5 / np.maximum(1e-6, r)))
    return np.where(w.sum(axis=0) > 1e-7, z, np.nan)


def code(db):
    # 0 is the crest, 192 denotes −96 dB and 255 is absent support.
    return (
        np.where(np.isfinite(db), np.clip(np.rint(-db * 2), 0, 192), 255)
        .astype(int)
        .tolist()
    )


def locations(xs, step, limit):
    if np.ptp(xs) < step:
        return [float(np.median(xs))]
    return (
        np.linspace(xs.min(), xs.max(), min(limit, 1 + math.ceil(np.ptp(xs) / step)))
        .round(4)
        .tolist()
    )


def surface(name, rows, *, paired=False):
    pitch = np.array([d.pitch for d in rows])
    pressure = np.array([d.touch for d in rows])
    reliable = np.array([d.reliability for d in rows])
    notes = locations(pitch, 3.0, 24)
    if paired:
        # Keep the original pitch/pressure smoothing and retain support at
        # each observed effort. Never create a third synthetic measurement.
        levels, counts = np.unique(pressure, return_counts=True)
        if len(levels) != 2 or min(counts) < 5:
            raise ValueError("Expected two supported efforts")
        touches = levels.tolist()
    elif len(rows) >= 15:
        touches = locations(pressure, 0.31, 3)
    else:
        touches = [float(np.median(pressure))]
    trace = np.array([d.trajectory for d in rows])
    bands = np.array([d.power for d in rows])
    partial = np.array([d.partials for d in rows])
    harmonic = np.array([d.harmonic_mix for d in rows])
    anchors = []
    for n in notes:
        for v in touches:
            radius = 2.65
            d = ((pitch - n) / radius) ** 2 + ((pressure - v) / 0.2) ** 2
            distance = max(
                1.0, np.partition(d, min(4, len(rows) - 1))[min(4, len(rows) - 1)] / 4
            )
            w = np.exp(-0.5 * (d - d.min()) / distance) * reliable
            w /= w.sum()
            loud = robust(trace, w)
            finite = np.flatnonzero(np.isfinite(loud))
            peak = max(loud[finite])
            loud = loud - peak
            for j in range(finite[-1] + 1, len(loud)):
                loud[j] = max(
                    -MAX_DB,
                    loud[j - 1]
                    - max(3.0, -loud[finite[-1]] / TIMES[finite[-1]])
                    * (TIMES[j] - TIMES[j - 1]),
                )
            h = robust(harmonic, w)
            anchors.append(
                {
                    "level": code(loud),
                    "bands": code(robust(bands, w) - peak),
                    "harmonics": code(robust(partial, w) - peak)
                    if np.any(np.isfinite(h))
                    else [],
                    "coherence": np.where(np.isfinite(h), np.rint(h * 100), 0)
                    .astype(int)
                    .tolist(),
                }
            )
    return {
        "name": name,
        "count": len(rows),
        "notes": notes,
        "touch": touches,
        "anchors": anchors,
    }


class Library:
    def __init__(self, folder):
        self.path = Path(folder)
        records, _ = catalog.read()
        self.fit = [
            rec for rec in records if rec["split"] == "fit" and not rec["exclude"]
        ]

    def fit_body(self, slug, sustained, *, tonal=True):
        _, relation = mapping(slug)
        chosen = [q for q in self.fit if eligible(slug, q)]
        if not chosen:
            return {}
        series = defaultdict(list)
        for rec in chosen:
            which = gesture(slug, rec)
            sustain = sustained and which not in ("pizzicato", "short")
            with read_features(self.path, rec) as d:
                sample = feature(
                    rec, d, sustain, tonal and rec["instrument"] not in groups.EVENTS
                )
            series[which].append(sample)
        return {
            "relation": relation,
            "ids": sorted(q["id"] for q in chosen),
            "time_ms": np.round(TIMES * 1000, 3).tolist(),
            "bands_hz": np.round(BANDS, 4).tolist(),
            "track_index": list(TRACKS),
            "gestures": [
                surface(k, r, paired=k in PAIRED_EFFORT.get(slug, ()))
                for k, r in sorted(series.items())
            ],
        }
