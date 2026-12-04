"""Model Context Protocol server for Cut-Macker (stdio, JSON-RPC 2.0).

An AI agent drives the same modelling kernel the GUI uses: primitives, sketch
extrusion, sweep, holes/threads, booleans, transforms, measurement, STL export
and project save/load.  No window is created, so it runs headless on servers and
inside agent sandboxes.

    python -m cutmacker.mcp            # new empty model
    python -m cutmacker.mcp part.cutm  # open an existing project

Configure it in an MCP client as: ``command: python``, ``args: -m cutmacker.mcp``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

from . import __version__
from . import build
from .build import (
    apply_feature,
    find_by_name,
    mesh_volume,
    object_summary,
    rebuild,
    record,
)
from .geometry import History, Scene
from .params import ParameterSet

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "cut-macker"

PRIMITIVES = ("box", "cylinder", "sphere", "cone", "torus", "pyramid")


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _target_name(session: "Session", args: dict, key: str = "id") -> str:
    value = args.get(key) or args.get("target")
    if not value:
        raise ValueError(f"需要 {key}")
    obj = session.scene.find(str(value))
    if obj is None:
        obj = next((o for o in session.scene.objects if o.name == str(value)), None)
    if obj is None:
        raise ValueError(f"找不到对象 {value}")
    return obj.name


def _run(session: "Session", op: str, args: dict) -> dict:
    """Apply a feature, then keep the resolved-name version in the feature log."""
    payload = apply_feature(session.scene, session.params, op, args)
    record(session.scene, op, args)
    return payload


def tool_add_primitive(session: "Session", args: dict) -> dict:
    return _run(session, "add_primitive", args)


def tool_list_objects(session: "Session", args: dict) -> dict:
    return {
        "project": session.scene.name,
        "count": len(session.scene.objects),
        "objects": [object_summary(o, session.scene) for o in session.scene.objects],
    }


def tool_transform(session: "Session", args: dict) -> dict:
    name = _target_name(session, args)
    payload = _run(session, "transform", {"target": name, **{k: args[k] for k in ("position", "rotation", "scale") if k in args}})
    return payload


def tool_delete(session: "Session", args: dict) -> dict:
    ids = args.get("ids") or ([args["id"]] if args.get("id") else [])
    if not ids:
        raise ValueError("需要 id 或 ids")
    names = [_target_name(session, {"id": i}) for i in ids]
    return _run(session, "delete_object", {"targets": names})


def tool_duplicate(session: "Session", args: dict) -> dict:
    name = _target_name(session, args)
    return _run(session, "duplicate_object", {"target": name})


def tool_boolean(session: "Session", args: dict) -> dict:
    a = _target_name(session, {"id": args.get("a")})
    b = _target_name(session, {"id": args.get("b")})
    payload = {
        "a": a,
        "b": b,
        "operation": str(args.get("operation", "subtract")).lower(),
        "keep_inputs": bool(args.get("keep_inputs", False)),
    }
    if args.get("name"):
        payload["name"] = args["name"]
    return _run(session, "boolean", payload)


def tool_extrude(session: "Session", args: dict) -> dict:
    return _run(session, "extrude", args)


def tool_sweep(session: "Session", args: dict) -> dict:
    return _run(session, "sweep", args)


def tool_drill(session: "Session", args: dict) -> dict:
    name = _target_name(session, args)
    payload = {"target": name, "holes": args.get("holes")}
    if args.get("segments") is not None:
        payload["segments"] = args["segments"]
    if args.get("name"):
        payload["name"] = args["name"]
    return _run(session, "drill_holes", payload)


def tool_threaded_rod(session: "Session", args: dict) -> dict:
    return _run(session, "threaded_rod", args)


def tool_measure(session: "Session", args: dict) -> dict:
    target = args.get("id")
    objs = [find_by_name(session.scene, _target_name(session, {"id": target}))] if target else list(session.scene.objects)
    if not objs:
        raise ValueError("场景里没有对象")
    results = []
    for obj in objs:
        lo, hi = obj.world_bounds()
        scale = abs(obj.scale[0] * obj.scale[1] * obj.scale[2])
        results.append(
            {
                "id": obj.id,
                "name": obj.name,
                "volume_mm3": round(mesh_volume(obj.mesh) * scale, 2),
                "size_mm": [round(hi[i] - lo[i], 3) for i in range(3)],
                "center_mm": [round((lo[i] + hi[i]) / 2, 3) for i in range(3)],
            }
        )
    return {"objects": results, "total_volume_mm3": round(sum(r["volume_mm3"] for r in results), 2)}


def tool_export_stl(session: "Session", args: dict) -> dict:
    path = str(args.get("path") or "cut-macker-export.stl")
    target = Path(path).expanduser()
    if target.suffix.lower() != ".stl":
        target = target.with_suffix(".stl")
    triangles = build.export(session.scene, str(target))
    return {"path": str(target), "triangles": triangles}


def tool_save_project(session: "Session", args: dict) -> dict:
    path = str(args.get("path") or "cut-macker.cutm")
    target = Path(path).expanduser()
    if target.suffix.lower() != ".cutm":
        target = target.with_suffix(".cutm")
    session.scene.params = session.params.raw()
    session.scene.save(str(target))
    return {"path": str(target), "objects": len(session.scene.objects), "features": len(session.scene.features)}


def tool_load_project(session: "Session", args: dict) -> dict:
    path = str(args.get("path") or "")
    if not path:
        raise ValueError("需要 path")
    scene = Scene.open(str(Path(path).expanduser()))
    session.scene = scene
    session.history = History(scene)
    session.params = ParameterSet(scene.params)
    return {"project": scene.name, "count": len(scene.objects), "features": len(scene.features)}


def tool_list_parameters(session: "Session", args: dict) -> dict:
    return {"parameters": session.params.table(), "count": len(session.params)}


def tool_set_parameter(session: "Session", args: dict) -> dict:
    name = args.get("name")
    value = args.get("value")
    if name is None or value is None:
        raise ValueError("需要 name 与 value")
    session.params.set(str(name), value)
    session.scene.params = session.params.raw()
    rebuilt = None
    if args.get("rebuild", True):
        rebuilt = rebuild(session.scene)
    row = next((r for r in session.params.table() if r["name"] == str(name)), None)
    return {"parameter": row, "rebuilt": rebuilt}


def tool_delete_parameter(session: "Session", args: dict) -> dict:
    name = str(args.get("name") or "")
    if not name:
        raise ValueError("需要 name")
    removed = session.params.delete(name)
    if not removed:
        raise ValueError(f"没有参数 {name}")
    session.scene.params = session.params.raw()
    rebuilt = rebuild(session.scene) if args.get("rebuild", True) else None
    return {"removed": name, "rebuilt": rebuilt}


def tool_rebuild(session: "Session", args: dict) -> dict:
    session.scene.params = session.params.raw()
    return rebuild(session.scene)


def tool_undo(session: "Session", args: dict) -> dict:
    session.history.undo()
    session.params = ParameterSet(session.scene.params)
    return {"objects": len(session.scene.objects)}


def tool_redo(session: "Session", args: dict) -> dict:
    session.history.redo()
    session.params = ParameterSet(session.scene.params)
    return {"objects": len(session.scene.objects)}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_objects",
        "description": "列出当前模型里的所有对象（尺寸、位置、面数）。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "add_primitive",
        "description": "添加图元：box / cylinder / sphere / cone / torus / pyramid。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(PRIMITIVES)},
                "params": {"type": "object", "description": "尺寸参数，单位为毫米"},
                "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "name": {"type": "string"},
            },
            "required": ["kind"],
            "additionalProperties": False,
        },
    },
    {
        "name": "transform",
        "description": "设置对象的位置 / 旋转（度）/ 缩放。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "rotation": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                "scale": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
            },
            "required": ["id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "delete_object",
        "description": "按 id（或 ids 数组）删除对象。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "ids": {"type": "array", "items": {"type": "string"}},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "duplicate_object",
        "description": "复制一个对象。",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "boolean",
        "description": "两个实体做布尔：union / subtract / intersect（默认 subtract）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "operation": {"type": "string", "enum": ["union", "subtract", "intersect"]},
                "keep_inputs": {"type": "boolean"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    },
    {
        "name": "extrude",
        "description": "把 XZ 平面上的闭合轮廓拉伸成实体（points 为 [[x,z], ...]）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}, "minItems": 3},
                "height": {"type": "number"},
                "name": {"type": "string"},
            },
            "required": ["points", "height"],
            "additionalProperties": False,
        },
    },
    {
        "name": "sweep",
        "description": "把闭合轮廓沿 3D 路径扫掠成实体（path 为 [[x,y,z], ...]）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}, "minItems": 3},
                "path": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}, "minItems": 2},
                "steps": {"type": "integer", "minimum": 2, "maximum": 240},
                "closed_path": {"type": "boolean"},
                "name": {"type": "string"},
            },
            "required": ["points", "path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "drill_holes",
        "description": "在对象顶面打孔，可选沉头/锥沉头与螺纹（thread_pitch）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "segments": {"type": "integer", "minimum": 8, "maximum": 96},
                "holes": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "properties": {
                            "x": {"type": "number"},
                            "z": {"type": "number"},
                            "diameter": {"type": "number"},
                            "depth": {"type": "number", "description": "0 表示通孔"},
                            "sink": {"type": "string", "enum": ["", "counterbore", "countersink"]},
                            "sink_diameter": {"type": "number"},
                            "sink_depth": {"type": "number"},
                            "thread_pitch": {"type": "number"},
                        },
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["id", "holes"],
            "additionalProperties": False,
        },
    },
    {
        "name": "threaded_rod",
        "description": "生成带外螺纹的圆柱杆。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "radius": {"type": "number"},
                "length": {"type": "number"},
                "pitch": {"type": "number"},
                "thread_height": {"type": "number"},
                "segments": {"type": "integer", "minimum": 16, "maximum": 160},
                "name": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "measure",
        "description": "测量对象体积与包围盒；不传 id 则测量全部。",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "export_stl",
        "description": "把当前模型导出为二进制 STL。",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "save_project",
        "description": "保存 .cutm 工程文件。",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "load_project",
        "description": "打开 .cutm 工程文件，替换当前模型。",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "undo",
        "description": "撤销上一步操作。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "redo",
        "description": "重做。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "list_parameters",
        "description": "列出命名参数及其当前求值结果（含错误提示）。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "set_parameter",
        "description": "设置/更新命名参数（数字或表达式，如 'width - 2*wall'），默认立即重建模型。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "value": {"type": ["number", "string"]},
                "rebuild": {"type": "boolean"},
            },
            "required": ["name", "value"],
            "additionalProperties": False,
        },
    },
    {
        "name": "delete_parameter",
        "description": "删除命名参数，默认立即重建。",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "rebuild": {"type": "boolean"}},
            "required": ["name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "rebuild",
        "description": "按当前参数重放所有特征，重建整个模型；返回失败特征列表。",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

# Tools that do not change the model (no undo snapshot, no history entry).
READ_ONLY = frozenset({"list_objects", "measure", "export_stl", "save_project", "list_parameters", "undo", "redo"})

HANDLERS: dict[str, Callable[["Session", dict], dict]] = {
    "list_objects": tool_list_objects,
    "add_primitive": tool_add_primitive,
    "transform": tool_transform,
    "delete_object": tool_delete,
    "duplicate_object": tool_duplicate,
    "boolean": tool_boolean,
    "extrude": tool_extrude,
    "sweep": tool_sweep,
    "drill_holes": tool_drill,
    "threaded_rod": tool_threaded_rod,
    "measure": tool_measure,
    "export_stl": tool_export_stl,
    "save_project": tool_save_project,
    "load_project": tool_load_project,
    "list_parameters": tool_list_parameters,
    "set_parameter": tool_set_parameter,
    "delete_parameter": tool_delete_parameter,
    "rebuild": tool_rebuild,
    "undo": tool_undo,
    "redo": tool_redo,
}


class Session:
    """One model plus its undo stack; the server keeps a single instance."""

    def __init__(self, scene: Scene | None = None) -> None:
        self.scene = scene or Scene()
        self.history = History(self.scene)
        self.params = ParameterSet(self.scene.params)


# ----------------------------------------------------------------------
# JSON-RPC plumbing
# ----------------------------------------------------------------------
def _response(request_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle(session: Session, message: dict) -> dict | None:
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}
    if method is None:
        return _error(request_id, -32600, "invalid request")

    if method == "initialize":
        return _response(
            request_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": __version__},
            },
        )
    if method == "notifications/initialized" or method.startswith("notifications/"):
        return None
    if method == "ping":
        return _response(request_id, {})
    if method == "tools/list":
        return _response(request_id, {"tools": TOOLS})
    if method == "tools/call":
        name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return _error(request_id, -32602, f"unknown tool: {name}")
        if not isinstance(args, dict):
            return _error(request_id, -32602, "arguments must be an object")
        skip_history = name in READ_ONLY
        if not skip_history:
            session.history.begin()
        try:
            payload = handler(session, args)
        except Exception as exc:  # surfaced to the agent as a failed tool call
            if not skip_history:
                session.history.cancel()
            return _response(
                request_id,
                {"content": [{"type": "text", "text": f"错误：{exc}"}], "isError": True},
            )
        if not skip_history:
            session.history.commit()
        return _response(
            request_id,
            {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": False},
        )
    return _error(request_id, -32601, f"method not found: {method}")


def serve(stdin=None, stdout=None, session: Session | None = None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    session = session or Session()
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            stdout.write(json.dumps(_error(None, -32700, f"parse error: {exc}")) + "\n")
            stdout.flush()
            continue
        reply = handle(session, message) if isinstance(message, dict) else _error(None, -32600, "invalid request")
        if reply is not None:
            stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    scene = None
    if argv and not argv[0].startswith("-"):
        scene = Scene.open(argv[0])
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    return serve(session=Session(scene))


if __name__ == "__main__":
    raise SystemExit(main())
