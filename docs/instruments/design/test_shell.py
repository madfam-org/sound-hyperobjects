import unittest
from dataclasses import replace

import numpy as np
from numpy.testing import assert_allclose

from .shell import Alloy, Solid


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.material = Alloy(8800, 111e9, 0.33)
        self.disk = np.array(
            [[[0.0, 0.0009], [0.0, -0.0009]], [[0.095, 0.0009], [0.095, -0.0009]]]
        )
        self.free = Solid(self.disk, self.material, step=0.01)

    def test_volume_and_kinetic_energy(self):
        mass = np.pi * 0.095**2 * 0.0018 * self.material.density
        self.assertAlmostEqual(self.free.mass, mass, places=10)
        # Translation along z is axisymmetric. Translation along x mixes
        # radial and azimuthal components at first angular order.
        for n, t in ((0, [0, 0, 1]), (1, [1, -1, 0])):
            v = np.tile(t, self.free.size // 3)
            self.assertAlmostEqual(
                (2 - n) * np.pi * v @ self.free.M @ v, mass, places=10
            )
            k = self.free.K + n * self.free.L + n * n * self.free.Q
            self.assertLess(np.linalg.norm(k @ v) / np.linalg.norm(k.data), 1.0e-12)
            mask = self.free.constrain(n)
            assert_allclose(
                mask @ ((mask.T @ v) / np.asarray(mask.power(2).sum(axis=0)).ravel()), v
            )

    def test_equal_dilatation(self):
        # Independent check of all three normal strain terms.
        p = self.free.points.reshape(-1, 2)
        u = np.column_stack((p[:, 0], np.zeros(len(p)), p[:, 1])).ravel()
        bulk = self.material.young / (3 * (1 - 2 * self.material.poisson))
        calc = 2 * np.pi * (u @ self.free.K @ u) / self.free.volume
        self.assertAlmostEqual(calc / (9 * bulk), 1.0, places=8)

    def test_scales(self):
        reference = np.array([m.frequency for m in self.free.solve(2, 4)])
        for scale, stiff in [(2.0, 1.0), (1.0, 1.45)]:
            trial = Solid(
                scale * self.disk,
                replace(self.material, young=self.material.young * stiff),
                step=0.01 * scale,
            )
            estimate = np.array([m.frequency for m in trial.solve(2, 4)])
            assert_allclose(estimate, reference * np.sqrt(stiff) / scale, rtol=2.0e-6)
        self.assertTrue(np.all(np.diff(reference) > 0))

    def test_refine_free_edge(self):
        fine = Solid(self.disk, self.material, step=0.004, degree=4)
        for n in (0, 1, 2, 3, 6):
            base = self.free.solve(n, 4)
            check = fine.solve(n, 4)
            assert_allclose(
                [x.frequency for x in base], [x.frequency for x in check], rtol=0.0014
            )
            self.assertTrue(all(x.mass > 0 for x in check))
