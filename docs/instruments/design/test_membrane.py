import unittest
from dataclasses import replace

import numpy as np
from numpy.testing import assert_allclose
from scipy.linalg import eigvalsh
from scipy.special import jn_zeros

from .drums import force
from .membrane import (
    Film,
    Patch,
    Vessel,
    disk,
    fluid,
    integrate,
    mass_matrix,
    modes,
    radial,
    ray,
)


class MembraneTests(unittest.TestCase):
    def setUp(self):
        self.r = 0.17
        self.head = Film(1400, 0.0002, 0, 0.36, 1250)
        self.open = Vessel(self.r)
        self.bowl = Vessel(self.r, 0.22)
        self.layer = Patch(1100, 0.0, np.array([0.0, 0.064]), np.array([0.001, 0.001]))

    def test_pure_film(self):
        for n in (0, 1, 5, 11):
            b = disk(n, 25, self.open, [self.head], 0)
            a = jn_zeros(n, len(b.roots))
            f = eigvalsh(b.stiffness, b.mass) ** 0.5
            assert_allclose(f, a / self.r * np.sqrt(self.head.tension / self.head.mass))
            x, w = integrate(0.0, 1.0, 90)
            h = radial(n, b.roots, x)
            assert_allclose((h.T * (2 * w * x)) @ h, np.eye(len(a)), atol=5e-13)
            ext, _beta, proj = fluid(n, 25)
            self.assertGreater(eigvalsh(ext)[0], 0)
            # Neumann functions plus the spatially constant component.
            metrics = proj.T @ proj
            if n == 0:
                metrics += np.outer(2 / a, 2 / a)
            assert_allclose(metrics, np.eye(len(a)), atol=0.00013)

    def test_uniform_load(self):
        b = disk(2, 40, self.open, [self.head], 0)
        layer = replace(self.layer, radius=np.array([0.0, self.r * (1 - 1.0e-9)]))
        assert_allclose(
            mass_matrix([b], self.r, layer), np.eye(len(b.roots)) * 1.1, atol=1.0e-10
        )
        # A thin central dot has a much stronger effect on the symmetric mode.
        tiny = replace(self.layer, radius=np.array([0.0, self.r * 0.012]))
        m = mass_matrix([disk(0, 30, self.open, [self.head], 0)], self.r, tiny)
        q = mass_matrix([disk(1, 30, self.open, [self.head], 0)], self.r, tiny)
        self.assertLess(q[0, 0], m[0, 0] * 0.001)

    def test_decoupled_and_displaced_load(self):
        free = [r[0].frequency for r in modes(self.bowl, [self.head], cut=36)]
        centre = modes(self.bowl, [self.head], cut=36, patch=self.layer)
        moved = modes(
            self.bowl, [self.head], cut=36, patch=replace(self.layer, offset=0.053)
        )
        self.assertLess(centre[0][0].frequency, free[0])
        self.assertEqual(
            len(moved), 2 * len(centre) - len([b for b in centre if b[0].n == 0])
        )
        self.assertGreater(abs(moved[1][0].frequency - moved[2][0].frequency), 0.001)
        self.assertGreater(abs(ray(moved[0], 0)[0]), 0.001)
        self.assertGreater(np.max(abs(ray(moved[0], 0) - ray(moved[0], np.pi))), 0.02)

    def test_port_and_symmetric_pair(self):
        head = self.head
        pair = disk(0, 34, self.bowl, [head, head])
        N = len(pair.roots)
        assert_allclose(pair.mass[N:, N:], pair.mass[:N, :N])
        freq = eigvalsh(pair.stiffness, pair.mass) ** 0.5
        self.assertLess(freq[0], freq[1])
        for aperture in [0.004, 0.008]:
            drum = replace(self.bowl, aperture=aperture, neck=0.006)
            port = disk(0, 34, drum, [head, head])
            f = eigvalsh(port.stiffness, port.mass) ** 0.5
            self.assertTrue(0 < f[0] < freq[0])
            if aperture == 0.004:
                small = f[0]
            else:
                self.assertGreater(f[0], small)

    def test_tuning_and_refinement(self):
        t = force(self.bowl, self.head, 254, self.layer, cut=54)
        h = replace(self.head, tension=t)
        estimates = []
        for cut in (54, 72):
            v = modes(self.bowl, [h], cut=cut, patch=self.layer)
            estimates.append([s.frequency for s, _, _ in v[:8]])
        self.assertAlmostEqual(estimates[0][1], 254, places=6)
        assert_allclose(estimates[0], estimates[1], rtol=0.00035)
