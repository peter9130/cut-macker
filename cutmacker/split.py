"""Plane splitting via CSG intersection with two half-space boxes."""

from __future__ import annotations

import math

from .csg import boolean_mesh
from .geometry import Mesh, Object3D, Vec3, make_primitive


def split_limits(obj: Object3D) -> tuple[float, float, Vec3]:
    """Return (object_center_axis, half_extent_axis, size) for the picker."""
    lo, hi = obj.world_bounds()
    size = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    return 0.0, max(size) * 0.5, size


def split_object(obj: Object3D, axis: int, offset: float) -> tuple[tuple[Mesh, Vec3], tuple[Mesh, Vec3]]:
    axis = max(0, min(2, int(axis)))
    lo, hi = obj.world_bounds()
    sizes = [hi[i] - lo[i] for i in range(3)]
    plane = (lo[axis] + hi[axis]) / 2.0 + float(offset)
    pad = max(8.0, max(sizes) * 0.35)
    if plane <= lo[axis] + 1e-4 or plane >= hi[axis] - 1e-4:
        raise ValueError("切割平面不在实体内部")
    out: list[tuple[Mesh, Vec3]] = []
    for side in (0, 1):
        dims = [sizes[0] + 2 * pad, sizes[1] + 2 * pad, sizes[2] + 2 * pad]
        if side == 0:
            dims[axis] = plane - (lo[axis] - pad)
            center_axis = (lo[axis] - pad + plane) / 2.0
        else:
            dims[axis] = (hi[axis] + pad) - plane
            center_axis = (plane + hi[axis] + pad) / 2.0
        center = [(lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, (lo[2] + hi[2]) / 2.0]
        center[axis] = center_axis
        if any(d <= 1e-4 for d in dims):
            raise ValueError("切割平面过于靠近实体边缘")
        cutter_mesh = make_primitive("box", {"width": dims[0], "height": dims[1], "depth": dims[2]})
        cutter = Object3D("切割工具", cutter_mesh, position=tuple(center))
        mesh, result_center = boolean_mesh(
            obj.mesh,
            obj.world_vertices(),
            cutter_mesh,
            cutter.world_vertices(),
            "intersect",
        )
        mesh.kind = "split"
        mesh.params = {"source_kind": obj.mesh.kind, "axis": axis, "plane": plane}
        out.append((mesh, result_center))
    return out[0], out[1]
