"""Replay bar development folds with each pitch removed from the fit in turn."""

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
from pathlib import Path

from design import compare, voicing
from references import cache, catalog, groups

from .plan import HERE, digest, encode, external, instrument, table, versions

HOME = Path(__file__).parent / "mallets"
BASE = "7da66de750e0444b64b50a3b1108647abb55ac7f"
BASE_SHA256 = "1a39e080442b43d0857ae02ed0a8f691168e0f0f7c4db5754d4cfd858787aa08"
MODELS = ("glockenspiel", "marimba", "vibraphone", "xylophone")
METRICS = ("bands_db", "level_db", "overlap")
FIELDS = (*METRICS, "pitch_cents", "local_cents")
require = catalog.require


def baseline(directory):
    """Verify every module of the comparison player before starting Node."""
    directory = external(directory)
    h = hashlib.sha256()
    for path in sorted(directory.glob("*.mjs")):
        if ".test." not in path.name:
            require(not path.is_symlink(), "Expected a checked copy of the player")
            h.update(
                path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest()
            )
    require(h.hexdigest() == BASE_SHA256, f"Use the player from {BASE}")
    return directory / "batch.mjs"


def groups_by_pitch(selected):
    labels = {groups.take(rec) for rec in selected}
    require(None not in labels and len(labels) > 1, "Expected labelled pitches")
    for label in sorted(labels):
        remaining = [r for r in selected if groups.take(r) != label]
        omitted = [r for r in selected if groups.take(r) == label]
        require(
            all(r["split"] == "fit" and not r["exclude"] for r in selected),
            "Development uses only the approved fit partition",
        )
        yield remaining, omitted


def folds():
    source, _ = catalog.read()
    for slug in MODELS:
        program, stamp = instrument(slug)
        net = program["instrument"]
        subset = [
            r
            for r in source
            if r["split"] == "fit" and not r["exclude"] and voicing.eligible(slug, r)
        ]
        require(
            {r["id"] for r in subset} == set(net["response"]["ids"]),
            "Fit partition changed",
        )
        for training, test in groups_by_pitch(subset):
            ports = [compare.select(slug, net, r) for r in test]
            ids = sorted(r["id"] for r in training)
            labels = [
                {
                    "model": slug,
                    "id": r["id"],
                    "midi": groups.key(r),
                    "port": port,
                    "touch": r["touch"],
                    "fit_count": len(ids),
                    "fit_ids_sha256": digest(encode(ids)),
                }
                for r, port in zip(test, ports, strict=True)
            ]
            yield program, stamp, training, test, labels


def replay(features, previous):
    features = external(features)
    library = voicing.Library(features)
    with compare.player(batch=baseline(previous)) as before, compare.player() as after:
        for program, _, training, test, labels in folds():
            slug = labels[0]["model"]
            net = program["instrument"]
            library.fit = training
            net["response"] = library.fit_body(slug, net["actuator"]["sustain"])
            require(
                set(net["response"]["ids"]) == {r["id"] for r in training},
                "Unexpected response inputs",
            )
            for tag, send in (("previous", before), ("current", after)):
                trials = compare.assess(send, program, test, features, variants=(1,))
                for row, trial in zip(labels, trials, strict=True):
                    require(
                        all(
                            row[k] == trial[k]
                            for k in ("model", "id", "port", "touch", "midi")
                        ),
                        "Different gesture",
                    )
                    row.update({tag + "_" + k: trial.get(k) for k in FIELDS})
            yield from labels


def metrics(rows, prefix=""):
    values = {}
    for key in METRICS:
        old, new = [
            [float(r[tag + "_" + prefix + key]) for r in rows]
            for tag in ("previous", "current")
        ]
        require(
            all(
                math.isfinite(x) and x >= 0 and (key != "overlap" or x <= 1)
                for x in old + new
            ),
            "Invalid metric",
        )
        sign = 1 if key == "overlap" else -1
        values[key] = {
            "previous": round(statistics.median(old), 5),
            "current": round(statistics.median(new), 5),
            "improved": sum(sign * (b - a) > 0 for a, b in zip(old, new, strict=True)),
        }
    return values


def summarize(records):
    rows = [r for r in records if r["port"] != ""]
    return {
        "observations": len(records),
        "folds": len({(r["model"], r["midi"]) for r in records}),
        "matched": len(rows),
        **metrics(rows),
        "blind_over_50_cents": {
            tag: sum(abs(float(r[tag + "_pitch_cents"])) > 50 for r in rows)
            for tag in ("previous", "current")
        },
    }


def verify(data):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    models = {}
    planned = []
    for _, stamp, _, _, labels in folds():
        models[labels[0]["model"]] = stamp
        planned.extend(labels)
    for row, label in zip(rows, planned, strict=True):
        require(
            all(row[k] == ("" if v is None else str(v)) for k, v in label.items()),
            "Assignment changed",
        )
        for tag in ("previous", "current"):
            for k in FIELDS:
                value = row[tag + "_" + k]
                require(
                    value == ""
                    if label["port"] is None
                    else math.isfinite(float(value)),
                    "Missing or unexpected result",
                )
    sources = (
        "design/voicing.py",
        "references/cache.py",
        "references/catalog.py",
        "bench/mallets.py",
    )
    return {
        "baseline": BASE,
        "baseline_sha256": BASE_SHA256,
        "models": models,
        "features": cache.INDEX,
        "ledger": catalog.LOCK,
        "method_sha256": {
            **versions(),
            **{p: digest((HERE / p).read_bytes()) for p in sources},
        },
        "observations_sha256": digest(data),
        "summary": {
            "all": summarize(rows),
            **{
                slug: summarize([r for r in rows if r["model"] == slug])
                for slug in MODELS
            },
        },
    }


def check():
    report = verify((HOME / "folds.csv").read_bytes())
    require(
        report == json.loads((HOME / "folds.json").read_bytes()),
        "Bar development report changed",
    )
    return report["summary"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--features", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if any(vars(args).values()):
        if not all(vars(args).values()):
            cli.error("Pass --previous, --features and --out together")
        out = external(args.out)
        require(not out.exists(), "Choose a new output directory")
        data = table(list(replay(args.features, args.previous)))
        report = verify(data)
        out.mkdir(parents=True)
        (out / "folds.csv").write_bytes(data)
        (out / "folds.json").write_bytes(encode(report))
        summary = report["summary"]
    else:
        summary = check()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
