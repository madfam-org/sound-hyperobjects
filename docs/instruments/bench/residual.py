"""Record the same residual trial for all pitched development fits except bars."""

import argparse
import csv
import io
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from design import compare

from . import transfer as t
from .plan import HERE, digest, encode, external, table, versions

PILOT = {"bassoon", "saxophone"}
CONTROLS = {"clarinet", "oboe", "bagpipe"}
PREVIOUS = "bd794dd834255165bbd8c8c4c98d79ffcb824f1aeff318c65f25b75dc6b25124"
HISTORICAL_PLAYER = "ce2be81b60acb97ae90bb04c00e8508532a0cf8a"
HOME = t.HOME / "residual"
require = t.require


def trial_player(folder):
    """In an external copy only, try the one rule on every eligible development fit."""
    paths = versions()
    condition = b"fit && coherentFits.has(voice.net.origin?.slug)"
    for name, expected in paths.items():
        if not name.startswith("player/"):
            continue
        contents = (HERE / name).read_bytes()
        require(digest(contents) == expected, "Player changed")
        if name == "player/noise.mjs":
            require(contents.count(condition) == 1, "Expected a single model filter")
            contents = contents.replace(condition, b"fit")
        (folder / Path(name).name).write_bytes(contents)
    return folder / "batch.mjs"


def trial(features):
    features = external(features)
    with (
        tempfile.TemporaryDirectory() as folder,
        compare.player(batch=trial_player(external(folder))) as send,
    ):
        for slug, program, _, selected in t.selections():
            if slug in t.mallets.MODELS or selected[0]["instrument"] in t.groups.EVENTS:
                continue
            net = program["instrument"]
            samples = t.precompute(features, selected, slug, net["actuator"]["sustain"])
            for training, test, labels in t.assignments(slug, net, selected):
                if not any(r["port"] is not None for r in labels):
                    continue
                response = t.reduce(
                    slug, training, samples, net["response"], previous=True
                )
                model = {**program, "instrument": {**net, "response": response}}
                results = t.measured(send, model, test, features, (1,))
                for r in labels:
                    if r["port"] is not None:
                        scored = results.pop((r["id"], 1))
                        require(scored["port"] == r["port"], "Position mismatch")
                        yield short(scored)
                require(not results, "Extra trial")


def short(row):
    return {k: row.get(k) for k in ("model", "id", *t.SCORES)}


def read(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def matched(data):
    return [r for r in read(data) if r["port"] and r["fit"] == "1"]


def miss(row, tag):
    value = row[tag + "_pitch_cents"]
    return not value or abs(float(value)) > 50


def assessment(items, development):
    """Development uses paired changes. The prior reserve uses differences of medians."""
    count = len(items)
    pitches = len({r["midi"] for r in items})
    new = sum(miss(r, "current") and not miss(r, "previous") for r in items)
    scores = {k: t.score(items, k) for k in t.METRICS}
    bands = scores["bands_db"]["update"]

    def change(k):
        score = scores[k]
        if development:
            return score["update"]["median_change"]
        return round(score["current"] - score["previous"], 6)

    if development:
        rules = {
            "direct": all(r["relation"] == "direct" for r in items),
            "pairs": count >= 20,
            "pitches": pitches >= 4,
            "bands": bands["improved"] * 5 >= 4 * count,
            "groups": bands["groups_improved"] * 4 >= 3 * pitches,
            "change": change("bands_db") <= -0.5,
            "level": change("level_db") <= 0.15,
        }
    else:
        rules = {
            "pairs": count >= 4,
            "pitches": pitches >= 2,
            "bands": bands["improved"] * 2 > count,
            "change": change("bands_db") < 0,
            "level": change("level_db") <= 0.25,
        }
    rules.update(overlap=change("overlap") >= -0.005, pitch=new == 0)
    return {
        "pairs": count,
        "pitches": pitches,
        "new_pitch_misses": new,
        "failed": [name for name, value in rules.items() if not value],
        **{
            k: {
                name: v
                for name, v in score.items()
                if name not in ("calibration", "base")
            }
            for k, score in scores.items()
        },
    }


def join(rows, values, *, development):
    by_model = defaultdict(list)
    for a, b in zip(rows, read(values), strict=True):
        require(
            a["id"] == b["id"] and a["model"] == b["model"], "Different observations"
        )
        row = {**a, "kind": "pitch", "group": a["midi"]}
        for k in t.SCORES:
            if development:
                row["current_" + k] = b[k]
            else:
                row["previous_" + k] = b[k]
                row["current_" + k] = row["base_" + k] = a[k]
        t.verify_scores(row)
        by_model[a["model"]].append(row)
    return {s: assessment(v, development) for s, v in by_model.items()}


def selected(rows, probe):
    items = [
        r
        for r in rows
        if r["port"] and r["kind"] == "pitch" and r["model"] not in t.mallets.MODELS
    ]
    results = join(items, probe, development=True)
    require(PILOT | CONTROLS <= results.keys(), "Pilot groups missing")
    eligible = {s for s, v in results.items() if not v["failed"] and s not in CONTROLS}
    for r, b in zip(items, read(probe), strict=True):
        # Every qualifying model passed the second check in this release.
        require(
            all(
                r["current_" + k]
                == (b[k] if r["model"] in eligible else r["previous_" + k])
                for k in t.SCORES
            ),
            "Released score disagrees with the selection",
        )
    return results, eligible


def verify(probe, prior):
    # Recheck the exact experiment as released, before the later change
    # to the effort grid. Both archived tables are pinned by SHA-256.
    data = t.previous_folds()
    reserved = t.previous_pairs()
    development, eligible = selected(read(data), probe)
    items = [r for r in matched(reserved) if r["model"] in eligible]
    repeated = join(items, prior, development=False)
    require(
        set(repeated) == eligible and all(not v["failed"] for v in repeated.values()),
        "Release does not meet reserved checks",
    )
    return {
        "previous": HISTORICAL_PLAYER,
        "previous_pairs_sha256": PREVIOUS,
        "reserved_pairs_sha256": digest(reserved),
        "folds_sha256": digest(data),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "trial_sha256": digest(probe),
        "prior_sha256": digest(prior),
        "pilot": sorted(PILOT),
        "controls": sorted(CONTROLS),
        "development": development,
        "recheck": repeated,
    }


def check(folder=HOME):
    verified = verify(
        (folder / "trial.csv").read_bytes(), (folder / "prior.csv").read_bytes()
    )
    require(
        encode(verified) == (folder / "selection.json").read_bytes(),
        "Selection changed",
    )
    return sorted(verified["recheck"])


def publish(probe, previous, where):
    require(
        digest(previous) == PREVIOUS,
        f"Use evaluation/pairs.csv from {HISTORICAL_PLAYER}",
    )
    _, eligible = selected(read(t.previous_folds()), probe)
    prior = table([short(r) for r in matched(previous) if r["model"] in eligible])
    snapshot = verify(probe, prior)
    where.mkdir(parents=True)
    (where / "trial.csv").write_bytes(probe)
    (where / "prior.csv").write_bytes(prior)
    (where / "selection.json").write_bytes(encode(snapshot))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--features", type=Path)
    cli.add_argument("--previous-pairs", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    where = HOME
    if any(vars(args).values()):
        if not all(vars(args).values()):
            cli.error("Supply --features, --previous-pairs and --out together")
        where = external(args.out)
        require(not where.exists(), "Choose a fresh directory")
        publish(
            table(list(trial(args.features))),
            external(args.previous_pairs).read_bytes(),
            where,
        )
    print(json.dumps(check(where), indent=2))


if __name__ == "__main__":
    main()
