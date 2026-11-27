"""Loft tests."""

from __future__ import annotations

import unittest

from cutmacker.loft import loft_profiles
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


class LoftTests(unittest.TestCase):
    def test_same_profile_prism(self):
        a = rectangle_profile(-10, -10, 10, 10)
        b = rectangle_profile(-10, -10, 10, 10)
        mesh, center = loft_profiles(a, b, 30)
        self.assertEqual(mesh.kind, "loft")
        self.assertAlmostEqual(volume(mesh, center), 12000.0, delta=1.0)
        self.assertAlmostEqual(mesh.size()[1], 30.0)

    def test_scaled_top(self):
        a = rectangle_profile(-10, -10, 10, 10)
        b = rectangle_profile(-20, -20, 20, 20)
        mesh, center = loft_profiles(a, b, 30)
        self.assertAlmostEqual(volume(mesh, center), 27666.7, delta=200.0)


if __name__ == "__main__":
    unittest.main()
