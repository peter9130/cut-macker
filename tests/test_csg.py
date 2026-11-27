"""Boolean CSG tests on closed primitive solids."""

from __future__ import annotations

import os
import tempfile
import unittest

from cutmacker.csg import boolean_mesh
from cutmacker.geometry import Object3D, Scene, make_primitive


def volume(world_vertices, faces) -> float:
    total = 0.0
    for face in faces:
        for k in range(1, len(face) - 1):
            a = world_vertices[face[0]]
            b = world_vertices[face[k]]
            c = world_vertices[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


def box(name: str, x: float) -> Object3D:
    return Object3D(name, make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(x, 10, 0))


class CsgTests(unittest.TestCase):
    def setUp(self):
        self.a = box("A", 0)
        self.b = box("B", 10)
        self.wa = self.a.world_vertices()
        self.wb = self.b.world_vertices()

    def test_overlapping_boolean_volumes(self):
        expected = {"union": 12000.0, "subtract": 4000.0, "intersect": 4000.0}
        for operation, target in expected.items():
            mesh, center = boolean_mesh(self.a.mesh, self.wa, self.b.mesh, self.wb, operation)
            world = [(v[0] + center[0], v[1] + center[1], v[2] + center[2]) for v in mesh.vertices]
            self.assertAlmostEqual(volume(world, mesh.faces), target, delta=0.5, msg=operation)
            self.assertEqual(mesh.kind, "boolean")

    def test_boolean_result_roundtrip(self):
        mesh, center = boolean_mesh(self.a.mesh, self.wa, self.b.mesh, self.wb, "subtract")
        scene = Scene()
        scene.add(Object3D("相减结果", mesh, position=center))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "boolean.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(loaded.objects[0].mesh.kind, "boolean")
            self.assertEqual(len(loaded.objects[0].mesh.faces), len(mesh.faces))

    def test_disjoint_union_and_empty_intersection(self):
        far = box("far", 100)
        wf = far.world_vertices()
        mesh, center = boolean_mesh(self.a.mesh, self.wa, far.mesh, wf, "union")
        world = [(v[0] + center[0], v[1] + center[1], v[2] + center[2]) for v in mesh.vertices]
        self.assertAlmostEqual(volume(world, mesh.faces), 16000.0, delta=0.5)
        with self.assertRaises(ValueError):
            boolean_mesh(self.a.mesh, self.wa, far.mesh, wf, "intersect")


if __name__ == "__main__":
    unittest.main()
