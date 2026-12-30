"""Local, operator-controlled recording sessions. Never persist a waveform in a report."""

from collections import Counter
from itertools import groupby

from design.compare import player
from references.catalog import require

from .meter import MAX_BYTES, Unsuitable, acquire, assess
from .plan import digest, encode, external, instrument, read_plan, table


def inspect(plan, rows, takes):
    """Yield every slot, including missing, duplicate and rejected recordings."""
    require(
        takes.is_dir() and not takes.is_symlink(), "Expected an ordinary takes folder"
    )
    assigned = {r["file"] for r in rows}
    unknown = [
        p
        for p in takes.iterdir()
        if p.suffix.lower() == ".wav" and p.name not in assigned
    ]
    require(not unknown, "Unscheduled WAV in takes. Check the schedule and filenames")
    seen = {}
    with player() as send:
        for slug, group in groupby(rows, key=lambda x: x["instrument"]):
            active = None
            for row in group:
                file = takes / row["file"]
                report = {"file": file.name, "instrument": slug, "port": row["port"]}
                if file.is_symlink() or (file.exists() and not file.is_file()):
                    raise ValueError("Expected ordinary files in takes")
                if not file.exists():
                    yield {**report, "status": "missing"}
                    continue
                try:
                    if file.stat().st_size > MAX_BYTES:
                        raise Unsuitable("size")
                    data = file.read_bytes()
                    report["sha256"] = digest(data)
                    meta, mid = acquire(data)
                    report.update(meta)
                    key = meta["pcm_sha256"]
                    if key in seen:
                        yield {**report, "status": "duplicate", "same_as": seen[key]}
                        continue
                    if active is None:
                        program, stamp = instrument(slug)
                        require(
                            stamp == plan["models"][slug],
                            "Program changed during comparison",
                        )
                        send(program)
                        active = program["instrument"]
                    result = assess(
                        send,
                        active,
                        row["port"],
                        row["effort_percent"] / 100,
                        mid,
                        air_rise_ms=row["air_rise_ms"],
                    )
                except Unsuitable as exc:
                    yield {**report, "status": "rejected", "reason": str(exc)}
                    continue
                seen[key] = file.name
                yield {**report, "status": "compared", **result}


def compare(folder, output):
    root = external(folder)
    dest = external(output)
    require(
        not dest.exists() and not dest.is_symlink(), "Select a fresh report directory"
    )
    plan, rows, setup = read_plan(root)
    results = list(inspect(plan, rows, root / "takes"))
    columns = dict.fromkeys(
        ["file", "instrument", "port", "status", "reason", "same_as"]
        + [k for r in results for k in r],
        "",
    )
    csv = table([{**columns, **r} for r in results])
    summary = {
        "version": plan["version"],
        "purpose": "evaluation-only",
        "specimen_verification": "unverified",
        "plan_sha256": digest(encode(plan)),
        "setup_sha256": digest(encode(setup)),
        "unspecified_setup": [k for k, v in sorted(setup.items()) if not v.strip()],
        "results_sha256": digest(csv),
        "counts": dict(Counter(r["status"] for r in results)),
        "pitch_review": sum(bool(r.get("review")) for r in results),
    }
    dest.mkdir(exist_ok=False, parents=True)
    (dest / "measurements.csv").write_bytes(csv)
    (dest / "summary.json").write_bytes(encode(summary))
    return summary
