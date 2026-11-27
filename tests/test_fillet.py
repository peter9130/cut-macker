"""Rounded-edge geometry and Fillet tool tests."""

from __future__ import annotations

import os
import tempfile
import unittest

from cutmacker.fillet import build_rounded_mesh, inspect_mesh
from cutmacker.geometry import Object3D, Scene, make_primitive


class FilletGeometryTests(unittest.TestCase):
    def test_supported_primitives(self):
        box_info = inspect_mesh(make_primitive("box"))
        cylinder_info = inspect_mesh(make_primitive("cylinder"))
        frustum_info = inspect_mesh(make_primitive("frustum", {"radius": 38, "top_radius": 55, "height": 62}))
        cone_info = inspect_mesh(make_primitive("cone"))
        self.assertTrue(box_info.supported)
        self.assertTrue(cylinder_info.supported)
        self.assertTrue(frustum_info.supported)
        self.assertTrue(cone_info.supported)
        self.assertGreater(box_info.max_radius, 1)
        self.assertGreater(cylinder_info.max_radius, 1)
        self.assertGreater(frustum_info.max_radius, 0.5)

    def test_unsupported_shapes_are_reported(self):
        for kind in ("sphere", "torus", "pyramid"):
            info = inspect_mesh(make_primitive(kind))
            self.assertFalse(info.supported, kind)
            self.assertTrue(info.message)

    def test_rounded_box_preserves_outer_size(self):
        base = make_primitive("box", {"width": 90, "height": 70, "depth": 50})
        info = inspect_mesh(base)
        rounded = build_rounded_mesh(info, info.max_radius * 0.6)
        self.assertEqual(rounded.kind, "rounded")
        self.assertGreater(len(rounded.faces), 500)
        for got, want in zip(rounded.size(), base.size()):
            self.assertAlmostEqual(got, want, places=2)
        self.assertEqual(rounded.params["base_kind"], "box")
        self.assertGreater(rounded.params["radius"], 0)

    def test_rounded_cylinder_and_frustum_preserve_size(self):
        for params in (
            {"radius": 35, "height": 60, "top_radius": 35, "segments": 48},
            {"radius": 45, "height": 35, "top_radius": 62, "segments": 48},
        ):
            base = make_primitive("cylinder", params)
            info = inspect_mesh(base)
            self.assertTrue(info.supported)
            rounded = build_rounded_mesh(info, info.max_radius * 0.55)
            for got, want in zip(rounded.size(), base.size()):
                self.assertAlmostEqual(got, want, places=2)

    def test_rounded_mesh_survives_save_and_edit(self):
        scene = Scene()
        base_info = inspect_mesh(make_primitive("box", {"width": 70, "height": 50, "depth": 70}))
        scene.add(Object3D(name="Round Box", mesh=build_rounded_mesh(base_info, 9)))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "rounded.cutm")
            scene.save(path)
            loaded = Scene.open(path)
            mesh = loaded.objects[0].mesh
            self.assertEqual(mesh.kind, "rounded")
            self.assertGreater(len(mesh.faces), 500)
            info = inspect_mesh(mesh)
            self.assertTrue(info.supported)
            self.assertEqual(info.base_kind, "box")
            self.assertAlmostEqual(info.current_radius, 9)

    def test_rounded_cone_geometry(self):
        base = make_primitive("cone")
        info = inspect_mesh(base)
        self.assertTrue(info.supported)
        rounded = build_rounded_mesh(info, 8)
        self.assertEqual(rounded.kind, "rounded")
        self.assertEqual(rounded.params["base_kind"], "cone")
        lo, hi = rounded.bounds()
        # A cone apex fillet trims both the tip and the sharp base rim.
        self.assertLess(hi[1], base.bounds()[1][1])
        self.assertLessEqual(hi[0], 38.0 + 0.01)

    def test_rounded_mesh_can_be_edited_again(self):
        base = make_primitive("box", {"width": 80, "height": 60, "depth": 80})
        info = inspect_mesh(base)
        rounded = build_rounded_mesh(info, 8)
        obj = Object3D(name="Rounded", mesh=rounded)
        info2 = inspect_mesh(obj.mesh)
        self.assertTrue(info2.supported)
        self.assertEqual(info2.base_kind, "box")
        self.assertAlmostEqual(info2.current_radius, 8)
        changed = build_rounded_mesh(info2, 12)
        self.assertAlmostEqual(changed.params["radius"], 12)


if __name__ == "__main__":
    unittest.main()
