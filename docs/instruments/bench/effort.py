"""Check previously pooled efforts using only pitch-omission fits.

The first trial keeps the original regression and retains the two observed
levels as interpolation points. The second separates the electric guitar's
two recorded signal paths. No test-partition audio or features are used.
"""

import argparse
import csv
import io
import json
from collections import defaultdict
from pathlib import Path

from design import compare, voicing
from references import catalog, groups

from . import transfer as t
from .plan import digest, encode, external, table

HOME = t.HOME / "effort"
require = catalog.require
SCREEN = ("bassoon", "electric-guitar", "harmonica", "saxophone", "viola")


def names(rec):
    return "clean" if voicing.gesture(rec["instrument"], rec) == "clean" else "main"


def tiers(rows):
    """Require paired pitches, independent of how many takes each pitch has."""
    pitches = defaultdict(set)
    for r in rows:
        require(r["split"] == "fit" and not r["exclude"], "Unusable effort source")
        if voicing.gesture(r["instrument"], r) in ("main", "clean"):
            pitches[r["touch"]].add(groups.key(r))
    require(
        len(pitches) == 2 and 0.2 <= max(pitches) - min(pitches) < 0.31,
        "Expected two nearby effort levels",
    )
    common = pitches[min(pitches)] & pitches[max(pitches)]
    require(None not in common and len(common) >= 6, "Insufficient paired pitches")
    return sorted(common)


def rows(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))


def experiment(features):
    folder = external(features)
    with compare.player() as send:
        for slug, program, _, chosen in t.selections():
            if slug not in SCREEN:
                continue
            tiers(chosen)
            net = program["instrument"]
            samples = t.precompute(folder, chosen, slug, net["actuator"]["sustain"])
            for train, withheld, labels in t.assignments(slug, net, chosen):
                target = {
                    r["id"]
                    for r in labels
                    if r["port"] is not None and r["technique"] in ("main", "clean")
                }
                if not target:
                    continue
                test = [r for r in withheld if r["id"] in target]
                # Change only the main effort grid. Preserve short bassoon notes.
                surface = t.reduce(slug, train, samples, net["response"], previous=True)
                fit = [
                    samples[r["id"]]
                    for r in train
                    if voicing.gesture(slug, r) in ("main", "clean")
                ]
                surface["gestures"] = [
                    voicing.surface("main", fit, paired=True)
                    if g["name"] == "main"
                    else g
                    for g in surface["gestures"]
                ]
                model = {**program, "instrument": {**net, "response": surface}}
                result = t.measured(send, model, test, folder, (1,))
                for r in labels:
                    if r["id"] not in target:
                        continue
                    score = result.pop((r["id"], 1))
                    require(score["port"] == r["port"], "Position changed")
                    yield {
                        "model": slug,
                        "id": r["id"],
                        "fit_ids_sha256": r["fit_ids_sha256"],
                        **{k: score[k] for k in t.SCORES},
                    }
                require(not result, "Extra effort comparison")


def new_miss(row):
    def miss(tag):
        v = row[tag + "_pitch_cents"]
        return not v or abs(float(v)) > 50

    return miss("current") and not miss("previous")


def assess(entries):
    """A louder group must not hide a regression in a quiet one or vice versa."""
    require(entries, "No observations")
    by_level = defaultdict(list)
    for r in entries:
        t.verify_scores(r)
        by_level[r["technique"], r["touch"]].append(r)
    checks = []
    for (path, touch), sample in sorted(by_level.items()):
        scores = {k: t.score(sample, k)["update"] for k in t.METRICS}
        band = scores["bands_db"]
        misses = sum(new_miss(r) for r in sample)
        accepted = (
            len(sample) >= 5
            and band["improved"] >= band["worse"]
            and band["median_change"] <= 0
            and scores["level_db"]["median_change"] <= 0.15
            and scores["overlap"]["median_change"] >= -0.005
            and not misses
        )
        checks.append(
            dict(
                path=path,
                effort=float(touch),
                pairs=len(sample),
                accepted=accepted,
                new_pitch_misses=misses,
                **scores,
            )
        )
    return {
        "supported": all(r["accepted"] for r in checks)
        and any(r["bands_db"]["improved"] for r in checks),
        "pairs": len(entries),
        "groups": len({r["group"] for r in entries}),
        "efforts": checks,
        **{name: t.score(entries, name) for name in t.METRICS},
    }


def verify(trial, ledger):
    pooled = defaultdict(list)
    selected = defaultdict(list)
    fit = {
        r["id"]: r
        for r in catalog.read()[0]
        if r["split"] == "fit" and not r["exclude"]
    }
    checks = {
        s: tiers([r for r in fit.values() if r["instrument"] == s]) for s in SCREEN
    }
    # A pairing requires the same pitches in each signal path. It cannot be
    # manufactured by using just the softer direct or firmer processed takes.
    electric = "electric-guitar"
    for path in ("main", "clean"):
        source = [
            r for r in fit.values() if r["instrument"] == electric and names(r) == path
        ]
        require(tiers(source) == checks[electric], "Inconsistent pickup pitches")
    candidates = iter(rows(trial))
    for item in rows(ledger):
        s = item["model"]
        if (
            s not in SCREEN
            or not item["port"]
            or item["technique"] not in ("main", "clean")
        ):
            continue
        probe = next(candidates, None)
        require(
            probe
            and all(probe[k] == item[k] for k in ("model", "id", "fit_ids_sha256")),
            "Changed training set or order",
        )
        record = fit[item["id"]]
        require(
            record["instrument"] == s and names(record) == item["technique"],
            "Wrong signal path",
        )
        measured = {**item, "technique": "main"}
        for k in t.SCORES:
            measured["current_" + k] = probe[k]
        pooled[s].append(measured)
        selected[s].append(item)
    require(next(candidates, None) is None, "Unexpected effort comparison")
    results = {}
    for s in SCREEN:
        first = assess(pooled[s])
        second = assess(selected[s])
        keep = s in voicing.PAIRED_EFFORT
        require(first["supported"] == keep, "Effort selection changed")
        if s == "electric-guitar":
            require(
                {r["technique"] for r in selected[s]} == {"main", "clean"}
                and second["supported"],
                "Unsupported signal path",
            )
            require(
                second["bands_db"]["current"] < first["bands_db"]["current"],
                "No benefit from separate paths",
            )
        else:
            for a, b in zip(pooled[s], selected[s], strict=True):
                require(
                    all(
                        a["current_" + k if keep else "previous_" + k]
                        == b["current_" + k]
                        for k in t.SCORES
                    ),
                    "Published scores differ from the chosen calibration",
                )
        results[s] = {
            "paired_midi": checks[s],
            "retained": keep,
            "two_efforts": first,
            "release": second,
        }
    return {
        "previous": t.PLAYER,
        "screen": list(SCREEN),
        "folds_sha256": digest(ledger),
        "trial_sha256": digest(trial),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "results": results,
    }


def check(folder=HOME):
    result = verify(
        (folder / "trial.csv").read_bytes(), (t.HOME / "folds.csv").read_bytes()
    )
    require(
        encode(result) == (folder / "selection.json").read_bytes(),
        "Effort report changed",
    )
    return sorted(k for k, v in result["results"].items() if v["retained"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    folder = HOME
    if args.out or args.features:
        if not args.out or not args.features:
            parser.error(
                "Supply the development cache and a new output directory together"
            )
        folder = external(args.out)
        require(not folder.exists(), "Choose a fresh results directory")
        trial = table(list(experiment(args.features)))
        report = verify(trial, (t.HOME / "folds.csv").read_bytes())
        folder.mkdir(parents=True)
        (folder / "trial.csv").write_bytes(trial)
        (folder / "selection.json").write_bytes(encode(report))
    print(json.dumps(check(folder)))


if __name__ == "__main__":
    main()
