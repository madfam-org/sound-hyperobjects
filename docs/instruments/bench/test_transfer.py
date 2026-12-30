import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import transfer as t


def take(key, name, source="guitar"):
    return {
        "instrument": source,
        "member": name,
        "id": key,
        "touch": 0.6,
        "split": "fit",
        "exclude": False,
    }


def folds(rows, slug="classical-guitar"):
    net = {"response": {"ids": [r["id"] for r in rows]}}
    with patch.object(t.compare, "select", return_value=0):
        return list(t.assignments(slug, net, rows))


class TransferTests(unittest.TestCase):
    def test_gestures_share_a_holdout_and_zero_is_playable(self):
        rows = [take("a", "muted/E3.wav"), take("b", "E3.wav"), take("c", "F3.wav")]
        (training, hidden, labels), other = folds(rows)
        self.assertEqual(training, rows[2:])
        self.assertEqual(hidden, rows[:2])
        self.assertEqual([r["group"] for r in labels], ["midi-052"] * 2)
        self.assertEqual([r["gesture_count"] for r in labels], [0, 1])
        self.assertEqual([r["port"] for r in labels], [0, 0])
        self.assertEqual(labels[0]["fit_ids_sha256"], t.digest(t.encode(["c"])))
        self.assertEqual(other[0], rows[:2])

    def test_drum_microphones_stay_together(self):
        rows = [
            take(str(i), f"{name}.wav", "snare")
            for i, name in enumerate(["Rim_1_close", "Rim_1_far", "Rim_2"])
        ]
        (_, hidden, labels), _ = folds(rows, "drum-kit")
        self.assertEqual(hidden, rows[:2])
        self.assertTrue(all(r["midi"] is None and r["kind"] == "event" for r in labels))

    def test_reject_holdout_leakage(self):
        for key, value in [("exclude", True), ("split", "test"), ("id", "a")]:
            rows = [take("a", "E3.wav"), take("b", "F3.wav")]
            rows[1][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                folds(rows)

    def test_incomplete_previous_player(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "batch.mjs").write_text("// stub")
            with self.assertRaisesRegex(ValueError, "Use the player"):
                t.baseline(Path(folder))

    def test_scores_are_paired_and_groups_are_distinct_per_model(self):
        rows = [
            {
                "model": model,
                "group": "midi-060",
                "base_bands_db": 12,
                "previous_bands_db": 5,
                "current_bands_db": now,
                "base_overlap": 0.7,
                "previous_overlap": 0.8,
                "current_overlap": coverage,
            }
            for model, now, coverage in [
                ("a", 3, 0.91),
                ("a", 6, 0.9),
                ("b", 5, 0.8),
                ("c", 8, 0.75),
            ]
        ]
        score = t.score(rows, "bands_db")
        self.assertEqual(score["calibration"]["improved"], 4)
        self.assertEqual(
            score["update"],
            {
                "improved": 1,
                "worse": 2,
                "ties": 1,
                "median_change": 0.5,
                "groups_improved": 1,
            },
        )
        self.assertEqual(t.score(rows, "overlap")["update"]["improved"], 2)

    def test_no_scores_for_skips_and_no_pitch_for_events(self):
        row = {f"{tag}_{field}": "" for tag in t.TAGS for field in t.SCORES}
        row.update(port="", kind="event")
        t.verify_scores(row)
        with self.assertRaises(ValueError):
            t.verify_scores({**row, "base_overlap": "0"})
        row["port"] = "0"
        for tag in t.TAGS:
            for field in t.METRICS:
                row[f"{tag}_{field}"] = "0"
        t.verify_scores(row)
        for key, value in [
            ("previous_bands_db", "nan"),
            ("base_overlap", "1.01"),
            ("current_pitch_cents", "0"),
            ("current_level_db", ""),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                t.verify_scores({**row, key: value})
