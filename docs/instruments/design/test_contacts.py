"""Analytical controls and regression checks for contacts and transfers."""

import unittest
from types import SimpleNamespace

import numpy as np
from numpy.testing import assert_allclose

from .bars import mutual_mass
from .beam import MATERIAL, flex
from .field import hz
from .filament import NYLON, STEEL, Wire
from .hammer import collision, felt, layers, spectrum, struck
from .stops import placement
from .structure import rolling_contact


class Filaments(unittest.TestCase):
    def setUp(self):
        self.string = Wire(
            "first", 64, np.zeros(3), np.array([650.0, 0.0, 0.0]), 0.000711, NYLON
        )

    def test_inverse_law(self):
        for stock in (NYLON, STEEL):
            w = Wire(
                "second", 57, np.zeros(3), np.array([657.0, 1.0, 2.0]), 0.00058, stock
            )
            f = hz(w.pitch)
            t = w.tension(f)
            self.assertAlmostEqual(w.frequency(t), f)
            n = np.arange(1, 120)
            b = w.dispersion(t)
            assert_allclose(
                w.frequency(t, order=n),
                f * n * np.sqrt((1 + b * n * n) / (1 + b)),
                rtol=1e-12,
            )
            self.assertGreater(w.frequency(t, order=2), 2 * f)
            self.assertRaises(ValueError, w.tension, 0.001)

    def test_crown_stretch_and_intonation(self):
        w = self.string
        t = w.tension(hz(64))
        spot, L, dT = w.stamp(325, -2.5)
        self.assertGreater(dT, 0)
        self.assertGreater(L, w.length * 0.5)
        self.assertAlmostEqual(dT, w.EA * (2 * L / w.length - 1))
        self.assertRaises(ValueError, w.stamp, 650, -0.001)
        gesture = SimpleNamespace(
            start=spot, extra=dT, pitch=76, index=12, mode="fixed"
        )
        f, v = placement(w, gesture, t)
        self.assertGreater(f, hz(76))
        self.assertGreater(v["passive_cents"], 0)
        gesture.mode = "slide"
        free, obs = placement(w, gesture, t)
        self.assertAlmostEqual(free, hz(76), places=8)
        self.assertGreater(obs["length_mm"], v["length_mm"])
        self.assertEqual(obs["passive_cents"], v["passive_cents"])

    def test_rim_excludes_shaft(self):
        w = Wire(
            "chanter",
            67,
            np.array([0.0, 0.0, 87.5]),
            np.array([360.0, 0.0, 87.5]),
            0.001,
            NYLON,
        )
        pts = np.array(
            [[-6.0, 0.0, 87.0], [6.0, 87.0, 0.0], [185.0, 4.0, 0.0], [-12.0, 14.0, 9.0]]
        )
        wheel = SimpleNamespace(
            offset=np.array([310.0, 0.0, 0.0]), surface=SimpleNamespace(points=pts)
        )
        wheel.world = lambda xyz: xyz + wheel.offset
        a = rolling_contact(wheel, w, w.start)
        self.assertAlmostEqual(a["strike"], 310 / 360)
        self.assertAlmostEqual(a["wheel_width_mm"], 12)
        start = np.array([180.0, 0.0, 87.5])
        self.assertAlmostEqual(rolling_contact(wheel, w, start)["strike"], 130 / 180)
        self.assertRaises(
            ValueError, rolling_contact, wheel, w, np.array([310.0, 0.0, 87.5])
        )
        wheel.offset[2] = 1
        self.assertRaises(ValueError, rolling_contact, wheel, w, w.start)

    def test_plate_gap(self):
        section = np.array([[-0.2, 0.016], [0.2, 0.016]])
        beam = flex(section, 0.06, MATERIAL["marimba"], resolution=32, modes=5)
        data = {"radius_mm": 22, "gap_mm": 10, "air_hz": 262}
        tight = mutual_mass(data, section, 0.06, beam)
        refined = mutual_mass(data, section, 0.06, beam, 20)
        self.assertAlmostEqual(tight / refined, 1, delta=0.002)
        self.assertGreater(tight, 0)
        self.assertLess(mutual_mass({**data, "gap_mm": 42}, section, 0.06, beam), tight)


class Contacts(unittest.TestCase):
    def test_no_tension_impulse_and_momentum(self):
        rate = 192000
        f0 = 196
        mass, k, p = felt(9, 55)
        for v in (0.67, 2.1, 4.7):
            F, out = struck(v, f0, 0.00035, 2.75, 0.13, mass, k, p, rate)
            self.assertGreater(F.max(), 0.0)
            self.assertGreaterEqual(F.min(), 0.0)
            self.assertEqual(F[-1], 0)
            self.assertLess(abs(out), v)
            self.assertAlmostEqual(F.sum() / rate, mass * (v - out), places=10)
            h = spectrum(F, rate, [0, f0, f0 * 5])
            self.assertAlmostEqual(abs(h[0]), 1)
            self.assertLessEqual(np.max(abs(h)), 1.0000001)

    def test_shock_peak_rigid_limit(self):
        f = np.arange(100, 5500, 5)
        for key, head, limits in ((21, 12.3, (775, 1370)), (101, 6.8, (1300, 3038))):
            m, k, p = felt(head, key)
            for v, peak in zip((1, 4), limits):
                force, _ = collision(v, 32, 1e9, 0.17, m, k, p)
                x = f * abs(spectrum(force, 192000, f))
                self.assertAlmostEqual(f[np.argmax(x)] / peak, 1, delta=0.12)

    def test_rate_convergence(self):
        args = (1.2, 1046, 0.002, 3.2, 0.18, *felt(7.8, 84))
        a, va = struck(*args, rate=192000)
        b, vb = struck(*args, rate=384000)
        self.assertAlmostEqual(va, vb, delta=0.004)
        freqs = np.arange(1, 9) * 1046
        assert_allclose(
            abs(spectrum(a, 192000, freqs)), abs(spectrum(b, 384000, freqs)), atol=0.003
        )

    def test_three_complex_layers(self):
        props, rows = layers(2093, 0.012, 1.7, 0.16, 6.8, 96, 3)
        self.assertGreater(props["peak_n"], 0)
        q = np.asarray(rows).reshape(3, -1, 2)
        self.assertLessEqual(np.max(abs(q)), 32767)
        self.assertGreater(np.std(q[:, 0, 0]), 1)
        self.assertGreater(np.std(q[:, 0, 1]), 1)
