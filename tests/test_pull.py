"""Press/pull tests for vertical parametric solids."""

from __future__ import annotations

import unittest

from cutmacker.geometry import Object3D, make_primitive
from cutmacker.pull import pull_info, pull_object


class PullTests(unittest.TestCase):
    def test_box_pull_and_base_is_fixed(self):
        obj = Object3D("box", make_primitive("box", {"width": 20, "height": 30, "depth": 20}), position=(5, 15, 7))
        info = pull_info(obj)
        self.assertIsNotNone(info)
        self.assertAlmostEqual(info["world_height"], 30.0)
        mesh, pos = pull_object(obj, 10.0)
        self.assertAlmostEqual(mesh.size()[1], 40.0)
        self.assertAlmostEqual(pos[1], 20.0)
        self.assertEqual(pos[0], 5)
        self.assertEqual(pos[2], 7)
        mesh2, pos2 = pull_object(obj, -5.0)
        self.assertAlmostEqual(mesh2.size()[1], 25.0)
        self.assertAlmostEqual(pos2[1], 12.5)

    def test_unsupported(self):
        sphere = Object3D("sphere", make_primitive("sphere", {}))
        self.assertIsNone(pull_info(sphere))
        with self.assertRaises(ValueError):
            pull_object(sphere, 5.0)


if __name__ == "__main__":
    unittest.main()
