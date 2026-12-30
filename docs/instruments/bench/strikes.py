"""Paired test on previously unused single impacts. No fitting or source playback."""

import argparse
import csv
import json
import math
import os
import re
import statistics
import time
from collections import Counter
from pathlib import Path

import numpy as np

from design import compare
from references import catalog, clip, measure
from references.catalog import require

from . import mallets, meter, study
from .plan import digest, encode, external, instrument, table, versions

HOME = Path(__file__).parent / "strikes"
RELEASE = "ce2be81b60acb97ae90bb04c00e8508532a0cf8a"
SELECTION = "6bc037e4ef1fafecfd344023c521a3b9d0075d91cfa183c43c2f0872ebe9fa3b"
# Only an exact reproduction of the published table is a replay of this test.
MEASUREMENTS = "2e3dcfdc5138d87c816f620ccdbc86b8bd707a74ff02729cc27ca4750e8fde4a"
PLAYER_TREE = "c4a708c478dc0162062b53b5309644cf47a0200b38818c8454b62fcd57547039"
ORIGINAL_TREE = "7f90e84aca8aabf3447e71490078b7c7e8be9293062829dabc4baacefe6df6f1"
PROTOCOL = "346629a1972335d9082a3b449f43aaeb2541928e8a69da0df0be082089f0a77e"
GROUPS = {
    "atonia": ("vibraphone", 37),
    "Komponist": ("vibraphone", 2),
    "cabled_mess": ("glockenspiel", 46),
    "juancamiloorjuela": ("xylophone", 16),
    "stamperadam": ("xylophone", 33),
    "stomachache": ("marimba", 12),
}
ABSOLUTE = {"atonia", "Komponist"}
WINDOWS = {"early": (0.21, 0.282), "full": (0.74, 0.82)}
PLAYERS = ("previous", "current")


def sources():
    require(
        digest((HOME / "plan.txt").read_bytes()) == PROTOCOL, "Analysis plan changed"
    )
    rows = [json.loads(b) for b in (HOME / "sources.jsonl").read_bytes().splitlines()]
    require(
        digest(json.dumps(rows, indent=1).encode()) == SELECTION, "Selection changed"
    )
    require(
        Counter(r["creator"] for r in rows) == {k: v[1] for k, v in GROUPS.items()},
        "Contributor counts changed",
    )
    previous = catalog.read()[0] + study.sources()
    require(
        not set(GROUPS).intersection(
            r["creator"] for r in previous if r["instrument"] in mallets.MODELS
        ),
        "Previously used session",
    )
    for field in ("sound", "url", "member"):
        unique = {r[field] for r in rows}
        require(
            len(unique) == len(rows)
            and unique.isdisjoint(str(p.get(field)) for p in previous),
            f"Repeated {field}",
        )
    previous_ids = {r["id"] for r in previous}
    for row in rows:
        sid, user = row["sound"], row["creator"]
        require(
            row["library"] == "FSD50K"
            and row["revision"] == "4060432"
            and row["licence"] == "CC0-1.0"
            and sid.isdigit()
            and row["url"] == f"https://freesound.org/people/{user}/sounds/{sid}/"
            and row["member"]
            in [f"FSD50K.{k}_audio/{sid}.wav" for k in ("dev", "eval")],
            "Source credit",
        )
        require("freesound-" + sid not in previous_ids, "Repeated recording")
    return rows


def label(row):
    """Use the contributor's note name and dynamic before inspecting the audio."""
    user = row["creator"]
    title = Path(row["title"]).stem.lower()
    if user == "atonia":
        return int(title), 68
    if user == "Komponist":
        # The description specifies mf. Hard refers to the stick.
        return {"33187": 65, "33188": 71}[row["sound"]], 68
    if user == "stomachache":
        note = re.fullmatch(r"(f-low-|g|a|c#|d#|f-hi-)[12]", title)[1]
        return {"f-low-": 53, "g": 55, "a": 57, "c#": 61, "d#": 63, "f-hi-": 65}[
            note
        ], 68
    note, modifier, octave = re.findall(
        r"(?<![a-z])([a-g])([#b]?)([0-8])(?!\d)", title
    )[0]
    key = (
        "c d ef g a b".index(note)
        + {"": 0, "#": 1, "b": -1}[modifier]
        + 12 * (int(octave) + 1)
    )
    strength = (
        32 if "soft" in title or "low " in title else 84 if "hard" in title else 68
    )
    return key, strength


def pitch(hz):
    return 69 + 12 * math.log2(hz / 440)


def registers(rows):
    """Choose one octave per uncertain set, using only the source peaks."""
    result = {}
    for name in sorted({r["creator"] for r in rows}):
        subset = [r for r in rows if r["creator"] == name]
        delta = [pitch(float(r["strongest_hz"])) - int(r["label_midi"]) for r in subset]
        shift = 0 if name in ABSOLUTE else round(statistics.median(delta) / 12)
        close = sum(abs(d - shift * 12) <= 2 for d in delta)
        result[name] = {
            "octaves": shift,
            "within_two": close,
            "usable": name in ABSOLUTE or close * 2 > len(delta),
        }
    return result


def credit(row, metadata):
    partition = row["member"].split(".")[1].split("_")[0]
    source = metadata[partition][row["sound"]]
    require(
        source["license"].replace("http:", "https:")
        == "https://creativecommons.org/publicdomain/zero/1.0/"
        and source["uploader"] == row["creator"]
        and source["title"] == row["title"],
        "Licence or credit changed",
    )
    if row["creator"] == "Komponist":
        note = {"33187": "F4", "33188": "B4"}[row["sound"]]
        require(
            source["description"].startswith(note + " ")
            and "mf" in source["description"],
            "Description changed",
        )


def fingerprints():
    """Verify the whole player before preparing either end of a comparison."""
    code = versions()
    tree = {k: v for k, v in code.items() if k.startswith("player/")}
    require(
        digest(encode(tree)) == PLAYER_TREE, "Use the player shipped with this replay"
    )
    for source in ("bench/strikes.py", "bench/mallets.py", "references/clip.py"):
        code[source] = digest((HOME.parents[1] / source).read_bytes())
    return code


def receipts(rows):
    ordered = {r["sound"]: r["sha256"] for r in rows}
    require(
        len(ordered) == len(rows) and set(ordered) == {r["sound"] for r in sources()},
        "Missing or duplicate source receipts",
    )
    require(
        len(set(ordered.values())) == len(rows)
        and all(re.fullmatch("[a-f0-9]{64}", h) for h in ordered.values()),
        "Repeated or invalid source receipts",
    )
    return ordered


def fetch(cache):
    """Fetch only individually credited archive members. Resume after interruption."""
    cache = external(cache)
    cache.mkdir(exist_ok=True, parents=True)
    records = receipts(read_rows(HOME))
    previous = time.monotonic()
    metadata = clip.metadata()
    for row in sources():
        credit(row, metadata)
        path = cache / (row["sound"] + ".wav")
        require(not path.is_symlink(), "Use a regular external file")
        if path.exists():
            data = path.read_bytes()
        else:
            time.sleep(max(0, previous + 66 - time.monotonic()))
            data = clip.shot(row)
            previous = time.monotonic()
        require(
            len(data) == row["size"] and digest(data) == records[row["sound"]],
            "Archive member changed",
        )
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)


def decode(path, row, expected):
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size == row["size"],
        "Missing or incomplete source",
    )
    data = path.read_bytes()
    checksum = digest(data)
    require(checksum == expected, "Archive member changed")
    rate, x = meter.decode(data)
    channels = x.shape[1]
    require(
        24000 <= rate <= 192000
        and channels in (1, 2)
        and 0 < len(x) <= rate * meter.MAX_SECONDS,
        "Unsupported source",
    )
    require(
        np.isfinite(x).all() and np.max(np.std(x, axis=0)) > 1e-6, "Invalid impulse"
    )
    peak = float(np.max(np.abs(x)))
    mid, meta = measure.prepare(rate, x)
    strongest = measure.peaks(measure.section(mid, 0.16, 0.32))[0]
    require(len(strongest) and meta["rms"] > 1e-6, "No resolvable onset")
    initial, effort = label(row)
    signature = (
        np.asarray([rate, channels], dtype="<i8").tobytes() + x.astype("<f4").tobytes()
    )
    return {
        "sound": row["sound"],
        "creator": row["creator"],
        "instrument": GROUPS[row["creator"]][0],
        "label_midi": initial,
        "effort": effort,
        "sha256": checksum,
        "pcm_sha256": digest(signature),
        "rate": int(rate),
        "channels": channels,
        "frames": len(x),
        "peak_dbfs": round(20 * math.log10(peak), 5),
        "full_scale_samples": int((np.abs(x) >= 0.99996).sum()),
        "onset_ms": round(1000 * meta["onset"], 4),
        "aligned_frames": len(mid),
        "strongest_hz": round(float(strongest[0]), 6),
    }, mid


def assignment(row, register, net):
    key = int(row["label_midi"]) + 12 * register["octaves"]
    rec = {"instrument": row["instrument"], "midi_hint": key, "member": "", "group": -1}
    i = compare.select(row["instrument"], net, rec) if register["usable"] else None
    diff = round(100 * (pitch(float(row["strongest_hz"])) - key), 4)
    reason = (
        "ambiguous-register"
        if not register["usable"]
        else "outside"
        if i is None
        else "short"
        if not eligible(row, "early")
        else "matched"
    )
    return rec, {
        "midi": key,
        "peak_cents": diff,
        "disagreement": int(abs(diff) > 200),
        "port": i,
        "status": reason,
    }


def eligible(row, window):
    return int(row["aligned_frames"]) >= round(WINDOWS[window][1] * measure.RATE)


def scores(wave, rec, row, features):
    result = {}
    for window, (duration, _) in WINDOWS.items():
        detail = (
            compare.metrics(wave, rec, features, duration=duration)
            if wave is not None and eligible(row, window)
            else {}
        )
        for metric in mallets.METRICS:
            result[window + "_" + metric] = detail.get(metric)
    return result


def replay(cache, previous, records):
    fingerprints()
    old = mallets.baseline(previous)
    cache = external(cache)
    raw = sources()
    # A single metadata check for each source before any audio analysis.
    require(
        os.environ.get("FSD_METADATA"), "Use the verified local FSD50K.metadata.zip"
    )
    metadata = clip.metadata()
    for row in raw:
        credit(row, metadata)
    rows = [
        decode(cache / (r["sound"] + ".wav"), r, records[r["sound"]])[0] for r in raw
    ]
    distinct(rows)
    register = registers(rows)
    with (
        compare.player(batch=old) as before,
        compare.player() as after,
    ):
        for slug in mallets.MODELS:
            program, _ = instrument(slug)
            before(program)
            after(program)
            for row, ref in zip(rows, raw, strict=True):
                if row["instrument"] != slug:
                    continue
                rec, info = assignment(
                    row, register[row["creator"]], program["instrument"]
                )
                row.update(info)
                inputs = None
                if info["status"] == "matched":
                    _, mid = decode(cache / (ref["sound"] + ".wav"), ref, row["sha256"])
                    inputs = meter.spectra(mid)
                settings = {
                    "rate": measure.RATE,
                    "velocity": row["effort"] / 100,
                    "technique": "main",
                    "seconds": 1.12,
                    "calibration": 1,
                }
                for tag, send in zip(PLAYERS, (before, after), strict=True):
                    wave = (
                        send({"port": info["port"], "settings": settings})
                        if inputs is not None
                        else None
                    )
                    row.update(
                        {
                            tag + "_" + k: v
                            for k, v in scores(wave, rec, row, inputs).items()
                        }
                    )
    return rows


def distinct(rows):
    previous = catalog.read()[0] + study.sources()
    with (study.HOME / "measurements.csv").open(encoding="utf-8-sig") as stream:
        pcm = {r["pcm_sha256"] for r in csv.DictReader(stream)}
    for field, used in [
        ("sha256", {r["sha256"] for r in previous}),
        ("pcm_sha256", pcm),
    ]:
        unique = {r[field] for r in rows}
        require(
            len(unique) == len(rows)
            and unique.isdisjoint(used)
            and all(re.fullmatch("[a-f0-9]{64}", s) for s in unique),
            "Repeated or invalid " + field,
        )


def block(rows):
    """Report paired changes even when the two marginal medians move differently."""
    out = {
        "total": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "disagreements": sum(int(r["disagreement"]) for r in rows),
    }
    for window in WINDOWS:
        pairs = [r for r in rows if r["status"] == "matched" and eligible(r, window)]
        stats = {
            "pairs": len(pairs),
            "positions": len({(r["instrument"], int(r["port"])) for r in pairs}),
            "disagreements": sum(int(r["disagreement"]) for r in pairs),
        }
        if pairs:
            stats.update(mallets.metrics(pairs, window + "_"))
            for metric in mallets.METRICS:
                name = "_" + window + "_" + metric
                delta = [
                    float(r["current" + name]) - float(r["previous" + name])
                    for r in pairs
                ]
                stats[metric]["median_change"] = round(statistics.median(delta), 5)
                stats[metric]["ties"] = delta.count(0)
        out[window] = stats
    return out


def read_rows(folder):
    with (folder / "measurements.csv").open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def snapshot(rows, raw):
    distinct(rows)
    register = registers(rows)
    models = {slug: instrument(slug) for slug in mallets.MODELS}
    for ref, r in zip(sources(), rows, strict=True):
        name = r["creator"]
        require(
            (r["sound"], name, r["instrument"])
            == (ref["sound"], ref["creator"], GROUPS[name][0]),
            "Source link changed",
        )
        require(
            label(ref) == (int(r["label_midi"]), int(r["effort"])),
            "Note or effort changed",
        )
        rate = int(r["rate"])
        frames = int(r["frames"])
        expected = math.ceil(min(frames, rate * 11) * measure.RATE / rate) - round(
            float(r["onset_ms"]) * measure.RATE / 1000
        )
        require(
            24000 <= rate <= 192000
            and int(r["channels"]) in (1, 2)
            and 0 < frames <= rate * meter.MAX_SECONDS
            and expected == int(r["aligned_frames"])
            and expected > 0
            and math.isfinite(float(r["peak_dbfs"]))
            and 0 <= int(r["full_scale_samples"]) <= frames * int(r["channels"]),
            "Invalid source timing",
        )
        _, info = assignment(
            r, register[name], models[r["instrument"]][0]["instrument"]
        )
        require(
            all(r[k] == ("" if v is None else str(v)) for k, v in info.items()),
            "Inconsistent assignment",
        )
        for window in WINDOWS:
            used = info["status"] == "matched" and eligible(r, window)
            for key in mallets.METRICS:
                require(
                    all(bool(r[f"{p}_{window}_{key}"]) == used for p in PLAYERS),
                    "Partial or unexpected comparison",
                )
    require(
        digest(raw) == MEASUREMENTS,
        "Unexpected strike results against the locked table",
    )
    return {
        "selection_sha256": SELECTION,
        "plan_sha256": PROTOCOL,
        "metadata_sha256": clip.METADATA,
        "measurements_sha256": digest(raw),
        "previous": mallets.BASE,
        "previous_player_sha256": mallets.BASE_SHA256,
        "original_release": RELEASE,
        "original_player_tree_sha256": ORIGINAL_TREE,
        "original_ledger_sha256": catalog.LOCK,
        "separate_study_sha256": study.LEDGER,
        "code": fingerprints(),
        "current_player_tree_sha256": PLAYER_TREE,
        "receipts_sha256": digest(encode(receipts(rows))),
        "programs": {s: m[1] for s, m in models.items()},
        "registers": register,
        "all": block(rows),
        "instruments": {
            k: block([r for r in rows if r["instrument"] == k]) for k in mallets.MODELS
        },
        "contributors": {
            k: block([r for r in rows if r["creator"] == k]) for k in GROUPS
        },
    }


def check(folder=HOME):
    raw = (folder / "measurements.csv").read_bytes()
    rows = read_rows(folder)
    summary = snapshot(rows, raw)
    require(
        encode(summary) == (folder / "snapshot.json").read_bytes(),
        "Unexpected strike results or player",
    )
    return summary["all"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="external directory of the selected WAVs"
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="populate the external cache from the reviewed archive",
    )
    parser.add_argument(
        "--previous", type=Path, help="external copy of the previous player"
    )
    parser.add_argument(
        "--out", type=Path, help="new external directory for a paired replay"
    )
    args = parser.parse_args()
    if (
        (args.fetch and not args.cache)
        or (args.out and not (args.previous and args.cache))
        or (args.previous and not args.out)
        or (args.cache and not (args.out or args.fetch))
    ):
        parser.error("Use --cache with --fetch or with both --previous and --out")
    if args.fetch:
        check()
        fetch(args.cache)
    folder = HOME
    if args.out:
        folder = external(args.out)
        require(not folder.exists(), "Use a new result directory")
        raw = table(replay(args.cache, args.previous, receipts(read_rows(HOME))))
        folder.mkdir(parents=True)
        (folder / "measurements.csv").write_bytes(raw)
        (folder / "snapshot.json").write_bytes(encode(snapshot(read_rows(folder), raw)))
    print(json.dumps(check(folder), indent=2))


if __name__ == "__main__":
    main()
