"""Geometry, serialization, undo and export tests."""

from __future__ import annotations

import os
import struct
import tempfile
import unittest

from cutmacker.geometry import (
    History,
    Mesh,
    Object3D,
    Scene,
    build_sample_scene,
    cylinder,
    export_stl,
    make_primitive,
    shade_hex,
    succulent_leaf,
    v_dot,
)


class PrimitiveTests(unittest.TestCase):
    def test_all_primitives_have_geometry(self):
        for kind in ("box", "cylinder", "sphere", "cone", "torus", "pyramid"):
            mesh = make_primitive(kind)
            self.assertGreater(len(mesh.vertices), 4, kind)
            self.assertGreaterEqual(len(mesh.faces), 6, kind)
            size = mesh.size()
            self.assertGreater(size[0], 0)
            self.assertGreater(size[1], 0)
            self.assertGreater(size[2], 0)

    def test_cylinder_frustum(self):
        mesh = cylinder(10, 20, top_radius=4, segments=16)
        self.assertEqual(mesh.kind, "frustum")
        self.assertAlmostEqual(mesh.size()[0], 20, places=4)
        self.assertAlmostEqual(mesh.size()[1], 20, places=4)

    def test_leaf_is_closed_and_pointed(self):
        mesh = succulent_leaf(40, 12, 3, segments=12, rings=6)
        self.assertGreater(len(mesh.faces), 40)
        lo, hi = mesh.bounds()
        self.assertLess(lo[1], 0)
        self.assertGreater(hi[1], 0)
        self.assertAlmostEqual(hi[2], 20.0, places=4)


class SceneTests(unittest.TestCase):
    def test_sample_scene(self):
        scene = build_sample_scene()
        self.assertEqual(len(scene.objects), 6)
        names = [obj.name for obj in scene.objects]
        self.assertIn("陶瓷花盆", names)
        self.assertIn("外层叶片", names)
        bounds = scene.bounds()
        self.assertIsNotNone(bounds)
        lo, hi = bounds
        self.assertGreater(hi[1], 100)

    def test_world_transform(self):
        obj = Object3D(
            name="Box",
            mesh=make_primitive("box", {"width": 10, "height": 10, "depth": 10}),
            position=(5, 6, 7),
            scale=(2, 1, 1),
        )
        lo, hi = obj.world_bounds()
        self.assertAlmostEqual(lo[0], -5)
        self.assertAlmostEqual(hi[0], 15)
        self.assertAlmostEqual(lo[1], 1)
        self.assertAlmostEqual(hi[2], 12)

    def test_serialization_roundtrip_with_compound(self):
        scene = build_sample_scene()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.cutm")
            scene.save(path)
            self.assertTrue(os.path.exists(path))
            loaded = Scene.open(path)
            self.assertEqual(len(loaded.objects), len(scene.objects))
            self.assertEqual(loaded.objects[0].name, scene.objects[0].name)
            # Compound foliage is serialized as raw vertices / faces.
            foliage = next(obj for obj in loaded.objects if obj.name == "外层叶片")
            self.assertGreater(len(foliage.mesh.faces), 100)

    def test_history_preserves_selection(self):
        scene = Scene()
        history = History(scene)
        history.begin()
        scene.add_primitive("box")
        history.commit()
        box_id = scene.primary.id
        self.assertEqual(scene.selected_ids, {box_id})
        self.assertTrue(history.undo())
        self.assertEqual(len(scene.objects), 0)
        self.assertEqual(scene.selected_ids, set())
        self.assertTrue(history.redo())
        self.assertEqual(len(scene.objects), 1)
        self.assertEqual(scene.selected_ids, {box_id})

    def test_stl_export(self):
        scene = build_sample_scene()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.stl")
            triangles = export_stl(scene, path)
            self.assertGreater(triangles, 1000)
            data = open(path, "rb").read()
            stored = struct.unpack("<I", data[80:84])[0]
            self.assertEqual(stored, triangles)
            self.assertAlmostEqual(len(data), 84 + triangles * 50)


class ColourTests(unittest.TestCase):
    def test_shade(self):
        color = shade_hex("#C9B7EC", 0.5)
        self.assertRegex(color, r"^#[0-9A-F]{6}$")


if __name__ == "__main__":
    unittest.main()
