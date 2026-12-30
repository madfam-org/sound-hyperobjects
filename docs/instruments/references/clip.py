"""Read one reviewed CC0 hit from the indexed FSD50K archive."""

import hashlib
import json
import os
import re
import struct
import subprocess
import zipfile
import zlib
from functools import lru_cache
from pathlib import Path

ZENODO = "https://zenodo.org/api/records/4060432/files/"
METADATA = "9a738e032546f9a2c6e3d04566928d04a65fb79b422cc9d78bb781723537bd19"


@lru_cache(maxsize=1)
def metadata():
    import io

    asset = os.environ.get("FSD_METADATA")
    data = (
        Path(asset).read_bytes()
        if asset
        else subprocess.check_output(
            [
                "curl",
                "--silent",
                "--show-error",
                "--fail",
                "--location",
                "--proto",
                "=https",
                "--retry",
                "2",
                "--max-time",
                "60",
                "--max-filesize",
                "7000000",
                ZENODO + "FSD50K.metadata.zip/content",
            ]
        )
    )
    if hashlib.sha256(data).hexdigest() != METADATA:
        raise ValueError("FSD50K metadata digest")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {
            s: json.loads(z.read(f"FSD50K.metadata/{s}_clips_info_FSD50K.json"))
            for s in ["dev", "eval"]
        }


def shot(rec):
    sid, part, name, author = rec["sound"], rec["part"], rec["member"], rec["creator"]
    m = re.fullmatch(r"FSD50K\.(dev|eval)_audio\.(?:zip|z0[1-5])", part)
    if (
        not m
        or rec["revision"] != "4060432"
        or not sid.isdigit()
        or name != f"FSD50K.{m[1]}_audio/{sid}.wav"
        or rec["url"] != f"https://freesound.org/people/{author}/sounds/{sid}/"
    ):
        raise ValueError("FSD50K identity")
    row = metadata()[m[1]][sid]
    if (
        author != row["uploader"]
        or row["license"].replace("http:", "https:")
        != "https://creativecommons.org/publicdomain/zero/1.0/"
    ):
        raise ValueError("FSD50K credit or rights")
    size, start = 30 + len(name) + 28 + rec["compressed_size"], rec["offset"]
    if not (60 < size < 8000000 and 0 <= start < 3221225472):
        raise ValueError("Range bounds")
    block = subprocess.check_output(
        [
            "curl",
            "--silent",
            "--show-error",
            "--fail",
            "--location",
            "--proto",
            "=https",
            "--max-time",
            "60",
            "--max-filesize",
            str(size),
            "--retry",
            "3",
            "--range",
            f"{start}-{start + size - 1}",
            ZENODO + part + "/content",
        ]
    )
    sig, _, flags, method, _, _, crc, clen, ulen, ln, extra = struct.unpack_from(
        "<4s5H3I2H", block
    )
    if (
        len(block) != size
        or sig != b"PK\x03\x04"
        or flags
        or method != 8
        or block[30 : 30 + ln].decode() != name
        or extra != 28
        or clen != rec["compressed_size"]
        or ulen != rec["size"]
        or not 0 < ulen <= 8000000
    ):
        raise ValueError("FSD50K header")
    dec = zlib.decompressobj(-15)
    data = dec.decompress(block[30 + ln + extra :], ulen + 1)
    if not dec.eof or len(data) != ulen or zlib.crc32(data) != crc:
        raise ValueError("FSD50K incomplete audio")
    return data
