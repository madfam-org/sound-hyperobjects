"""Analytic and passivity checks independent of any reference instrument."""

import unittest

import numpy as np
from numpy.testing import assert_allclose

from .duct import Branch, Duct, Span
from .field import AIR, hz
from .fingering import Stop, approach
from .transmission import end_load, longitudinal, peaks, response, reverse, shunt
from .winds import drive


class AirColumns(unittest.TestCase):
    def setUp(self):
        self.bore = Duct()
        self.bore.segment("body", 490, 7)
        self.f = np.linspace(27.0, 6600, 161)
        self.k = self.f * (2 * np.pi / AIR)

    def test_cylinder_terminal(self):
        # Unit reflection at zero and a passive load for all positive ka.
        self.assertEqual(end_load(0), 0j)
        t = end_load(self.k * 0.007)
        self.assertGreater(t.real.min(), 0)
        y = 1j * np.tan(0.49 * self.k)
        z = (t + y) / (1 + y * t)
        field = response(self.bore, self.f, loss=0)
        assert_allclose(field.impedance, z, atol=2.0e-13)
        assert_allclose(abs(field.emission) ** 2, z.real, rtol=2.0e-11)
        low = peaks(self.bore, high=950, step=0.1, loss=0)
        first = AIR / (4 * (0.49 + 0.6133 * 0.007))
        self.assertAlmostEqual(low[0].frequency / first, 1, places=5)
        self.assertAlmostEqual(low[1].frequency / first, 3, places=4)

    def test_cone_split_and_reciprocity(self):
        # Two adjacent frusta on a common cone must propagate as one.
        def op(p, u, start, end, length):
            return reverse(self.k, p, u, length, start, end, 0)

        a, b = op(1, 0, 0.003, 0.028, 0.7)
        c, d = op(0, 1, 0.003, 0.028, 0.7)
        assert_allclose(a * d - b * c, 1, atol=2e-13)
        x, y = op(1, 0.000002, 0.013, 0.028, 0.42)
        p, v = op(x, y, 0.003, 0.013, 0.28)
        assert_allclose(p, a + 0.000002 * c, rtol=2.0e-12)
        assert_allclose(v, b + 0.000002 * d, rtol=2.0e-12)

    def test_tone_hole_and_power(self):
        side = Branch("vent", 0.0038, 0.0046, 0.007, 0)
        self.bore.sections.extend([side, Span("foot", 0.14, 0.007, 0.007)])
        self.bore.holes.append(side)
        for a in (0.0, 0.02, 0.39, 1.0):
            h = response(self.bore, self.f, shading={0: a}, loss=0)
            assert_allclose(h.impedance.real, abs(h.emission) ** 2, atol=2.0e-11)
        closed = shunt(self.k, side, 0, 1)[0]
        partial = shunt(self.k, side, 1.0e-12, 1)[0]
        assert_allclose(partial, closed, rtol=8.0e-6)
        self.assertLess(
            peaks(self.bore, holes=0)[0].frequency,
            peaks(self.bore, holes=1)[0].frequency,
        )
        with self.assertRaises(ValueError):
            response(self.bore, 350, shading={0: 1.1})

    def test_closed_valve_and_continuous_travel(self):
        self.bore.segment("valve", 43, 7, extra=170, switch=0)
        self.bore.segment("slide", 514, 7, extra=400)
        self.bore.slide = 200
        assert_allclose(
            response(self.bore, self.f, valves=1).impedance,
            response(self.bore, self.f, travel=0.425).impedance,
            rtol=3.0e-12,
        )
        hit = approach(
            self.bore,
            AIR,
            Stop(38, 0.0, 0.0, 1),
            lambda x: Stop(38, 0.0, 0.0, 1, travel=x),
        )
        self.assertGreater(len(hit), 0)
        self.assertAlmostEqual(
            peaks(self.bore, **hit[0].args(), step=0.15)[0].frequency, hz(38), places=4
        )
        with self.assertRaises(ValueError):
            response(self.bore, 350, travel=-0.01)

    def test_dissipation_and_breath(self):
        field = response(self.bore, self.f)
        self.assertGreater(np.min(field.impedance.real - abs(field.emission) ** 2), 0)
        f = np.arange(1, 101) * 200.0
        z = response(self.bore, f).impedance
        attrs = {
            "corner_hz": 3500.0,
            "source_length_mm": 10.0,
            "gap_mm": 1.0,
            "area_ratio": 0.4,
        }
        for kind in ("single-reed", "double-reed", "drone-reed", "lip", "jet"):
            a, b = [drive(kind, attrs, f, z, x) for x in (0.3, 1.0)]
            self.assertGreater(abs(b[0]), 0.03)
            self.assertTrue(np.isfinite(b).all())
            self.assertGreater(np.linalg.norm(a / a[0] - b / b[0]), 0.045)

    def test_interior_pressure(self):
        f = np.array([120.0, 560.0, 1150.0, 3650.0])
        x, r, p, w = longitudinal(self.bore, f, 95, loss=0)
        k = 2 * np.pi * f / AIR
        distance = 0.49 - x[:, None]
        shape = end_load(k * 0.007) * np.cos(k * distance) + 1j * np.sin(k * distance)
        assert_allclose(r, 0.007)
        assert_allclose(p * 0.007**2, shape, atol=3.0e-13)
        self.bore.segment("bell", 150, 7, 59)
        x, r, p, w = longitudinal(self.bore, f)
        self.assertAlmostEqual(r[-1], 0.059)
        assert_allclose(p[-1], end_load(k * r[-1]) / r[-1] ** 2)
        assert_allclose(
            p[0], w.impedance / (0.007 * w.emission) * np.sqrt((p[-1]).real)
        )
