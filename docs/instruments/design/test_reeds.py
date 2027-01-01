import unittest

import numpy as np

from .geometry import Surface
from .reeds import _chest_volume
from .test_plate import rectangle


def chest(*, wall=6, guide=0):
    """Signed boundary of a rectangular chest with a rear plenum and front guide."""
    shell = rectangle(30, 20, 10).surface
    vertices = [shell.points]
    faces = [shell.triangles]

    def subtract(box, origin):
        faces.append(box.triangles[:, ::-1] + sum(map(len, vertices)))
        vertices.append(box.points + origin)

    subtract(rectangle(24, 20 - wall, 6).surface, [3, wall, 2])
    if guide:
        subtract(rectangle(2, guide, 2).surface, [5, 0, 4])
    return Surface(np.vstack(vertices) + [200, -40, 50], np.vstack(faces))


class ReedChestTests(unittest.TestCase):
    def test_exterior_guide_does_not_feed_reeds(self):
        plain = chest()
        guided = chest(guide=3)
        self.assertAlmostEqual(plain.volume - guided.volume, 12)
        for surface in plain, guided:
            self.assertAlmostEqual(_chest_volume(surface, 6), 24 * 14 * 6)

    def test_larger_plenum_still_changes_feed_volume(self):
        self.assertAlmostEqual(_chest_volume(chest(wall=5, guide=3), 5), 24 * 15 * 6)

    def test_wall_with_no_feed_or_no_seal(self):
        for wall in 0, 20:
            with self.assertRaises(ValueError):
                _chest_volume(chest(), wall)
