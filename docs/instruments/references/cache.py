"""Exact feature cache identity independent of ZIP compression and timestamps."""

from __future__ import annotations

import hashlib
import io
import zipfile
from contextlib import contextmanager
from functools import lru_cache

import numpy as np

from .catalog import ROOT, require

INDEX = "1d974babe210d8af5b83a9efc1d98a72527ff3b871b4bdd113d2b78d6b505da6"


@lru_cache(maxsize=1)
def sums():
    text = (ROOT / "features.sha256").read_bytes()
    require(hashlib.sha256(text).hexdigest() == INDEX, "feature inventory mismatch")
    return dict(line.split()[::-1] for line in text.decode("ascii").splitlines())


def digest(data):
    with zipfile.ZipFile(io.BytesIO(data)) as f:
        require(
            len(f.filelist) == 18 and sum(v.file_size for v in f.filelist) <= 500000,
            "invalid feature archive",
        )
        h = hashlib.sha256()
        for name in sorted(f.namelist()):
            h.update(name.encode("ascii") + b"\0")
            h.update(f.read(name))
        return h.hexdigest()


@contextmanager
def read_features(cache, rec, review=False):
    raw = (cache / (rec["id"] + ".npz")).read_bytes()
    found = digest(raw)
    if sums().get(rec["id"]) != found:
        require(review, "noncanonical measurement")
        print(rec["id"], "numerical drift, review", found)
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        require(str(data["sha256"]) == rec["sha256"], "source SHA-256 mismatch")
        yield data
