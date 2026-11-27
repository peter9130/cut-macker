"""Pattern and alignment helpers shared by the viewport and tests."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from .geometry import Mesh, Object3D, Vec3


def _fresh_copy(obj: Object3D) -> Object3D:
    c = copy.deepcopy(obj)
    from .geometry import new_id

    c.id = new_id()
    return c


def rectangular_copies(
    objects: list[Object3D],
    count_x: int,
    count_z: int,
    spacing_x: float,
    spacing_z: float,
) -> list[Object3D]:
    nx = max(1, int(count_x))
    nz = max(1, int(count_z))
    if nx == 1 and nz == 1:
        return []
    copies: list[Object3D] = []
    for obj in objects:
        for ix in range(nx):
            for iz in range(nz):
                if ix == 0 and iz == 0:
                    continue
                c = _fresh_copy(obj)
                c.name = f"{obj.name} 阵列"
                c.position = (
                    obj.position[0] + ix * spacing_x,
                    obj.position[1],
                    obj.position[2] + iz * spacing_z,
                )
                copies.append(c)
    return copies


def selection_center(objects: list[Object3D]) -> tuple[float, float]:
    if not objects:
        return (0.0, 0.0)
    mins = [math.inf, math.inf, math.inf]
    maxs = [-math.inf, -math.inf, -math.inf]
    for obj in objects:
        lo, hi = obj.world_bounds()
        for i in range(3):
            mins[i] = min(mins[i], lo[i])
            maxs[i] = max(maxs[i], hi[i])
    return ((mins[0] + maxs[0]) / 2.0, (mins[2] + maxs[2]) / 2.0)


def circular_copies(
    objects: list[Object3D],
    count: int,
    total_angle: float,
    center: tuple[float, float] | None = None,
) -> list[Object3D]:
    count = max(2, int(count))
    total = float(total_angle)
    if abs(total) < 1e-6:
        return []
    full = abs(abs(total) - 360.0) < 1e-6
    step = total / count if full else total / (count - 1)
    cx, cz = center if center is not None else selection_center(objects)
    copies: list[Object3D] = []
    for obj in objects:
        dx = obj.position[0] - cx
        dz = obj.position[2] - cz
        for k in range(1, count):
            angle = math.radians(step * k)
            c = _fresh_copy(obj)
            c.name = f"{obj.name} 环形阵列"
            c.position = (
                cx + dx * math.cos(angle) + dz * math.sin(angle),
                obj.position[1],
                cz - dx * math.sin(angle) + dz * math.cos(angle),
            )
            c.rotation = (obj.rotation[0], obj.rotation[1] + step * k, obj.rotation[2])
            copies.append(c)
    return copies


def mirrored_copies(objects: list[Object3D], axis: str = "x") -> list[Object3D]:
    axis = "z" if str(axis).lower() == "z" else "x"
    copies: list[Object3D] = []
    for obj in objects:
        world = obj.world_vertices()
        if not world:
            continue
        if axis == "x":
            mirrored = [(-v[0], v[1], v[2]) for v in world]
        else:
            mirrored = [(v[0], v[1], -v[2]) for v in world]
        xs = [v[0] for v in mirrored]
        ys = [v[1] for v in mirrored]
        zs = [v[2] for v in mirrored]
        center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
        local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in mirrored]
        faces = [list(reversed(f)) for f in obj.mesh.faces]
        mesh = Mesh(local, faces, "mirrored", {"mirror_axis": axis, "source_kind": obj.mesh.kind})
        clone = Object3D(
            name=f"{obj.name} 镜像",
            mesh=mesh,
            position=center,
            rotation=(0.0, 0.0, 0.0),
            scale=(1.0, 1.0, 1.0),
            color=obj.color,
            visible=obj.visible,
        )
        copies.append(clone)
    return copies


def aligned_positions(objects: list[Object3D], axis: int, mode: str) -> dict[str, Vec3]:
    """Return new positions for aligning the AABBs of two or more objects."""
    if len(objects) < 2:
        return {}
    axis = max(0, min(2, int(axis)))
    mode = mode if mode in ("min", "center", "max") else "center"
    bounds = [obj.world_bounds() for obj in objects]
    lo = min(b[0][axis] for b in bounds)
    hi = max(b[1][axis] for b in bounds)
    target = lo if mode == "min" else hi if mode == "max" else (lo + hi) / 2.0
    out: dict[str, Vec3] = {}
    for obj, (mn, mx) in zip(objects, bounds):
        current = mn[axis] if mode == "min" else mx[axis] if mode == "max" else (mn[axis] + mx[axis]) / 2.0
        delta = target - current
        pos = [obj.position[0], obj.position[1], obj.position[2]]
        pos[axis] += delta
        out[obj.id] = (pos[0], pos[1], pos[2])
    return out
