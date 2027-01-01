"""Learn broad spectral and envelope corrections using the fit partition only."""

import warnings
from collections import defaultdict

import numpy as np
from scipy.ndimage import gaussian_filter1d

from design import compare, voicing
from references import cache, groups, measure
from references.catalog import require

from . import transfer

WINDOWS = 15


def folds(records):
    """Take every fourth pitch or event group, without splitting a take."""
    labels = sorted({groups.take(r) for r in records})
    require(len(labels) > 1 and all(labels), "Need at least two labelled groups")
    require(
        all(r["split"] == "fit" and not r["exclude"] for r in records),
        "Development cannot read an excluded or reserved observation",
    )
    for i in range(min(len(labels), 4)):
        block = set(labels[i::4])
        yield (
            [r for r in records if groups.take(r) not in block],
            [r for r in records if groups.take(r) in block],
        )


def reduce_fit(slug, program, records, directory):
    """Rebuild the base response as well as the correction for each split."""
    net = program["instrument"]
    samples = transfer.precompute(directory, records, slug, net["actuator"]["sustain"])
    full = net["response"]
    grid = {k: full[k] for k in ("time_ms", "bands_hz", "track_index", "relation")}
    require(
        transfer.reduce(slug, records, samples, grid) == full,
        "Calibration differs from the published response",
    )
    for train, hold in folds(records):
        reduced = transfer.reduce(slug, train, samples, grid)
        yield {**program, "instrument": {**net, "response": reduced}}, train, hold


def error_tracks(wave, reference):
    """Measure the first 740 ms on the same clock and axes as design.compare."""
    x, _ = measure.prepare(measure.RATE, wave)
    times = reference["time"][:WINDOWS]
    frames = [measure.section(x, t, np.clip(0.68 * t, 0.006, 0.16)) for t in times]
    made = np.array([measure.bands(z) for z in frames])
    wanted = reference["bands"][:WINDOWS].astype(float)
    made_rms = np.array([np.sqrt(np.mean(z * z)) for z in frames])
    ref_rms = reference["rms_track"][:WINDOWS].astype(float)

    def db(v):
        return 20 * np.log10(np.maximum(v, 1e-9))

    def spectrum(v):
        return db(v / np.maximum(1e-9, np.linalg.norm(v, axis=1)[:, None]))

    target, rendered = spectrum(wanted), spectrum(made)
    level, envelope = db(ref_rms / max(ref_rms)), db(made_rms / max(made_rms))
    error = np.maximum(target, -60) - np.maximum(rendered, -60)
    # Exclude silent windows from colour. Suppress the contribution of a
    # band close to the floor, and bound a large error in a missing mode.
    error[level < -35] = np.nan
    evidence = np.clip((np.maximum(target, rendered) + 66) / 17, 0.1, 1)
    error = np.clip(error, -21, 21) * evidence
    trace = np.maximum(level, -60) - np.maximum(envelope, -60)
    missing = WINDOWS - len(times)
    return np.pad(error, ((0, missing), (0, 0)), constant_values=np.nan), np.pad(
        trace, (0, missing), constant_values=np.nan
    )


def correction(tracks):
    """One observation per group in the final statistic, regardless of dynamics."""
    if len(tracks) < 3:
        return None
    with warnings.catch_warnings():
        # Empty windows at the end of short observations have no influence.
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        warnings.filterwarnings("ignore", message="Mean of empty slice")

        def robust(values):
            support = np.isfinite(values).sum(axis=0)
            centre = (
                np.nanmedian(values, axis=0) * 0.6 + np.nanmean(values, axis=0) * 0.4
            )
            return np.nan_to_num(centre) * np.minimum(1, support / 5)

        bodies, gains = [], []
        for key in sorted(tracks):
            shape, trace = map(np.stack, zip(*tracks[key], strict=True))
            reduced = np.stack(
                [
                    np.nanmedian(shape[:, a:b], axis=1)
                    for a, b in [(0, 4), (4, 9), (9, 15)]
                ],
                axis=1,
            )
            bodies.append(np.nanmedian(reduced, axis=0))
            gains.append(np.nanmedian(trace, axis=0))
        # Gaussian width in source-band indices. Store every third centre.
        body = gaussian_filter1d(robust(bodies), 1.65, axis=1)[:, ::3]
        gain = gaussian_filter1d(robust(gains), 0.85)
    return {
        "body": np.rint(np.clip(body * 0.9, -14, 14) * 4).astype(int).tolist(),
        "gain": np.rint(np.clip(gain * 0.77, -6, 6) * 4).astype(int).tolist(),
    }


def excitation(port, rec, tag):
    return {
        "port": port,
        "settings": {
            "rate": measure.RATE,
            "seconds": 1.12,
            "velocity": float(rec["touch"]),
            "technique": tag,
            "calibration": 1,
        },
    }


def fit(send, slug, program, records, directory):
    """No observation audio goes to the renderer. No IDs are in the result."""
    net = program["instrument"]
    require(
        all(r["split"] == "fit" and not r["exclude"] for r in records),
        "Only approved fit records may calibrate a response",
    )
    require(
        sorted(r["id"] for r in records) == sorted(net["response"]["ids"]),
        "Mismatched development scope",
    )
    send(program)
    waves = {}
    trials = defaultdict(lambda: defaultdict(list))
    for rec in records:
        port = compare.select(slug, net, rec)
        if port is None:
            continue
        tag = voicing.gesture(slug, rec)
        key = (port, rec["touch"], tag)
        if key not in waves:
            waves[key] = send(excitation(port, rec, tag))
        with cache.read_features(directory, rec) as data:
            trials[tag][groups.take(rec)].append(error_tracks(waves[key], data))
    return {k: curve for k in sorted(trials) if (curve := correction(trials[k]))}
