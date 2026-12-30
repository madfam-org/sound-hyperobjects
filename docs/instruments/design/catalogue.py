"""Public identifiers for the independently authored physical instruments."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parents[1]

GROUPS = {
    "strings": """baglama balalaika banjo bass-guitar cello charango cimbalom
    classical-guitar dombra double-bass electric-guitar harp harpsichord
    hurdy-gurdy lute lyre mandolin morin-khuur oud piano qanun shamisen sitar
    ukulele veena viola violin zither""",
    "winds": """bagpipe bassoon clarinet didgeridoo euphonium flute horn oboe
    recorder saxophone trombone trumpet tuba""",
    "pipes": "ocarina pan-flute pipe-organ",
    "reeds": "accordion harmonica reed-organ",
    "bars": "marimba vibraphone glockenspiel xylophone celesta",
    "drums": "tabla timpani",
    "metals": "bell cymbal drum-kit gong tambourine",
    "mouth": "jaw-harp",
    "electronics": "synthesizer theremin",
}
SOLVERS = {k: name for name, names in GROUPS.items() for k in names.split()}

# Operating point for one deliberately small probe. Players can address
# every port through the full graph, including controls with the same pitch.
KEYS = {
    "classical-guitar": 52,
    "piano": 60,
    "flute": 72,
    "violin": 69,
    "viola": 62,
    "cello": 55,
    "double-bass": 43,
    "bass-guitar": 40,
    "electric-guitar": 57,
    "ukulele": 60,
    "glockenspiel": 84,
    "lyre": 60,
    "didgeridoo": 42,
    "tuba": 39,
    "tambourine": 54,
    "sitar": 54,
    "trumpet": 65,
    "theremin": 69,
    "harp": 60,
    "ocarina": 72,
    "harmonica": 60,
    "pipe-organ": 60,
}
PORTS = {
    "gong": 0,
    "tabla": 4,
    "cymbal": 0,
    "bell": 0,
    "drum-kit": 2,
    "jaw-harp": 5,
    "tambourine": 0,
    "hurdy-gurdy": 2,
    "timpani": 5,
}


def default_port(net):
    k = net["origin"]["slug"]
    if k in PORTS:
        return PORTS[k]

    def cost(i):
        p = net["ports"][i]
        s = net["systems"][p["sources"][0]]
        excluded = s["colour"] in ("drone", "buzz", "sympathetic", "pulse")
        return (
            excluded,
            abs(p["note"] - KEYS.get(k, 60)),
            abs(p["controls"].get("position", 0)),
            i,
        )

    return min(range(len(net["ports"])), key=cost)


PEERS = {
    "winds": ("bamboo-flute", "Bamboo flute", "Flauta de bambú"),
    "pipes": ("bamboo-flute", "Bamboo flute", "Flauta de bambú"),
    "metals": ("bronze-bowl", "Bronze bowl", "Cuenco de bronce"),
    "drums": ("frame-drum", "Frame drum", "Tambor de marco"),
    "strings": ("finger-pluck", "Finger pluck", "Pulsación con el dedo"),
    "bars": ("wooden-block", "Woodblock", "Bloque de madera"),
    "mouth": ("reed-tine", "Struck tine", "Lengüeta percutida"),
    "reeds": ("reed-tine", "Struck tine", "Lengüeta percutida"),
    "electronics": ("bronze-bowl", "Bronze bowl", "Cuenco de bronce"),
}


def peer(net):
    if net["family"] == "bowed":
        return ("bowed-string", "Bowed string", "Cuerda frotada")
    return PEERS[SOLVERS[net["origin"]["slug"]]]
