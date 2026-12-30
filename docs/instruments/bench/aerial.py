"""Summarise moving theremin effects independently of the instrument and its player."""

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from bench.plan import digest, encode, external, instrument, table
from references import measure, pitch
from references.catalog import read, require

HOME = Path(__file__).parent / "aerial"
LOCK = "d9b76e547830f8dd98ace0204c7f5edad139392f6e8bc2d33f2cc9a12ebc54e0"
REGIONS = dict(zip(range(501042, 501048), (4, 5, 5, 5, 5, 4), strict=True))
RATE = 44100


def sources():
    data = (HOME / "sources.jsonl").read_bytes()
    require(digest(data) == LOCK, "Moving sound sources changed")
    rows = [json.loads(line) for line in data.splitlines()]
    require(len(rows) == len(REGIONS), "Expected six independent files")
    original, _ = read()
    for field in ("id", "sha256"):
        values = {r[field] for r in rows}
        require(
            len(values) == len(rows) and values.isdisjoint(r[field] for r in original),
            "Duplicate or shared training source",
        )
    for row, code in zip(rows, REGIONS, strict=True):
        require(
            row["id"] == f"freesound:{code}"
            and row["licence"] == "CC0-1.0"
            and row["creator"] == "realtheremin"
            and row["page"]
            == f"https://freesound.org/people/realtheremin/sounds/{code}/"
            and row["download"]
            == f"https://cdn.freesound.org/previews/501/{code}_2145723-hq.mp3",
            "Unreviewed recording",
        )
    return rows


def regions(stereo):
    require(
        stereo.ndim == 2 and stereo.shape[1] == 2 and np.isfinite(stereo).all(),
        "Invalid stereo",
    )
    mid = stereo.mean(axis=1)
    block = RATE // 100
    bins = mid[: len(mid) // block * block].reshape(-1, block)
    energy = np.sqrt(np.mean(bins**2, axis=1))
    peak = energy.max(initial=0)
    require(peak > 0, "Empty recording")
    active = np.flatnonzero(energy > 0.01 * peak)
    for section in np.split(active, np.flatnonzero(np.diff(active) >= 200) + 1):
        first, last = int(section[0]), int(section[-1]) + 1
        yield (
            first * 10,
            last * 10,
            resample_poly(mid[first * block : last * block], 160, 147),
            peak,
        )


def summarise(signal, peak, limits):
    points = []
    for i in range(0, len(signal) - 12000, 4800):
        frame = signal[i : i + 12000]
        if np.sqrt(np.mean(frame**2)) < peak * 0.02:
            continue
        hz, amp = measure.peaks(frame)
        if not len(hz):
            continue
        guess = measure.fundamental(hz, amp)[0]
        f0 = pitch.refine(hz, amp, guess, stiff=False).f0
        points.append((f0, hz[0]))
    require(len(points) >= 2, "Insufficient moving tone")
    f, dominant = np.array(points).T
    require(np.isfinite(f).all() and np.all(f > 0), "No finite pitch")
    lo, hi = limits
    low, centre, high = np.percentile(f, [5, 50, 95])
    return {
        "windows": len(f),
        "below": int(np.count_nonzero(f < lo)),
        "above": int(np.count_nonzero(f > hi)),
        "within_50c_of_peak": int(
            np.count_nonzero(np.abs(1200 * np.log2(f / dominant)) <= 50)
        ),
        "p05_hz": round(float(low), 2),
        "median_hz": round(float(centre), 2),
        "p95_hz": round(float(high), 2),
    }


def decode(cache, row, code):
    import soundfile as sf

    path = external(cache / f"{code}.mp3")
    require(
        path.is_file() and path.stat().st_size == row["bytes"], "Incorrect file size"
    )
    blob = path.read_bytes()
    require(digest(blob) == row["sha256"], "Changed MP3 preview")
    with sf.SoundFile(io.BytesIO(blob)) as stream:
        require(
            stream.format == "MP3"
            and stream.channels == 2
            and stream.samplerate == RATE
            and 0 < stream.frames < 180 * RATE,
            "Unexpected preview format",
        )
        return stream.read(dtype="float64", always_2d=True)


def measure_all(cache, limits):
    rows = []
    for source, code in zip(sources(), REGIONS, strict=True):
        for i, (a, b, signal, peak) in enumerate(
            regions(decode(cache, source, code)), start=1
        ):
            rows.append(
                {
                    "id": source["id"],
                    "region": i,
                    "start_ms": a,
                    "stop_ms": b,
                    **summarise(signal, peak, limits),
                }
            )
    return table(rows)


def bounds():
    program, stamp = instrument("theremin")
    rows = program["instrument"]["systems"]
    return (rows[0]["hz"], rows[-1]["hz"]), stamp


def verify(data):
    lohi, stamp = bounds()
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    require(
        Counter(r["id"] for r in rows)
        == {r["id"]: REGIONS[n] for n, r in zip(REGIONS, sources(), strict=True)},
        "Changed region counts",
    )
    totals = Counter()
    last = {}
    for r in rows:
        idx, end = last.get(r["id"], (0, 0))
        start, stop = int(r["start_ms"]), int(r["stop_ms"])
        require(
            int(r["region"]) == idx + 1
            and end <= start < stop <= 180000
            and start % 10 == stop % 10 == 0,
            "Repeated or overlapping span",
        )
        last[r["id"]] = (idx + 1, stop)
        n, below, above, agree = (
            int(r[k]) for k in ("windows", "below", "above", "within_50c_of_peak")
        )
        require(
            2 <= n <= (stop - start) // 100
            and 0 <= below <= n
            and 0 <= above <= n - below
            and 0 <= agree <= n,
            "Inconsistent window counts",
        )
        require(
            0
            < float(r["p05_hz"])
            <= float(r["median_hz"])
            <= float(r["p95_hz"])
            < 24000,
            "Invalid frequency percentiles",
        )
        totals.update(
            windows=n,
            below=below,
            above=above,
            in_range=n - below - above,
            within_50c_of_peak=agree,
        )
    scripts = (Path(__file__), Path(measure.__file__), Path(pitch.__file__))
    return {
        "program": stamp,
        "limits_hz": lohi,
        "sources_sha256": LOCK,
        "method_sha256": {p.name: digest(p.read_bytes()) for p in scripts},
        "regions_sha256": digest(data),
        "summary": {"files": len(last), "regions": len(rows), **totals},
    }


def check(folder=HOME):
    report = verify((folder / "regions.csv").read_bytes())
    require(
        encode(report) == (folder / "snapshot.json").read_bytes(),
        "Moving sound summary changed",
    )
    return report["summary"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    folder = HOME
    if args.cache or args.out:
        if not (args.cache and args.out):
            cli.error("Supply both --cache and --out")
        folder = external(args.out)
        require(not folder.exists(), "Expected a fresh output folder")
        data = measure_all(external(args.cache), bounds()[0])
        report = verify(data)
        folder.mkdir(parents=True)
        (folder / "regions.csv").write_bytes(data)
        (folder / "snapshot.json").write_bytes(encode(report))
    print(json.dumps(check(folder), indent=2))


if __name__ == "__main__":
    main()
