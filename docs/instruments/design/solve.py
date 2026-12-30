"""Regenerate a physical instrument in a fresh directory, offline."""

from __future__ import annotations

import argparse
import importlib
import json
import tempfile
from pathlib import Path

from hyperobjects_sound import read_complex
from references.catalog import read

from .author import compile_instrument, encode, manifest
from .catalogue import SOLVERS
from .geometry import Instrument
from .notes import notes
from .voicing import Library


def calculate(part):
    if part.slug not in SOLVERS:
        raise ValueError(f"No physical model for {part.slug}")
    builder = importlib.import_module("." + SOLVERS[part.slug], __package__)
    part.verify()
    network = builder.build(part)
    if network.model is not part:
        raise ValueError("Unrelated assembly")
    return network.resolved()


def generate(destination, part, net, records):
    index, doc = compile_instrument(net, part.twin, part.cert)
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=True)
    k = part.slug
    output = root / k
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    item = manifest(k, part.assembly["name"], net)
    ref = doc["meta"]["study"]["hz"]
    text = notes(item["name"], net, index, ref, records)
    with tempfile.TemporaryDirectory(dir=root) as work:
        staging = Path(work) / k
        (staging / "docs").mkdir(parents=True)
        (staging / "project.json").write_bytes(encode(item, pretty=True))
        (staging / "sound.graph.json").write_bytes(encode(doc))
        (staging / "docs/README.md").write_text(text, encoding="utf-8")
        source = read_complex(staging / "project.json")
        if source["graph"] != doc:
            raise ValueError("Changed graph")
        if output.exists():
            raise FileExistsError(output)
        staging.rename(output)
    return output


def solve(pack, commons, output, cache):
    model = Instrument(pack, commons)
    net = calculate(model)
    records, _ = read()
    if cache:
        net["response"] = Library(cache).fit_body(
            model.slug, net["actuator"]["sustain"]
        )
    else:
        net["response"] = {}
    p = generate(output, model, net, records)
    return {
        "model": model.slug,
        "gestures": len(net["ports"]),
        "elements": len(net["systems"]),
        "relation": net["response"].get("relation", "model"),
        "records": len(net["response"].get("ids", [])),
        "output": str(p),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="analysis twin directory")
    parser.add_argument(
        "--commons", type=Path, required=True, help="solid commons checkout"
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="parent of a new cartridge directory"
    )
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--cache", type=Path, help="verified .npz reference cache")
    options.add_argument(
        "--physics-only", action="store_true", help="omit the optional response fit"
    )
    args = parser.parse_args()
    print(
        json.dumps(solve(args.pack, args.commons, args.out, args.cache), sort_keys=True)
    )
