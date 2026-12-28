"""Acceptance checks for the public sound studies. No platform or CAD dependency."""
import json
from pathlib import Path

from hyperobjects_sound import catalog, response


def check():
    root = Path(__file__).resolve().parents[1]
    assert json.loads((root / "graph-waiting.json").read_bytes()) == {"waiting": []}
    sounds = {s["slug"]: s for s in catalog(root)}
    for slug, study in sounds.items():
        assert study["licence"] == "MIT", slug
        meta = study["graph"]["meta"]
        assert meta["licence"] == "MIT"
        assert meta["notice"] == (root / "LICENSE").read_text().strip()
        assert (root / slug / "docs/README.md").is_file(), slug
        length = 650 if study["excitation"]["role"] == "string" else None
        for hz in (1, 82.41, 220, 440, 20000):
            modes = response(study, hz, length)["modes"]
            assert modes[0]["hz"] == hz
            assert all(0 < m["hz"] < 24000 for m in modes)
            assert abs(sum(m["gain"] for m in modes) - 0.9) < 1e-9
    midpoint = response(sounds["finger-pluck"], 220, 224)
    assert [m["hz"] for m in midpoint["modes"]] == [220, 660, 1100, 1540, 1980]
    assert response(sounds["bridge-pluck"], 220, 650) != response(sounds["finger-pluck"], 220, 650)
    assert response(sounds["reed-tine"], 220)["modes"][1]["hz"] == 448.8
    print(f"{len(sounds)} MIT studies checked at five frequencies each")


if __name__ == "__main__":
    check()
