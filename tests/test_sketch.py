"""Sketch profile and extrusion tests."""

from __future__ import annotations

import os
import tempfile
import unittest

from cutmacker.geometry import Scene
from cutmacker.sketch import (
    SketchProfile,
    circle_profile,
    ensure_ccw,
    extrude_profile,
    polygon_profile,
    rectangle_profile,
    triangulate,
)


class SketchGeometryTests(unittest.TestCase):
    def test_rectangle_extrusion(self):
        profile = rectangle_profile(10, 20, 50, 60)
        self.assertAlmostEqual(profile.area, 1600.0)
        mesh, center = extrude_profile(profile, 12)
        self.assertEqual(mesh.kind, "extruded")
        self.assertEqual(center, (30.0, 6.0, 40.0))
        self.assertEqual(mesh.size(), (40.0, 12.0, 40.0))
        self.assertEqual(len(mesh.faces), 6)

    def test_circle_extrusion(self):
        profile = circle_profile(0, 0, 20, 32)
        mesh, center = extrude_profile(profile, 10)
        self.assertAlmostEqual(center[0], 0.0, places=6)
        self.assertAlmostEqual(center[1], 5.0, places=6)
        self.assertAlmostEqual(center[2], 0.0, places=6)
        self.assertAlmostEqual(mesh.size()[0], 40.0, places=3)
        self.assertAlmostEqual(mesh.size()[1], 10.0)
        self.assertEqual(mesh.params["profile_kind"], "circle")

    def test_concave_polygon_triangulation(self):
        points = ensure_ccw([(0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)])
        profile = SketchProfile(points, "polyline")
        tris = triangulate(points)
        self.assertEqual(len(tris), 4)
        mesh, _center = extrude_profile(profile, 6)
        self.assertGreater(len(mesh.faces), 10)

    def test_polygon_profile(self):
        profile = polygon_profile(0, 0, 20, 6)
        self.assertEqual(len(profile.points), 6)
        self.assertGreater(profile.area, 900)

    def test_sketch_object_roundtrip(self):
        from cutmacker.sketch import make_sketch_object

        scene = Scene()
        obj = make_sketch_object([rectangle_profile(-10, -5, 10, 5)], "草图 A")
        scene.add(obj)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sketch_object.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(loaded.objects[0].mesh.kind, "sketch")
            self.assertEqual(loaded.objects[0].name, "草图 A")
            self.assertEqual(len(loaded.objects[0].mesh.params["profiles"]), 1)

    def test_scene_sketches_roundtrip(self):
        scene = Scene()
        scene.sketches.append({
            "id": "sk1",
            "name": "草图 1",
            "visible": True,
            "profiles": [{"points": [[0, 0], [10, 0], [10, 10]], "kind": "polyline", "closed": True, "label": "轮廓"}],
        })
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sketch.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(len(loaded.sketches), 1)
            self.assertEqual(loaded.sketches[0]["profiles"][0]["points"][2], [10, 10])

    def test_extruded_mesh_roundtrip(self):
        profile = rectangle_profile(-20, -10, 20, 10)
        mesh, center = extrude_profile(profile, 8)
        scene = Scene()
        from cutmacker.geometry import Object3D

        scene.add(Object3D(name="拉伸矩形", mesh=mesh, position=center))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sketch.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            self.assertEqual(loaded.objects[0].mesh.kind, "extruded")
            self.assertEqual(len(loaded.objects[0].mesh.faces), len(mesh.faces))


if __name__ == "__main__":
    unittest.main()
