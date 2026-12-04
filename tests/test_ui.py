"""Headless UI smoke tests (run offscreen)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from cutmacker.app import build_application
from cutmacker.geometry import Scene, build_sample_scene
from cutmacker.window import MainWindow


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.window, _args = build_application([])
        cls.window.resize(1440, 900)
        cls.window.show()
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.window.hide()
        cls.window.deleteLater()
        cls.app.processEvents()

    def setUp(self):
        self.window._replace_scene(build_sample_scene(), None)
        self.app.processEvents()

    def test_brand_menu_has_mcp_panel_entry(self):
        from PyQt6.QtWidgets import QMenu

        captured = {}
        original = QMenu.exec

        def fake_exec(self, *args, **kwargs):
            captured["titles"] = [action.text() for action in self.actions()]
            return None

        QMenu.exec = fake_exec
        try:
            self.window.show_project_menu()
        finally:
            QMenu.exec = original
        self.assertIn("MCP 控制面板…", captured["titles"])
        self.assertIn("检查更新…", captured["titles"])

    def test_mcp_panel_opens_and_shows_commands(self):
        from cutmacker.mcp_config import server_command
        from cutmacker.mcp_panel import McpPanel

        panel = McpPanel(self.window)
        try:
            texts = [child.toPlainText() for child in panel.findChildren(__import__("PyQt6.QtWidgets", fromlist=["QPlainTextEdit"]).QPlainTextEdit)]
            joined = "\n".join(texts)
            self.assertIn(server_command(sys.executable if hasattr(sys, "executable") else None) or "-m cutmacker.mcp", joined)
            self.assertIn("mcpServers", joined)
            self.assertIn("claude mcp add", joined)
        finally:
            panel.deleteLater()
            self.app.processEvents()

    def test_hole_panel_applies_and_records_feature(self):
        self.window._replace_scene(Scene(), None)
        viewport = self.window.viewport
        obj = viewport.scene.add_primitive("box", params={"width": 40, "height": 10, "depth": 40})
        viewport.scene.select(obj)
        viewport.open_hole_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._hole_panel)

        viewport._apply_hole(
            {
                "diameter": 8.0,
                "depth": 0.0,
                "sink": "",
                "sink_diameter": 0.0,
                "sink_depth": 0.0,
                "thread_pitch": 0.0,
                "x": 0.0,
                "z": 0.0,
            }
        )
        self.app.processEvents()
        self.assertIsNone(viewport._hole_panel)
        self.assertEqual(len(viewport.scene.objects), 1)
        self.assertIn("打孔", viewport.scene.objects[0].name)
        self.assertEqual(viewport.scene.features[-1]["op"], "drill_holes")

    def test_sweep_panel_builds_solid_from_selected_sketch(self):
        from cutmacker.sketch import SketchProfile, make_sketch_object

        scene = Scene()
        sketch = make_sketch_object(
            [SketchProfile([(-5.0, -5.0), (5.0, -5.0), (5.0, 5.0), (-5.0, 5.0)])],
            "草图",
        )
        scene.add(sketch, select=True)
        self.window._replace_scene(scene, None)
        viewport = self.window.viewport
        viewport.scene.select(sketch)
        viewport.open_sweep_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._sweep_panel)

        viewport._apply_sweep(
            {"path": [[0.0, 0.0, 0.0], [0.0, 40.0, 0.0]], "steps": 12, "closed_path": False}
        )
        self.app.processEvents()
        self.assertIsNone(viewport._sweep_panel)
        kinds = [o.mesh.kind for o in viewport.scene.objects]
        self.assertIn("sweep", kinds)
        self.assertEqual(viewport.scene.features[-1]["op"], "sweep")

    def test_window_and_overlay_geometry(self):
        self.assertGreater(self.window.width(), 1000)
        self.assertTrue(self.window.topbar.isVisible())
        self.assertTrue(self.window.viewport.view_cube.isVisible())
        self.assertTrue(self.window.sidebar.isVisible())

    def test_new_solids_share_default_color(self):
        from cutmacker.geometry import DEFAULT_OBJECT_COLOR

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.add_primitive("box")
        viewport.add_primitive("cylinder")
        viewport.add_primitive("sphere")
        self.assertTrue(all(o.color == DEFAULT_OBJECT_COLOR for o in self.window.scene.objects))

    def test_add_and_undo_each_tool(self):
        for kind in ("box", "cylinder", "sphere", "cone", "torus", "pyramid"):
            before = len(self.window.scene.objects)
            self.window.viewport.add_primitive(kind)
            self.assertEqual(len(self.window.scene.objects), before + 1)
            self.assertEqual(self.window.viewport._transform_tool, "move")
            self.window.undo()
            self.assertEqual(len(self.window.scene.objects), before)

    def test_pattern_and_align_commands(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        a = Object3D("A", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(0, 10, 0))
        b = Object3D("B", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(80, 10, 0))
        self.window.scene.add(a)
        self.window.scene.add(b, select=False)
        self.window.scene.selected_ids = {a.id, b.id}
        viewport._notify_selection()
        viewport.context.pattern_btn.click()
        self.app.processEvents()
        self.assertTrue(viewport._pattern_panel is not None)
        viewport._close_pattern_panel()
        viewport.apply_pattern({"kind": "rect", "count_x": 2, "count_z": 1, "spacing_x": 40, "spacing_z": 0})
        self.assertEqual(len(self.window.scene.objects), 4)
        copied_names = [o.name for o in self.window.scene.objects]
        self.assertEqual(len(copied_names), len(set(copied_names)))
        self.window.undo()
        self.assertEqual(len(self.window.scene.objects), 2)
        # History restores new object instances, so re-read the scene.
        a = next(o for o in self.window.scene.objects if o.name == "A")
        b = next(o for o in self.window.scene.objects if o.name == "B")
        self.window.scene.selected_ids = {a.id, b.id}
        viewport._notify_selection()
        viewport.align_selected("0:center")
        self.assertAlmostEqual(a.position[0], 40.0)
        self.assertAlmostEqual(b.position[0], 40.0)

    def test_selection_bounds_and_tools(self):
        pot = next(o for o in self.window.scene.objects if o.name == "陶瓷花盆")
        self.window.viewport.select_object_by_id(pot.id)
        self.assertTrue(self.window.viewport.context.isVisible())
        self.assertFalse(self.window.viewport.hint.isVisible())
        rect = self.window.viewport._selection_screen_rect()
        self.assertGreater(rect.width(), 10)
        for tool in ("move", "rotate", "scale"):
            self.window.viewport.set_transform_tool(tool)
            self.assertEqual(self.window.viewport.renderer.active_tool, tool)
            self.assertTrue(self.window.viewport.context.tool_buttons[tool].isChecked())

    def test_material_units_display_mode_and_camera(self):
        pot = next(o for o in self.window.scene.objects if o.name == "陶瓷花盆")
        self.window.viewport.select_object_by_id(pot.id)
        self.window.viewport.apply_material("#A9C0AC")
        self.assertEqual(pot.color, "#A9C0AC")
        self.window.viewport.set_units("cm")
        self.assertEqual(self.window.sidebar._unit, "cm")
        self.window.viewport.cycle_display_mode()
        self.assertIn(self.window.viewport.renderer.options.display_mode, ("shaded", "wireframe", "outlined"))
        self.window.viewport.toggle_projection()
        self.assertTrue(self.window.viewport.camera.ortho)
        self.window.viewport.fit_view(animate=False)
        self.window.viewport.set_standard_view("TOP")
        self.app.processEvents()

    def test_fillet_preview_apply_and_undo(self):
        self.window.viewport.add_primitive("box")
        box = self.window.scene.primary
        self.window.viewport.open_fillet_panel()
        self.assertTrue(self.window.viewport.has_fillet_panel())
        QTest.qWait(90)
        self.app.processEvents()
        self.assertEqual(box.mesh.kind, "rounded")
        panel = self.window.viewport._fillet_panel
        self.assertIsNotNone(panel)
        panel.spin.setValue(9.0)
        QTest.qWait(90)
        self.window.viewport.apply_fillet()
        self.app.processEvents()
        self.assertFalse(self.window.viewport.has_fillet_panel())
        self.assertEqual(self.window.scene.primary.mesh.kind, "rounded")
        self.window.undo()
        boxes = [o for o in self.window.scene.objects if o.name.startswith("长方体")]
        self.assertTrue(boxes)
        self.assertEqual(boxes[0].mesh.kind, "box")

    def test_fillet_is_cancelled_on_selection_change(self):
        self.window.viewport.add_primitive("box")
        box = self.window.scene.primary
        self.window.viewport.open_fillet_panel()
        QTest.qWait(60)
        other = next(o for o in self.window.scene.objects if o.name == "托盘")
        self.window.viewport.select_object_by_id(other.id)
        self.app.processEvents()
        self.assertFalse(self.window.viewport.has_fillet_panel())
        self.assertEqual(box.mesh.kind, "box")

    def test_resolution_font_scale(self):
        from cutmacker import theme

        self.assertEqual(theme.scale_for_height(720), 0.92)
        self.assertEqual(theme.scale_for_height(1000), 1.10)
        old = theme.ui_scale()
        try:
            theme.set_ui_scale(1.2)
            self.assertAlmostEqual(theme.font(10).pointSizeF(), 12.0, places=2)
        finally:
            theme.set_ui_scale(old)

    def test_interactive_quality_restores(self):
        from PyQt6.QtTest import QTest

        viewport = self.window.viewport
        # _replace_scene schedules a short fit animation; let it finish so it
        # cannot keep restarting the interaction idle timer.
        QTest.qWait(380)
        viewport._anim_timer.stop()
        viewport._begin_interaction()
        self.assertTrue(viewport.renderer.options.interactive)
        QTest.qWait(260)
        self.assertFalse(viewport.renderer.options.interactive)

    def test_sketch_base_cache_reused(self):
        from PyQt6.QtCore import QPointF
        from cutmacker.geometry import Scene

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport.grab()
        first = viewport._sketch_cache
        self.assertIsNotNone(first)
        viewport._sketch_cursor = (10.0, 10.0)
        viewport.grab()
        self.assertIs(viewport._sketch_cache, first)
        viewport.exit_sketch_mode()

    def test_sketch_button_entry(self):
        from cutmacker.geometry import Scene

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        self.window.topbar.sketch_btn.click()
        self.app.processEvents()
        self.assertTrue(self.window.viewport._sketch_mode)
        self.window.viewport.exit_sketch_mode()

    def test_sketch_actual_mouse_draw_and_extrude(self):
        from PyQt6.QtCore import QPoint, Qt
        from PyQt6.QtTest import QTest
        from cutmacker.geometry import Scene

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        QTest.qWait(360)
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        self.app.processEvents()

        def screen(x, z):
            pt = viewport.camera.project((x, 0.02, z), viewport.width(), viewport.height())
            return QPoint(int(pt.x()), int(pt.y()))

        # Real click-click rectangle, not the direct _sketch_click shortcut.
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, screen(-40, -20))
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, screen(30, 35))
        self.app.processEvents()
        self.assertEqual(len(viewport._sketch_profiles), 1)

        # Real drag-to-draw circle.
        viewport._set_sketch_tool("circle")
        c = screen(65, 0)
        radius = screen(90, 0)
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, c)
        QTest.mouseMove(viewport, radius)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, radius)
        self.app.processEvents()
        self.assertEqual(len(viewport._sketch_profiles), 2)

        viewport.sketch_bar.height_spin.setValue(60.0)
        viewport.sketch_bar.extrude_btn.click()
        self.app.processEvents()
        self.assertFalse(viewport._sketch_mode)
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertEqual(kinds.count("extruded"), 2)
        self.assertEqual(kinds.count("sketch"), 1)
        self.assertTrue(all(o.mesh.params.get("height") == 60.0 for o in self.window.scene.objects if o.mesh.kind == "extruded"))

    def test_boolean_ui_and_undo(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        a = Object3D("A", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(0, 10, 0))
        b = Object3D("B", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(10, 10, 0))
        self.window.scene.add(a)
        self.window.scene.add(b, select=False)
        self.window.scene.selected_ids = {a.id, b.id}
        viewport._notify_selection()
        viewport.boolean_selected("subtract")
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 1)
        result = self.window.scene.objects[0]
        self.assertEqual(result.mesh.kind, "boolean")
        self.assertEqual(result.name, "相减结果")
        self.window.undo()
        self.assertEqual(len(self.window.scene.objects), 2)

    def test_shell_ui_and_undo(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 40, "height": 40, "depth": 40}), position=(0, 20, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.open_shell_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._shell_panel)
        viewport.apply_shell(5.0)
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "shell")
        self.assertFalse(viewport._shell_panel is not None)
        self.window.undo()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "box")

    def test_chamfer_ui_and_undo(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 40, "height": 30, "depth": 50}), position=(0, 15, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.open_chamfer_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._chamfer_panel)
        viewport.apply_chamfer(5.0)
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "chamfered")
        self.window.undo()
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "box")

    def test_text_ui_and_undo(self):
        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.open_text_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._text_panel)
        viewport._text_panel.text_edit.setText("L")
        viewport._text_panel.height_spin.setValue(18.0)
        viewport._text_panel.thickness_spin.setValue(4.0)
        viewport._text_panel._apply()
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "text")
        self.assertAlmostEqual(self.window.scene.objects[0].mesh.size()[1], 4.0)
        self.window.undo()
        self.assertEqual(len(self.window.scene.objects), 0)

    def test_split_ui_and_undo(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 40, "height": 30, "depth": 50}), position=(0, 15, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.open_split_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._split_panel)
        viewport.apply_split(0, 0.0)
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 2)
        self.assertTrue(all(o.mesh.kind == "split" for o in self.window.scene.objects))
        self.window.undo()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertEqual(self.window.scene.objects[0].mesh.kind, "box")

    def test_pull_ui_and_undo(self):
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 20, "height": 30, "depth": 20}), position=(0, 15, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.open_pull_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._pull_panel)
        viewport.apply_pull(10.0)
        self.app.processEvents()
        self.assertEqual(len(self.window.scene.objects), 1)
        self.assertAlmostEqual(self.window.scene.objects[0].mesh.size()[1], 40.0)
        self.window.undo()
        self.assertAlmostEqual(self.window.scene.objects[0].mesh.size()[1], 30.0)

    def test_revolve_sketch_profile(self):
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(10, -5, 20, 5)]
        viewport.sketch_bar.set_profiles_ready(True)
        viewport._revolve_sketch("z")
        self.app.processEvents()
        self.assertFalse(viewport._sketch_mode)
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("revolved", kinds)
        self.assertIn("sketch", kinds)
        self.window.undo()
        self.assertEqual([o.mesh.kind for o in self.window.scene.objects], ["sketch"])

    def test_loft_sketch_profiles(self):
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-10, -10, 10, 10), rectangle_profile(-15, -15, 15, 15)]
        viewport.sketch_bar.set_profiles_ready(True)
        viewport.open_loft_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._loft_panel)
        viewport._apply_loft(30.0)
        self.app.processEvents()
        self.assertFalse(viewport._sketch_mode)
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("loft", kinds)
        self.assertIn("sketch", kinds)
        self.window.undo()
        self.assertEqual([o.mesh.kind for o in self.window.scene.objects], ["sketch"])

    def test_sketch_is_retained_on_canvas(self):
        from cutmacker.geometry import Scene
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-20, -20, 20, 20)]
        viewport.exit_sketch_mode()
        self.app.processEvents()
        sketch = self.window.scene.objects[0]
        self.assertEqual(sketch.mesh.kind, "sketch")
        self.assertEqual(len(sketch.mesh.params["profiles"]), 1)
        self.window.sidebar.refresh()
        # Drawing the retained overlay must not fail outside sketch mode, and
        # the empty-canvas placeholder must not cover a sketch.
        viewport.grab()
        self.assertFalse(viewport.renderer.options.show_empty_state)
        viewport.set_sketches_visible(False)
        viewport.grab()
        self.assertTrue(viewport.renderer.options.show_empty_state)
        self.assertFalse(viewport.has_visible_sketches())
        viewport.clear_sketches()
        self.assertEqual(len(self.window.scene.objects), 0)

    def test_sketch_retained_after_extrude_and_undo(self):
        from cutmacker.geometry import Scene
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-20, -20, 20, 20)]
        viewport._extrude_sketch()
        self.app.processEvents()
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("extruded", kinds)
        self.assertIn("sketch", kinds)
        self.window.undo()
        self.assertEqual([o.mesh.kind for o in self.window.scene.objects], ["sketch"])

    def test_move_retained_sketch_and_extrude(self):
        from cutmacker.geometry import Scene
        from cutmacker.sketch import rectangle_profile, sketch_world_contours

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-20, -20, 20, 20)]
        viewport.exit_sketch_mode()
        self.app.processEvents()
        sketch = next(o for o in self.window.scene.objects if o.mesh.kind == "sketch")
        old = sketch.position
        sketch.position = (old[0] + 25.0, old[1], old[2] + 10.0)
        viewport.scene.selected_ids = {sketch.id}
        viewport._notify_selection()
        viewport.open_sketch_extrude_panel()
        self.app.processEvents()
        self.assertIsNotNone(viewport._sketch_extrude_panel)
        viewport._apply_sketch_extrude(12.0)
        self.app.processEvents()
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("extruded", kinds)
        self.assertIn("sketch", kinds)
        extruded = next(o for o in self.window.scene.objects if o.mesh.kind == "extruded")
        self.assertAlmostEqual(extruded.position[0], 25.0, delta=1.0)
        # The sketch remains selectable by its projected contour.
        contour = sketch_world_contours(sketch)[0]
        pt = viewport.camera.project(contour[0], viewport.width(), viewport.height())
        self.assertIs(viewport.pick_sketch(pt.x(), pt.y()), sketch)
        self.window.undo()
        self.assertIn("sketch", [o.mesh.kind for o in self.window.scene.objects])

    def test_xyz_gizmo_axis_move(self):
        from PyQt6.QtCore import QPoint
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(0, 10, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.set_transform_tool("move")
        self.app.processEvents()
        gizmo = viewport._gizmo_geometry()
        self.assertEqual(len(gizmo), 3)
        x_axis = gizmo[0]
        mid = QPoint(
            int((x_axis["origin"].x() + x_axis["end"].x()) / 2),
            int((x_axis["origin"].y() + x_axis["end"].y()) / 2),
        )
        target = QPoint(
            int(mid.x() + x_axis["unit"].x() * 42 + 2),
            int(mid.y() + x_axis["unit"].y() * 42 + 2),
        )
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mid)
        QTest.mouseMove(viewport, target)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, target)
        self.app.processEvents()
        self.assertNotAlmostEqual(box.position[0], 0.0)
        self.assertAlmostEqual(box.position[1], 10.0)
        self.assertAlmostEqual(box.position[2], 0.0)

    def test_topbar_extrude_selected_sketch(self):
        from cutmacker.geometry import Scene
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-10, -10, 10, 10)]
        viewport.exit_sketch_mode()
        self.app.processEvents()
        sketch = next(o for o in self.window.scene.objects if o.mesh.kind == "sketch")
        viewport.select_object_by_id(sketch.id)
        self.window.topbar.pull_btn.click()
        self.app.processEvents()
        self.assertIsNotNone(viewport._sketch_extrude_panel)
        viewport._close_sketch_extrude_panel()

    def test_scale_xyz_axes(self):
        from PyQt6.QtCore import QPoint
        from cutmacker.geometry import Object3D, make_primitive

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        box = Object3D("box", make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=(0, 10, 0))
        self.window.scene.add(box)
        viewport._notify_selection()
        viewport.set_transform_tool("scale")
        self.app.processEvents()
        gizmo = viewport._gizmo_geometry()
        self.assertEqual(len(gizmo), 3)
        axis = gizmo[0]
        mid = QPoint(int((axis["origin"].x() + axis["end"].x()) / 2), int((axis["origin"].y() + axis["end"].y()) / 2))
        target = QPoint(int(mid.x() + axis["unit"].x() * 45), int(mid.y() + axis["unit"].y() * 45))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mid)
        QTest.mouseMove(viewport, target)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, target)
        self.app.processEvents()
        self.assertNotAlmostEqual(box.scale[0], 1.0)
        self.assertAlmostEqual(box.scale[1], 1.0)
        self.assertAlmostEqual(box.scale[2], 1.0)

    def test_sketch_up_axis_extrude(self):
        from PyQt6.QtCore import QPoint
        from cutmacker.geometry import Scene
        from cutmacker.sketch import rectangle_profile

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        viewport._sketch_profiles = [rectangle_profile(-15, -15, 15, 15)]
        viewport.exit_sketch_mode()
        self.app.processEvents()
        sketch = next(o for o in self.window.scene.objects if o.mesh.kind == "sketch")
        viewport.select_object_by_id(sketch.id)
        viewport.set_transform_tool("select")
        self.app.processEvents()
        geom = viewport._sketch_pull_geometry()
        self.assertIsNotNone(geom)
        _obj, origin, end = geom
        mid = QPoint(int(origin.x()), int((origin.y() + end.y()) / 2))
        target = QPoint(int(origin.x()), int(origin.y() - 75))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mid)
        QTest.mouseMove(viewport, target)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, target)
        self.app.processEvents()
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("extruded", kinds)
        self.assertIn("sketch", kinds)

    def test_sketch_mode_and_extrusion(self):
        from PyQt6.QtCore import QPointF
        from cutmacker.geometry import Scene

        self.window._replace_scene(Scene(), None)
        self.app.processEvents()
        viewport = self.window.viewport
        viewport.enter_sketch_mode()
        self.assertTrue(viewport._sketch_mode)
        self.assertTrue(viewport.sketch_bar.isVisible())

        def screen(x, z):
            pt = viewport.camera.project((x, 0.02, z), viewport.width(), viewport.height())
            return QPointF(pt.x(), pt.y())

        viewport._sketch_click(screen(-30, -20))
        viewport._sketch_click(screen(30, 20))
        self.assertEqual(len(viewport._sketch_profiles), 1)
        viewport._extrude_sketch()
        self.app.processEvents()
        self.assertFalse(viewport._sketch_mode)
        kinds = [o.mesh.kind for o in self.window.scene.objects]
        self.assertIn("extruded", kinds)
        self.assertIn("sketch", kinds)

    def test_fillet_entry_points(self):
        self.window.viewport.add_primitive("box")
        self.app.processEvents()
        self.window.viewport.context.fillet_btn.click()
        self.app.processEvents()
        self.assertTrue(self.window.viewport.has_fillet_panel())
        self.window.viewport.cancel_fillet()
        self.window._handle_top_action("fillet")
        self.app.processEvents()
        self.assertTrue(self.window.viewport.has_fillet_panel())
        self.window.viewport.cancel_fillet()

    def test_screenshot_and_export_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "ui.png")
            self.assertTrue(self.window.grab().save(image, "PNG"))
            self.assertGreater(os.path.getsize(image), 50_000)
            project = os.path.join(tmp, "ui.cutm")
            self.window.scene.save(project)
            loaded = Scene.open(project)
            self.assertEqual(len(loaded.objects), 6)


if __name__ == "__main__":
    unittest.main()
