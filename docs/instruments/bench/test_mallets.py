"""Partition and comparison invariants using invented test rows."""

import tempfile
import unittest
from pathlib import Path

from .mallets import baseline, groups_by_pitch, metrics


def strike(key, touch):
    return {
        "group": -1,
        "member": "",
        "midi_hint": key,
        "touch": touch,
        "instrument": "marimba",
        "split": "fit",
        "exclude": "",
    }


class MalletTests(unittest.TestCase):
    def test_pitch_excludes_all_dynamics_and_takes(self):
        quiet, loud, high = strike(60, 0.1), strike(60, 0.9), strike(72, 0.5)
        self.assertEqual(
            list(groups_by_pitch([quiet, loud, high])),
            [([high], [quiet, loud]), ([quiet, loud], [high])],
        )

    def test_excluded_or_reserved_cannot_enter_development(self):
        for change in ({"exclude": "outlier"}, {"split": "reserved"}):
            with self.assertRaises(ValueError):
                list(groups_by_pitch([strike(60, 0.5), {**strike(72, 0.5), **change}]))

    def test_missing_pitch_or_only_one_group(self):
        for key in (None, 60):
            with self.assertRaises(ValueError):
                list(groups_by_pitch([strike(60, 0.5), strike(key, 0.9)]))

    def test_locked_reference_player(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "batch.mjs").write_text("throw new Error()")
            with self.assertRaisesRegex(ValueError, "Use the player"):
                baseline(root)

    def test_paired_counts_and_bounds(self):
        first = {
            "previous_bands_db": 1,
            "current_bands_db": 0.8,
            "previous_level_db": 2,
            "current_level_db": 2,
            "previous_overlap": 0.4,
            "current_overlap": 0.5,
        }
        other = {**first, "current_bands_db": 1.4, "current_overlap": 0.6}
        result = metrics([first, other])
        self.assertEqual(
            [result[k]["improved"] for k in ("bands_db", "level_db", "overlap")],
            [1, 0, 2],
        )
        for k, v in (
            ("current_bands_db", -1),
            ("current_overlap", 1.1),
            ("previous_level_db", "nan"),
        ):
            with self.assertRaises(ValueError):
                metrics([{**first, k: v}])
