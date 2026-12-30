import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import notes


class ComparisonTests(unittest.TestCase):
    def test_credits_counts_exclusions_and_distinct_windows(self):
        found = notes.check()
        self.assertEqual(set(found), {"synthesizer", "baglama", "mandolin"})
        self.assertEqual(sum(r["sources"] for r in found.values()), 42)
        self.assertEqual(sum(r["comparisons"] for r in found.values()), 38)
        self.assertEqual(sum(r["observations"] for r in found.values()), 49)
        self.assertEqual(found["mandolin"]["sources"], 1)
        self.assertEqual(found["mandolin"]["window_ms"], 210)
        self.assertEqual(found["mandolin"]["positions"], 8)
        self.assertTrue(found["mandolin"]["lossy"])
        self.assertEqual(found["baglama"]["unmatched"], 4)
        self.assertEqual(found["baglama"]["pitch_review"], 5)
        self.assertEqual(found["synthesizer"]["clipped"], 2)
        self.assertFalse(found["synthesizer"]["lossy"])
        self.assertEqual(found["synthesizer"]["unmatched"], 5)
        self.assertEqual(set(found["synthesizer"]["paths"]), {"saw", "pulse"})
        self.assertEqual(found["synthesizer"]["window_ms"], 740)
        for r in found.values():
            self.assertEqual(r["positions"], r["comparisons"])
            self.assertEqual(
                r["observations"], r["comparisons"] + r["unmatched"] + r["clipped"]
            )

    def test_fret_lies_between_integer_notes(self):
        program, _ = notes.instrument("baglama")
        p = notes.positions(program["instrument"])
        self.assertEqual((p[46], p[46.5], p[47]), (1, 2, 3))
        self.assertNotIn(44.5, p)
        self.assertNotIn(60.5, p)
        slots = {
            s["note"]: s["key"] for s in notes.sources() if s["instrument"] == "baglama"
        }
        self.assertEqual(slots["B-flat2"], 46.5)
        self.assertEqual(slots["C-sharp3"], 48.5)

    def test_no_automatic_downloads_or_partial_input(self):
        r = notes.sources()[0]
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(notes.subprocess, "check_output") as fetch,
        ):
            with self.assertRaisesRegex(ValueError, "Missing"):
                notes.audio(d, r, False)
            (Path(d) / r["sha256"]).write_bytes(bytes(r["bytes"]))
            with self.assertRaisesRegex(ValueError, "digest"):
                notes.audio(d, r, True)
            fetch.assert_not_called()
        sample = next(s for s in notes.sources() if s["instrument"] == "synthesizer")
        with self.assertRaisesRegex(ValueError, "range"):
            notes.unpack(b"PK", sample)

    def test_rejects_bad_alternate_or_clipped_scored_row(self):
        with (notes.HOME / "measurements.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        r = next(
            row
            for row in rows
            if row["instrument"] == "synthesizer" and row["status"] == "compared"
        )
        for key, value in [
            ("saw_bands_db", "-1"),
            ("pulse_overlap", "nan"),
            ("full_scale", "3"),
            ("saw_model_t90_ms", "inf"),
        ]:
            with (
                self.subTest(key=key),
                patch.dict(r, {key: value}),
                self.assertRaises(ValueError),
            ):
                notes.verify(notes.table(rows))

    def test_segments_do_not_reuse_samples(self):
        scale = next(r for r in notes.sources() if r["instrument"] == "mandolin")
        self.assertEqual(len(list(notes.slots(scale, {}))), 8)
        scale["segments"][1]["start"] = scale["segments"][0]["stop"] - 1
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            list(notes.slots(scale, {}))
