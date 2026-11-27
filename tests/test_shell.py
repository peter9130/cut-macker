"""Shell geometry tests."""

from __future__ import annotations

import os
import tempfile
import unittest

from cutmacker.geometry import Object3D, Scene, make_primitive
from cutmacker.shell import build_shell, shell_limits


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


class ShellTests(unittest.TestCase):
    def test_box_shell_volume_and_limits(self):
        obj = Object3D("box", make_primitive("box", {"width": 40, "height": 40, "depth": 40}), position=(0, 20, 0))
        limits = shell_limits(obj)
        self.assertIsNotNone(limits)
        mesh, center = build_shell(obj, 5)
        self.assertEqual(mesh.kind, "shell")
        # Open-top box: outer 40^3 minus a 30 x 30 x 35 cavity.
        self.assertAlmostEqual(volume(mesh, center), 64000.0 - 31500.0, delta=1.0)

    def test_cylinder_shell(self):
        obj = Object3D("cyl", make_primitive("cylinder", {"radius": 20, "height": 40, "segments": 32}), position=(0, 20, 0))
        mesh, center = build_shell(obj, 5)
        self.assertEqual(mesh.kind, "shell")
        self.assertGreater(len(mesh.faces), 20)
        self.assertLess(volume(mesh, center), 50265.0)

    def test_unsupported_and_save_roundtrip(self):
        sphere = Object3D("sphere", make_primitive("sphere", {}))
        self.assertIsNone(shell_limits(sphere))
        box = Object3D("box", make_primitive("box", {"width": 40, "height": 40, "depth": 40}), position=(0, 20, 0))
        mesh, center = build_shell(box, 4)
        scene = Scene()
        scene.add(Object3D("抽壳结果", mesh, position=center))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "shell.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(loaded.objects[0].mesh.kind, "shell")
            self.assertEqual(len(loaded.objects[0].mesh.faces), len(mesh.faces))


if __name__ == "__main__":
    unittest.main()
