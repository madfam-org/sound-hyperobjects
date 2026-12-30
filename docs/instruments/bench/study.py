"""A separate, evaluation-only set of single notes, recorded on other instruments."""

import argparse
import csv
import io
import json
import math
import platform
import statistics
import subprocess
import tarfile
from collections import Counter
from itertools import groupby
from pathlib import Path

import numpy as np
import scipy

from design.compare import player, select
from references.catalog import LOCK, read, require

from .meter import acquire, assess
from .plan import digest, encode, external, instrument, table, versions

HOME = Path(__file__).parent / "observations"
LEDGER = "111d61289058e33f6e43fcc78e0d71036f8c5561989314f126fbc5e6110c9e40"
COUNTS = {"celesta": 24, "oud": 3, "pan-flute": 10, "reed-organ": 39}
METRICS = ("bands_db", "level_db", "overlap")
# An exploratory second performance on the same notes. Never count these twice.
AIR = {"pan-flute": 400, "reed-organ": 1400}
REPEAT = (
    *METRICS,
    "model_t10_ms",
    "model_t90_ms",
    "model_peak_at_ms",
    "model_blind_delta_cents",
    "model_near_delta_cents",
    "review",
)
INDEX = ("id", "instrument", "midi", "effort", "sha256")


def sources():
    data = (HOME / "sources.jsonl").read_bytes()
    require(digest(data) == LEDGER, "External source ledger changed")
    rows = [json.loads(line) for line in data.splitlines()]
    require(
        Counter(r["instrument"] for r in rows) == COUNTS, "Reference coverage changed"
    )
    population, _ = read()
    for field in ("id", "sha256"):
        distinct = {r[field] for r in rows}
        require(len(distinct) == len(rows), f"Repeated {field}")
        require(
            distinct.isdisjoint(r[field] for r in population),
            "Original ledger collision",
        )
    for row in rows:
        require(
            row["licence"] == "CC0-1.0" and row["page"].startswith("https://"),
            "Expected a reviewed CC0 source",
        )
        require(
            row["effort"] == {"soft": 32, "hard": 84, None: 68}[row.get("dynamic")],
            "Effort convention changed",
        )
    return rows


def fetch(cache):
    """Explicit opt-in for the reviewed ledger. Never replace an existing file."""
    root = external(cache)
    paths = set()
    for row in sources():
        path = root / row["cache"]
        if path in paths:
            continue
        paths.add(path)
        require(root in path.resolve().parents, "Unexpected cache path")
        size = row.get("container_size", row["size"])
        checksum = row.get("container_sha256", row["sha256"])
        if path.exists():
            require(
                path.is_file()
                and path.stat().st_size == size
                and digest(path.read_bytes()) == checksum,
                "Unexpected local file. Use a clean cache.",
            )
            continue
        data = subprocess.check_output(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--proto",
                "=https",
                "--max-time",
                "90",
                "--max-filesize",
                str(size),
                "--user-agent",
                "Vibes/1.0 (https://github.com/madfam-org/sound-hyperobjects)",
                row["download"],
            ]
        )
        require(
            len(data) == size and digest(data) == checksum,
            "Unexpected bytes from upstream",
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(data)


def load(cache, row, packages):
    path = (cache / row["cache"]).resolve()
    require(cache in path.parents and path.is_file(), "Expected an external source")
    if "member" in row:
        if path not in packages:
            file = path.read_bytes()
            require(
                len(file) == row["container_size"]
                and digest(file) == row["container_sha256"],
                "Archive changed",
            )
            packages[path] = file
        with tarfile.open(fileobj=io.BytesIO(packages[path]), mode="r:") as archive:
            entry = archive.getmember(row["member"])
            require(
                entry.isreg() and entry.size == row["size"], "Unexpected audio member"
            )
            data = archive.extractfile(entry).read()
    else:
        data = path.read_bytes()
    require(
        len(data) == row["size"] and digest(data) == row["sha256"], "Changed recording"
    )
    return data


def assignment(row, net):
    # Choose a port from the documented note before examining source bytes.
    # On the two-rank reed organ the score addresses the upper rank. We
    # compare against the labelled bass rank, retaining the upper one.
    reed = row["instrument"] == "reed-organ"
    target = row["midi"] + 12 * reed
    port = select(
        row["instrument"],
        net,
        {
            "instrument": row["instrument"],
            "group": -1,
            "member": "",
            "midi_hint": target,
        },
    )
    if reed:
        require(port is not None, "No matching two-rank gesture")
        ids = net["ports"][port]["sources"]
        low = net["systems"][ids[1]]
        require(
            low["colour"] == "low" and low["note"] == row["midi"],
            "Expected the bass rank",
        )
    return {
        **{k: row[k] for k in INDEX},
        "port": port,
        "rank_index": int(reed),
        "status": "outside" if port is None else "compared",
    }


def records():
    for slug, group in groupby(sources(), key=lambda r: r["instrument"]):
        program, stamp = instrument(slug)
        net = program["instrument"]
        require(
            not net.get("response"),
            "The original comparison used an uncalibrated model",
        )
        yield slug, stamp, program, [(r, assignment(r, net)) for r in group]


def measure(cache):
    packages, seen, output, models = {}, set(), [], {}
    with player() as send:
        for slug, stamp, program, items in records():
            models[slug] = stamp
            send(program)
            for row, slot in items:
                meta, mid = acquire(
                    load(cache, row, packages), mp3=row["encoding"] == "MPEG_LAYER_III"
                )
                require(
                    all(
                        meta[k] == row[k]
                        for k in ("sha256", "rate", "frames", "channels")
                    ),
                    "Decode changed",
                )
                require(meta["pcm_sha256"] not in seen, "Repeated PCM data")
                seen.add(meta["pcm_sha256"])
                item = {**slot, **meta}
                if slot["port"] is not None:
                    item.update(
                        assess(
                            send,
                            program["instrument"],
                            slot["port"],
                            row["effort"] / 100,
                            mid,
                            primary=slot["rank_index"],
                        )
                    )
                air = AIR.get(slug) if slot["port"] is not None else None
                trial = (
                    assess(
                        send,
                        program["instrument"],
                        slot["port"],
                        row["effort"] / 100,
                        mid,
                        primary=slot["rank_index"],
                        air_rise_ms=air,
                    )
                    if air
                    else {}
                )
                item["rise_ms"] = air
                item.update({"rise_" + k: trial.get(k) for k in REPEAT})
                output.append(item)
    return models, output


def summary(rows):
    result = {}
    for slug in COUNTS:
        selected = [r for r in rows if r["instrument"] == slug]
        matched = [r for r in selected if r["status"] == "compared"]
        result[slug] = {
            "observations": len(selected),
            "comparisons": len(matched),
            "positions": len({r["port"] for r in matched}),
            "pitch_review": sum(bool(r["review"]) for r in matched),
            "median": {
                k: round(statistics.median(float(r[k]) for r in matched), 5)
                for k in (*METRICS, "source_t90_ms", "model_t90_ms")
            },
        }
        if slug in AIR:
            result[slug]["alternate"] = {
                "rise_ms": AIR[slug],
                "median": {
                    k: round(
                        statistics.median(float(r["rise_" + k]) for r in matched), 5
                    )
                    for k in (*METRICS, "model_t90_ms")
                },
                "lower_level_error": sum(
                    float(r["rise_level_db"]) < float(r["level_db"]) for r in matched
                ),
            }
    return result


def snapshot(models, data, rows):
    return {
        "programs": models,
        "original_ledger": LOCK,
        "source_lock": LEDGER,
        "method_sha256": {
            **versions(),
            "bench/study.py": digest(Path(__file__).read_bytes()),
        },
        "measurements_sha256": digest(data),
        "summary": summary(rows),
    }


def write(cache, out):
    import soundfile

    folder = external(out)
    require(not folder.exists(), "Choose a new report folder")
    models, rows = measure(external(cache))
    data = table(rows)
    report = snapshot(models, data, rows)
    report["versions"] = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "soundfile": soundfile.__version__,
        "libsndfile": soundfile.__libsndfile_version__,
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
    }
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "measurements.csv").write_bytes(data)
    (folder / "snapshot.json").write_bytes(encode(report))
    return report["summary"]


def check(folder=HOME):
    """Verify selection, model revisions, assigned gestures and results offline."""
    data = (folder / "measurements.csv").read_bytes()
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    saved = json.loads((folder / "snapshot.json").read_bytes())
    models, slots = {}, []
    for slug, stamp, _, assigned in records():
        models[slug] = stamp
        slots.extend(s for _, s in assigned)
    require(
        len(rows) == len({r["pcm_sha256"] for r in rows}) == len(slots),
        "Duplicate or missing observation",
    )
    for row, slot in zip(rows, slots, strict=True):
        require(
            all(row[k] == (str(v) if v is not None else "") for k, v in slot.items()),
            "A source or port changed",
        )
        if slot["instrument"] in AIR and slot["port"] is not None:
            require(
                int(row["rise_ms"]) == AIR[slot["instrument"]]
                and all(
                    math.isfinite(float(row["rise_" + key]))
                    and float(row["rise_" + key]) >= 0
                    for key in METRICS
                )
                and float(row["rise_overlap"]) <= 1,
                "Invalid exploratory result",
            )
        else:
            require(
                not row["rise_ms"] and not any(row["rise_" + k] for k in REPEAT),
                "Unexpected repeat",
            )
        if slot["port"] is None:
            require(all(not row[k] for k in METRICS), "Unmatched note has metrics")
        else:
            require(
                all(
                    math.isfinite(float(row[k])) and float(row[k]) >= 0 for k in METRICS
                )
                and float(row["overlap"]) <= 1,
                "Invalid metrics",
            )
    expected = snapshot(models, data, rows)
    for k, v in expected.items():
        require(saved[k] == v, f"External comparison changed at {k}")
    return expected["summary"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument(
        "--fetch",
        action="store_true",
        help="Get missing reviewed CC0 sources into the external cache",
    )
    args = cli.parse_args()
    if bool(args.cache) != bool(args.out) or (args.fetch and not args.cache):
        cli.error("Pass --cache and --out together")
    if args.fetch:
        fetch(args.cache)
    print(json.dumps(write(args.cache, args.out) if args.out else check(), indent=2))


if __name__ == "__main__":
    main()
