"""Feature application and parametric rebuild.

Every constructive operation becomes a recorded *feature* whose arguments keep
the user's expressions (``"width - 2*wall"``).  Changing a parameter and calling
:func:`rebuild` clears the solids and replays the features in order, so the model
re-derives itself instead of being patched in place.

Features refer to objects by **name** (not id) so a replay produces the same
model even though ids are regenerated.
"""

from __future__ import annotations

from typing import Any

from .csg import boolean_mesh
from .geometry import Mesh, Object3D, Scene, Vec3, export_stl, make_primitive
from .holes import Hole, drill_holes, threaded_rod
from .params import ParameterSet
from .sketch import SketchProfile, extrude_profile
from .sweep import sweep_profile

PRIMITIVES = ("box", "cylinder", "sphere", "cone", "torus", "pyramid")
CREATION_OPS = ("add_primitive", "extrude", "sweep", "drill_holes", "threaded_rod")
FEATURE_OPS = CREATION_OPS + ("transform", "boolean", "delete_object", "duplicate_object")


def mesh_volume(mesh: Mesh) -> float:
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


def object_summary(obj: Object3D, scene: Scene) -> dict:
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


def add_mesh(scene: Scene, mesh: Mesh, name: str, center: Vec3) -> Object3D:
    obj = Object3D(name=name, mesh=mesh, position=center)
    return scene.add(obj, position=center)


def find_by_name(scene: Scene, name: str) -> Object3D:
    for obj in scene.objects:
        if obj.name == name:
            return obj
    raise ValueError(f"找不到对象 {name}")


# ----------------------------------------------------------------------
# individual features
# ----------------------------------------------------------------------
def _add_primitive(scene: Scene, params: ParameterSet, args: dict) -> dict:
    kind = str(args.get("kind", "")).lower()
    if kind not in PRIMITIVES:
        raise ValueError(f"kind 必须是 {', '.join(PRIMITIVES)} 之一")
    raw = args.get("params") or {}
    if not isinstance(raw, dict):
        raise ValueError("params 必须是对象")
    numeric = {k: params.resolve(v) for k, v in raw.items()}
    obj = scene.add_primitive(kind, params=numeric, name=args.get("name"))
    if args.get("position") is not None:
        obj.position = tuple(params.resolve(v) for v in args["position"])
    scene.dirty = True
    return {"object": object_summary(obj, scene)}


def _transform(scene: Scene, params: ParameterSet, args: dict) -> dict:
    obj = find_by_name(scene, str(args.get("target") or args.get("name") or ""))
    for key in ("position", "rotation", "scale"):
        if args.get(key) is not None:
            values = tuple(params.resolve(v) for v in args[key])
            if len(values) != 3:
                raise ValueError(f"{key} 需要三个数值")
            if key == "scale" and any(abs(v) < 1e-9 for v in values):
                raise ValueError("缩放不能为 0")
            setattr(obj, key, values)
    scene.dirty = True
    return {"object": object_summary(obj, scene)}


def _delete(scene: Scene, params: ParameterSet, args: dict) -> dict:
    names = args.get("targets") or ([args["target"]] if args.get("target") else [])
    if not names:
        raise ValueError("需要 target 或 targets")
    doomed = []
    for name in names:
        for candidate in scene.objects:
            if candidate.name == str(name):
                doomed.append(candidate.id)
    scene.remove(doomed)
    scene.dirty = True
    return {"removed": names, "count": len(scene.objects)}


def _duplicate(scene: Scene, params: ParameterSet, args: dict) -> dict:
    obj = find_by_name(scene, str(args.get("target") or ""))
    copies = scene.duplicate([obj.id])
    scene.dirty = True
    return {"objects": [object_summary(c, scene) for c in copies]}


def _boolean(scene: Scene, params: ParameterSet, args: dict) -> dict:
    a = find_by_name(scene, str(args.get("a") or ""))
    b = find_by_name(scene, str(args.get("b") or ""))
    operation = str(args.get("operation", "subtract")).lower()
    if operation not in ("union", "subtract", "intersect"):
        raise ValueError("operation 必须是 union / subtract / intersect")
    mesh, center = boolean_mesh(a.mesh, a.world_vertices(), b.mesh, b.world_vertices(), operation)
    keep = bool(args.get("keep_inputs", False))
    if not keep:
        scene.remove([a.id, b.id])
    label = {"union": "合并", "subtract": "相减", "intersect": "相交"}[operation]
    name = str(args.get("name") or f"实体 · 布尔{label}")
    obj = add_mesh(scene, mesh, name, center)
    scene.select(obj)
    scene.dirty = True
    return {"object": object_summary(obj, scene), "removed_inputs": not keep}


def _profile(params: ParameterSet, raw: Any) -> SketchProfile:
    if not isinstance(raw, (list, tuple)) or len(raw) < 3:
        raise ValueError("轮廓至少需要三个点")
    points = []
    for p in raw:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            raise ValueError("轮廓点必须是 [x, z] 形式")
        points.append((params.resolve(p[0]), params.resolve(p[1])))
    return SketchProfile(points)


def _path(params: ParameterSet, raw: Any) -> list[Vec3]:
    if not isinstance(raw, (list, tuple)) or len(raw) < 2:
        raise ValueError("路径至少需要两个点")
    out = []
    for p in raw:
        if not isinstance(p, (list, tuple)) or len(p) < 3:
            raise ValueError("路径点必须是 [x, y, z] 形式")
        out.append((params.resolve(p[0]), params.resolve(p[1]), params.resolve(p[2])))
    return out


def _extrude(scene: Scene, params: ParameterSet, args: dict) -> dict:
    profile = _profile(params, args.get("points"))
    mesh, center = extrude_profile(profile, params.resolve(args.get("height", 10.0)))
    name = str(args.get("name") or "实体 · 拉伸")
    obj = add_mesh(scene, mesh, name, center)
    scene.select(obj)
    scene.dirty = True
    return {"object": object_summary(obj, scene)}


def _sweep(scene: Scene, params: ParameterSet, args: dict) -> dict:
    profile = _profile(params, args.get("points"))
    path = _path(params, args.get("path"))
    mesh, center = sweep_profile(
        profile,
        path,
        steps=int(params.resolve(args.get("steps", 48))),
        closed_path=bool(args.get("closed_path", False)),
    )
    name = str(args.get("name") or "实体 · 扫掠")
    obj = add_mesh(scene, mesh, name, center)
    scene.select(obj)
    scene.dirty = True
    return {"object": object_summary(obj, scene)}


def _holes(params: ParameterSet, raw: Any) -> list[Hole]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("holes 需要一个非空数组")
    result = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("每个孔必须是对象")
        result.append(
            Hole(
                x=params.resolve(item.get("x", 0.0)),
                z=params.resolve(item.get("z", 0.0)),
                diameter=params.resolve(item.get("diameter", 10.0)),
                depth=params.resolve(item.get("depth", 0.0)),
                sink=str(item.get("sink", "")),
                sink_diameter=params.resolve(item.get("sink_diameter", 0.0)),
                sink_depth=params.resolve(item.get("sink_depth", 0.0)),
                thread_pitch=params.resolve(item.get("thread_pitch", 0.0)),
            )
        )
    return result


def _drill(scene: Scene, params: ParameterSet, args: dict) -> dict:
    target = args.get("target") or args.get("id")
    obj = scene.find(str(target)) if target and scene.find(str(target)) else find_by_name(scene, str(target or ""))
    holes = _holes(params, args.get("holes"))
    mesh, center = drill_holes(obj, holes, segments=int(params.resolve(args.get("segments", 32))))
    base = obj.name.split(" · 打孔")[0]
    name = str(args.get("name") or f"{base} · 打孔")
    scene.remove([obj.id])
    new = add_mesh(scene, mesh, name, center)
    scene.select(new)
    scene.dirty = True
    return {"object": object_summary(new, scene)}


def _threaded_rod(scene: Scene, params: ParameterSet, args: dict) -> dict:
    mesh, center = threaded_rod(
        radius=params.resolve(args.get("radius", 6.0)),
        length=params.resolve(args.get("length", 40.0)),
        pitch=params.resolve(args.get("pitch", 2.0)),
        thread_height=(params.resolve(args["thread_height"]) if args.get("thread_height") is not None else None),
        segments=int(params.resolve(args.get("segments", 64))),
    )
    name = str(args.get("name") or "实体 · 螺纹杆")
    obj = add_mesh(scene, mesh, name, center)
    scene.select(obj)
    scene.dirty = True
    return {"object": object_summary(obj, scene)}


_APPLY = {
    "add_primitive": _add_primitive,
    "transform": _transform,
    "delete_object": _delete,
    "duplicate_object": _duplicate,
    "boolean": _boolean,
    "extrude": _extrude,
    "sweep": _sweep,
    "drill_holes": _drill,
    "threaded_rod": _threaded_rod,
}


def apply_feature(scene: Scene, params: ParameterSet, op: str, args: dict) -> dict:
    handler = _APPLY.get(op)
    if handler is None:
        raise ValueError(f"未知特征：{op}")
    return handler(scene, params, args)


def record(scene: Scene, op: str, args: dict) -> None:
    scene.features.append({"op": op, "args": args})


def rebuild(scene: Scene) -> dict:
    """Re-derive every solid from the recorded features and current parameters."""
    features = list(scene.features)
    params = ParameterSet(scene.params)
    scene.objects.clear()
    scene.selected_ids.clear()
    scene._counter = 0
    errors: list[dict] = []
    for index, feature in enumerate(features):
        try:
            apply_feature(scene, params, feature["op"], feature.get("args") or {})
        except Exception as exc:  # keep going; report the failing feature
            errors.append({"index": index, "op": feature["op"], "error": str(exc)})
    scene.features = features
    scene.dirty = True
    return {
        "objects": len(scene.objects),
        "features": len(features),
        "errors": errors,
        "names": [o.name for o in scene.objects],
    }


def export(scene: Scene, path: str) -> int:
    if not scene.objects:
        raise ValueError("场景为空，没有可导出的实体")
    return export_stl(scene, path)
