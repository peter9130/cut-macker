"""Simple top-face Press/Pull for parametric solids."""

from __future__ import annotations

import math

from .geometry import Mesh, Object3D, Vec3, make_primitive
from .sketch import SketchProfile, extrude_profile

SUPPORTED = ("box", "cylinder", "cone", "frustum", "extruded")


def pull_info(obj: Object3D) -> dict | None:
    mesh = obj.mesh
    if mesh.kind not in SUPPORTED:
        return None
    if abs(obj.rotation[0]) > 1e-5 or abs(obj.rotation[2]) > 1e-5:
        return None
    sy = obj.scale[1]
    if sy <= 1e-5:
        return None
    params = dict(mesh.params)
    if mesh.kind == "extruded":
        h = float(params.get("height", 1.0))
    else:
        h = float(params.get("height", 60.0))
    world_h = h * sy
    return {
        "kind": mesh.kind,
        "params": params,
        "height": h,
        "world_height": world_h,
        "max_out": max(1.0, world_h * 4.0),
        "max_in": max(0.5, world_h - 0.5),
    }


def pull_object(obj: Object3D, distance_mm: float) -> tuple[Mesh, Vec3]:
    info = pull_info(obj)
    if info is None:
        raise ValueError("推拉仅支持长方体、圆柱、圆锥、圆台或草图拉伸实体")
    sy = abs(obj.scale[1])
    old_h = float(info["height"])
    new_h = old_h + float(distance_mm) / sy
    if new_h < 0.5:
        raise ValueError("推拉后厚度过小")
    params = dict(info["params"])
    center: Vec3
    if info["kind"] == "extruded":
        profile = params.get("profile", [])
        if len(profile) < 3:
            raise ValueError("拉伸轮廓数据缺失")
        mesh, center = extrude_profile(
            SketchProfile([tuple(p) for p in profile], params.get("profile_kind", "polyline")),
            new_h,
        )
        mesh.kind = "extruded"
        mesh.params = {"height": new_h, "plane": "ground", "profile": params.get("profile", []),
                       "profile_kind": params.get("profile_kind", "polyline"),
                       "profile_label": params.get("profile_label", "轮廓")}
    else:
        params["height"] = new_h
        mesh = make_primitive(info["kind"], params)
        center = (obj.position[0], obj.position[1], obj.position[2])
    base_y = obj.position[1] - old_h * sy / 2.0
    new_y = base_y + new_h * sy / 2.0
    return mesh, (obj.position[0], new_y, obj.position[2])
