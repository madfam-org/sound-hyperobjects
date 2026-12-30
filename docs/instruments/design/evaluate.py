"""Compare the fixed release to the reserved observations. No fitting here."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import platform
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import scipy
from hyperobjects_schemas.generator_output import canonical_json

from references import catalog, groups

from .audit import programs
from .catalogue import ROOT, SOLVERS
from .compare import PLAYER, assess, player
from .voicing import eligible

HOME = Path(__file__).resolve().parents[1]
FIELDS = (
    "model",
    "id",
    "source",
    "relation",
    "port",
    "midi",
    "technique",
    "touch",
    "fit",
    "bands_db",
    "level_db",
    "overlap",
    "centroid_octaves",
    "onset_ms",
    "crest_ms",
    "pitch_cents",
    "pitch_confidence",
    "reference_cents",
    "local_cents",
    "local_db",
)


def selected():
    with (HOME / "selection/comparison.csv").open(encoding="utf-8") as stream:
        return [
            row["representative"]
            for row in csv.DictReader(stream)
            if int(row["rank"]) <= 50
        ]


def snapshot(program):
    """Releasing a frozen assembly changes its owner commit. Retain every
    numerical field and the geometry and twin hashes in the comparison."""
    net = program["instrument"]
    origin = dict(net["origin"])
    del origin["commit"]
    data = {**program, "instrument": {**net, "origin": origin}}
    return hashlib.sha256(canonical_json(data)).hexdigest()


def software():
    paths = list(PLAYER.parent.glob("*.mjs")) + [
        Path(__file__).with_name(k) for k in ("compare.py", "voicing.py")
    ]
    paths += [Path(mod.__file__) for mod in (groups,)]
    paths += [
        HOME / "references" / f"{name}.py" for name in ("measure", "pitch", "cache")
    ]
    return {
        str(p.relative_to(HOME)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paths)
        if ".test." not in p.name
    }


def inputs(root):
    records, _ = catalog.read()
    test = {r["id"]: r for r in records if r["split"] == "test" and not r["exclude"]}
    fingerprints = {}
    used = set()
    for path, _, program in programs(root):
        net = program["instrument"]
        catalog.require(path.name == net["origin"]["slug"], "Unexpected instrument")
        fingerprints[path.name] = snapshot(program)
        used.update(net["response"].get("ids", []))
    catalog.require(set(fingerprints) == set(SOLVERS), "Expected the complete release")
    fit = {r["id"] for r in records if r["split"] == "fit" and not r["exclude"]}
    catalog.require(
        used <= fit and used.isdisjoint(test), "Fit and test must be disjoint"
    )
    catalog.require(len(test) == 685, "Reserved population changed")
    return test, {
        "instruments": fingerprints,
        "analysis": software(),
        "ledger": catalog.LOCK,
        "reserved": len(test),
        "unique_fit": len(used),
    }


def run(root, cache):
    # Fixed order and a separate subprocess. No observation waveform, spectrum
    # or pitch estimate is sent to the player.
    test, meta = inputs(root)
    rows = []
    with player() as send:
        for _, _, program in programs(root):
            rows.extend(assess(send, program, test.values(), cache))
    check_pairs(rows, test)
    return rows, meta


def check_pairs(rows, test):
    expected = {
        (slug, r["id"]) for slug in SOLVERS for r in test.values() if eligible(slug, r)
    }
    found = {}
    for row in rows:
        key = row["model"], row["id"]
        catalog.require(key in expected, "Unexpected instrument and observation")
        catalog.require(
            test[key[1]]["instrument"] == row["source"], "Wrong ledger label"
        )
        port = row["port"]
        if port is None:
            catalog.require(row.get("fit") is None, "Fitted an unavailable port")
        else:
            catalog.require(row.get("fit") in {0, 1}, "Missing comparison mode")
            catalog.require(
                all(np.isfinite(row[k]) for k in ("level_db", "bands_db", "overlap")),
                "Invalid result",
            )
        found.setdefault(key, []).append((port, row.get("fit")))
    catalog.require(found.keys() == expected, "Coverage changed")
    for pair in found.values():
        which = pair[0][0]
        if which is None:
            catalog.require(pair == [(None, None)], "Duplicate omission")
        else:
            catalog.require(
                pair == [(which, 0), (which, 1)], "Expected matched controls"
            )


def distribution(values):
    if not values:
        return {"count": 0}
    q10, median, q90 = np.percentile(values, [10, 50, 90])
    return {
        "count": len(values),
        "median": round(float(median), 4),
        "p10": round(float(q10), 4),
        "p90": round(float(q90), 4),
    }


def report(rows):
    measured = [x for x in rows if x["port"] is not None]
    base = [x for x in measured if x["fit"] == 0]
    mix = [x for x in measured if x["fit"] == 1]
    unavailable = len(rows) - len(measured)
    pitch = [r for r in mix if r["source"] not in groups.EVENTS]
    result = {
        "pairs": len(mix),
        "unique": len({r["id"] for r in mix}),
        "out_of_range": unavailable,
        "pitched": len(pitch),
    }
    for k in ("bands_db", "level_db", "overlap"):
        sign = 1 if k == "overlap" else -1
        delta = [sign * (b[k] - a[k]) for a, b in zip(base, mix, strict=True)]
        result[k] = {
            "base": distribution([r[k] for r in base]),
            "fit": distribution([r[k] for r in mix]),
            "improvement": distribution(delta),
            "improved": sum(x > 0 for x in delta),
            "unchanged": sum(x == 0 for x in delta),
        }
    for k in ("pitch_cents", "local_cents", "reference_cents"):
        values = [abs(x[k]) for x in pitch if x[k] is not None]
        result[k] = {**distribution(values), "over_50": sum(x > 50 for x in values)}
    for k in ("centroid_octaves", "crest_ms"):
        result[k] = distribution([abs(x[k]) for x in mix])
    return result


def summary(rows, test):
    top = set(selected())
    measured = {r["id"] for r in rows if r["port"] is not None}
    outside = {r["id"] for r in rows if r["port"] is None} - measured
    extra = set(test) - measured - outside
    return {
        "reserved": len(test),
        "distinct_rendered": len(measured),
        "outside_every_range": len(outside),
        "no_matching_source": dict(
            sorted(Counter(test[i]["instrument"] for i in extra).items())
        ),
        "all": report(rows),
        "top_50": report([r for r in rows if r["model"] in top]),
        "source_relations": {
            k: report([r for r in rows if r["relation"] == k])
            for k in ("direct", "components", "related")
        },
        "models": {
            k: report([r for r in rows if r["model"] == k]) for k in sorted(SOLVERS)
        },
    }


def dumps(data):
    return json.dumps(data, allow_nan=False, indent=2, sort_keys=True) + "\n"


def metrics_file(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def read_rows(data):
    parsed = []
    for raw in csv.DictReader(io.StringIO(data.decode())):
        row = {}
        for k in FIELDS:
            value = raw[k]
            if not value:
                row[k] = None
            elif k in {"model", "id", "source", "relation", "technique"}:
                row[k] = value
            elif k in {"port", "fit"}:
                row[k] = int(value)
            else:
                row[k] = float(value)
        parsed.append(row)
    return parsed


def check(root, folder):
    test, meta = inputs(root)
    saved = json.loads((folder / "snapshot.json").read_bytes())
    for k, v in meta.items():
        catalog.require(saved[k] == v, f"Snapshot changed at {k}")
    data = (folder / "pairs.csv").read_bytes()
    catalog.require(
        hashlib.sha256(data).hexdigest() == saved["metrics"], "Metrics changed"
    )
    rows = read_rows(data)
    check_pairs(rows, test)
    stats = summary(rows, test)
    catalog.require(
        stats == json.loads((folder / "summary.json").read_bytes()), "Statistics drift"
    )
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check", type=Path, help="Check a saved comparison without replay"
    )
    mode.add_argument("--out", type=Path, help="A fresh destination for a comparison")
    parser.add_argument("--cache", type=Path, help="Immutable feature directory")
    args = parser.parse_args()
    if args.check:
        stats = check(args.root, args.check)
    else:
        if not args.cache or args.out.exists():
            parser.error("Supply --cache and a new output directory")
        rows, meta = run(args.root, args.cache)
        test = {
            r["id"]: r
            for r in catalog.read()[0]
            if r["split"] == "test" and not r["exclude"]
        }
        stats = summary(rows, test)
        data = metrics_file(rows)
        meta["metrics"] = hashlib.sha256(data).hexdigest()
        meta["versions"] = {
            "node": subprocess.check_output(["node", "-v"], text=True).strip(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        }
        out = args.out
        out.mkdir()
        (out / "pairs.csv").write_bytes(data)
        (out / "summary.json").write_text(dumps(stats), encoding="utf-8")
        (out / "snapshot.json").write_text(dumps(meta), encoding="utf-8")
        check(args.root, out)
    print(dumps(stats["all"]), end="")


if __name__ == "__main__":
    main()
