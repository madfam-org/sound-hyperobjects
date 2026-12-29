"""Acceptance checks for the public sound studies. No platform or CAD dependency."""
import json
from collections import Counter
from pathlib import Path

from hyperobjects_sound import iter_catalog, response

FAMILIES = ("instruments", "nature", "voices", "animals")
RANGES = {
    "hz": (40, 6000),
    "duration_s": (0.2, 4),
    "end_ratio": (0.4, 2.5),
    "noise": (0, 1),
    "pulse_hz": (0, 50),
    "depth": (0, 1),
}


def check_preview(study, notes):
    slug = study["slug"]
    settings = study["graph"]["meta"]["study"]
    assert settings["family"] in FAMILIES, slug
    for key, (low, high) in RANGES.items():
        value = settings[key]
        assert type(value) in (int, float) and low <= value <= high, (slug, key)
    tags = settings["tags"]
    assert isinstance(tags, list) and tags and len(tags) == len(set(tags)), slug
    assert all(isinstance(tag, str) and tag.strip() for tag in tags), slug
    assert (settings["pulse_hz"] > 0) == (settings["depth"] > 0), slug

    # Every default mode stays inside the preview's passband over the entire sweep.
    hz = settings["hz"]
    for drive in (hz, hz * settings["end_ratio"]):
        modes = response({k: v for k, v in study.items() if k != "graph"}, drive)["modes"]
        assert len(modes) == len(study["modes"]), slug
        assert all(20 <= mode["hz"] <= 20000 for mode in modes), slug
    assert f"{hz} Hz" in notes, slug
    return settings["family"]


def check():
    root = Path(__file__).resolve().parents[1]
    assert json.loads((root / "graph-waiting.json").read_bytes()) == {"waiting": []}
    # Each native graph is validated by iter_catalog. Keep the compact modal
    # projection for the repeated frequency probes and the final twin checks.
    sounds = {path.parent.name: None for path in root.glob("*/sound.graph.json")}
    families = Counter()
    spectra = set()
    index = (root / "README.md").read_text()
    directory = (root / "docs/CATALOGUE.md").read_text()
    for study in iter_catalog(root):
        slug = study["slug"]
        sounds[slug] = {k: v for k, v in study.items() if k != "graph"}
        assert study["licence"] == "MIT", slug
        meta = study["graph"]["meta"]
        assert meta["licence"] == "MIT"
        assert meta["notice"] == (root / "LICENSE").read_text().strip()
        notes = (root / slug / "docs/README.md").read_text(encoding="utf-8")
        assert all(name in notes for name in study["name"].values()), slug
        if "provenance" in meta:
            assert f"](../{slug}/docs/README.md)" in directory, slug
        else:
            assert f"]({slug}/docs/README.md)" in index, slug
        if study["excitation"]["role"] == "probe":
            assert study["excitation"]["kind"] == "excite", slug
            families[check_preview(study, notes)] += 1
            assert any(f"](../../{peer}/docs/README.md)" in notes
                       for peer in sounds if peer != slug), f"missing comparison for {slug}"
            spectrum = json.dumps(study["modes"], sort_keys=True)
            assert spectrum not in spectra, f"repeated spectrum at {slug}"
            spectra.add(spectrum)
        else:
            families["instruments"] += 1
        length = 650 if study["excitation"]["role"] == "string" else None
        for hz in (1, 82.41, 220, 440, 20000):
            modes = response(sounds[slug], hz, length)["modes"]
            assert modes[0]["hz"] == hz
            assert all(0 < m["hz"] < 24000 for m in modes)
            assert abs(sum(m["gain"] for m in modes) - 0.9) < 1e-9
    assert all(families[family] >= 8 for family in FAMILIES), families
    assert response(sounds["bronze-bowl"], 232)["modes"][1]["hz"] == 234.552
    midpoint = response(sounds["finger-pluck"], 220, 224)
    assert [m["hz"] for m in midpoint["modes"]] == [220, 660, 1100, 1540, 1980]
    assert response(sounds["bridge-pluck"], 220, 650) != response(sounds["finger-pluck"], 220, 650)
    assert response(sounds["reed-tine"], 220)["modes"][1]["hz"] == 448.8
    print(f"{len(sounds)} MIT studies checked at five frequencies each, {dict(families)}")


if __name__ == "__main__":
    check()
