"""Sketch profile revolve tests."""

from __future__ import annotations

import math
import unittest

from cutmacker.revolve import revolve_profile
from cutmacker.sketch import rectangle_profile


def volume(mesh, center) -> float:
    total = 0.0
    for face in mesh.faces:
        for k in range(1, len(face) - 1):
            a = (mesh.vertices[face[0]][0] + center[0], mesh.vertices[face[0]][1] + center[1], mesh.vertices[face[0]][2] + center[2])
            b = (mesh.vertices[face[k]][0] + center[0], mesh.vertices[face[k]][1] + center[1], mesh.vertices[face[k]][2] + center[2])
            c = (mesh.vertices[face[k + 1]][0] + center[0], mesh.vertices[face[k + 1]][1] + center[1], mesh.vertices[face[k + 1]][2] + center[2])
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


class RevolveTests(unittest.TestCase):
    def test_rectangular_ring_volume(self):
        profile = rectangle_profile(10, -5, 20, 5)
        mesh, center = revolve_profile(profile, "z", 48)
        self.assertEqual(mesh.kind, "revolved")
        self.assertAlmostEqual(volume(mesh, center), 2 * math.pi * 15 * 100, delta=50.0)
        self.assertEqual(len(mesh.faces), 4 * 48)

    def test_axis_crossing_rejected(self):
        profile = rectangle_profile(-5, -5, 5, 5)
        with self.assertRaises(ValueError):
            revolve_profile(profile, "z")

    def test_x_axis(self):
        profile = rectangle_profile(-5, 10, 5, 20)
        mesh, center = revolve_profile(profile, "x", 32)
        self.assertGreater(volume(mesh, center), 0)


if __name__ == "__main__":
    unittest.main()
