"""Holes, counterbores and helical threads on top of the CSG kernel."""

from __future__ import annotations

import math
import unittest

from cutmacker.geometry import Mesh, Object3D, box, cylinder
from cutmacker.holes import Hole, drill_holes, hole_tool, threaded_cylinder, threaded_rod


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


def plate() -> Object3D:
    return Object3D("板", box(40.0, 10.0, 40.0))


class HoleTests(unittest.TestCase):
    def test_through_hole_removes_a_cylinder(self):
        obj = plate()
        before = volume(obj.mesh)
        mesh, _center = drill_holes(obj, [Hole(diameter=8.0)], segments=24)
        after = volume(mesh)
        expected = math.pi * 4.0 ** 2 * 10.0
        self.assertGreater(before - after, expected * 0.85)
        self.assertLess(before - after, expected * 1.2)

    def test_blind_hole_removes_less(self):
        obj = plate()
        before = volume(obj.mesh)
        through, _ = drill_holes(obj, [Hole(diameter=8.0)], segments=20)
        blind, _ = drill_holes(obj, [Hole(diameter=8.0, depth=4.0)], segments=20)
        self.assertGreater(volume(blind), volume(through))

    def test_counterbore_removes_more_than_plain(self):
        obj = plate()
        plain, _ = drill_holes(obj, [Hole(diameter=6.0)], segments=20)
        bored, _ = drill_holes(
            obj,
            [Hole(diameter=6.0, sink="counterbore", sink_diameter=12.0, sink_depth=3.0)],
            segments=20,
        )
        self.assertLess(volume(bored), volume(plain))

    def test_two_holes_remove_more_than_one(self):
        obj = plate()
        one, _ = drill_holes(obj, [Hole(x=-8.0, diameter=6.0)], segments=20)
        two, _ = drill_holes(
            obj,
            [Hole(x=-8.0, diameter=6.0), Hole(x=8.0, diameter=6.0)],
            segments=20,
        )
        self.assertLess(volume(two), volume(one))

    def test_rejects_empty_hole_list(self):
        with self.assertRaises(ValueError):
            drill_holes(plate(), [])


class ThreadTests(unittest.TestCase):
    def test_threaded_cylinder_is_watertight_and_positive(self):
        mesh = threaded_cylinder(radius=5.0, height=20.0, pitch=2.0)
        self.assertEqual(mesh.kind, "thread")
        self.assertGreater(volume(mesh), 0.0)
        self.assertGreater(len(mesh.faces), 100)
        # Every ring uses the same vertex count, so the grid is closed.
        self.assertEqual(len(mesh.vertices) % 64, 2)

    def test_threaded_rod_has_more_material_than_plain(self):
        core = cylinder(6.0, 30.0, segments=64)
        rod, _center = threaded_rod(radius=6.0, length=30.0, pitch=2.0, segments=64)
        self.assertGreater(volume(rod), volume(core))
        self.assertLess(volume(rod), volume(core) * 1.8)

    def test_threaded_hole_tool_is_smaller_than_plain(self):
        plain, _ = hole_tool(Hole(diameter=10.0), depth=12.0, top_y=0.0, segments=32)
        tapped, _ = hole_tool(
            Hole(diameter=10.0, thread_pitch=2.0), depth=12.0, top_y=0.0, segments=32
        )
        self.assertLess(volume(tapped), volume(plain))


if __name__ == "__main__":
    unittest.main()
