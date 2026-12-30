"""Leave a sounding pitch or an identified take group out of calibration."""

import argparse
import csv
import gzip
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from bench import mallets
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
from design import compare, voicing
from references import cache, catalog, groups

require = catalog.require
HOME = Path(__file__).parent / "transfer"
METRICS = ("bands_db", "level_db", "overlap")
SCORES = (*METRICS, "pitch_cents", "local_cents")
TAGS = ("base", "previous", "current")
PLAYER = "9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd"
PLAYER_HASH = "78d7c73a8252740b1e756761193a2ace9f02cf4f882a1d08badbe636ffa047c3"


def published(filename, fingerprint):
    """Read one public result table from the preceding release, never its audio."""
    raw = gzip.decompress((HOME / "prior" / filename).read_bytes())
    require(digest(raw) == fingerprint, f"Expected {filename} from {PLAYER}")
    return raw


def previous_folds():
    return published(
        "folds.csv.gz",
        "30b38602523ba9b7c7b757f98e107c35b2ab64d301bdced34a30cee2db34503e",
    )


def previous_pairs():
    return published(
        "pairs.csv.gz",
        "550e3dd273009c38e15c08a1374e5af0826625cebbfd0e0cee6d7fbb6fe3043e",
    )


def stamps():
    code = versions()
    for key in (
        "design/voicing.py",
        "references/cache.py",
        "references/catalog.py",
        "bench/mallets.py",
    ):
        code[key] = digest((HERE / key).read_bytes())
    code["bench/transfer.py"] = digest(Path(__file__).read_bytes())
    return code


def baseline(directory):
    directory = external(directory)
    tree = {}
    for path in directory.glob("*.mjs"):
        if ".test." not in path.name:
            require(not path.is_symlink(), "Use a checked player")
            tree[f"player/{path.name}"] = digest(path.read_bytes())
    require(digest(encode(tree)) == PLAYER_HASH, f"Use the player from {PLAYER}")
    return directory / "batch.mjs"


def assignments(slug, net, selected):
    """Select by immutable labels. Keep entire pitches or take groups together."""
    require(
        set(net["response"]["ids"]) == {r["id"] for r in selected}, "Fit IDs changed"
    )
    kinds = {"event" if r["instrument"] in groups.EVENTS else "pitch" for r in selected}
    require(len(kinds) == 1, "Mixed selection")
    kind = next(iter(kinds))
    for training, test in mallets.groups_by_pitch(selected):
        ids = sorted(r["id"] for r in training)
        group = groups.take(test[0])
        require(
            group
            and all(groups.take(r) == group for r in test)
            and all(groups.take(r) != group for r in training),
            "Leaked group",
        )
        require(
            len(set(ids)) == len(ids)
            and not set(ids).intersection(r["id"] for r in test),
            "Repeated source",
        )
        seed = digest(encode(ids))
        gestures = Counter(voicing.gesture(slug, r) for r in training)
        labels = []
        for rec in test:
            name = voicing.gesture(slug, rec)
            labels.append(
                {
                    "model": slug,
                    "id": rec["id"],
                    "source": rec["instrument"],
                    "relation": voicing.mapping(slug)[1],
                    "kind": kind,
                    "group": group,
                    "port": compare.select(slug, net, rec),
                    "midi": groups.key(rec) if kind == "pitch" else None,
                    "technique": name,
                    "touch": rec["touch"],
                    "fit_count": len(ids),
                    "gesture_count": gestures[name],
                    "fit_ids_sha256": seed,
                }
            )
        yield training, test, labels


def precompute(folder, selected, slug, sustained):
    """Extract each observation separately. No cross-observation statistics here."""
    samples = {}
    for rec in selected:
        name = voicing.gesture(slug, rec)
        with cache.read_features(folder, rec) as data:
            samples[rec["id"]] = voicing.feature(
                rec,
                data,
                sustained and name not in ("pizzicato", "short"),
                rec["instrument"] not in groups.EVENTS,
            )
    return samples


def reduce(slug, training, dataset, template, *, previous=False):
    """Reuse only the fixed time, frequency and gesture grids and local measurements."""
    series = defaultdict(list)
    for rec in training:
        name = voicing.gesture(slug, rec)
        if previous and slug == "electric-guitar" and name == "clean":
            name = "main"
        series[name].append(dataset[rec["id"]])
    ids = sorted(r["id"] for r in training)
    return {
        **template,
        "ids": ids,
        "gestures": [
            voicing.surface(
                k, r, paired=not previous and k in voicing.PAIRED_EFFORT.get(slug, ())
            )
            for k, r in sorted(series.items())
        ],
    }


def selections():
    fit = [r for r in catalog.read()[0] if r["split"] == "fit" and not r["exclude"]]
    for slug in sorted(SOLVERS):
        selected = [r for r in fit if voicing.eligible(slug, r)]
        if selected:
            program, stamp = instrument(slug)
            yield slug, program, stamp, selected


def measured(send, program, items, directory, variants):
    result = {}
    for out in compare.assess(send, program, items, directory, variants=variants):
        if out["port"] is None:
            continue
        key = out["id"], out["fit"]
        require(key not in result, "Duplicate comparison")
        result[key] = out
    return result


def replay(features, previous):
    """Recalculate all eligible matches without access to the reserved partition."""
    path = external(features)
    library = voicing.Library(path)
    with compare.player(batch=baseline(previous)) as before, compare.player() as after:
        for slug, program, _, selected in selections():
            net = program["instrument"]
            sustained = net["actuator"]["sustain"]
            response = net["response"]
            samples = precompute(path, selected, slug, sustained)
            grid = {
                k: response[k]
                for k in ("time_ms", "bands_hz", "track_index", "relation")
            }
            require(
                reduce(slug, selected, samples, grid)
                == library.fit_body(slug, sustained)
                == response,
                "Full response differs from published calibration",
            )
            for training, test, labels in assignments(slug, net, selected):
                old, new = {}, {}
                if any(r["port"] is not None for r in labels):
                    reduced = reduce(slug, training, samples, grid)
                    require(
                        digest(encode(reduced["ids"])) == labels[0]["fit_ids_sha256"],
                        "Wrong inputs",
                    )
                    model = {**program, "instrument": {**net, "response": reduced}}
                    prior = reduce(slug, training, samples, grid, previous=True)
                    require(
                        prior["ids"] == reduced["ids"], "Previous selection changed"
                    )
                    original = {**program, "instrument": {**net, "response": prior}}
                    old = measured(before, original, test, path, (1,))
                    new = measured(after, model, test, path, (0, 1))
                for row in labels:
                    for tag, source, mix in (
                        ("base", new, 0),
                        ("previous", old, 1),
                        ("current", new, 1),
                    ):
                        trial = source.pop((row["id"], mix), {})
                        if row["port"] is not None:
                            require(
                                all(
                                    trial.get(k) == row[k]
                                    for k in (
                                        "model",
                                        "id",
                                        "port",
                                        "touch",
                                        "source",
                                        "technique",
                                    )
                                ),
                                "Gesture changed",
                            )
                        row.update({tag + "_" + k: trial.get(k) for k in SCORES})
                    yield row
                require(not old and not new, "Unexpected comparison")


def score(rows, metric):
    sign = 1 if metric == "overlap" else -1
    values = {tag: [float(r[tag + "_" + metric]) for r in rows] for tag in TAGS}
    out = {k: round(median(v), 6) for k, v in values.items()}
    for test, tag in [("calibration", "base"), ("update", "previous")]:
        change = [
            round(b - a, 6) for a, b in zip(values[tag], values["current"], strict=True)
        ]
        folded = defaultdict(list)
        for row, delta in zip(rows, change, strict=True):
            folded[(row["model"], row["group"])].append(delta)
        out[test] = {
            "improved": sum(sign * d > 0 for d in change),
            "worse": sum(sign * d < 0 for d in change),
            "ties": change.count(0),
            "median_change": round(median(change), 6),
            "groups_improved": sum(sign * median(v) > 0 for v in folded.values()),
        }
    return out


def summary(rows):
    matched = [r for r in rows if r["port"] != ""]
    named = [r for r in matched if r["kind"] == "pitch"]

    def count(items, field):
        return len({(r["model"], r[field]) for r in items})

    result = {
        "observations": len(rows),
        "distinct": len({r["id"] for r in rows}),
        "matched": len(matched),
        "unique_matched": len({r["id"] for r in matched}),
        "groups": count(rows, "group"),
        "matched_groups": count(matched, "group"),
        "positions": count(matched, "port"),
        "pitched": len(named),
        "unseen_gesture": sum(int(r["gesture_count"]) == 0 for r in matched),
    }
    if matched:
        result.update({k: score(matched, k) for k in METRICS})
    if named:
        result["pitch_review"] = {
            tag: sum(
                not r[tag + "_pitch_cents"] or abs(float(r[tag + "_pitch_cents"])) > 50
                for r in named
            )
            for tag in TAGS
        }
    return result


def verify_scores(row):
    for tag in TAGS:
        for field in SCORES:
            value = row[tag + "_" + field]
            if not row["port"]:
                require(value == "", "Score without an exact match")
                continue
            if field not in METRICS:
                if row["kind"] == "event":
                    require(value == "", "Event labelled with pitch score")
                if not value:
                    continue
            require(value and math.isfinite(float(value)), "Missing or invalid value")
            if field in METRICS:
                require(
                    float(value) >= 0 and (field != "overlap" or float(value) <= 1),
                    "Score outside bounds",
                )


def verify(data):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    models = {}
    tests = []
    for slug, program, stamp, selected in selections():
        models[slug] = stamp
        for _, _, labels in assignments(slug, program["instrument"], selected):
            tests.extend(labels)
    require(len(rows) == len(tests), "Incomplete table")
    published_rows = csv.DictReader(io.StringIO(previous_folds().decode("utf-8-sig")))
    for row, expected, earlier in zip(rows, tests, published_rows, strict=True):
        require(
            all(
                earlier[k] == row[k]
                for k in ("model", "id", "port", "group", "touch", "fit_ids_sha256")
            ),
            "Different pitch omission or training material",
        )
        for key in SCORES:
            require(
                earlier["current_" + key] == row["previous_" + key]
                and earlier["base_" + key] == row["base_" + key],
                "Previous release or uncalibrated score changed",
            )
        require(
            all(row[k] == ("" if v is None else str(v)) for k, v in expected.items()),
            "Changed assignment",
        )
        verify_scores(row)
    return {
        "ledger_sha256": catalog.LOCK,
        "features_sha256": cache.INDEX,
        "previous": PLAYER,
        "previous_player_sha256": PLAYER_HASH,
        "method_sha256": stamps(),
        "programs": models,
        "results_sha256": digest(data),
        "all": summary(rows),
        "by_kind": {
            kind: summary([r for r in rows if r["kind"] == kind])
            for kind in ("pitch", "event")
        },
        "models": {
            slug: summary([r for r in rows if r["model"] == slug]) for slug in models
        },
    }


def check(folder=HOME):
    report = verify((folder / "folds.csv").read_bytes())
    require(
        encode(report) == (folder / "snapshot.json").read_bytes(),
        "Unexpected transfer report",
    )
    return report["all"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--features", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    where = HOME
    if any(vars(args).values()):
        if not all(vars(args).values()):
            cli.error("Use --features, --previous and --out together")
        where = external(args.out)
        require(not where.exists(), "Choose a fresh directory")
        data = table(list(replay(args.features, args.previous)))
        report = verify(data)
        where.mkdir(parents=True)
        (where / "folds.csv").write_bytes(data)
        (where / "snapshot.json").write_bytes(encode(report))
    print(json.dumps(check(where), indent=2))


if __name__ == "__main__":
    main()
