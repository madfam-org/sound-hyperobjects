"""Check whether the same gesture survives a change in export rate."""

import argparse
import csv
import io
import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path
from statistics import median

import numpy as np
from scipy import signal
from scipy.io import wavfile

from bench import meter
from bench.plan import (
    HERE,
    SOLVERS,
    digest,
    encode,
    external,
    instrument,
    table,
    versions,
)
from design import compare
from design.catalogue import default_port
from references import measure
from references.catalog import require

HOME = Path(__file__).parent / "rates"
PREVIOUS = "92bd6e3c8fde603daa2d3503355d00079f51c599"
TREE = "78d7c73a8252740b1e756761193a2ace9f02cf4f882a1d08badbe636ffa047c3"
SCOPE = "2c2a4d450ba0c94832c92ebd109b44a753dbf18bfb1d3c8363f40dd67694d591"
RATES = (96000, 192000)
N = 3 * 48000


def csv_rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def schedule():
    raw = (HOME / "positions.csv").read_bytes()
    require(digest(raw) == SCOPE, "Position list changed")
    rows = csv_rows(raw)
    opening = [r["slug"] for r in rows if r["selection"] == "opening"]
    require(
        len(opening) == 62 and set(opening) == set(SOLVERS), "Missing starting example"
    )
    require(
        len(rows) == len({(r["slug"], r["port"]) for r in rows}) == 207,
        "Unexpected repeated position",
    )
    return rows


def previous_player(path):
    root = external(path)
    items = {}
    for file in root.glob("*.mjs"):
        if ".test." not in file.name:
            require(not file.is_symlink(), "Use a checked source tree")
            items[f"player/{file.name}"] = digest(file.read_bytes())
    require(digest(encode(items)) == TREE, f"Use the player from {PREVIOUS}")
    return root


@lru_cache(maxsize=3)
def taps(rate):
    # Equal delay in seconds and the same passband, including the reference.
    return signal.firwin(
        112 * (rate // 48000) + 1, 22000, window=("kaiser", 9), fs=rate
    )


def common(channels, rate):
    low = signal.upfirdn(taps(rate), channels, axis=0, down=rate // 48000)
    return low[56 : 56 + N]


def decode(stream, rate):
    data = stream.read(44 + rate * 18)
    require(
        len(data) == 44 + rate * 18 and data[34:36] == b"\x18\0", "Expected 24-bit PCM"
    )
    fs, stereo = wavfile.read(io.BytesIO(data))
    require(
        fs == rate and stereo.shape == (3 * fs, 2) and stereo.dtype == np.int32,
        "Unexpected export",
    )
    channels = stereo.astype(float) / 2**31
    require(np.max(abs(channels)) < 0.988, "Peak outside the tested ceiling")
    return common(channels, fs)


def compare_rate(ref, target, record, features):
    # No time search, gain correction or averaging of channels in the null.
    ratio = np.linalg.norm(ref) / max(1e-18, np.linalg.norm(ref - target))
    scores = compare.metrics(target.mean(axis=1), record, features, duration=0.74)
    return dict(
        snr_db=round(20 * math.log10(ratio), 4),
        **{k: scores[k] for k in ("overlap", "bands_db", "level_db")},
    )


def replay(previous):
    root = previous_player(previous)
    for row in schedule():
        slug, port = row["slug"], int(row["port"])
        program, stamp = instrument(slug)
        net = program["instrument"]
        require(
            (default_port(net) == port) == (row["selection"] == "opening"),
            "Starting position changed",
        )
        record = {
            "instrument": slug,
            "midi_hint": net["ports"][port]["note"],
            "member": "",
            "group": -1,
        }
        request = {
            "program": program,
            "port": port,
            "calibration": int(row["calibration"]),
        }
        data = subprocess.check_output(
            ["node", HERE / "bench/exports.mjs", root], input=encode(request)
        )
        stream = io.BytesIO(data)
        ref = decode(stream, 48000)
        features = meter.spectra(measure.prepare(48000, ref.mean(axis=1))[0])
        for rate in RATES:
            output = dict(**row, rate=rate, program_sha256=stamp["program_sha256"])
            for tag in ("previous", "current"):
                scores = compare_rate(ref, decode(stream, rate), record, features)
                output.update({f"{tag}_{k}": v for k, v in scores.items()})
            yield output
        require(stream.read(1) == b"", "Unexpected extra audio")


def summarize(rows):
    report = {}
    for rate in RATES:
        subset = [r for r in rows if int(r["rate"]) == rate]
        item = {"positions": len(subset)}
        for metric in ("snr_db", "overlap", "bands_db", "level_db"):
            old, new = (
                [float(r[f"{label}_{metric}"]) for r in subset]
                for label in ("previous", "current")
            )
            larger = metric in ("snr_db", "overlap")
            worst = min if larger else max
            require(all(math.isfinite(n) for n in old + new), "Invalid measurement")
            if metric == "overlap":
                require(0 <= min(old + new) <= max(old + new) <= 1, "Invalid overlap")
            elif not larger:
                require(min(old + new) >= 0, "Negative distance")
            item[metric] = {
                "previous_median": median(old),
                "current_median": median(new),
                "previous_worst": worst(old),
                "current_worst": worst(new),
                "improved": sum(
                    (b > a if larger else b < a) for a, b in zip(old, new, strict=True)
                ),
                "ties": sum(a == b for a, b in zip(old, new, strict=True)),
            }
        report[str(rate)] = item
    return report


def verify(data):
    rows = csv_rows(data)
    expected = [(row, rate) for row in schedule() for rate in RATES]
    require(len(rows) == len(expected), "Incomplete export pairs")
    programs = {}
    for row, (sample, rate) in zip(rows, expected, strict=True):
        require(
            int(row["rate"]) == rate and all(row[k] == v for k, v in sample.items()),
            "Unexpected gesture or rate",
        )
        slug = sample["slug"]
        sha = row["program_sha256"]
        require(
            len(sha) == 64
            and all(c in "0123456789abcdef" for c in sha)
            and programs.setdefault(slug, sha) == sha,
            "Program mismatch",
        )
    method = versions()
    for name in ("bench/rates.py", "bench/exports.mjs"):
        method[name] = digest((HERE / name).read_bytes())
    return {
        "previous": PREVIOUS,
        "previous_player_sha256": TREE,
        "method_sha256": method,
        "positions_sha256": SCOPE,
        "pairs_sha256": digest(data),
        "graphs_sha256": {
            k: digest((HERE.parents[1] / k / "sound.graph.json").read_bytes())
            for k in programs
        },
        "results": summarize(rows),
    }


def check(where=HOME):
    report = verify((where / "pairs.csv").read_bytes())
    require(
        encode(report) == (where / "snapshot.json").read_bytes(),
        "Stale export comparison",
    )
    return report["results"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    folder = HOME
    if args.previous or args.out:
        if not args.previous or not args.out:
            cli.error("Use --previous and --out together")
        folder = external(args.out)
        require(not folder.exists(), "Choose a fresh directory")
        data = table(list(replay(args.previous)))
        report = verify(data)
        folder.mkdir(parents=True)
        (folder / "pairs.csv").write_bytes(data)
        (folder / "snapshot.json").write_bytes(encode(report))
    print(json.dumps(check(folder), indent=2))


if __name__ == "__main__":
    main()
