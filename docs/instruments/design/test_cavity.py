import unittest

import numpy as np
from scipy import linalg

from .cavity import Interior, acoustic_basis, coupled, reduce, room
from .field import AIR, RHO_AIR
from .plate import SITKA, panel
from .projection import Grid
from .test_plate import rectangle


class CavityChecks(unittest.TestCase):
    def setUp(self):
        self.p = rectangle(400, 300, 3)
        self.grid = Grid(self.p, 112)

    def test_box_modes(self):
        k2, b = acoustic_basis(self.grid, np.full(self.grid.size, 0.108), 4)
        np.testing.assert_allclose(
            np.sqrt(k2[:3]),
            np.pi * np.array([1 / 0.4, 1 / 0.3, np.hypot(1 / 0.3, 1 / 0.4)]),
            rtol=0.0001,
        )
        modes = b(self.grid.xy.reshape(-1, 2))
        np.testing.assert_allclose(
            modes.T @ modes / len(modes), np.eye(modes.shape[1]), atol=1e-7
        )

    def test_displaced_volume(self):
        back = rectangle(400, 300, 2)
        back.offset[2] = -102
        wall = rectangle(100, 300, 100)
        wall.offset[2] = -100
        v = room(self.grid, wall, back, [rectangle(200, 10, 5)], 0)
        self.assertAlmostEqual(v.volume, 0.009 - 0.00001)
        self.assertAlmostEqual(v.depth.sum() * self.grid.area, v.volume)
        self.assertEqual(v.count, 0)

    def test_piston(self):
        # One elastic mode and one vent have a closed-form quadratic solution.
        plate = panel(self.grid, SITKA, 9, ends=("pinned", "pinned"))
        p = reduce(plate, count=1)
        vent = 0.065
        volume = 0.012
        a = p.area @ p.values[:, 0]
        r = Interior(
            np.full(self.grid.size, 0.1),
            volume,
            1,
            0.0035,
            vent,
            np.array([0.2, 0.15]),
            np.empty((0, 2)),
        )
        body = coupled(p, interior=r, order=0, external=False)
        f0 = p.freq[0]
        h = AIR / (2 * np.pi) * np.sqrt(vent / volume)
        shift = RHO_AIR * (AIR * a / (2 * np.pi)) ** 2 / volume
        self.assertAlmostEqual(body.hz[0] * body.hz[1], f0 * h, places=6)
        self.assertAlmostEqual(body.hz @ body.hz, h * h + f0 * f0 + shift, places=6)
        self.assertTrue(np.all(body.t60 > 0))
        self.assertLess(body.hz[0], min(f0, h))
        self.assertGreater(body.hz[1], max(f0, h))
        self.assertGreater(linalg.norm(body.emission), 0)
        M = np.diag([1, RHO_AIR / vent])
        np.testing.assert_allclose(body.modes.T @ M @ body.modes, np.eye(2), atol=1e-9)

    def test_post_transfers_energy(self):
        left = reduce(panel(self.grid, SITKA, 8, ends=("fixed", "fixed")), count=5)
        right = reduce(
            panel(self.grid, SITKA, 8, ends=("fixed", "fixed")), count=5, side=-1
        )
        free = coupled(left, right, external=False)
        joined = coupled(
            left, right, post=(np.array([0.2, 0.15]), 1e6, 0), external=False
        )
        np.testing.assert_allclose(free.hz[0], free.hz[1])
        self.assertAlmostEqual(joined.hz[0], free.hz[0], places=5)
        self.assertGreater(joined.hz[1], free.hz[1])
        trace = joined.at([[200, 150, 0], [0, 150, 0]])
        self.assertGreater(abs(trace[0, 0]), 1)
        self.assertLess(np.max(abs(trace[1])), 1e-8)
