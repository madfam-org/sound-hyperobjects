"""Fixed-position comparisons on other instruments. Never use these notes for a fit."""

import argparse
import csv
import io
import json
import math
import struct
import subprocess
import zlib
from collections import Counter
from itertools import groupby
from pathlib import Path
from statistics import median

import numpy as np
from scipy.io import wavfile

from bench import meter
from bench.plan import digest, encode, external, instrument, table, versions
from design import compare
from references import measure
from references.catalog import read, require

HOME = Path(__file__).parent / "notes"
LOCK = "61ea773dcd46ce636c363806bd07a5664145d1bc6080adc7f0bba8074a871b97"
COUNTS = {"baglama": 30, "mandolin": 1, "synthesizer": 11}
ARCHIVE = (
    "https://github.com/publicsamples/Moog-Minitaur/releases/download/1.0/Audio.zip.001"
)
METRICS = ("bands_db", "level_db", "overlap")
RESULTS = (*METRICS, "source_t90_ms", "model_t90_ms")
ATTACK = "mandolin"


def sources():
    raw = (HOME / "sources.jsonl").read_bytes()
    require(digest(raw) == LOCK, "Source ledger changed")
    rows = [json.loads(s) for s in raw.splitlines()]
    require(
        Counter(r["instrument"] for r in rows) == COUNTS, "Source population changed"
    )
    original, _ = read()
    for field in ("id", "sha256"):
        seen = {r[field] for r in rows}
        require(
            len(seen) == 42 and seen.isdisjoint(r[field] for r in original),
            "Duplicate or shared training source",
        )
    for r in rows:
        code = r["id"].removeprefix("freesound:")
        page = f"https://freesound.org/people/{r['creator']}/sounds/{code}/"
        require(
            r["licence"] == "CC0-1.0" and r["page"] == page and code.isdecimal(),
            "Unreviewed source",
        )
        if r["instrument"] == "synthesizer":
            require(
                r["download"] == ARCHIVE
                and r["member"].startswith("Audio/MTsawBasic/"),
                "Expected the individual saw samples",
            )
        else:
            require(
                r["download"].startswith(
                    f"https://cdn.freesound.org/previews/{code[:3]}/{code}_"
                )
                and r["download"].endswith("-hq.mp3"),
                "Expected a credited preview",
            )
    return rows


def unpack(block, record):
    """Read one pinned member within the first part of the public archive."""
    require(
        len(block) == record["compressed"] + 512 and block[:4] == b"PK\x03\x04",
        "Wrong archive range",
    )
    n, m = struct.unpack_from("<HH", block, 26)
    start = 30 + n + m
    require(
        start <= 512
        and block[30 : 30 + n].decode() == record["member"]
        and int.from_bytes(block[8:10], "little") == 8,
        "Wrong sample",
    )
    dec = zlib.decompressobj(-15)
    data = dec.decompress(
        block[start : start + record["compressed"]], record["bytes"] + 1
    )
    require(
        dec.eof and not dec.unused_data and zlib.crc32(data) == record["crc32"],
        "Damaged member",
    )
    return data


def audio(cache, r, fetch):
    path = external(cache) / r["sha256"]
    require(
        path.parent == path.resolve().parent and not path.is_symlink(),
        "Use a local file",
    )
    if not path.exists() and fetch:
        args = [
            "curl",
            "--proto",
            "=https",
            "-fsSL",
            "--max-time",
            "90",
            "--retry",
            "2",
            "--max-filesize",
            "1800000",
        ]
        if "offset" in r:
            lo = r["offset"]
            args.extend(["--range", f"{lo}-{lo + r['compressed'] + 511}"])
        data = subprocess.check_output([*args, r["download"]])
        if "offset" in r:
            data = unpack(data, r)
        require(
            len(data) == r["bytes"] and digest(data) == r["sha256"],
            "Changed source audio",
        )
        with path.open("xb") as f:
            f.write(data)
    require(
        path.is_file() and path.stat().st_size == r["bytes"],
        "Missing or changed source",
    )
    data = path.read_bytes()
    require(digest(data) == r["sha256"], "Source digest changed")
    return data


def positions(net):
    # Every intermediate fret has its own physical length even if its nominal
    # integer note also appears elsewhere. Prefer the lowest fret, then port.
    opens = {
        p["controls"]["course"]: p["note"]
        for p in net["ports"]
        if "course" in p["controls"] and p["controls"].get("position") == 0
    }
    candidates = {}
    for i, p in enumerate(net["ports"]):
        c = p["controls"]
        key = p["note"]
        if net["origin"]["slug"] == "baglama":
            key = opens[c["course"]] + c["interval_cents"] / 100
        candidates.setdefault(key, []).append((c.get("position", 0), i))
    return {n: min(choices)[1] for n, choices in candidates.items()}


def slots(r, ports):
    end = 0
    for j, segment in enumerate(r.get("segments", [r]), 1):
        a, b = segment.get("start", 0), segment.get("stop", r["frames"])
        require(end <= a < b <= r["frames"], "Overlapping note windows")
        end = b
        key = segment["key"]
        yield {
            "id": r["id"],
            "sha256": r["sha256"],
            "instrument": r["instrument"],
            "segment": j,
            "start": a,
            "stop": b,
            "key": key,
            "port": ports.get(key),
            "window_ms": 210 if r["instrument"] == ATTACK else 740,
            "effort": 68,
        }


def short(send, net, index, samples, rate):
    # Respect the next attack. Use the same 210 ms analysis and 282 ms
    # minimum support as the struck-bar study, without filling a silent tail.
    ref, info = measure.prepare(rate, samples)
    require(len(ref) >= round(0.282 * measure.RATE), "Incomplete attack")
    raw = send(
        {
            "port": index,
            "settings": {
                "seconds": meter.PERIOD,
                "rate": measure.RATE,
                "velocity": 0.68,
                "live": False,
                "calibration": 1,
            },
        }
    )
    model, _ = measure.prepare(measure.RATE, raw)
    guide = meter.targets(net, index)
    n = min(len(ref) // 240, len(model) // 240, 64)
    spectrum = meter.spectra(ref)
    probe = {
        "instrument": ATTACK,
        "group": -1,
        "member": "",
        "midi_hint": net["ports"][index]["note"],
    }
    errors = compare.metrics(raw, probe, spectrum, duration=0.21)
    out = {
        "onset_ms": round(info["onset"] * 1000, 3),
        "flags": "lossy scale-segment",
        "guide_hz": guide[0],
        "rise_window_ms": n * 5,
        **{k: errors[k] for k in METRICS},
    }
    flags = []
    for name, signal in (("source", ref), ("model", model)):
        detail = meter.tone(signal, guide, "wire")
        detail.update(meter.rise(signal, n))
        out.update({name + "_" + k: v for k, v in detail.items()})
        for method in ("blind", "near"):
            err = detail[method + "_delta_cents"]
            if err is None or abs(err) > 50:
                flags.append(name + "-" + method)
    if abs(out["source_near_level_db"] or 0) > 35:
        flags.append("source-weak")
    out["review"] = " ".join(flags)
    return out


def decode(data, r):
    if r["encoding"] == "MPEG_LAYER_III":
        fs, x = meter.decode(data, mp3=True)
    else:
        import soundfile

        with soundfile.SoundFile(io.BytesIO(data)) as f:
            require(
                (f.format, f.subtype) == ("AIFF", "PCM_24"), "Expected a 24-bit source"
            )
            fs = f.samplerate
            x = f.read(dtype="int32", always_2d=True).astype(float) / 2**31
    require(
        (len(x), x.shape[1], fs) == (r["frames"], r["channels"], r["rate"]),
        "Decoder mismatch",
    )
    require(np.isfinite(x).all(), "Invalid samples")
    return fs, x


def measurements(record, slot, send, net, data):
    fs, x = decode(data, record)
    port = slot["port"]
    section = x[slot["start"] : slot["stop"]]
    pcm = (
        np.asarray([fs, x.shape[1]], dtype="<i8").tobytes()
        + section.astype("<f4").tobytes()
    )
    label = {
        **slot,
        "pcm_sha256": digest(pcm),
        "full_scale": int((abs(section) >= 0.99996).sum()),
    }
    if port is None:
        return {**label, "status": "unmatched"}
    if record["instrument"] == ATTACK:
        require(label["full_scale"] == 0, "Clipped attack")
        return {**label, "status": "compared", **short(send, net, port, section, fs)}
    lossy = record["encoding"] == "MPEG_LAYER_III"
    if not lossy:
        # Wrap the exact left-aligned integer samples for the bench WAV reader.
        wav = io.BytesIO()
        wavfile.write(wav, fs, (x * 2**31).astype(np.int32))
        data = wav.getvalue()
    try:
        meta, mid = meter.acquire(data, mp3=lossy)
    except meter.Unsuitable as error:
        if str(error) != "clipped":
            raise
        return {**label, "status": "clipped"}
    require(meta["pcm_sha256"] == label["pcm_sha256"], "PCM changed")
    result = meter.assess(send, net, port, 0.68, mid)
    if record["instrument"] == "synthesizer":
        # The source is one oscillator. Keep the default two-oscillator
        # comparison as well as both endpoints on exactly the same sources.
        for name, mix in (("saw", 0), ("pulse", 1)):

            def solo(request, balance=mix):
                return send(
                    {
                        **request,
                        "settings": {**request["settings"], "oscillatorMix": balance},
                    }
                )

            alternate = meter.assess(solo, net, port, 0.68, mid)
            result.update({name + "_" + k: alternate[k] for k in RESULTS})

    return {
        **label,
        "status": "compared",
        "onset_ms": meta["onset_ms"],
        "flags": meta["flags"],
        **result,
    }


def groups():
    for name, rows in groupby(sources(), lambda x: x["instrument"]):
        program, stamp = instrument(name)
        ports = positions(program["instrument"])
        yield name, program, stamp, [(r, list(slots(r, ports))) for r in rows]


def measure_all(cache, fetch=False):
    cache = external(cache)
    if fetch:
        cache.mkdir(exist_ok=True, parents=True)
    rows = []
    with compare.player() as send:
        for _, program, _, items in groups():
            send(program)
            for r, notes in items:
                data = audio(cache, r, fetch)
                for slot in notes:
                    rows.append(
                        measurements(r, slot, send, program["instrument"], data)
                    )
    fields = dict.fromkeys(k for r in rows for k in r)
    return table([{**fields, **r} for r in rows])


def describe(rows):
    slug = rows[0]["instrument"]
    scored = [r for r in rows if r["status"] == "compared"]
    paths = {}
    if slug == "synthesizer":
        for name in ("saw", "pulse"):
            paths[name] = {
                k: round(median(float(r[name + "_" + k]) for r in scored), 5)
                for k in RESULTS
            }
    return {
        "paths": paths,
        "sources": len({r["id"] for r in rows}),
        "observations": len(rows),
        "comparisons": len(scored),
        "positions": len({r["port"] for r in scored}),
        "pitch_review": sum(bool(r["review"]) for r in scored),
        "unmatched": sum(r["status"] == "unmatched" for r in rows),
        "clipped": sum(r["status"] == "clipped" for r in rows),
        "window_ms": int(rows[0]["window_ms"]),
        "lossy": slug != "synthesizer",
        "median": {k: round(median(float(r[k]) for r in scored), 5) for k in RESULTS},
    }


def verify(data):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    require(
        len(rows) == len({r["pcm_sha256"] for r in rows}) == 49,
        "Repeated or missing note",
    )
    programs = {}
    slots_expected = []
    for slug, _, stamp, items in groups():
        programs[slug] = stamp
        slots_expected.extend(note for _, notes in items for note in notes)
    for row, slot in zip(rows, slots_expected, strict=True):
        require(
            all(row[k] == ("" if v is None else str(v)) for k, v in slot.items()),
            "Source, timing or port changed",
        )
        if slot["port"] is None:
            require(row["status"] == "unmatched", "Unmatched note marked comparable")
        elif row["status"] == "clipped":
            require(int(row["full_scale"]) >= 3, "Missing clipping evidence")
        else:
            require(
                row["status"] == "compared"
                and 0 <= int(row["full_scale"]) < 3
                and all(
                    math.isfinite(float(row[k])) and float(row[k]) >= 0 for k in RESULTS
                ),
                "Invalid metrics",
            )
            require(
                0 <= float(row["overlap"]) <= 1
                and min(float(row["level_db"]), float(row["bands_db"])) >= 0,
                "Out of bounds",
            )
        if row["status"] != "compared":
            require(all(row[k] == "" for k in RESULTS), "Excluded take carries scores")
        for name in ("saw", "pulse"):
            values = [row[name + "_" + k] for k in RESULTS]
            if slot["instrument"] == "synthesizer" and row["status"] == "compared":
                require(
                    all(math.isfinite(float(n)) and float(n) >= 0 for n in values)
                    and 0 <= float(row[name + "_overlap"]) <= 1
                    and float(row[name + "_source_t90_ms"])
                    == float(row["source_t90_ms"]),
                    "Incorrect oscillator comparison",
                )
            else:
                require(not any(values), "Unexpected oscillator metrics")
    summary = {
        k: describe(list(g)) for k, g in groupby(rows, lambda r: r["instrument"])
    }
    return {
        "source_lock": LOCK,
        "method_sha256": {
            **versions(),
            "bench/notes.py": digest(Path(__file__).read_bytes()),
        },
        "measurements_sha256": digest(data),
        "programs": programs,
        "summary": summary,
    }


def check(folder=HOME):
    report = verify((folder / "measurements.csv").read_bytes())
    require(
        encode(report) == (folder / "snapshot.json").read_bytes(), "Changed note study"
    )
    return report["summary"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    folder = HOME
    if any(vars(args).values()):
        if not (args.cache and args.out):
            cli.error("Supply both --cache and --out")
        folder = external(args.out)
        require(not folder.exists(), "Use a fresh output directory")
        data = measure_all(args.cache, args.fetch)
        report = verify(data)
        folder.mkdir(parents=True)
        (folder / "measurements.csv").write_bytes(data)
        (folder / "snapshot.json").write_bytes(encode(report))
    print(json.dumps(check(folder), indent=2))


if __name__ == "__main__":
    main()
