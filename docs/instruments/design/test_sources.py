import unittest

import numpy as np
from numpy.testing import assert_allclose

from .electronics import DIALS, Aerial, beat, ladder, mixer
from .field import hz
from .mouth import DENSITY, tongue


class ControlTests(unittest.TestCase):
    def test_aerial_distance(self):
        for shape in (Aerial.rod(0.452, 0.0045), Aerial.ring(0.084, 0.0035)):
            cap = np.array([shape.pf(x) for x in np.geomspace(0.012, 0.66, 30)])
            self.assertGreater(cap[-1], 0)
            self.assertTrue(np.all(np.diff(cap) < 0))
            self.assertGreater(shape.pf(0.05, 0.09), shape.pf(0.05, 0.065))
            with self.assertRaises(ValueError):
                shape.pf(0.0)

    def test_lc(self):
        a = Aerial.rod(0.452, 0.0045)
        fixed, L, sweep = beat(a)
        self.assertGreater(L, 0)
        self.assertGreater(fixed, 0)
        self.assertAlmostEqual(sweep(0.015), 2300, places=5)
        self.assertAlmostEqual(sweep(0.66), 0, places=5)
        self.assertTrue(0 < sweep(0.45) < sweep(0.15) < 2300)
        self.assertGreater(Aerial.rod(0.5, 0.0045).pf(0.08), a.pf(0.08))

    def test_audio_band(self):
        for f in (65.0, 442.0, 1999.0):
            for tone in (ladder(f, 1450, 0.46, 0, 0.2, 0.94), mixer(f)):
                self.assertLessEqual(tone[-1][0], 21800)
                for row in tone:
                    self.assertAlmostEqual(row[0], f * row[3])
        tone = ladder(160.0, 2800.0, 0.32, 1, 0.5, 1.1)
        self.assertTrue(all(row[3] % 2 for row in tone))
        asym = ladder(160.0, 2800.0, 0.32, 1, 0.31, 1.1)
        self.assertTrue(any(row[3] % 2 == 0 for row in asym))

    def test_bent_blade(self):
        length, width, stock, tip = 0.089, 0.00388, 0.001107, 0.0135
        f, _, u, g = tongue(length, width, stock, tip, step=0.0025)
        self.assertAlmostEqual(
            g, DENSITY * width * stock * (length + tip - 0.5 * stock)
        )
        fine = tongue(length, width, stock, tip, step=0.00125)[0]
        assert_allclose(f[:6], fine[:6], rtol=0.001)
        self.assertEqual(u[0, 1, 0], 0)
        short = tongue(length, width, stock, 0.005)[0]
        self.assertLess(f[0], short[0])

    def test_ladder_omits_zero_slopes_after_normalisation(self):
        d = DIALS
        for note in range(48, 85):
            for side in ("a", "b"):
                f = hz(note + d["pitch_" + side] + d["fine_" + side + "_cents"] / 100)
                modes = ladder(
                    f,
                    d["cutoff_hz"] * (f / 440) ** 0.46,
                    d["emphasis"],
                    d["shape_" + side],
                    d["width_" + side],
                    d["drive"],
                )
                with self.subTest(note=note, side=side):
                    self.assertEqual(modes[0][2:4], [1, 1])
                    self.assertEqual(len(modes[0]), 7)
                    self.assertTrue(any(len(m) == 8 for m in modes[1:]))
                    self.assertTrue(all(len(m) < 8 or m[7] != 0 for m in modes))
