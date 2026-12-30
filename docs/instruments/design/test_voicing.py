"""Independent partition, response and spatial provenance checks."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from references import catalog

from .audit import verify_response
from .catalogue import SOLVERS
from .voicing import (
    TIMES,
    Library,
    code,
    eligible,
    feature,
    gesture,
    locations,
    mapping,
    robust,
    surface,
)


class VoicingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = catalog.read()

    def test_partition_is_applied_before_opening_the_cache(self):
        library = Library("missing")
        self.assertEqual(len(library.fit), 2744)
        bad = [r for r in self.rows if r["split"] != "fit" or r["exclude"]]
        for r in bad:
            with self.assertRaisesRegex(ValueError, "fit"):
                feature(r, None, False, True)
        with patch("design.voicing.read_features") as opening:
            self.assertEqual(library.fit_body("theremin", True), {})
            opening.assert_not_called()

    def test_relatives_are_labelled(self):
        self.assertEqual(mapping("banjo"), ({"ganjo"}, "related"))
        self.assertEqual(mapping("drum-kit")[1], "components")
        self.assertEqual(mapping("classical-guitar"), ({"guitar"}, "direct"))
        self.assertFalse(eligible("bell", {"instrument": "bell", "gesture": "jingle"}))
        self.assertFalse(eligible("bell", {"instrument": "bell", "gesture": "cast"}))
        self.assertTrue(eligible("bell", {"instrument": "bell-hand"}))
        self.assertEqual(len(SOLVERS), 62)

    def test_holdout_cannot_appear_in_graph(self):
        row = next(
            t for t in self.rows if t["instrument"] == "guitar" and t["split"] == "test"
        )
        with self.assertRaisesRegex(ValueError, "partition"):
            verify_response("classical-guitar", {"ids": [row["id"]]}, self.rows)

    def test_compound_strokes_and_techniques(self):
        for key, tag in (
            ("ghe", "bass"),
            ("tun", "centre"),
            ("da", "pair"),
            ("na", "ring"),
        ):
            rec = {"instrument": "tabla", "gesture": key, "member": "drum"}
            self.assertEqual(gesture("tabla", rec), tag)
        for file, tag in (
            ("hat_close_1", "pedal"),
            ("hh_open_01", "open"),
            ("hh1", "closed"),
        ):
            rec = {"instrument": "hi-hat", "member": file}
            self.assertEqual(gesture("drum-kit", rec), tag)

    def test_missing_values_are_not_silence(self):
        self.assertEqual(code(np.array([0, -3, -140, np.nan])), [0, 6, 192, 255])
        data = np.array(
            [
                [-1, -96, np.nan],
                [-1, np.nan, np.nan],
                [-1, np.nan, np.nan],
                [-80, -96, np.nan],
            ]
        )
        v = robust(data, np.ones(4) / 4)
        self.assertLess(abs(v[0] + 1), 6)
        self.assertEqual(v[1], -96)
        self.assertTrue(np.isnan(v[2]))
        self.assertEqual(locations(np.ones(20) * 60, 3, 24), [60])

    def test_two_nearby_efforts_survive_the_native_surface(self):
        def take(touch):
            return SimpleNamespace(
                pitch=60,
                touch=touch,
                reliability=1,
                trajectory=np.linspace(0, -10 * touch, len(TIMES)),
                power=np.ones(3) * -12 * touch,
                partials=np.ones(3) * -18 * touch,
                harmonic_mix=np.ones(3) * touch,
            )

        samples = [take(t) for t in (0.3, 0.6) for _ in range(8)]
        pooled = surface("main", samples)
        self.assertEqual(len(pooled["touch"]), 1)
        response = surface("main", samples, paired=True)
        self.assertEqual(response["touch"], [0.3, 0.6])
        self.assertEqual(len(response["anchors"]), 2)
        light, firm = response["anchors"]
        self.assertNotEqual(light["level"], firm["level"])
        self.assertNotEqual(light["bands"], firm["bands"])
        for bad in (samples[:8], samples[:12], [*samples, take(0.95)]):
            with self.assertRaisesRegex(ValueError, "two supported"):
                surface("main", bad, paired=True)

    def test_clean_signal_depends_on_the_credited_source(self):
        row = {
            "instrument": "electric-guitar",
            "member": "clean/E3.wav",
            "library": "FreePats/electric-guitar-FSBS-direct",
        }
        self.assertEqual(gesture("electric-guitar", row), "main")
        row["library"] = "FreePats/electric-guitar-FSBS-clean"
        self.assertEqual(gesture("electric-guitar", row), "clean")
        self.assertEqual(gesture("classical-guitar", row), "main")
