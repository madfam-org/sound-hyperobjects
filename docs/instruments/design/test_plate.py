import math
import unittest

import numpy as np

from .geometry import Part, Surface
from .plate import SITKA, cross_sections, panel, stiffen
from .projection import Grid, conductivity


def rectangle(length, width, height):
    points = np.array(
        [
            [0, 0, 0],
            [1, 0, 0],
            [1, 1, 0],
            [0, 1, 0],
            [0, 0, 1],
            [1, 0, 1],
            [1, 1, 1],
            [0, 1, 1],
        ]
    ) * [length, width, height]
    faces = np.array(
        [
            [0, 2, 1],
            [0, 3, 2],
            [4, 5, 6],
            [4, 6, 7],
            [0, 1, 5],
            [0, 5, 4],
            [1, 2, 6],
            [1, 6, 5],
            [2, 3, 7],
            [2, 7, 6],
            [3, 0, 4],
            [3, 4, 7],
        ]
    )
    return Part(
        "rectangle", "panel", {}, Surface(points, faces), np.eye(3), np.zeros(3)
    )


class PlateChecks(unittest.TestCase):
    def test_integrated_mesh(self):
        p = rectangle(400, 300, 3)
        p.offset = np.array([100, -110, -5.0])
        g = Grid(p)
        np.testing.assert_allclose(g.layer.thickness, 0.003, atol=1e-12)
        np.testing.assert_allclose(g.layer.centre, -0.0035, atol=1e-12)
        self.assertAlmostEqual(
            p.surface.volume * 1e-9, g.layer.thickness.sum() * g.area
        )
        self.assertFalse(g.openings.any())

    def test_multiple_holes(self):
        a = 0.022
        step = a / 21
        x = np.arange(-21, 22) * step
        q = np.array(np.meshgrid(x, x)).reshape(2, -1).T
        q = q[np.linalg.norm(q, axis=1) < a]
        clear = conductivity(q, step**2, 0)
        self.assertLess(abs(clear / (2 * a) - 1), 0.025)
        deep = conductivity(q, step**2, 0.004)
        self.assertLess(deep, clear)
        pair = conductivity(np.vstack([q, q + [3 * a, 0]]), step**2, 0)
        self.assertTrue(clear < pair < 2 * clear)
        self.assertEqual(conductivity([], step**2, 0), 0)

    def test_pinned_orthotropic(self):
        p = rectangle(400, 300, 3)
        h = 0.003
        a, b, c, g = SITKA.c

        def theory(m, n):
            x = m * np.pi / 0.4
            y = n * np.pi / 0.3
            k = (a * x**4 + b * y**4 + (2 * c + 4 * g) * x * x * y * y) * h**3 / 12
            mu = SITKA.density * h * (1 + h * h / 12 * (x * x + y * y))
            return math.sqrt(k / mu) / (2 * np.pi)

        exact = sorted(theory(m, n) for m in range(1, 6) for n in range(1, 8))[:6]
        estimates = []
        for mesh, order in [(75, 6), (149, 13)]:
            plate = panel(Grid(p, mesh), SITKA, order, ends=("pinned", "pinned"))
            f, q = plate.spectrum(6)
            np.testing.assert_allclose(q.T @ plate.mass @ q, np.eye(6), atol=1e-8)
            estimates.append(max(abs(f / exact - 1)))
        self.assertLess(estimates[1], estimates[0])
        self.assertLess(estimates[1], 0.001)

    def test_integrated_brace(self):
        g = Grid(rectangle(400, 300, 3), 88)
        rib = rectangle(320, 8, 14)
        rib.offset = np.array([40, 146, -14])
        xy, A, I, dx, _, centre = cross_sections(g, rib)
        np.testing.assert_allclose(A, 0.008 * 0.014, atol=1e-12)
        np.testing.assert_allclose(I, 0.008 * 0.014**3 / 12, atol=1e-15)
        np.testing.assert_allclose(xy[:, 1], 0.15, atol=1e-12)
        np.testing.assert_allclose(centre, -0.007, atol=3e-6)
        self.assertAlmostEqual(A.sum() * dx, rib.surface.volume * 1e-9)
        p = panel(g, SITKA, 8, ends=("fixed", "fixed"))
        free = p.spectrum(1)[0][0]
        stiffen(p, rib, SITKA)
        expected = (g.part.surface.volume + rib.surface.volume) * 1e-9 * SITKA.density
        self.assertAlmostEqual(p.weight, expected)
        self.assertGreater(p.spectrum(1)[0][0], free)
