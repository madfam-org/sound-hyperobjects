"""Isolated synthetic tones and numerical invariants, no recorded fixtures."""

import unittest

import numpy as np

from . import meter
from .period import HOP, RATE, SIZE, normalised, periodicity


def cycle(hz):
    return np.sin(2 * np.pi * np.arange(RATE) * hz / RATE + 0.07)


class PeriodTest(unittest.TestCase):
    def test_linear_lags_use_only_the_overlap(self):
        signal = np.random.default_rng(30).standard_normal(53)
        zero = signal - signal.mean()
        measured = normalised(signal, 28)
        self.assertAlmostEqual(measured[0], 1)
        for lag in range(1, 29):
            x, y = zero[:-lag], zero[lag:]
            self.assertAlmostEqual(
                measured[lag], 2 * (x @ y) / (x @ x + y @ y), places=12
            )
        with self.assertRaises(ValueError):
            normalised(signal, len(signal))

    def test_range_gain_offset_and_missing_fundamental(self):
        for hz in (27.5, 82.41, 220, 440, 783.99, 1760, 4186, 6100):
            with self.subTest(hz=hz):
                answer = periodicity(0.033 * cycle(hz) + 0.18)
                self.assertEqual(answer.windows, 5)
                self.assertGreater(answer.clarity, 0.99)
                self.assertLess(abs(1200 * np.log2(answer.hz / hz)), 4)
        combined = periodicity(cycle(400) + cycle(600))
        self.assertAlmostEqual(combined.hz, 200, places=2)
        # A high-frequency sine must not be reinterpreted an octave down.
        self.assertIsNone(periodicity(cycle(8100)).hz)

    def test_no_pitch_for_empty_silent_or_aperiodic_windows(self):
        for x in (
            [],
            np.zeros(RATE),
            np.ones(RATE),
            np.random.default_rng(71).standard_normal(RATE),
        ):
            self.assertIsNone(periodicity(x).hz)
        short = periodicity(cycle(392)[:SIZE])
        self.assertEqual(short.windows, 1)
        self.assertIsNone(short.spread_cents)

    def test_divided_vote_does_not_make_an_intermediate_note(self):
        tone = cycle(330)
        tone[2 * HOP + SIZE // 2 :] = cycle(660)[2 * HOP + SIZE // 2 :]
        answer = periodicity(tone)
        self.assertLess(min(abs(answer.hz - f) for f in [330, 660]), 0.1)
        self.assertGreater(answer.spread_cents, 1190)

    def test_many_quiet_peaks_do_not_relabel_the_dominant_tone(self):
        t = np.arange(RATE) / RATE
        x = cycle(783.99) * np.exp(-3 * t)
        rng = np.random.default_rng(271)
        for f in rng.uniform(820, 1500, 54):
            x += 0.015 * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
        one = meter.tone(x, [783.99], "beam")
        two = meter.tone(x, [392], "beam")
        for name in ("period_hz", "period_windows", "period_clarity", "blind_hz"):
            self.assertEqual(one[name], two[name])
        self.assertLess(abs(one["period_delta_cents"]), 15)
        self.assertGreater(two["period_delta_cents"], 1185)
        self.assertIsNone(meter.tone(x, [], "beam")["period_delta_cents"])
