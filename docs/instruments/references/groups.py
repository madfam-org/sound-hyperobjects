"""Split by playing mechanism and sounding pitch or identifiable take."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from pathlib import Path

# No reliable note label in these libraries. Do not treat a fitted harmonic
# series as independent evidence for their pitch.
EVENTS = frozenset(
    [
        "agogo",
        "bell",
        "bell-hand",
        "bongos",
        "cajon",
        "castanets",
        "clash",
        "conga",
        "cymbal",
        "darbuka",
        "didgeridoo",
        "frame-drum",
        "gong",
        "hi-hat",
        "jaw-harp",
        "kick",
        "maracas",
        "ride",
        "shaker",
        "snare",
        "tabla",
        "tambourine",
        "timpani",
        "tom",
        "tubular-bell",
    ]
)


def anchor(rec):
    """Correct each library's octave convention before the pitch search."""
    key = rec.get("midi_hint")
    if key is None:
        return
    group = rec["group"]
    path = rec["member"]
    if (
        "Man3Open_" in path
        or "/Buzz/" in path
        or rec["instrument"] in ("gong", "tubular-bell")
    ):
        return
    shift = (
        group in (17, 23)
        or "UR1_" in path
        or ("LLVln_" in path and "/spic/" not in path)
        or group == 7
    )
    return key - 12 * shift


def key(rec):
    """Post-measurement target. The Spanish guitar was fitted blind."""
    if rec["instrument"] == "guitar":
        letter, sharp, octave = re.fullmatch(
            r"([A-G])(#?)([0-8])", Path(rec["member"]).stem
        ).groups()
        return 12 * (int(octave) + 1) + "C D EF G A B".index(letter) + len(sharp)
    return anchor(rec)


def take(rec):
    if rec["instrument"] not in EVENTS:
        n = key(rec)
        return None if n is None else f"midi-{n:03d}"
    term = Path(rec["member"]).stem.lower()
    # Share the split across mix positions, common reissues and file extensions.
    term = re.sub(r"(_(?:sum|mid|main|close|far|outrigger))$", "", term)
    return "hit-" + re.sub("[^a-z0-9]", "", term)


def division(rows):
    """Hold out approximately every fifth distinct pitch or take per instrument.

    Sort pitch labels numerically, and name events deterministically. The split
    does not use any pitch fit, spectrum or listening impression.
    """
    groups = defaultdict(set)
    for rec in rows:
        if event := take(rec):
            groups[rec["instrument"]].add(event)
    held = {}
    for inst, items in groups.items():
        ordered = sorted(items)
        count = 0 if len(ordered) < 3 else max(1, round(len(ordered) / 5))
        held[inst] = {
            ordered[math.floor((i + 0.5) * len(ordered) / count)] for i in range(count)
        }
    return {
        r["id"]: (
            "unlabelled"
            if not take(r)
            else "test"
            if take(r) in held[r["instrument"]]
            else "fit"
        )
        for r in rows
    }


def distance(rec, f0):
    if rec["instrument"] in EVENTS or key(rec) is None:
        return
    if f0 <= 0:
        return math.inf
    return 1200 * math.log2(f0 / 440) + 100 * (69 - key(rec))


def reason(rec, f0):
    delta = distance(rec, f0)
    if delta is not None and abs(delta) > 60:
        return "pitch"
    if key(rec) is None and rec["instrument"] not in EVENTS:
        return "unlabelled"
    if "scrape" in rec["member"].lower():
        return "gesture"
    return ""
