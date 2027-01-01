"""Check every published performance graph without a CAD kernel or recordings.

A local, independent pack export is optional. The builder always compares the
graph to the twin at authoring time. --packs repeats this check for a release.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

from hyperobjects_sound import read_complex
from hyperobjects_sound.graph import compile_program
from hyperobjects_sound.performance import check_geometry
from references.catalog import read, require

from .author import document, manifest, probe
from .catalogue import HERE, ROOT, SOLVERS
from .geometry import _open
from .notes import notes
from .voicing import Library, eligible, gesture, mapping


def verify_response(slug, response, records):
    rows = [
        r
        for r in records
        if r["split"] == "fit" and not r["exclude"] and eligible(slug, r)
    ]
    require(bool(rows) == bool(response), f"{slug}: fit availability")
    if not rows:
        return
    require(response["ids"] == sorted(r["id"] for r in rows), f"{slug}: fit partition")
    require(response["relation"] == mapping(slug)[1], f"{slug}: relationship")
    require(
        Counter(gesture(slug, r) for r in rows)
        == {s["name"]: s["count"] for s in response["gestures"]},
        f"{slug}: articulation counts",
    )


def programs(root=ROOT):
    for slug in sorted(SOLVERS):
        path = Path(root) / slug
        if not path.exists():
            continue
        study = read_complex(path / "project.json")
        data = compile_program(study["graph"])
        require("instrument" in data, f"{slug}: expected a performance graph")
        yield path, study, data


def audit(
    root=ROOT,
    *,
    packs=None,
    cache=None,
    complete=False,
    playback=None,
    player="reference",
):
    records, _ = read()
    library = Library(cache) if cache else None
    found = set()
    seen = set()
    n = Counter()
    for folder, study, data in programs(root):
        slug = folder.name
        found.add(slug)
        net = data["instrument"]
        origin = net["origin"]
        require(slug == origin["slug"] == study["slug"], f"{slug}: model name")
        require(origin["status"] == "unmeasured", f"{slug}: measurement status")
        require(
            origin["repository"] == "https://github.com/madfam-org/solid-hyperobjects",
            f"{slug}: geometry source",
        )
        require(origin["licences"] == ["CERN-OHL-W-2.0"], f"{slug}: geometry terms")
        verify_response(slug, net["response"], records)
        if library:
            fit = library.fit_body(slug, net["actuator"]["sustain"])
            require(fit == net["response"], f"{slug}: fit drift")
        if packs:
            twin, cert, _ = _open(Path(packs) / slug)
            check_geometry(data, twin, cert)
        graph = study["graph"]
        port, sample = probe(net)
        require(document(net, sample) == graph, f"{slug}: probe or graph drift")
        item = manifest(slug, study["name"], net)
        require(
            json.loads((folder / "project.json").read_bytes()) == item,
            f"{slug}: manifest drift",
        )
        text = notes(study["name"], net, port, sample["reference"], records)
        require(
            (folder / "docs/README.md").read_text(encoding="utf-8") == text,
            f"{slug}: source or listening notes changed",
        )
        if playback:
            result = subprocess.run(
                ["node", HERE / "design/playback.mjs", playback, player],
                input=json.dumps(data, allow_nan=False),
                stdout=subprocess.PIPE,
                text=True,
                check=True,
            )
            trials = int(result.stdout)
            count = len(net["ports"])
            expected = 5 * count if playback == "all" else min(count, 3)
            require(trials == expected, f"{slug}: incomplete playback coverage")
            n["renders"] += trials
        seen.update(net["response"].get("ids", []))
        n["gestures"] += len(net["ports"])
        n["elements"] += len(net["systems"])
        n["nodes"] += len(graph["nodes"])
        n[net["response"].get("relation", "model")] += 1
    require(found, f"No physical instruments found in {root}")
    if complete:
        require(found == set(SOLVERS), f"Missing {sorted(set(SOLVERS) - found)}")
    return dict(n, instruments=len(found), unique_fit=len(seen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--packs", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--complete", action="store_true")
    parser.add_argument(
        "--playback", choices=["sample", "all"], help="Exercise the Node player"
    )
    parser.add_argument(
        "--player",
        choices=["reference", "playing"],
        default="reference",
        help="Use the reference response or the shared calibrated gesture layer",
    )
    print(json.dumps(audit(**vars(parser.parse_args())), sort_keys=True))
