"""Describe the locked update on previously published reserved comparisons.

This module is downstream of the development screen. It cannot select a fit.
Historical and new results share the same source IDs and mechanical controls.
"""

import json
from collections import defaultdict
from pathlib import Path

from design import voicing
from references import catalog

from . import effort, transfer
from .plan import HERE, digest, encode

require = catalog.require
KEYS = ("model", "id", "source", "relation", "port", "midi", "touch", "fit")


def compare(old, new, records, changed):
    require(len(old) == len(new) and old, "Reserved table changed length")
    controls = {}
    pairs = []
    seen = set()
    for former, row in zip(old, new, strict=True):
        require(
            former.keys() == row.keys() and all(former[k] == row[k] for k in KEYS),
            "Changed source, gesture, control or position",
        )
        name = row["model"]
        key = (name, row["id"])
        rec = records[row["id"]]
        require(
            rec["split"] == "test"
            and not rec["exclude"]
            and rec["instrument"] == row["source"],
            "Expected a reserved source",
        )
        path = voicing.gesture(name, rec)
        require(path == row["technique"], "Signal path does not match the credit")
        before = "main" if name == "electric-guitar" and path == "clean" else path
        require(before == former["technique"], "Previous signal path changed")
        same = {**former, "technique": path} == row
        require(name in changed or same, "Unaffected score changed")
        require((*key, row["fit"]) not in seen, "Repeated comparison")
        seen.add((*key, row["fit"]))
        if row["fit"] != "1":
            require(same, "Uncalibrated control changed")
            if row["port"]:
                require(row["fit"] == "0", "Missing control")
                controls[key] = row
            else:
                require(row["fit"] == "", "Comparison without a position")
            continue
        require(key in controls and row["port"], "Missing uncalibrated control")
        base = controls.pop(key)
        if name not in changed:
            continue
        require(
            all(base[k] == row[k] for k in (*KEYS[:-1], "technique")),
            "Control mismatch",
        )
        entry = {k: row[k] for k in KEYS}
        entry.update(technique=path, group="midi-" + row["midi"], kind="pitch")
        for tag, data in zip(transfer.TAGS, (base, former, row), strict=True):
            entry.update({tag + "_" + k: data[k] for k in transfer.SCORES})
        transfer.verify_scores(entry)
        pairs.append(entry)
    require(not controls, "Unpaired controls")
    return pairs


def describe(items):
    return {
        "pairs": len(items),
        "positions": len({(r["model"], r["port"]) for r in items}),
        "new_pitch_misses": sum(effort.new_miss(r) for r in items),
        **{name: transfer.score(items, name) for name in transfer.METRICS},
    }


def report():
    changed = effort.check()
    prior = transfer.previous_pairs()
    current = (HERE / "evaluation/pairs.csv").read_bytes()
    records = {r["id"]: r for r in catalog.read()[0]}
    pairs = compare(effort.rows(prior), effort.rows(current), records, changed)
    groups = defaultdict(list)
    for item in pairs:
        groups[item["model"], item["technique"], item["touch"]].append(item)
    return {
        "prior": transfer.PLAYER,
        "previous_sha256": digest(prior),
        "current_sha256": digest(current),
        "development_sha256": digest((effort.HOME / "selection.json").read_bytes()),
        "method_sha256": digest(Path(__file__).read_bytes()),
        "all_changed_models": describe(pairs),
        "models": {
            s: describe([p for p in pairs if p["model"] == s])
            for s in changed
            if any(p["model"] == s for p in pairs)
        },
        "efforts": [
            {"model": s, "path": p, "effort": float(v), **describe(rows)}
            for (s, p, v), rows in sorted(groups.items())
        ],
    }


def main():
    doc = report()
    require(
        encode(doc) == (effort.HOME / "replay.json").read_bytes(),
        "Reserved replay changed",
    )
    print(json.dumps(doc["all_changed_models"], sort_keys=True))


if __name__ == "__main__":
    main()
