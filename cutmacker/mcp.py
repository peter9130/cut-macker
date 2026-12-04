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
import math
import sys
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .csg import boolean_mesh
from .geometry import History, Mesh, Object3D, Scene, Vec3, box, cone, cylinder, export_stl, make_primitive, pyramid, sphere, torus
from .holes import Hole, drill_holes, threaded_rod
from .sketch import SketchProfile, extrude_profile
from .sweep import sweep_profile

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "cut-macker"

PRIMITIVES = ("box", "cylinder", "sphere", "cone", "torus", "pyramid")


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _mesh_volume(mesh: Mesh) -> float:
    total = 0.0
    for face in mesh.faces:
        for k in range(1, len(face) - 1):
            a, b, c = mesh.vertices[face[0]], mesh.vertices[face[k]], mesh.vertices[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return abs(total)


def _world(mesh: Mesh, offset: Vec3) -> list[Vec3]:
    return [(v[0] + offset[0], v[1] + offset[1], v[2] + offset[2]) for v in mesh.vertices]


def _object_summary(obj: Object3D, scene: Scene) -> dict:
    lo, hi = obj.world_bounds()
    return {
        "id": obj.id,
        "name": obj.name,
        "kind": obj.mesh.kind,
        "position": [round(v, 3) for v in obj.position],
        "rotation": [round(v, 3) for v in obj.rotation],
        "scale": [round(v, 3) for v in obj.scale],
        "size": [round(hi[i] - lo[i], 3) for i in range(3)],
        "min": [round(v, 3) for v in lo],
        "max": [round(v, 3) for v in hi],
        "vertices": len(obj.mesh.vertices),
        "faces": len(obj.mesh.faces),
        "selected": obj.id in scene.selected_ids,
    }


def _add_mesh(scene: Scene, mesh: Mesh, name: str, center: Vec3) -> Object3D:
    obj = Object3D(name=name, mesh=mesh, position=center)
    return scene.add(obj, position=center)


def _find(scene: Scene, object_id: str) -> Object3D:
    obj = scene.find(str(object_id))
    if obj is None:
        raise ValueError(f"找不到对象 {object_id}")
    return obj


def _profile(points: Any) -> SketchProfile:
    if not isinstance(points, (list, tuple)) or len(points) < 3:
        raise ValueError("轮廓至少需要三个点")
    cleaned = []
    for p in points:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            raise ValueError("轮廓点必须是 [x, z] 形式")
        cleaned.append((float(p[0]), float(p[1])))
    return SketchProfile(cleaned)


def _path(points: Any) -> list[Vec3]:
    if not isinstance(points, (list, tuple)) or len(points) < 2:
        raise ValueError("路径至少需要两个点")
    out = []
    for p in points:
        if not isinstance(p, (list, tuple)) or len(p) < 3:
            raise ValueError("路径点必须是 [x, y, z] 形式")
        out.append((float(p[0]), float(p[1]), float(p[2])))
    return out


# ----------------------------------------------------------------------
# tools
# ----------------------------------------------------------------------
def tool_add_primitive(session: "Session", args: dict) -> dict:
    kind = str(args.get("kind", "")).lower()
    if kind not in PRIMITIVES:
        raise ValueError(f"kind 必须是 {', '.join(PRIMITIVES)} 之一")
    params = args.get("params") or {}
    if not isinstance(params, dict):
        raise ValueError("params 必须是对象")
    numeric = {k: float(v) for k, v in params.items()}
    obj = session.scene.add_primitive(kind, params=numeric, name=args.get("name"))
    if "position" in args:
        obj.position = tuple(float(v) for v in args["position"])
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene)}


def tool_list_objects(session: "Session", args: dict) -> dict:
    return {
        "project": session.scene.name,
        "count": len(session.scene.objects),
        "objects": [_object_summary(o, session.scene) for o in session.scene.objects],
    }


def tool_transform(session: "Session", args: dict) -> dict:
    obj = _find(session.scene, args.get("id"))
    for key in ("position", "rotation", "scale"):
        if key in args and args[key] is not None:
            values = tuple(float(v) for v in args[key])
            if len(values) != 3:
                raise ValueError(f"{key} 需要三个数值")
            if key == "scale" and any(v == 0 for v in values):
                raise ValueError("缩放不能为 0")
            setattr(obj, key, values)
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene)}


def tool_delete(session: "Session", args: dict) -> dict:
    ids = args.get("ids") or ([args["id"]] if args.get("id") else [])
    if not ids:
        raise ValueError("需要 id 或 ids")
    existing = [i for i in ids if session.scene.find(str(i))]
    session.scene.remove(existing)
    session.scene.dirty = True
    return {"removed": existing, "count": len(session.scene.objects)}


def tool_duplicate(session: "Session", args: dict) -> dict:
    obj = _find(session.scene, args.get("id"))
    copies = session.scene.duplicate([obj.id])
    session.scene.dirty = True
    return {"objects": [_object_summary(c, session.scene) for c in copies]}


def tool_boolean(session: "Session", args: dict) -> dict:
    a = _find(session.scene, args.get("a"))
    b = _find(session.scene, args.get("b"))
    operation = str(args.get("operation", "subtract")).lower()
    if operation not in ("union", "subtract", "intersect"):
        raise ValueError("operation 必须是 union / subtract / intersect")
    mesh, center = boolean_mesh(
        a.mesh, a.world_vertices(), b.mesh, b.world_vertices(), operation
    )
    keep_inputs = bool(args.get("keep_inputs", False))
    if not keep_inputs:
        session.scene.remove([a.id, b.id])
    label = {"union": "合并", "subtract": "相减", "intersect": "相交"}[operation]
    obj = _add_mesh(session.scene, mesh, f"实体 · 布尔{label}", center)
    session.scene.select(obj)
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene), "removed_inputs": not keep_inputs}


def tool_extrude(session: "Session", args: dict) -> dict:
    profile = _profile(args.get("points"))
    height = float(args.get("height", 10.0))
    mesh, center = extrude_profile(profile, height)
    obj = _add_mesh(session.scene, mesh, args.get("name") or "实体 · 拉伸", center)
    session.scene.select(obj)
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene)}


def tool_sweep(session: "Session", args: dict) -> dict:
    profile = _profile(args.get("points"))
    path = _path(args.get("path"))
    mesh, center = sweep_profile(
        profile,
        path,
        steps=int(args.get("steps", 48)),
        closed_path=bool(args.get("closed_path", False)),
    )
    obj = _add_mesh(session.scene, mesh, args.get("name") or "实体 · 扫掠", center)
    session.scene.select(obj)
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene)}


def tool_drill(session: "Session", args: dict) -> dict:
    obj = _find(session.scene, args.get("id"))
    raw = args.get("holes")
    if not isinstance(raw, list) or not raw:
        raise ValueError("holes 需要一个非空数组")
    holes = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("每个孔必须是对象")
        holes.append(
            Hole(
                x=float(item.get("x", 0.0)),
                z=float(item.get("z", 0.0)),
                diameter=float(item.get("diameter", 10.0)),
                depth=float(item.get("depth", 0.0)),
                sink=str(item.get("sink", "")),
                sink_diameter=float(item.get("sink_diameter", 0.0)),
                sink_depth=float(item.get("sink_depth", 0.0)),
                thread_pitch=float(item.get("thread_pitch", 0.0)),
            )
        )
    mesh, center = drill_holes(obj, holes, segments=int(args.get("segments", 32)))
    name = f"{obj.name} · 打孔"
    session.scene.remove([obj.id])
    new = _add_mesh(session.scene, mesh, name, center)
    session.scene.select(new)
    session.scene.dirty = True
    return {"object": _object_summary(new, session.scene)}


def tool_threaded_rod(session: "Session", args: dict) -> dict:
    mesh, center = threaded_rod(
        radius=float(args.get("radius", 6.0)),
        length=float(args.get("length", 40.0)),
        pitch=float(args.get("pitch", 2.0)),
        thread_height=args.get("thread_height"),
        segments=int(args.get("segments", 64)),
    )
    obj = _add_mesh(session.scene, mesh, args.get("name") or "实体 · 螺纹杆", center)
    session.scene.select(obj)
    session.scene.dirty = True
    return {"object": _object_summary(obj, session.scene)}


def tool_measure(session: "Session", args: dict) -> dict:
    target = args.get("id")
    objs = [_find(session.scene, target)] if target else list(session.scene.objects)
    if not objs:
        raise ValueError("场景里没有对象")
    results = []
    for obj in objs:
        lo, hi = obj.world_bounds()
        results.append(
            {
                "id": obj.id,
                "name": obj.name,
                "volume_mm3": round(_mesh_volume(obj.mesh) * abs(obj.scale[0] * obj.scale[1] * obj.scale[2]), 2),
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
    if not session.scene.objects:
        raise ValueError("场景为空，没有可导出的实体")
    triangles = export_stl(session.scene, str(target))
    return {"path": str(target), "triangles": triangles}


def tool_save_project(session: "Session", args: dict) -> dict:
    path = str(args.get("path") or "cut-macker.cutm")
    target = Path(path).expanduser()
    if target.suffix.lower() != ".cutm":
        target = target.with_suffix(".cutm")
    session.scene.save(str(target))
    return {"path": str(target), "objects": len(session.scene.objects)}


def tool_load_project(session: "Session", args: dict) -> dict:
    path = str(args.get("path") or "")
    if not path:
        raise ValueError("需要 path")
    scene = Scene.open(str(Path(path).expanduser()))
    session.scene = scene
    session.history = History(scene)
    return {"project": scene.name, "count": len(scene.objects)}


def tool_undo(session: "Session", args: dict) -> dict:
    session.history.undo()
    return {"objects": len(session.scene.objects)}


def tool_redo(session: "Session", args: dict) -> dict:
    session.history.redo()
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
]

# Tools that do not change the model (no undo snapshot, no history entry).
READ_ONLY = frozenset({"list_objects", "measure", "export_stl", "save_project", "undo", "redo"})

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
    "undo": tool_undo,
    "redo": tool_redo,
}


class Session:
    """One model plus its undo stack; the server keeps a single instance."""

    def __init__(self, scene: Scene | None = None) -> None:
        self.scene = scene or Scene()
        self.history = History(self.scene)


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
