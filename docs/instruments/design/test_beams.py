"""Numerical controls independent of the instrument presets."""

import math
import unittest

import numpy as np

from .bars import coupled
from .beam import MATERIAL, bending, flex, torsion, twist
from .tune import tune


class BeamTests(unittest.TestCase):
    def setUp(self):
        self.mat = MATERIAL["vibraphone"]
        self.uniform = np.array([[-0.18, 0.012], [0.18, 0.012]])

    def test_exact_classical_limits(self):
        # Nonzero roots of cos(x)cosh(x)=±1.
        for clamped, roots in [
            (True, [1.87510407, 4.69409113, 7.85475744, 10.99554073]),
            (False, [4.73004074, 7.85320462, 10.99560784, 14.13716549]),
        ]:
            branch = bending(
                self.uniform,
                0.034,
                self.mat,
                resolution=100,
                modes=4,
                classical=True,
                fixed=clamped,
            )
            E, rho, _ = self.mat
            expected = (
                np.square(roots)
                * 0.012
                / (2 * math.pi * 0.36**2)
                * math.sqrt(E / (12 * rho))
            )
            np.testing.assert_allclose(branch.hz, expected, rtol=2e-6)
            self.assertTrue((branch.modal_kg > 0).all())
            if not clamped:
                self.assertAlmostEqual(branch.root() / 0.36, 0.27584, places=4)
            else:
                np.testing.assert_allclose(branch.shape(-0.18), 0, atol=1e-10)
                self.assertAlmostEqual(
                    branch.modal_kg[0], rho * 0.36 * 0.012 * 0.034 / 4, places=6
                )

    def test_shear_and_mesh_convergence(self):
        s = self.uniform.copy()
        s[:, 1] = 0.034
        args = s, 0.036, self.mat
        fine = bending(*args, resolution=372, modes=10)
        medium = bending(*args, resolution=186, modes=10)
        coarse = bending(*args, resolution=93, modes=10)
        ideal = bending(*args, resolution=186, modes=10, classical=True)
        self.assertTrue((fine.hz < ideal.hz).all())
        self.assertLess(fine.hz[9] / ideal.hz[9], fine.hz[0] / ideal.hz[0])
        self.assertLess(
            np.linalg.norm(medium.hz - fine.hz),
            0.31 * np.linalg.norm(coarse.hz - fine.hz),
        )
        np.testing.assert_allclose(medium.hz, fine.hz, rtol=0.003)
        shorter = bending(0.72 * s, 0.72 * 0.036, self.mat, resolution=372, modes=10)
        np.testing.assert_allclose(shorter.hz, fine.hz / 0.72, rtol=1e-5)

    def test_torsional_wave(self):
        # Free-free prismatic square with Saint-Venant constant 0.140577 a^4.
        q = torsion(self.uniform, 0.012, self.mat, modes=5, resolution=280)
        _, rho, G = self.mat
        speed = math.sqrt(0.140577 * 6 * G / rho)
        np.testing.assert_allclose(
            q.hz, speed * np.arange(1, 6) / (0.36 * 2), rtol=0.0002
        )

    def test_edge_coordinates(self):
        lo = torsion(self.uniform, 0.034, self.mat, modes=4, resolution=400)
        hi = twist(self.uniform, 0.034, self.mat, modes=4, resolution=24)
        np.testing.assert_allclose(lo.hz, hi.hz, rtol=1e-4)
        np.testing.assert_allclose(lo.modal_kg, hi.modal_kg, rtol=2e-4)
        st = flex(self.uniform, 0.034, self.mat, modes=5, fixed=True)
        ct = bending(self.uniform, 0.034, self.mat, modes=5, resolution=300, fixed=True)
        np.testing.assert_allclose(st.hz, ct.hz, rtol=1e-4)
        np.testing.assert_allclose(st.modal_kg, ct.modal_kg, rtol=2e-4)

    def test_passive_exchange(self):
        for res in (417.0, 440.0, 460.0):
            modes = coupled(440, 3.1, res, 46, 8)
            self.assertTrue(all(f > 0 and t > 0 for f, t, _ in modes))
            self.assertAlmostEqual(sum(row[0] for row in modes), 440 + res)
            self.assertAlmostEqual(abs(sum(row[2] for row in modes) - 1), 0)
            self.assertAlmostEqual(
                sum(math.log(1000) / row[1] for row in modes),
                math.log(1000) / 3.1 + math.pi * res / 46,
            )
            low, high = sorted(modes)
            self.assertLess(low[0], min(440, res))
            self.assertGreater(high[0], max(440, res))

    def test_tune_then_forward(self):
        trial = {
            "length": 243.1811865,
            "width": 50.75,
            "thickness": 16.05,
            "cut_depth": 0.619171,
            "cut_span": 0.281,
            "note_number": 69,
        }
        result = tune("marimba", trial)
        self.assertAlmostEqual(result["length"], 216.9142009, places=3)
        self.assertAlmostEqual(result["rest"], 0.3106696, places=5)
        span = result["cut_span"]
        x = np.r_[-0.5, np.linspace(-span, span, 25), 0.5]
        d = np.minimum(1, (abs(x) / span) ** 3)
        y = 1 - result["cut_depth"] * (1 - d) * (1 + result["shoulder"] * d)
        shape = np.column_stack((x * result["length"], y * 16.05)) * 0.001
        high = flex(shape, 0.05075, MATERIAL["marimba"], modes=3, resolution=72)
        lower = flex(
            shape, 0.05075, MATERIAL["marimba"], modes=3, resolution=24, degree=3
        )
        classical = bending(
            shape, 0.05075, MATERIAL["marimba"], modes=3, resolution=672
        )
        # Independent extrapolation from the converging end-load element.
        fine = bending(shape, 0.05075, MATERIAL["marimba"], modes=3, resolution=1344)
        np.testing.assert_allclose((4 * fine.hz - classical.hz) / 3, high.hz, rtol=3e-6)
        np.testing.assert_allclose(lower.hz, high.hz, rtol=2e-6)
        self.assertLess(np.max(abs(1200 * np.log2(high.hz / [440, 1760, 4400]))), 0.001)
        self.assertAlmostEqual(
            high.root() * 1000, result["rest"] * result["length"], places=3
        )


if __name__ == "__main__":
    unittest.main()
