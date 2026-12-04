"""Sweep feature: closed profile dragged along a 3D path."""

from __future__ import annotations

import math
import unittest

from cutmacker.geometry import Mesh
from cutmacker.sketch import SketchProfile
from cutmacker.sweep import sweep_profile


def square(size: float = 10.0) -> SketchProfile:
    h = size / 2
    return SketchProfile([(-h, -h), (h, -h), (h, h), (-h, h)], kind="polyline")


def volume(mesh: Mesh) -> float:
    total = 0.0
    for face in mesh.faces:
        for k in range(1, len(face) - 1):
            a, b, c = mesh.vertices[face[0]], mesh.vertices[face[k]], mesh.vertices[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return abs(total)


class SweepTests(unittest.TestCase):
    def test_straight_path_matches_prism(self):
        profile = square(10.0)
        path = [(0.0, 0.0, 0.0), (0.0, 100.0, 0.0)]
        mesh, center = sweep_profile(profile, path, steps=12)
        self.assertEqual(mesh.kind, "sweep")
        self.assertAlmostEqual(volume(mesh), 10.0 * 10.0 * 100.0, delta=10.0)
        self.assertAlmostEqual(center[1], 50.0, delta=1.0)
        # 12 rings × 4 sides, plus 2 caps of 2 triangles each.
        self.assertEqual(len(mesh.vertices), 12 * 4)
        self.assertEqual(len(mesh.faces), 11 * 4 + 4)

    def test_curved_path_produces_solid(self):
        profile = square(8.0)
        path = [
            (0.0, 0.0, 0.0),
            (60.0, 0.0, 0.0),
            (60.0, 40.0, 0.0),
            (60.0, 80.0, 0.0),
        ]
        mesh, center = sweep_profile(profile, path, steps=32)
        lo = [min(v[i] for v in mesh.vertices) for i in range(3)]
        hi = [max(v[i] for v in mesh.vertices) for i in range(3)]
        for i in range(3):
            self.assertAlmostEqual(lo[i] + hi[i], 0.0, delta=0.5)
        self.assertGreater(volume(mesh), 8.0 * 8.0 * 100.0 * 0.8)
        self.assertAlmostEqual(center[0], 30.0, delta=2.0)

    def test_closed_path_is_ring(self):
        profile = square(6.0)
        radius = 40.0
        path = [
            (radius * math.cos(2 * math.pi * i / 16), 0.0, radius * math.sin(2 * math.pi * i / 16))
            for i in range(16)
        ]
        mesh, center = sweep_profile(profile, path, steps=32, closed_path=True)
        self.assertGreater(volume(mesh), 1.0)
        ys = [v[1] for v in mesh.vertices]
        self.assertLess(max(ys) - min(ys), 12.0)
        self.assertEqual(mesh.params["closed_path"], True)
        self.assertAlmostEqual(center[0], 0.0, delta=6.0)

    def test_duplicate_points_are_merged(self):
        path = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 50.0, 0.0)]
        mesh, _center = sweep_profile(square(4.0), path, steps=6)
        self.assertGreater(volume(mesh), 1.0)

    def test_rejects_degenerate_input(self):
        with self.assertRaises(ValueError):
            sweep_profile(SketchProfile([(0.0, 0.0), (1.0, 0.0)]), [(0, 0, 0), (0, 10, 0)])
        with self.assertRaises(ValueError):
            sweep_profile(square(), [(0.0, 0.0, 0.0)])
        with self.assertRaises(ValueError):
            sweep_profile(square(), [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)])


if __name__ == "__main__":
    unittest.main()
