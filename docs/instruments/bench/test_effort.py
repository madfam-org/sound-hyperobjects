"""Keep path selection reproducible using only omitted development pitches."""

import unittest
from unittest.mock import patch

from . import effort as e
from . import effort_replay as replay


def paired(notes=6, path="direct"):
    return [
        {
            "instrument": "electric-guitar",
            "library": "FreePats/electric-guitar-FSBS-" + path,
            "member": f"voice/{pitch}.wav",
            "group": 1,
            "split": "fit",
            "exclude": False,
            "midi_hint": pitch,
            "id": f"{path}-{pitch}-{level}",
            "touch": level,
        }
        for pitch in range(52, 52 + notes)
        for level in (0.3, 0.6)
    ]


def scores(takes):
    results = []
    for rec in takes:
        row = {
            "technique": e.names(rec),
            "model": rec["instrument"],
            "id": rec["id"],
            "group": str(rec["midi_hint"]),
            "port": "0",
            "kind": "pitch",
            "touch": str(rec["touch"]),
            "fit_ids_sha256": "consistent",
        }
        for tag in e.t.TAGS:
            for key, score in zip(e.t.SCORES, ("8", "4", "0.8", "0", "0"), strict=True):
                row[tag + "_" + key] = score
        row["current_bands_db"] = "6"
        results.append(row)
    return results


def pooled(rows):
    return [
        {
            "model": r["model"],
            "id": r["id"],
            "fit_ids_sha256": r["fit_ids_sha256"],
            **{k: r["current_" + k] if k != "bands_db" else "7" for k in e.t.SCORES},
        }
        for r in rows
    ]


class EffortTests(unittest.TestCase):
    def test_non_fit_or_excluded_never_eligible(self):
        self.assertEqual(e.tiers(paired()), list(range(52, 58)))
        for changes in ({"split": "test"}, {"exclude": True}):
            with self.assertRaisesRegex(ValueError, "Unusable"):
                e.tiers([*paired(), {**paired()[0], **changes}])

    def test_two_levels_must_overlap_distinct_pitches(self):
        with self.assertRaisesRegex(ValueError, "paired pitches"):
            e.tiers(paired(5) * 5)
        with self.assertRaisesRegex(ValueError, "paired pitches"):
            e.tiers(paired()[:-1])
        with self.assertRaisesRegex(ValueError, "nearby"):
            e.tiers(paired()[::2])
        with self.assertRaisesRegex(ValueError, "nearby"):
            e.tiers([*paired(), {**paired()[0], "touch": 0.9}])

    def test_reject_small_group_invalid_or_missing_pitch(self):
        sample = scores(paired(5))
        self.assertTrue(e.assess(sample)["supported"])
        self.assertFalse(e.assess(sample[1:])["supported"])
        for value in ("", "-50.01", "51"):
            sample[0]["current_pitch_cents"] = value
            self.assertFalse(e.assess(sample)["supported"])
        sample[0]["current_pitch_cents"] = "-50"
        self.assertTrue(e.assess(sample)["supported"])
        for value in ("", "nan", "1.01", "-0.1"):
            sample[0]["current_overlap"] = value
            with self.assertRaises(ValueError):
                e.assess(sample)

    def test_more_takes_cannot_hide_a_path_or_effort_regression(self):
        winners = scores(paired(35))
        clean = scores(paired(6, "clean"))
        self.assertTrue(e.assess(winners + clean)["supported"])
        for key, value in (
            ("bands_db", "8.1"),
            ("level_db", "4.151"),
            ("overlap", "0.794"),
        ):
            rows = [dict(r) for r in clean]
            for row in rows[1::2]:
                row["current_" + key] = value
            score = e.assess(winners + rows)
            self.assertFalse(score["supported"])
            self.assertEqual(len(score["efforts"]), 4)

    def test_paths_share_a_pitch_omission(self):
        takes = paired() + paired(6, "clean")
        net = {"response": {"ids": [r["id"] for r in takes]}}
        with patch.object(e.compare, "select", return_value=0):
            splits = list(e.t.assignments("electric-guitar", net, takes))
        self.assertEqual(len(splits), 6)
        for train, withheld, labels in splits:
            self.assertEqual(len(withheld), 4)
            self.assertEqual(len(train), 20)
            self.assertEqual({r["technique"] for r in labels}, {"main", "clean"})
            self.assertEqual(len({r["fit_ids_sha256"] for r in labels}), 1)
            self.assertFalse(
                {r["midi_hint"] for r in train} & {r["midi_hint"] for r in withheld}
            )

    def test_a_pair_cannot_cross_signal_paths(self):
        takes = paired(7) + paired(7, "clean")[:-1]
        with (
            patch.object(e, "SCREEN", ("electric-guitar",)),
            patch.object(e.catalog, "read", return_value=(takes, None)),
            self.assertRaisesRegex(ValueError, "Inconsistent pickup"),
        ):
            e.verify(b"", b"")

    def test_missing_changed_and_unexpected_trials_are_rejected(self):
        takes = paired() + paired(6, "clean")
        ledger = scores(takes)
        trials = pooled(ledger)
        with (
            patch.object(e, "SCREEN", ("electric-guitar",)),
            patch.object(e.catalog, "read", return_value=(takes, None)),
        ):
            result = e.verify(e.table(trials), e.table(ledger))
            self.assertTrue(result["results"]["electric-guitar"]["retained"])
            for altered in (
                trials[:-1],
                trials[::-1],
                trials + trials[-1:],
                [{**trials[0], "fit_ids_sha256": "changed"}, *trials[1:]],
            ):
                with self.assertRaises(ValueError):
                    e.verify(e.table(altered), e.table(ledger))
            ledger[-1]["technique"] = "main"
            with self.assertRaisesRegex(ValueError, "signal path"):
                e.verify(e.table(trials), e.table(ledger))
            ledger[-1]["technique"] = "clean"
            for row in trials:
                row["bands_db"] = "6"
            with self.assertRaisesRegex(ValueError, "benefit"):
                e.verify(e.table(trials), e.table(ledger))


class RecheckTests(unittest.TestCase):
    def setUp(self):
        rec = {**paired(1, "clean")[0], "split": "test"}
        self.records = {rec["id"]: rec}
        row = {
            "id": rec["id"],
            "source": "electric-guitar",
            "model": "electric-guitar",
            "port": "0",
            "fit": "0",
            "technique": "main",
            "midi": "52",
            "touch": "0.3",
            "relation": "direct",
            "bands_db": "13",
            "level_db": "5",
            "overlap": "0.65",
            "pitch_cents": "0.1",
            "local_cents": "0.02",
        }
        self.before = [row, {**row, "fit": "1", "bands_db": "7"}]
        self.after = [{**v, "technique": "clean"} for v in self.before]
        self.after[1]["bands_db"] = "8"
        self.changed = {"electric-guitar"}

    def run_check(self):
        return replay.compare(self.before, self.after, self.records, self.changed)

    def test_negative_result_is_retained(self):
        report = replay.describe(self.run_check())
        self.assertEqual(report["pairs"], 1)
        self.assertEqual(report["bands_db"]["update"]["worse"], 1)
        self.assertEqual(report["bands_db"]["base"], 13)
        self.assertEqual(report["bands_db"]["previous"], 7)

    def test_unchanged_instruments_controls_and_sources(self):
        self.changed.clear()
        with self.assertRaisesRegex(ValueError, "Unaffected"):
            self.run_check()
        self.changed.add("electric-guitar")
        self.after[0]["bands_db"] = "12"
        with self.assertRaisesRegex(ValueError, "control changed"):
            self.run_check()
        self.after[0]["bands_db"] = "13"
        self.after[1]["port"] = "1"
        with self.assertRaisesRegex(ValueError, "position"):
            self.run_check()
        self.after[1]["port"] = "0"
        self.after[1]["technique"] = "main"
        with self.assertRaisesRegex(ValueError, "Signal path"):
            self.run_check()

    def test_dropped_control_repeated_pair_and_fit_source(self):
        with self.assertRaisesRegex(ValueError, "Repeated"):
            replay.compare(self.before * 2, self.after * 2, self.records, self.changed)
        with self.assertRaisesRegex(ValueError, "control"):
            replay.compare(self.before[1:], self.after[1:], self.records, self.changed)
        for rec in self.records.values():
            rec["split"] = "fit"
        with self.assertRaisesRegex(ValueError, "reserved"):
            self.run_check()
