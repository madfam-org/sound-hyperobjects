"""Update only the instrument list and the total in the root guide."""

import argparse
import csv
import re

from .audit import programs
from .catalogue import HERE, ROOT

OPEN = "<!-- physical:start -->"
CLOSE = "<!-- physical:end -->"
KIND = {
    "direct": "Same instrument type",
    "related": "Related instrument",
    "components": "Component recordings",
    "model": "Model only",
}


def rank():
    with (HERE / "selection/comparison.csv").open(encoding="utf-8") as fp:
        return {
            row["representative"]: int(row["rank"])
            for row in csv.DictReader(fp)
            if int(row["rank"]) <= 50
        }


def listing(root):
    chosen = rank()
    rows = []
    count = 0
    for folder, study, program in programs(root):
        k = folder.name
        n = program["instrument"]
        r = n["response"]
        ports = len(n["ports"])
        count += ports
        name = study["name"]
        number = chosen.get(k)
        relation = KIND[r.get("relation", "model")]
        label = f"{relation} ({len(r['ids'])})" if r else relation
        title = f"[{name['en']} · {name['es']}]({k}/docs/README.md)"
        rows.append(
            ((number or 51, k), f"| {number or '—'} | {title} | {ports} | {label} |")
        )
    howmany = sum(i[0] <= 50 for i, _ in rows)
    return "\n".join(
        [
            OPEN,
            "## Play a physical instrument",
            "",
            (
                "The first instrument provides "
                if len(rows) == 1
                else f"These **{len(rows)} instruments** provide "
            )
            + f"**{count:,} gestures**. "
            + ("It belongs" if len(rows) == 1 else f"{howmany} belong")
            + " to the [selection of 50](docs/instruments/selection/README.md).",
            "A dash marks a companion model. The last column gives the source of the",
            "optional calibration and its number of observations. All builds are unmeasured.",
            "The [player guide](docs/instruments/README.md) explains how to play each contact,",
            "see its motion and compare the spectrum with and without calibration.",
            "Read the [reserved-set replay](docs/instruments/evaluation/README.md)",
            "for the coverage, errors and limitations of each instrument.",
            "Examine [pitch and take omissions](docs/instruments/bench/transfer/README.md),",
            "[mallet decay](docs/instruments/bench/mallets/README.md),",
            "[air rise time](docs/instruments/bench/observations/README.md) and",
            "[a separate test on 146 new strikes](docs/instruments/bench/strikes/README.md).",
            "",
            "| Rank | Instrument · Instrumento | Gestures | Calibration |",
            "| ---: | --- | ---: | --- |",
            *[s for _, s in sorted(rows)],
            CLOSE,
        ]
    )


def update(text, root=ROOT):
    if text.count(OPEN) != 1 or text.count(CLOSE) != 1:
        raise ValueError("Missing or repeated physical table")
    a, b = text.index(OPEN), text.index(CLOSE) + len(CLOSE)
    count = len(list(root.glob("*/sound.graph.json")))
    if count < 1159:
        raise ValueError("Incomplete checkout")
    header, n = re.subn(
        r"\*\*[\d,]+ native graphs\*\*", f"**{count:,} native graphs**", text[:a]
    )
    if n != 1:
        raise ValueError("Missing graph count")
    return header + listing(root) + text[b:]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    path = ROOT / "README.md"
    old = path.read_text(encoding="utf-8")
    new = update(old)
    if parser.parse_args().check:
        if new != old:
            raise SystemExit("Run python -m design.index to update README.md")
    else:
        path.write_text(new, encoding="utf-8")
