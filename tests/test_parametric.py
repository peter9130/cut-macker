"""Parametric rebuild: features replay with the current parameter values."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from cutmacker import build, mcp
from cutmacker.geometry import Scene
from cutmacker.params import ParameterSet


def make_scene(params: dict, features: list[tuple[str, dict]]) -> Scene:
    scene = Scene()
    scene.params = dict(params)
    ps = ParameterSet(scene.params)
    for op, args in features:
        build.apply_feature(scene, ps, op, args)
        build.record(scene, op, args)
    return scene


BOX = (
    "add_primitive",
    {"kind": "box", "params": {"width": "width", "height": "height", "depth": "width"}},
)


class RebuildTests(unittest.TestCase):
    def test_parameter_change_rebuilds_geometry(self):
        scene = make_scene({"width": 40, "height": 10}, [BOX])
        self.assertEqual([round(v, 3) for v in scene.objects[0].mesh.size()], [40.0, 10.0, 40.0])

        scene.params["width"] = 80
        report = build.rebuild(scene)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["objects"], 1)
        self.assertEqual([round(v, 3) for v in scene.objects[0].mesh.size()], [80.0, 10.0, 80.0])

    def test_expressions_inside_feature_arguments(self):
        features = [
            BOX,
            (
                "drill_holes",
                {
                    "target": "长方体",
                    "holes": [{"diameter": "width / 8", "x": "width / 4", "z": "-width / 4"}],
                },
            ),
        ]
        scene = make_scene({"width": 40, "height": 8}, features)
        self.assertEqual(len(scene.objects), 1)
        self.assertIn("打孔", scene.objects[0].name)

        scene.params["width"] = 80
        report = build.rebuild(scene)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["names"], ["长方体 · 打孔"])

    def test_rebuild_reports_broken_features(self):
        scene = make_scene({"width": 40, "height": 10}, [BOX])
        scene.params["height"] = "1 / 0"  # still a number in isolation, fails when box needs it
        report = build.rebuild(scene)
        self.assertEqual(report["objects"], 0)
        self.assertEqual(len(report["errors"]), 1)
        self.assertIn("除数", report["errors"][0]["error"])

    def test_feature_log_survives_save_and_open(self):
        scene = make_scene({"width": 30, "height": 12}, [BOX])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "part.cutm"
            scene.save(str(path))
            raw = json.loads(path.read_text())
            self.assertEqual(raw["params"], {"width": 30, "height": 12})
            self.assertEqual(raw["features"][0]["op"], "add_primitive")

            reopened = Scene.open(str(path))
            self.assertEqual(reopened.params["width"], 30)
            reopened.params["width"] = 60
            report = build.rebuild(reopened)
            self.assertEqual(report["errors"], [])
            self.assertEqual(round(reopened.objects[0].mesh.size()[0], 3), 60.0)

    def test_boolean_feature_replays_by_name(self):
        features = [
            ("add_primitive", {"kind": "box", "params": {"width": 20, "height": 20, "depth": 20}, "name": "底板"}),
            ("add_primitive", {"kind": "cylinder", "params": {"radius": 5, "height": 40}, "name": "销"}),
            ("boolean", {"a": "底板", "b": "销", "operation": "subtract", "name": "减完"}),
        ]
        scene = make_scene({}, features)
        self.assertEqual([o.name for o in scene.objects], ["减完"])
        report = build.rebuild(scene)
        self.assertEqual(report["errors"], [])
        self.assertEqual([o.name for o in scene.objects], ["减完"])


class McpParameterTests(unittest.TestCase):
    def _call(self, session, name, arguments=None):
        reply = mcp.handle(
            session,
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments or {}}},
        )
        result = reply["result"]
        text = result["content"][0]["text"]
        return result["isError"], (None if result["isError"] else json.loads(text)), text

    def test_set_parameter_rebuilds_the_model(self):
        session = mcp.Session()
        err, _payload, text = self._call(session, "set_parameter", {"name": "width", "value": 40})
        self.assertFalse(err, text)
        err, payload, text = self._call(
            session, "add_primitive", {"kind": "box", "params": {"width": "width", "depth": "width", "height": 10}}
        )
        self.assertFalse(err, text)
        self.assertEqual(payload["object"]["size"], [40.0, 10.0, 40.0])

        err, payload, text = self._call(session, "set_parameter", {"name": "width", "value": "40 + 20"})
        self.assertFalse(err, text)
        self.assertEqual(payload["parameter"]["value"], 60.0)
        self.assertEqual(payload["rebuilt"]["objects"], 1)

        err, listed, _ = self._call(session, "list_objects")
        self.assertEqual(listed["objects"][0]["size"], [60.0, 10.0, 60.0])

    def test_list_and_delete_parameters(self):
        session = mcp.Session()
        self._call(session, "add_primitive", {"kind": "box", "params": {"width": "10"}})
        self._call(session, "set_parameter", {"name": "wall", "value": 2})
        err, payload, _ = self._call(session, "list_parameters", {})
        self.assertFalse(err)
        names = {row["name"] for row in payload["parameters"]}
        self.assertEqual(names, {"wall"})

        err, payload, _ = self._call(session, "delete_parameter", {"name": "wall"})
        self.assertFalse(err)
        self.assertEqual(payload["removed"], "wall")

    def test_rebuild_tool(self):
        session = mcp.Session()
        self._call(session, "add_primitive", {"kind": "box", "params": {"width": "20"}})
        session.params.set("width", 90)
        err, payload, _ = self._call(session, "rebuild", {})
        self.assertFalse(err)
        self.assertEqual(payload["objects"], 1)
        self.assertEqual(payload["errors"], [])


if __name__ == "__main__":
    unittest.main()
