"""Boundaries between development, the renderer and the published replay."""

import unittest
from unittest.mock import Mock

import numpy as np

from . import balance, balance_fit


def rows():
    return [
        dict(
            model="sample",
            group=str(i),
            kind="pitch",
            technique="main",
            port=0,
            reference_bands_db=9.6,
            reference_level_db=3.5,
            reference_overlap=0.82,
            reference_pitch_cents=5,
            trial_bands_db=9.1,
            trial_level_db=3.52,
            trial_overlap=0.823,
            trial_pitch_cents=2,
            available=1,
        )
        for i in range(6)
    ]


class BalanceTests(unittest.TestCase):
    def test_regression_screen_only_withdraws_whole_techniques(self):
        def take(name, cents, label="viola"):
            return dict(model="model", technique=name, pitch_cents=cents, source=label)

        withheld = balance.withdraw(
            [
                (take("main", 3), take("main", 49)),
                (take("existing", -90), take("existing", None)),
                (take("hit", None, "kick"), take("hit", None, "kick")),
                (take("soft", -50), take("soft", None)),
                (take("pluck", 2), take("pluck", 0)),
                (take("pluck", 4), take("pluck", -1200)),
            ]
        )
        self.assertEqual(withheld, {("model", "soft"), ("model", "pluck")})
        curves = {"model": {"byTag": {"main": [3], "soft": [4], "pluck": [5]}}}
        self.assertEqual(
            balance.release(curves, withheld),
            balance.profile_source({"model": {"byTag": {"main": [3]}}}),
        )
        self.assertEqual(len(curves["model"]["byTag"]), 3)

    def test_each_instrument_gets_one_vote_regardless_of_number_of_takes(self):
        def case(slug, band, overlap):
            return dict(model=slug, bands_db=band, level_db=1, overlap=overlap)

        many = (case("many", 10, 0.8), case("many", 9, 0.9))
        rare = (case("rare", 8, 0.7), case("rare", 11, 0.5))
        summary = balance.equal_weight([many] * 100 + [rare])
        self.assertEqual(summary["instruments"], 2)
        self.assertEqual(summary["bands_db"]["mean_median_before"], 9)
        self.assertEqual(summary["bands_db"]["mean_median_after"], 10)
        self.assertEqual(summary["level_db"]["equal"], 2)
        self.assertEqual(summary["overlap"]["better"], 1)
        self.assertEqual(summary["overlap"]["worse"], 1)
        self.assertIsNone(balance.equal_weight([])["bands_db"]["mean_median_before"])

    def test_folds_keep_the_same_strike_together(self):
        records = [
            dict(instrument="kick", split="fit", exclude="", member=name)
            for name in ("1_main.wav", "1_far.wav", "2.wav", "3.wav", "4.wav", "5.wav")
        ]
        trials = list(balance_fit.folds(records))
        self.assertEqual(len(trials), 4)
        for train, test in trials:
            self.assertFalse(
                set(map(balance.groups.take, train))
                & set(map(balance.groups.take, test))
            )
        self.assertEqual(sum(len(test) for _, test in trials), len(records))
        for field, value in (("split", "test"), ("exclude", "bad take")):
            with self.assertRaisesRegex(ValueError, "excluded or reserved"):
                list(balance_fit.folds([{**records[0], field: value}, *records[1:]]))

    def test_no_render_or_io_for_a_reserved_or_wrong_selection(self):
        send = Mock()
        nominal = {"instrument": {"response": {"ids": ["x"]}}}
        for event, split in (("x", "test"), ("y", "fit")):
            with self.assertRaises(ValueError):
                balance_fit.fit(
                    send,
                    "demo",
                    nominal,
                    [{"id": event, "split": split, "exclude": ""}],
                    None,
                )
        send.assert_not_called()

    def test_bounded_correction_and_equal_take_weight(self):
        first = (np.full((15, 46), 84.0), np.full(15, -45.0))
        last = (np.zeros((15, 46)), np.zeros(15))
        self.assertIsNone(balance_fit.correction({"a": [first], "b": [last]}))
        tracks = {letter: [first] for letter in "abcdef"}
        tracks["g"] = [last]
        curve = balance_fit.correction(tracks)
        balance.verify_curve(curve)
        self.assertEqual(curve["body"][0], [56] * 16)
        self.assertEqual(curve["gain"], [-24] * 15)
        tracks["g"] *= 67
        self.assertEqual(balance_fit.correction(tracks), curve)
        for bad in (
            dict(gain=[25] * 15),
            dict(body=[[0] * 16] * 2),
            dict(body=[[1.2] * 16] * 3),
            dict(recording="x"),
        ):
            with self.assertRaises(ValueError):
                balance.verify_curve({**curve, **bad})

    def test_selection_is_per_technique_and_requires_reliable_improvement(self):
        enough = rows()
        self.assertEqual(balance.selected(enough), {("sample", "main")})
        self.assertFalse(balance.selected(enough[:-1]))
        self.assertFalse(balance.selected([{**r, "group": "one"} for r in enough]))
        for field, value in (
            ("trial_bands_db", 9.51),
            ("trial_level_db", 3.6),
            ("trial_overlap", 0.81),
            ("available", 0),
            ("trial_pitch_cents", 51),
            ("trial_pitch_cents", ""),
        ):
            failed = [{**r, "technique": "short", field: value} for r in enough]
            self.assertEqual(
                balance.selected(enough + failed), {("sample", "main")}, field
            )
        enough[0]["trial_pitch_cents"] = -51
        self.assertFalse(balance.selected(enough))
        enough[0]["reference_pitch_cents"] = -51
        self.assertTrue(balance.selected(enough))
        # An unavailable pitch is no evidence, regardless of the displayed scores.
        enough[0]["port"] = ""
        self.assertFalse(balance.selected(enough))

    def test_score_checks_preserve_controls_and_unavailable_rows(self):
        empty = {
            prefix + k: ""
            for k in balance.transfer.SCORES
            for prefix in ("reference_", "trial_")
        }
        row = {**empty, "port": "", "available": "0", "kind": "pitch"}
        case = dict(port=None, available=0, kind="pitch")
        balance.verify_case(row, case)
        for change in (dict(trial_bands_db="0"), dict(port="0"), dict(available="1")):
            with self.assertRaises(ValueError):
                balance.verify_case({**row, **change}, case)
        observed = {k: "0.2" for k in empty}
        row = {**row, **observed, "port": "0"}
        case["port"] = 0
        balance.verify_case(row, case)
        with self.assertRaises(ValueError):
            balance.verify_case({**row, "trial_overlap": "0.21"}, case)
        for field, value in (
            ("overlap", "1.1"),
            ("bands_db", "nan"),
            ("level_db", "-1"),
        ):
            with self.assertRaises(ValueError):
                balance.verify_case(
                    {**row, "trial_" + field: value, "reference_" + field: value}, case
                )


if __name__ == "__main__":
    unittest.main()
