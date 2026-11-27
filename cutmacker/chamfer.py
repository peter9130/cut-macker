"""Flat-edge chamfer geometry for boxes.

A chamfered box is a convex polyhedron defined by the box faces plus
trimmed edge and corner planes.  Intersecting these half-spaces avoids
SDF sampling and produces true flat bevels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .geometry import Mesh, Vec3, clamp, make_primitive


@dataclass
class ChamferInfo:
    supported: bool
    base_params: dict = field(default_factory=dict)
    max_size: float = 0.0
    current_size: float = 0.0
    message: str = ""


def inspect_chamfer(mesh: Mesh) -> ChamferInfo:
    if mesh.kind == "chamfered":
        base = dict(mesh.params.get("base_params", {}))
        current = float(mesh.params.get("chamfer", 0.0))
    elif mesh.kind == "box":
        base = dict(mesh.params)
        current = 0.0
    else:
        if mesh.kind in ("sphere", "torus"):
            message = "该实体已是光滑曲面，无需倒角。"
        else:
            message = "倒角当前支持长方体。"
        return ChamferInfo(False, message=message)
    w = float(base.get("width", 80.0))
    h = float(base.get("height", 60.0))
    d = float(base.get("depth", 80.0))
    maximum = max(0.0, min(w, h, d) * 0.45)
    if maximum < 0.2:
        return ChamferInfo(False, message="实体过薄，无法倒角。")
    return ChamferInfo(True, base, maximum, clamp(current, 0.0, maximum))


def _norm(v: Vec3) -> Vec3 | None:
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return None
    return (v[0] / length, v[1] / length, v[2] / length)


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def build_chamfered_box(params: dict, size: float) -> Mesh:
    w = float(params.get("width", 80.0))
    h = float(params.get("height", 60.0))
    d = float(params.get("depth", 80.0))
    c = clamp(size, 0.0, min(w, h, d) * 0.45)
    if c <= 1e-5:
        return make_primitive("box", {"width": w, "height": h, "depth": d})
    hx, hy, hz = w / 2.0, h / 2.0, d / 2.0
    planes: list[tuple[Vec3, float]] = [
        ((1.0, 0.0, 0.0), hx), ((-1.0, 0.0, 0.0), hx),
        ((0.0, 1.0, 0.0), hy), ((0.0, -1.0, 0.0), hy),
        ((0.0, 0.0, 1.0), hz), ((0.0, 0.0, -1.0), hz),
    ]
    half = (hx, hy, hz)
    # 12 bevel planes, one per box edge.
    for a, b in ((0, 1), (0, 2), (1, 2)):
        for sa in (-1.0, 1.0):
            for sb in (-1.0, 1.0):
                n = [0.0, 0.0, 0.0]
                n[a] = sa
                n[b] = sb
                normal = _norm((n[0], n[1], n[2]))
                if normal is None:
                    continue
                planes.append((normal, (half[a] + half[b] - c) / math.sqrt(2.0)))
    # 8 corner planes.
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                normal = _norm((sx, sy, sz))
                if normal is None:
                    continue
                planes.append((normal, (hx + hy + hz - c) / math.sqrt(3.0)))

    raw_vertices: list[Vec3] = []
    for i in range(len(planes)):
        n1, w1 = planes[i]
        for j in range(i + 1, len(planes)):
            n2, w2 = planes[j]
            for k in range(j + 1, len(planes)):
                n3, w3 = planes[k]
                det = _dot(n1, _cross(n2, n3))
                if abs(det) < 1e-8:
                    continue
                p = _mul(_add(_add(_mul(_cross(n2, n3), w1), _mul(_cross(n3, n1), w2)), _mul(_cross(n1, n2), w3)), 1.0 / det)
                if all(_dot(n, p) <= ww + 2e-5 for n, ww in planes):
                    raw_vertices.append(p)
    # Deduplicate.
    vertices: list[Vec3] = []
    seen: set[tuple[int, int, int]] = set()
    for p in raw_vertices:
        key = (round(p[0] * 1e5), round(p[1] * 1e5), round(p[2] * 1e5))
        if key in seen:
            continue
        seen.add(key)
        vertices.append(p)
    if len(vertices) < 8:
        raise ValueError("倒角参数导致几何退化")

    faces: list[list[int]] = []
    for normal, offset in planes:
        indices = [i for i, p in enumerate(vertices) if abs(_dot(normal, p) - offset) < 2e-5]
        if len(indices) < 3:
            continue
        centroid = (
            sum(vertices[i][0] for i in indices) / len(indices),
            sum(vertices[i][1] for i in indices) / len(indices),
            sum(vertices[i][2] for i in indices) / len(indices),
        )
        axis = (0.0, 1.0, 0.0) if abs(normal[1]) < 0.9 else (1.0, 0.0, 0.0)
        u = _norm(_cross(normal, axis))
        if u is None:
            continue
        v = _cross(normal, u)
        ordered = sorted(
            indices,
            key=lambda i: math.atan2(
                _dot((vertices[i][0] - centroid[0], vertices[i][1] - centroid[1], vertices[i][2] - centroid[2]), v),
                _dot((vertices[i][0] - centroid[0], vertices[i][1] - centroid[1], vertices[i][2] - centroid[2]), u),
            ),
        )
        # Ensure winding matches the outward plane normal.
        a = vertices[ordered[0]]
        b = vertices[ordered[1]]
        cc = vertices[ordered[2]]
        fn = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (cc[0] - a[0], cc[1] - a[1], cc[2] - a[2]))
        if _dot(fn, normal) < 0:
            ordered.reverse()
        if ordered not in faces and list(reversed(ordered)) not in faces:
            faces.append(ordered)
    if not faces:
        raise ValueError("倒角结果为空")
    return Mesh(vertices, faces, "chamfered", {"base_kind": "box", "base_params": dict(params), "chamfer": c})
