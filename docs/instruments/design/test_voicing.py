"""Independent partition, response and spatial provenance checks."""

import unittest
from unittest.mock import patch

import numpy as np
from references import catalog

from .audit import verify_response
from .catalogue import SOLVERS
from .voicing import (
    Library,
    code,
    eligible,
    feature,
    gesture,
    locations,
    mapping,
    robust,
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
