"""Plan a session before listening. No pitch search or automatic port selection."""

import csv
import hashlib
import io
import json
from pathlib import Path

from hyperobjects_schemas.generator_output import canonical_json
from hyperobjects_sound import read_complex
from hyperobjects_sound.graph import compile_program

from design.catalogue import HERE, ROOT, SOLVERS
from references.catalog import require

VERSION = 1
# These programs use action or controller numbers. A key number alone
# cannot tell us what pitch a listener should hear in the result.
EVENTS = frozenset(
    {"drum-kit", "gong", "cymbal", "bell", "jaw-harp", "tabla", "tambourine"}
)
SETUP = (
    "specimen",
    "instrument_setup",
    "room",
    "microphones",
    "distance_mm",
    "gain",
    "temperature_c",
    "reference_pitch_hz",
    "source",
    "rights",
)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def encode(doc):
    return (
        json.dumps(doc, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
        + "\n"
    ).encode()


def table(rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def external(path):
    path = Path(path).resolve()
    require(
        ROOT != path and ROOT not in path.parents,
        "Keep measurement files outside the commons",
    )
    return path


def versions():
    """Invalidate a stale schedule after a change to the renderer or analysis."""
    here = Path(__file__).parent
    sources = [
        here / file for file in ("plan.py", "meter.py", "period.py", "session.py")
    ]
    sources += [
        HERE / k
        for k in (
            "design/compare.py",
            "references/measure.py",
            "references/pitch.py",
            "references/groups.py",
        )
    ]
    sources += [p for p in (HERE / "player").glob("*.mjs") if ".test." not in p.name]
    return {str(p.relative_to(HERE)): digest(p.read_bytes()) for p in sorted(sources)}


def instrument(slug):
    require(slug in SOLVERS, "Unknown physical instrument")
    base = ROOT / slug
    study = read_complex(base / "project.json")
    program = compile_program(study["graph"])
    net = program["instrument"]
    origin = net["origin"]
    require(origin["slug"] == slug, "Unexpected assembly")
    nodes = [n for n in study["graph"]["nodes"] if "system" in n.get("params", {})]
    require(len(nodes) == len(net["systems"]), "Element count changed")
    # The graph permits a different serialisation order than its program.
    by_id = {n["id"]: n["params"]["system"] for n in nodes}
    require(
        all(by_id.get(f"element_{i}") == s for i, s in enumerate(net["systems"])),
        "Unresolved element in the graph",
    )
    stamp = {
        "graph_sha256": digest((base / "sound.graph.json").read_bytes()),
        "program_sha256": digest(canonical_json(program) + b"\n"),
        "assembly_commit": origin["commit"],
        "model_sha256": origin["model"],
        "twin_sha256": origin["twin"],
        "status": origin["status"],
        "positions": len(net["ports"]),
    }
    return program, stamp


def points(net, index):
    """Declared elements. Opposed tongues and registers can be muted at runtime."""
    port = net["ports"][index]
    return [net["systems"][i] for i in port["sources"]]


def contact(net, i, air_rise_ms=0):
    slug = net["origin"]["slug"]
    port = net["ports"][i]
    elements = points(net, i)
    # Both published controls have 10 ms steps. For finer bench timings
    # preserve the exact input in the schedule and never send a rounded value.
    air = f"&air={air_rise_ms}" if air_rise_ms and air_rise_ms % 10 == 0 else ""
    return {
        "instrument": slug,
        "port": i,
        "position_en": port["label"]["en"],
        "position_es": port["label"]["es"],
        "gesture": net["actuator"]["kind"],
        "controls": json.dumps(port["controls"], sort_keys=True, separators=(",", ":")),
        "related": " | ".join(
            dict.fromkeys([port["node"], *port["also"], *(s["node"] for s in elements)])
        ),
        "part": port["node"],
        "resonators": " | ".join(e["node"] for e in elements),
        "nodes": " | ".join(f"element_{j}" for j in port["sources"]),
        "element_hz": " | ".join(str(e["hz"]) for e in elements),
        "mode": "event" if slug in EVENTS else "pitched",
        "studio": f"https://app.yantra4d.com/projects?instrument={slug}&port={i}",
        "lab": f"https://vibes-lab.madfam.io/?port={i}{air}#{slug}",
        "practice": f"https://nuit.one/practice/synesthesia?instrument={slug}&port={i}&view=inspect{air}",
    }


def integers(values, limit, first=0):
    return (
        isinstance(values, list)
        and values
        and all(type(i) is int and first <= i < limit for i in values)
        and len(set(values)) == len(values)
    )


def schedule(slugs, ports, efforts, repeats, air_rise_ms=0):
    require(
        isinstance(slugs, list)
        and slugs
        and all(type(s) is str and s in SOLVERS for s in slugs)
        and len(slugs) == len(set(slugs)),
        "Choose distinct instruments",
    )
    require(
        integers(efforts, 101, 1) and len(efforts) <= 5,
        "Choose 1–5 distinct efforts in 1–100",
    )
    require(type(repeats) is int and 1 <= repeats <= 10, "Choose 1–10 repeats")
    require(ports is None or len(slugs) == 1, "Port selection needs one instrument")
    require(
        type(air_rise_ms) is int and 0 <= air_rise_ms <= 2000,
        "Air rise must be 0–2000 ms",
    )
    rows, models = [], {}
    for slug in slugs:
        data, models[slug] = instrument(slug)
        net = data["instrument"]
        n = len(net["ports"])
        require(
            ports is None or integers(ports, n),
            f"{slug} needs distinct ports from 0 to {n - 1}",
        )
        for i in range(n) if ports is None else ports:
            fields = contact(net, i, air_rise_ms)
            if air_rise_ms:
                require(
                    fields["gesture"]
                    in (
                        "bellows",
                        "jet",
                        "flue",
                        "breath",
                        "lip",
                        "single-reed",
                        "double-reed",
                    ),
                    "Air rise needs wind or free reeds",
                )
            for effort in efforts:
                for rep in range(1, repeats + 1):
                    rows.append(
                        {
                            "file": f"{slug}-p{i:03d}-v{effort:03d}-r{rep:02d}.wav",
                            **fields,
                            "effort_percent": effort,
                            "repeat": rep,
                            "air_rise_ms": air_rise_ms,
                        }
                    )
    return {
        "version": VERSION,
        "selection": {
            "slugs": slugs,
            "ports": ports,
            "efforts": efforts,
            "repeats": repeats,
            "air_rise_ms": air_rise_ms,
        },
        "models": models,
        "method_sha256": versions(),
        "schedule_sha256": digest(table(rows)),
    }, rows


def create(folder, slugs, ports, efforts, repeats, air_rise_ms=0):
    root = external(folder)
    plan, rows = schedule(slugs, ports, efforts, repeats, air_rise_ms)
    root.mkdir(parents=True, exist_ok=False)
    (root / "takes").mkdir()
    (root / "plan.json").write_bytes(encode(plan))
    (root / "schedule.csv").write_bytes(table(rows))
    (root / "setup.json").write_bytes(encode(dict.fromkeys(SETUP, "")))
    return len(rows)


def read_plan(folder):
    root = external(folder)
    plan = json.loads((root / "plan.json").read_bytes())
    expected, rows = schedule(**plan["selection"])
    require(
        encode(plan) == encode(expected),
        "Stale plan or different program. Keep this session with its original checkout.",
    )
    require((root / "schedule.csv").read_bytes() == table(rows), "Schedule changed")
    setup = json.loads((root / "setup.json").read_bytes())
    require(
        set(setup) == set(SETUP)
        and all(isinstance(v, str) and len(v) <= 1024 for v in setup.values()),
        "Expected the supplied setup fields as short strings",
    )
    return plan, rows, setup
