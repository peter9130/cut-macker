"""MCP server: JSON-RPC framing and the modelling tools it exposes."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from cutmacker import mcp


def call(session, name, arguments=None, request_id=1):
    reply = mcp.handle(
        session,
        {"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": {"name": name, "arguments": arguments or {}}},
    )
    result = reply["result"]
    text = result["content"][0]["text"]
    payload = None if result["isError"] else json.loads(text)
    return result["isError"], payload, text


class ProtocolTests(unittest.TestCase):
    def test_initialize_and_tools_list(self):
        session = mcp.Session()
        init = mcp.handle(session, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "cut-macker")
        self.assertIn("tools", init["result"]["capabilities"])

        listed = mcp.handle(session, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        for expected in ("add_primitive", "sweep", "drill_holes", "threaded_rod", "boolean", "export_stl", "undo"):
            self.assertIn(expected, names)
        for tool in listed["result"]["tools"]:
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_ping_notifications_and_unknown_method(self):
        session = mcp.Session()
        self.assertEqual(mcp.handle(session, {"jsonrpc": "2.0", "id": 1, "method": "ping"})["result"], {})
        self.assertIsNone(mcp.handle(session, {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        unknown = mcp.handle(session, {"jsonrpc": "2.0", "id": 2, "method": "nope"})
        self.assertEqual(unknown["error"]["code"], -32601)
        missing = mcp.handle(session, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}})
        self.assertEqual(missing["error"]["code"], -32602)

    def test_stdio_framing(self):
        stdin = io.StringIO(
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"
            + "not json\n"
        )
        stdout = io.StringIO()
        self.assertEqual(mcp.serve(stdin, stdout), 0)
        lines = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "cut-macker")
        self.assertIn("tools", lines[1]["result"])
        self.assertEqual(lines[2]["error"]["code"], -32700)


class ModellingTests(unittest.TestCase):
    def setUp(self):
        self.session = mcp.Session()

    def test_primitive_transform_and_measure(self):
        err, payload, _ = call(self.session, "add_primitive", {"kind": "box", "params": {"width": 20, "height": 10, "depth": 20}})
        self.assertFalse(err)
        obj_id = payload["object"]["id"]
        self.assertEqual(payload["object"]["size"], [20.0, 10.0, 10.0][:1] + [10.0, 20.0])

        err, payload, _ = call(self.session, "transform", {"id": obj_id, "position": [0, 5, 0]})
        self.assertFalse(err)
        self.assertEqual(payload["object"]["position"], [0.0, 5.0, 0.0])

        err, payload, _ = call(self.session, "measure", {"id": obj_id})
        self.assertFalse(err)
        self.assertGreater(payload["objects"][0]["volume_mm3"], 0)

    def test_boolean_removes_inputs(self):
        _, a, _ = call(self.session, "add_primitive", {"kind": "box", "params": {"width": 20, "height": 20, "depth": 20}})
        _, b, _ = call(self.session, "add_primitive", {"kind": "cylinder", "params": {"radius": 6, "height": 40}})
        err, payload, _ = call(self.session, "boolean", {"a": a["object"]["id"], "b": b["object"]["id"], "operation": "subtract"})
        self.assertFalse(err)
        _, listed, _ = call(self.session, "list_objects")
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["objects"][0]["id"], payload["object"]["id"])

    def test_boolean_keep_inputs(self):
        _, a, _ = call(self.session, "add_primitive", {"kind": "box"})
        _, b, _ = call(self.session, "add_primitive", {"kind": "sphere", "params": {"radius": 20}})
        err, _payload, _ = call(
            self.session, "boolean",
            {"a": a["object"]["id"], "b": b["object"]["id"], "operation": "union", "keep_inputs": True},
        )
        self.assertFalse(err)
        _, listed, _ = call(self.session, "list_objects")
        self.assertEqual(listed["count"], 3)

    def test_extrude_sweep_and_holes(self):
        square = [[-10, -10], [10, -10], [10, 10], [-10, 10]]
        err, ext, _ = call(self.session, "extrude", {"points": square, "height": 12})
        self.assertFalse(err)
        self.assertAlmostEqual(ext["object"]["size"][1], 12.0, places=3)

        err, swept, _ = call(self.session, "sweep", {"points": square, "path": [[0, 0, 0], [0, 50, 0]], "steps": 12})
        self.assertFalse(err)
        # The square profile lives in the plane perpendicular to the path, so the
        # path direction (Y) only spans the 50 mm of travel.
        self.assertAlmostEqual(swept["object"]["size"][1], 50.0, delta=1.0)

        err, drilled, _ = call(
            self.session,
            "drill_holes",
            {"id": ext["object"]["id"], "holes": [{"diameter": 6.0}, {"x": 5, "z": 5, "diameter": 3.0}]},
        )
        self.assertFalse(err)
        self.assertIn("打孔", drilled["object"]["name"])

    def test_threaded_rod(self):
        err, payload, _ = call(self.session, "threaded_rod", {"radius": 4, "length": 20, "pitch": 2})
        self.assertFalse(err)
        self.assertEqual(payload["object"]["kind"], "thread")
        self.assertGreater(payload["object"]["faces"], 100)

    def test_undo_redo(self):
        _, first, _ = call(self.session, "add_primitive", {"kind": "box"})
        call(self.session, "add_primitive", {"kind": "sphere"})
        _, listed, _ = call(self.session, "list_objects")
        self.assertEqual(listed["count"], 2)
        call(self.session, "undo")
        _, listed, _ = call(self.session, "list_objects")
        self.assertEqual(listed["count"], 1)
        call(self.session, "redo")
        _, listed, _ = call(self.session, "list_objects")
        self.assertEqual(listed["count"], 2)

    def test_export_save_load(self):
        call(self.session, "add_primitive", {"kind": "box"})
        with tempfile.TemporaryDirectory() as tmp:
            stl = Path(tmp) / "part.stl"
            err, payload, _ = call(self.session, "export_stl", {"path": str(stl)})
            self.assertFalse(err)
            self.assertTrue(stl.exists())
            self.assertGreater(payload["triangles"], 0)
            self.assertGreater(stl.stat().st_size, 84)

            project = Path(tmp) / "part.cutm"
            err, _payload, _ = call(self.session, "save_project", {"path": str(project)})
            self.assertFalse(err)
            self.assertTrue(project.exists())

            fresh = mcp.Session()
            err, payload, _ = call(fresh, "load_project", {"path": str(project)})
            self.assertFalse(err)
            self.assertEqual(payload["count"], 1)

    def test_errors_are_reported(self):
        err, payload, text = call(self.session, "add_primitive", {"kind": "dodecahedron"})
        self.assertTrue(err)
        self.assertIsNone(payload)
        self.assertIn("kind", text)

        err, _, text = call(self.session, "measure", {"id": "missing"})
        self.assertTrue(err)
        self.assertIn("找不到", text)

        err, _, text = call(self.session, "extrude", {"points": [[0, 0], [1, 0]], "height": 1})
        self.assertTrue(err)
        self.assertIn("三个点", text)


if __name__ == "__main__":
    unittest.main()
