"""Plane split tests."""

from __future__ import annotations

import unittest

from cutmacker.geometry import Object3D, make_primitive
from cutmacker.split import split_object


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


class SplitTests(unittest.TestCase):
    def test_split_box_in_half(self):
        obj = Object3D("box", make_primitive("box", {"width": 40, "height": 30, "depth": 50}), position=(0, 15, 0))
        a, b = split_object(obj, 0, 0)
        self.assertEqual(a[0].kind, "split")
        self.assertEqual(b[0].kind, "split")
        self.assertAlmostEqual(volume(a[0], a[1]) + volume(b[0], b[1]), 60000.0, delta=1.0)
        self.assertAlmostEqual(volume(a[0], a[1]), 30000.0, delta=1.0)
        self.assertAlmostEqual(volume(b[0], b[1]), 30000.0, delta=1.0)

    def test_split_offset_changes_ratio(self):
        obj = Object3D("box", make_primitive("box", {"width": 40, "height": 30, "depth": 50}), position=(0, 15, 0))
        a, b = split_object(obj, 0, 5)
        va = volume(a[0], a[1])
        vb = volume(b[0], b[1])
        self.assertGreater(va, vb)
        self.assertAlmostEqual(va + vb, 60000.0, delta=1.0)

    def test_split_plane_outside(self):
        obj = Object3D("box", make_primitive("box", {"width": 40, "height": 30, "depth": 50}), position=(0, 15, 0))
        with self.assertRaises(ValueError):
            split_object(obj, 0, 100)


if __name__ == "__main__":
    unittest.main()
