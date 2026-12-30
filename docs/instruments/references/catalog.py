"""Verify the pinned selection and statistics without downloading any sounds."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from .groups import division, reason, take

ROOT = Path(__file__).parent
LOCK = "481d0ef9038a839df89971b5cb6701c67e6a16560e5d6b55879739c8cd8fb77e"
JAW = "https://freepats.zenvoid.org/Ethnic/JawHarp/JawHarp-SFZ-20200606.tar.bz2"
JAW_DIGEST = "8f635c9bf279774cd34dd5a336b63a6e652015f3514253f7be53467d67e5b90c"
FREEPATS = (
    "electric-guitar-FSBS-direct",
    "electric-guitar-FSBS-clean",
    "spanish-classical-guitar",
    "ukulele1",
    "electric-bass-YR",
    "button-accordion-HN",
    "bagpipe",
    "ocarina1",
    "world-percussion",
)
SFZ = (
    "cithara-barbarica",
    "ganjo",
    "hungarian_zither",
    "virtuosity_drums",
    "Discord-SFZ-GM-Bank",
)
REPOS = {
    "VCSL": "sgossner/VCSL",
    "VSCO 2 CE": "sgossner/VSCO-2-CE",
    "Kanun": "joetessy/qanun",
}
REPOS.update({"FreePats/" + name: "freepats/" + name for name in FREEPATS})
REPOS.update({"SFZ/" + name: "sfzinstruments/" + name for name in SFZ})


def require(check, msg):
    if not check:
        raise ValueError(msg)


def load(name, digest):
    data = gzip.decompress((ROOT / (name + ".jsonl.gz")).read_bytes())
    require(hashlib.sha256(data).hexdigest() == digest, name + " digest mismatch")
    return [json.loads(line) for line in data.splitlines()]


def check(rec, lib):
    name, revision, path = rec["library"], rec["revision"], rec["member"]
    require(
        rec["licence"] == lib["licence"] == "CC0-1.0"
        and rec["creator"] in lib["credits"]
        and revision == lib["revision"],
        name + " credit",
    )
    require(
        re.fullmatch("[a-f0-9]{40}", rec["id"])
        and re.fullmatch("[a-f0-9]{64}", rec["sha256"]),
        name + " digest",
    )
    require(
        not set(path.split("/")) & {"", ".", ".."}
        and "\\" not in path
        and path.lower().endswith((".wav", ".flac", ".m4a")),
        name + " path",
    )
    require(
        0 < rec["size"] <= 24000000 and 0 < rec["touch"] <= 1, name + " size or touch"
    )
    if name == "FreePats/jaw-harp":
        require(
            revision == JAW_DIGEST
            and rec["url"] == JAW
            and re.fullmatch(r"JawHarp-SFZ-20200606/samples/jaw_harp[0-9]+\.wav", path),
            "jaw harp archive",
        )
    elif name == "FSD50K":
        sid, part = rec["sound"], rec["part"]
        require(
            re.fullmatch("[0-9]+", sid)
            and revision == "4060432"
            and rec["url"]
            == f"https://freesound.org/people/{rec['creator']}/sounds/{sid}/",
            "FSD50K credit",
        )
        m = re.fullmatch(r"FSD50K\.(dev|eval)_audio\.(?:zip|z0[1-5])", part)
        require(
            m
            and path == f"FSD50K.{m[1]}_audio/{sid}.wav"
            and 0 < rec["compressed_size"] < 8000000
            and 0 <= rec["offset"] < 3221225472,
            "FSD50K member",
        )
    else:
        require(
            name in REPOS and re.fullmatch("[a-f0-9]{40}", revision),
            "unpinned git source",
        )
        require(
            rec["url"]
            == "https://github.com/"
            + REPOS[name]
            + "/blob/"
            + revision
            + "/"
            + quote(path, safe="/"),
            "unexpected source URL",
        )
        if name == "SFZ/Discord-SFZ-GM-Bank":
            require(
                re.fullmatch(r"Discord GM/Melodic/105-Sitar/Str[0-9]+\.flac", path),
                "outside the individually dedicated sitar subset",
            )
        if name == "Kanun" or path.endswith(".m4a"):
            require(
                name == "Kanun"
                and re.fullmatch(r"public/samples/qanun/qanun-[A-G]s?[3-6]\.m4a", path),
                "qanun subset",
            )


def verify(rows, readings, libs):
    require(
        len(rows)
        == len(readings)
        == len({r["id"] for r in rows})
        == len({r["sha256"] for r in rows}),
        "duplicate or missing record",
    )
    require(
        sorted(r["id"] for r in rows) == [r["id"] for r in readings],
        "unordered readings",
    )
    require(
        Counter(r["library"] for r in rows) == {k: g["count"] for k, g in libs.items()},
        "library inventory",
    )
    for lib in libs.values():
        require(
            lib["evidence"]
            and all(
                re.fullmatch("[a-f0-9]{64}", e["sha256"])
                and e["url"].startswith("https://")
                for e in lib["evidence"]
            ),
            "licence evidence",
        )
    groups = division(rows)
    events = {}
    for r, q in zip(rows, readings, strict=True):
        check(r, libs[r["library"]])
        require(
            q["id"] == r["id"]
            and groups[r["id"]] == r["split"]
            and reason(r, q["f0"]) == r["exclude"],
            "observation mismatch",
        )
        v = r["instrument"], take(r)
        require(
            events.setdefault(v, r["split"]) == r["split"], "overlap across partitions"
        )


def read():
    data = json.loads((ROOT / "libraries.json").read_text(encoding="utf-8"))
    require(data["sources"] == LOCK, "unreviewed source list")
    records = load("sources", LOCK)
    obs = load("observations", data["observations"])
    verify(records, obs, data["libraries"])
    return records, {r["id"]: r for r in obs}


if __name__ == "__main__":
    records, _ = read()
    print(len(records), "unique CC0 sounds")
    print(dict(Counter(r["exclude"] or r["split"] for r in records)))
