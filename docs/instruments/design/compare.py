"""Isolated gesture comparisons against a reserved subset of the reference ledger.

The renderer sees only graph data and playing instructions. Never request
the closest-sounding note or optimise the excitation against an evaluation row.
"""

from __future__ import annotations

import json
import re
import struct
import subprocess
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from references import groups, measure, pitch
from references.cache import read_features

from .field import cents, hz
from .voicing import eligible, gesture, mapping

PLAYER = Path(__file__).resolve().parents[1] / "player" / "batch.mjs"


@contextmanager
def player(*, batch=PLAYER):
    """Start the current player or the checked baseline for a paired replay."""
    with subprocess.Popen(
        ["node", str(batch)], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:

        def send(data):
            child.stdin.write(
                json.dumps(data, allow_nan=False, separators=(",", ":")).encode()
                + b"\n"
            )
            child.stdin.flush()
            if "instrument" in data:
                return
            (length,) = struct.unpack("<I", child.stdout.read(4))
            if length != round(data["settings"]["seconds"] * measure.RATE):
                raise ValueError("Wrong rendered length")
            values = np.frombuffer(child.stdout.read(4 * length), dtype="<f4").astype(
                float
            )
            if (
                len(values) != length
                or not np.isfinite(values).all()
                or np.max(abs(values)) >= 1
            ):
                raise ValueError("Invalid render")
            return values

        try:
            yield send
        finally:
            child.stdin.close()
        if child.wait():
            raise RuntimeError("Player failed")


def select(slug, net, rec):
    key = groups.key(rec)
    if rec["instrument"] in groups.EVENTS:
        if slug == "tabla":
            return {"ring": 0, "centre": 1, "bass": 2, "pair": 4}[gesture(slug, rec)]
        if slug == "tambourine" and gesture(slug, rec) == "shake":
            return 1
        if slug == "drum-kit":
            path = rec["member"].lower()
            index = {
                "kick": 0,
                "snare": 2,
                "tom": 3,
                "hi-hat": 4,
                "ride": 10,
                "cymbal": 8,
            }[rec["instrument"]]
            if index == 4:
                if re.search("pedal|hat_close_", path):
                    index = 5
                elif re.search("_open|half|hito|loose", path):
                    index = 6
            elif index == 3:
                if "htom" in path:
                    index = 9
                elif "mtom" in path:
                    index = 7
            return index
        # Event identities do not determine an exact pressure, tension,
        # resonant vowel or impact site. Fix a port in advance.
        return len(net["ports"]) // 2 if slug in ("jaw-harp", "timpani") else 0
    choices = []
    for i, p in enumerate(net["ports"]):
        if p["note"] != key:
            continue
        choices.append((abs(p["controls"].get("position", 0)), i))
    return min(choices)[1] if choices else None


def level(v):
    return np.maximum(-60, 20 * np.log10(np.maximum(v, 1.0e-6)))


def metrics(raw, rec, features, duration=0.74):
    # Same analysis grid, onset and mid-channel rules as the reference set.
    x, meta = measure.prepare(measure.RATE, raw)
    t = features["time"]
    n = int(np.sum(t <= duration))
    if n < 2:
        raise ValueError("Too few time windows")
    moments = t[:n]
    pieces = [measure.section(x, t0, np.clip(0.68 * t0, 0.006, 0.16)) for t0 in moments]
    x_rms = np.array([np.sqrt(np.mean(p * p)) for p in pieces])
    source = features["rms_track"][:n].astype(float)
    if min(max(x_rms), max(source)) < 1.0e-9:
        raise ValueError("Silent gesture")
    envelope = level(source / max(source))
    error = level(x_rms / max(x_rms)) - envelope
    ref = features["bands"][:n].astype(float)
    made = np.array([measure.bands(z) for z in pieces])

    def normalise(z):
        return z / np.maximum(np.linalg.norm(z, axis=1)[:, None], 1.0e-9)

    a, b = normalise(ref), normalise(made)
    # Compare spectra only at active reference times. The temporal error
    # separately counts tails, attack and early releases.
    active = envelope > -35
    shape = (level(b) - level(a))[active]
    centre = lambda m: (m**2) @ measure.BANDS
    out = {
        "bands_db": np.sqrt(np.mean(shape**2)),
        "level_db": np.sqrt(np.mean(error**2)),
        "overlap": np.mean(np.sum(a * b, axis=1)[active]),
        "centroid_octaves": np.median(
            np.log2((centre(b)[active] + 1) / (centre(a)[active] + 1))
        ),
        "onset_ms": meta["onset"] * 1000,
        "crest_ms": 1000 * (moments[np.argmax(x_rms)] - moments[np.argmax(source)]),
        "pitch_cents": None,
        "pitch_confidence": None,
        "reference_cents": None,
        "local_cents": None,
        "local_db": None,
    }
    if rec["instrument"] not in groups.EVENTS:
        n = groups.key(rec)
        f = hz(n)
        h, z = measure.peaks(measure.section(x, 0.16, 0.32))
        # Blind estimate from the generated signal. The requested pitch
        # provides the error denominator only.
        estimate = measure.fundamental(h, z)[0]
        if estimate > 0:
            q = pitch.refine(h, z, estimate, stiff=rec["instrument"] in pitch.STRINGS)
            out["pitch_cents"] = cents(q.f0, f)
            out["pitch_confidence"] = q.confidence
        # Independent, pitch-guided check. Retain the loudest peak within
        # one semitone if present, even when the blind estimate disagrees.
        # A weak expected component cannot establish the perceived pitch.
        near = np.flatnonzero(np.abs(1200 * np.log2(h / f)) <= 100)
        if len(near):
            j = near[np.argmax(z[near])]
            out["local_cents"] = cents(h[j], f)
            out["local_db"] = 20 * np.log10(z[j] / np.max(z))
        ref_f = float(features["f0"])
        if ref_f > 0:
            out["reference_cents"] = cents(ref_f, f)
    return {k: round(float(v), 6) if v is not None else v for k, v in out.items()}


def assess(send, program, records, root, variants=(0, 1)):
    net = program["instrument"]
    slug = net["origin"]["slug"]
    _, relation = mapping(slug)
    fitted = set(net.get("response", {}).get("ids", []))
    send(program)
    for rec in records:
        if not eligible(slug, rec):
            continue
        if rec["id"] in fitted:
            raise ValueError("Comparison would reuse a fit record")
        port = select(slug, net, rec)
        row = {
            "id": rec["id"],
            "source": rec["instrument"],
            "model": slug,
            "port": port,
            "relation": relation,
            "touch": rec["touch"],
            "technique": gesture(slug, rec),
            "midi": groups.key(rec),
        }
        if port is None:
            yield row
            continue
        with read_features(root, rec) as features:
            for mix in variants:
                settings = {
                    "rate": measure.RATE,
                    "velocity": float(rec["touch"]),
                    "technique": row["technique"],
                    "seconds": 1.12,
                    "calibration": mix,
                }
                wave = send({"port": port, "settings": settings})
                yield {**row, "fit": mix, **metrics(wave, rec, features)}
