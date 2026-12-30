"""Construct the source graph and its compact, backwards-compatible probe."""

from __future__ import annotations

import json
import subprocess

from hyperobjects_sound.graph import compile_program
from hyperobjects_sound.performance import attach, check_geometry

from .catalogue import HERE, ROOT, default_port


def encode(data, pretty=False):
    style = {"indent": 2} if pretty else {"separators": (",", ":")}
    return (
        json.dumps(data, ensure_ascii=False, allow_nan=False, **style) + "\n"
    ).encode()


def probe(net):
    index = default_port(net)
    blob = subprocess.check_output(
        ["node", str(HERE / "player" / "probe.mjs")],
        input=encode({"instrument": net, "port": index}),
    )
    return index, json.loads(blob)


def document(net, sample):
    reference = sample["reference"]
    nodes = [
        {"id": "input", "type": "drive"},
        {"id": "probe", "type": "excite", "inputs": {"drive": "input"}},
        {"id": "tones", "type": "partials", "params": {"modes": sample["modes"]}},
        {
            "id": "response",
            "type": "resonate",
            "inputs": {"excitation": "probe", "modes": "tones"},
        },
        {
            "id": "model",
            "type": "envelope",
            "inputs": {"spectrum": "response"},
            "params": {"attack_ms": sample["attack"]},
        },
    ]
    output = attach(nodes, "model", "input", net, reference)
    settings = {
        "family": "instruments",
        "hz": reference,
        "duration_s": 2.8,
        "end_ratio": 1,
        "noise": 0,
        "pulse_hz": 0,
        "depth": 0,
        "tags": list(
            dict.fromkeys(
                [
                    "physical",
                    net["family"],
                    net["actuator"]["kind"],
                    *sorted({s["law"] for s in net["systems"]}),
                ]
            )
        ),
    }
    return {
        "version": "1.2.0",
        "kernel": "sound",
        "units": "mm",
        "meta": {
            "licence": "MIT",
            "notice": (ROOT / "LICENSE").read_text().strip(),
            "study": settings,
        },
        "nodes": nodes,
        "outputs": {"voice": output},
    }


def compile_instrument(net, twin, cert):
    index, sample = probe(net)
    doc = document(net, sample)
    program = compile_program(doc)
    if program["instrument"] != net:
        raise ValueError("The linked graph changed during compilation")
    check_geometry(program, twin, cert)
    return index, doc


def manifest(slug, name, net):
    r = net["response"]
    basis = "Original physical simulation derived from an unmeasured assembly. "
    if r:
        kind = {
            "direct": "this instrument type",
            "related": "a different instrument",
            "components": "individual components",
        }[r["relation"]]
        basis += (
            f"Response calibration uses {len(r['ids'])} CC0 observations of {kind}. "
        )
    else:
        basis += "Material and excitation properties are model assumptions. "
    basis += "The small probe represents one gesture. See the source graph for the other contacts and spatial modes."
    return {
        "contract": "sound.complex.v1",
        "slug": slug,
        "version": "0.1.0",
        "name": name,
        "licence": "MIT",
        "basis": basis,
        "graph_file": "sound.graph.json",
    }
