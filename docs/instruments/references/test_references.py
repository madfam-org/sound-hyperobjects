"""Offline rights, partition, integrity and signal checks."""

import io
import json
import unittest
from copy import deepcopy

import numpy as np

from .cache import digest, sums
from .catalog import ROOT, check, read, verify
from .groups import key, reason, take
from .measure import BANDS, RATE, bands, measure, prepare


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.obs = read()
        cls.libraries = json.loads((ROOT / "libraries.json").read_text())["libraries"]

    def test_inventory(self):
        self.assertEqual(len(self.rows), 3479)
        self.assertEqual(set(self.obs), set(sums()))
        self.assertEqual(
            [
                sum(r["split"] == part and not r["exclude"] for r in self.rows)
                for part in ("fit", "test")
            ],
            [2744, 685],
        )
        self.assertEqual(sum(r["exclude"] == "pitch" for r in self.rows), 24)

    def test_rights(self):
        for name in [
            "SFZ/Discord-SFZ-GM-Bank",
            "FSD50K",
            "FreePats/jaw-harp",
            "VCSL",
            "Kanun",
        ]:
            r = next(t for t in self.rows if t["library"] == name)
            for attr, v in [
                ("licence", "CC-BY-4.0"),
                ("revision", "main"),
                ("member", "../x.wav"),
                ("creator", "unknown"),
                ("url", "http://localhost"),
            ]:
                with self.assertRaises(ValueError):
                    check({**r, attr: v}, self.libraries[name])
            if name.startswith("SFZ/"):
                with self.assertRaises(ValueError):
                    check(
                        {
                            **r,
                            **{
                                k: r[k].replace("105-Sitar", "110-Bagpipe")
                                for k in ("member", "url")
                            },
                        },
                        self.libraries[name],
                    )

    def test_no_leakage(self):
        rows = deepcopy(self.rows)
        sides = [
            {(r["instrument"], take(r)) for r in rows if r["split"] == split}
            for split in ("fit", "test")
        ]
        self.assertFalse(sides[0] & sides[1])
        next(r for r in rows if r["split"] == "test")["split"] = "fit"
        with self.assertRaises(ValueError):
            verify(rows, list(self.obs.values()), self.libraries)
        self.assertEqual(
            take({"instrument": "snare", "member": "Snare2-HitNS_v1_rr2_Sum.wav"}),
            take({"instrument": "snare", "member": "Snare2_HitNS_v1_rr2_Mid.wav"}),
        )

    def test_blind_string(self):
        r = next(
            r
            for r in self.rows
            if r["instrument"] == "guitar" and r["member"] == "samples/D4.flac"
        )
        self.assertIsNone(r["midi_hint"])
        self.assertEqual(key(r), 62)
        self.assertEqual(reason(r, 290), "")
        self.assertEqual(reason(r, 270), "pitch")

    def test_cache_integrity(self):
        def blob(value):
            buf = io.BytesIO()
            np.savez(buf, **{str(i): np.array([value * i]) for i in range(18)})
            return digest(buf.getvalue())

        self.assertNotEqual(blob(1), blob(2))

    def test_stiff_series(self):
        from .pitch import estimate, stretch

        t = np.arange(0, 0.89, 1 / 44100)
        for f in (48.04, 132.4, 492.0, 1217.0):
            for b in (0.0, 0.00005, 0.00021, 0.00046, 0.001, 0.002, 0.004):
                with self.subTest(f=f, dispersion=b):
                    x = sum(
                        np.sin(2 * np.pi * stretch(f, b, h) * t) / (h**0.78)
                        for h in range(1, 28)
                        if stretch(f, b, h) < 19800
                    ) * np.exp(-1.1 * t)
                    info = measure(44100, np.column_stack((x, x * 0.85)))
                    pitched = estimate(info, "piano")
                    self.assertAlmostEqual(pitched.f0, f, delta=0.008)
                    self.assertAlmostEqual(pitched.dispersion, b, delta=0.000005)
                    self.assertGreater(pitched.confidence, 0.8)
                    self.assertGreaterEqual(pitched.count, 10)
                    self.assertGreater(len(info["harmonics"]), 10)

    def test_energy_and_antiphase(self):
        t = np.arange(RATE) / RATE
        x = np.cos(2 * np.pi * 440 * t)
        m = measure(RATE, np.column_stack((x, -x)))
        y, info = prepare(RATE, x)
        self.assertAlmostEqual(float(m["f0"]), 440, delta=0.2)
        self.assertGreater(float(m["side"]), 1.28)
        self.assertGreater(info["rms"], 0.6)
        b = bands(x)
        self.assertEqual(len(BANDS), len(b))
        self.assertAlmostEqual(float(np.sum(b**2)), 0.5, places=4)
        self.assertTrue(np.isfinite(y).all())


if __name__ == "__main__":
    unittest.main()
