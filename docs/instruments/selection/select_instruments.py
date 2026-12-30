"""Recompute the instrument interest panel from fixed, reviewed inputs. Python ≥3.10."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGIONS = {
    "Africa": "SC ZA",
    "Asia": "AZ ID IL IN JP KG KR MN PH SG TH TW",
    "Europe": "AT BE BG CH DE ES FI FR GB IE IT LV NO PL RO SE UA",
    "Latin America": "BR CO GT MX VE",
    "Northern America": "CA US",
    "Oceania": "AU NZ",
}
REGION = {code: area for area, codes in REGIONS.items() for code in codes.split()}
SLUGS = {"guitar": "classical-guitar", "Jew's harp": "jaw-harp", "bağlama": "baglama"}
SEATS = 50


def inputs():
    for row in (ROOT / "inputs.sha256").read_text().splitlines():
        digest, name = row.split()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Incorrect digest for {name}")
    topics = json.loads((ROOT / "topics.json").read_bytes())
    months = json.loads(gzip.decompress((ROOT / "monthly.json.gz").read_bytes()))
    geo = [
        json.loads(line) for line in (ROOT / "sample.jsonl").read_bytes().splitlines()
    ]
    read = set()
    for q, edition, title, counts in months:
        if (q, edition) in read or topics[q]["group"] not in topics or not title:
            raise ValueError(f"Duplicate or unreviewed article at {q} {edition}")
        read.add((q, edition))
        if len(counts) != 24 or any(
            n is not None and (type(n) is not int or n < 0) for n in counts
        ):
            raise ValueError(f"Invalid monthly counts at {q} {edition}")
    if len({x["date"] for x in geo}) != 24 or len(geo) != 24:
        raise ValueError("Incomplete geographical sample")
    return topics, months, geo


def observed(months):
    values = [n for n in months if n is not None]
    if not values:
        return 0
    limit = max(1, 4 * statistics.median(values))
    return sum(min(limit, n) for n in values)


def shares(topics, monthly, interval=slice(None), alternative=False):
    volumes = defaultdict(dict)
    for q, edition, _, counts in monthly:
        v = topics[q]
        group = v.get("alternative", v["group"]) if alternative else v["group"]
        a = volumes[edition]
        a[group] = max(a.get(group, 0), observed(counts[interval]))
    return {
        lang: (sum(a.values()), a) for lang, a in volumes.items() if sum(a.values())
    }


def order(topics, stats, power=0.5, omit=None):
    weighted = []
    for lang, (total, counts) in sorted(stats.items()):
        if lang != omit:
            weighted.append((total**power, total, counts))
    norm = math.fsum(t for t, _, _ in weighted)
    results = {}
    for q in sorted({key for _, _, v in weighted for key in v}):
        score = math.fsum(w * v.get(q, 0) / n for w, n, v in weighted) / norm
        results[q] = round(10000 * score, 6)

    def sort_by(q):
        return -round(results[q], 1), -int(topics[q]["priority"]), -results[q], q

    return {q: results[q] for q in sorted(results, key=sort_by)}


def position(score):
    return {q: i for i, q in enumerate(score, 1)}


def sightings(topics, geo):
    seen = defaultdict(lambda: defaultdict(set))
    for day in geo:
        for code, items in day["counts"].items():
            for q in items:
                seen[topics[q]["group"]][code].add(day["date"])
    return seen


def compare(topics, months, geo):
    stats = shares(topics, months)
    edition_count = len(stats)
    if edition_count != 49:
        raise ValueError("Edition set changed")
    full = order(topics, stats)
    sensitivity = {
        "year_2024": order(topics, shares(topics, months, slice(12))),
        "year_2025": order(topics, shares(topics, months, slice(12, 24))),
        "volume_weight": order(topics, stats, 1),
        "equal_weight": order(topics, stats, 0),
        "without_en": order(topics, stats, omit="en"),
        "broader_groups": order(topics, shares(topics, months, alternative=True)),
    }
    ranks = {label: position(scores) for label, scores in sensitivity.items()}
    seen = sightings(topics, geo)
    robustness = Counter()
    for lang in stats:
        robustness.update(list(order(topics, stats, omit=lang))[:SEATS])
    for i, (q, value) in enumerate(full.items(), 1):
        name = topics[q]["name"]
        counts = [v.get(q, 0) for _, v in stats.values()]
        local = seen[q]
        yield {
            "rank": i,
            "topic": name,
            "representative": SLUGS.get(name, name.replace(" ", "-"))
            if i <= 52
            else "",
            "wikidata": q,
            "share_per_10000": f"{value:.6f}",
            "editions": sum(n > 0 for n in counts),
            "capped_views": round(sum(counts)),
            **{key: ranking.get(q, "grouped") for key, ranking in ranks.items()},
            "in_50_when_one_edition_omitted_of_49": robustness[q],
            "places_seen": len(local),
            "regions_seen": len({REGION[c] for c in local}),
            "country_days": sum(map(len, local.values())),
            "codes": " ".join(sorted(local)),
            "codes_seen_twice": " ".join(
                sorted(c for c, x in local.items() if len(x) >= 2)
            ),
        }


def table(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="replace comparison.csv after reviewing input changes",
    )
    args = parser.parse_args()
    data = inputs()
    rows = list(compare(*data))
    report = table(rows)
    out = ROOT / "comparison.csv"
    if args.write:
        out.write_bytes(report)
    elif report != out.read_bytes():
        raise SystemExit("Evidence and report disagree")
    top = rows[:SEATS]
    for col in (
        "year_2024",
        "year_2025",
        "volume_weight",
        "equal_weight",
        "without_en",
        "broader_groups",
    ):
        print(col, sum(type(r[col]) is int and r[col] <= SEATS for r in top))
    print(
        "all omissions",
        sum(r["in_50_when_one_edition_omitted_of_49"] == 49 for r in top),
    )
    print("country sample", sum(r["places_seen"] > 0 for r in top))
    print(
        "topics",
        len(rows),
        "total score",
        round(sum(float(r["share_per_10000"]) for r in rows), 2),
    )


if __name__ == "__main__":
    main()
