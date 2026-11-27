"""Chamfer geometry tests."""

from __future__ import annotations

import os
import tempfile
import unittest

from cutmacker.chamfer import build_chamfered_box, inspect_chamfer
from cutmacker.geometry import Object3D, Scene, make_primitive


def volume(mesh) -> float:
    total = 0.0
    for face in mesh.faces:
        for k in range(1, len(face) - 1):
            a = mesh.vertices[face[0]]
            b = mesh.vertices[face[k]]
            c = mesh.vertices[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


class ChamferTests(unittest.TestCase):
    def test_box_chamfer_geometry(self):
        params = {"width": 40, "height": 30, "depth": 50}
        mesh = build_chamfered_box(params, 5)
        self.assertEqual(mesh.kind, "chamfered")
        self.assertEqual(mesh.size(), (40.0, 30.0, 50.0))
        self.assertGreater(len(mesh.faces), 8)
        self.assertLess(volume(mesh), 60000.0)
        self.assertGreater(volume(mesh), 0.0)
        self.assertIn("chamfer", mesh.params)

    def test_chamfer_zero_and_inspection(self):
        box = make_primitive("box", {"width": 40, "height": 30, "depth": 50})
        info = inspect_chamfer(box)
        self.assertTrue(info.supported)
        self.assertAlmostEqual(info.max_size, 13.5)
        mesh = build_chamfered_box(box.params, 0)
        self.assertEqual(mesh.kind, "box")
        sphere = Object3D("s", make_primitive("sphere", {}))
        self.assertFalse(inspect_chamfer(sphere.mesh).supported)

    def test_chamfer_save_roundtrip(self):
        mesh = build_chamfered_box({"width": 40, "height": 30, "depth": 50}, 4)
        scene = Scene()
        scene.add(Object3D("倒角结果", mesh))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "chamfer.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(loaded.objects[0].mesh.kind, "chamfered")
            self.assertEqual(len(loaded.objects[0].mesh.faces), len(mesh.faces))


if __name__ == "__main__":
    unittest.main()
