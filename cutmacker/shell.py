"""Open-top shell construction for simple solid primitives.

The shell is built as a true CSG subtraction of an inset cavity from the
original solid.  Only the top face is opened, matching the common 123D
shell workflow without face-selection support.
"""

from __future__ import annotations

import math

from .csg import boolean_mesh
from .geometry import Mesh, Object3D, Vec3, make_primitive


def shell_limits(obj: Object3D) -> tuple[float, float] | None:
    """Return (default_thickness, max_thickness) in world millimetres."""
    mesh = obj.mesh
    p = mesh.params or {}
    sx, sy, sz = (abs(obj.scale[0]), abs(obj.scale[1]), abs(obj.scale[2]))
    kind = mesh.kind
    if kind == "box":
        w = float(p.get("width", 80)) * sx
        h = float(p.get("height", 60)) * sy
        d = float(p.get("depth", 80)) * sz
        largest = min(w, h, d) * 0.45
    elif kind == "cylinder":
        r = float(p.get("radius", 35))
        h = float(p.get("height", 60)) * sy
        radial = 2.0 * r * min(sx, sz)
        largest = min(radial, h) * 0.45
    else:
        return None
    if largest < 0.6:
        return None
    default = max(0.5, min(4.0, largest * 0.18))
    return default, largest


def build_shell(obj: Object3D, thickness_mm: float) -> tuple[Mesh, Vec3]:
    mesh = obj.mesh
    p = dict(mesh.params or {})
    kind = mesh.kind
    t = max(0.2, float(thickness_mm))
    sx, sy, sz = (abs(obj.scale[0]), abs(obj.scale[1]), abs(obj.scale[2]))
    sx, sy, sz = max(sx, 1e-4), max(sy, 1e-4), max(sz, 1e-4)
    tx, ty, tz = t / sx, t / sy, t / sz
    if kind == "box":
        w = float(p.get("width", 80))
        h = float(p.get("height", 60))
        d = float(p.get("depth", 80))
        cw = w - 2.0 * tx
        cd = d - 2.0 * tz
        if cw < 0.2 or cd < 0.2 or h - ty < 0.2:
            raise ValueError("壁厚过大，无法抽壳")
        extension = max(1.0, h * 0.1)
        floor_y = -h / 2.0 + ty
        top_y = h / 2.0 + extension
        cavity_h = top_y - floor_y
        cavity_center_y = (top_y + floor_y) / 2.0
        cavity = make_primitive("box", {"width": cw, "height": cavity_h, "depth": cd})
        cavity.vertices = [(v[0], v[1] + cavity_center_y, v[2]) for v in cavity.vertices]
    elif kind == "cylinder":
        r = float(p.get("radius", 35))
        h = float(p.get("height", 60))
        segments = int(p.get("segments", 48))
        # Radial wall uses the average X/Z scale; vertical floor uses Y.
        tr = t / max(1e-4, (sx + sz) / 2.0)
        cr = r - tr
        if cr < 0.2 or h - ty < 0.2:
            raise ValueError("壁厚过大，无法抽壳")
        extension = max(1.0, h * 0.1)
        floor_y = -h / 2.0 + ty
        top_y = h / 2.0 + extension
        cavity_h = top_y - floor_y
        cavity_center_y = (top_y + floor_y) / 2.0
        cavity = make_primitive("cylinder", {"radius": cr, "height": cavity_h, "segments": segments})
        cavity.vertices = [(v[0], v[1] + cavity_center_y, v[2]) for v in cavity.vertices]
    else:
        raise ValueError("当前抽壳支持长方体与圆柱")
    cut = Object3D(
        name="抽壳工具",
        mesh=cavity,
        position=obj.position,
        rotation=obj.rotation,
        scale=obj.scale,
    )
    outer_world = obj.world_vertices()
    inner_world = cut.world_vertices()
    result, center = boolean_mesh(mesh, outer_world, cavity, inner_world, "subtract")
    result.kind = "shell"
    result.params = {"source_kind": kind, "thickness": t, "open_face": "top"}
    return result, center
