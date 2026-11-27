"""Rounded-edge geometry for the Fillet tool.

The application's primitives are procedural, so instead of a full CAD kernel
we generate high-quality rounded variants analytically:

* Box -> a true rounded box sampled from its signed distance field.
* Cylinder / frustum -> a surface of revolution whose two rim corners are
  replaced by radius-r arcs, preserving the original outer dimensions.

The result is still a regular Cut-Macker mesh and therefore renders, saves and
exports exactly like every other solid.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

from .geometry import Mesh, Vec3, clamp, make_primitive, v_add, v_cross, v_mul, v_norm, v_sub

SUPPORTED_KINDS = ("box", "cylinder", "frustum", "cone")


@dataclass
class FilletInfo:
    supported: bool
    base_kind: str = ""
    base_params: dict = field(default_factory=dict)
    max_radius: float = 0.0
    current_radius: float = 0.0
    message: str = ""


def _normalize(values: Iterable[float]) -> tuple[float, float]:
    vals = tuple(values)
    length = math.hypot(*vals)
    if length < 1e-12:
        return (0.0, 0.0)
    return (vals[0] / length, vals[1] / length)


def _distance2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _lathe_geometry(params: dict) -> tuple[float, float, float, float]:
    rb = float(params.get("radius", 35.0))
    rt = float(params.get("top_radius", rb))
    if rt is None:
        rt = rb
    rt = float(rt)
    height = float(params.get("height", 60.0))
    return rb, rt, height, math.hypot(rt - rb, height)


def _corner_angle(prev: tuple[float, float], curr: tuple[float, float], nxt: tuple[float, float]) -> tuple[float, tuple[float, float], tuple[float, float]]:
    u_in = _normalize((prev[0] - curr[0], prev[1] - curr[1]))
    u_out = _normalize((nxt[0] - curr[0], nxt[1] - curr[1]))
    dot = clamp(u_in[0] * u_out[0] + u_in[1] * u_out[1], -1.0, 1.0)
    theta = math.acos(dot)
    return theta, u_in, u_out


def _max_lathe_fillet(rb: float, rt: float, height: float) -> float:
    if rb <= 0.2 or rt <= 0.2 or height <= 0.2:
        return 0.0
    a = (0.0, -height / 2.0)
    b = (rb, -height / 2.0)
    t = (rt, height / 2.0)
    c = (0.0, height / 2.0)
    side = _distance2(b, t)
    if side < 1e-6:
        return 0.0
    theta_b, _ui, _uo = _corner_angle(a, b, t)
    theta_t, _ui2, _uo2 = _corner_angle(b, t, c)
    fb = 1.0 / math.tan(theta_b / 2.0)
    ft = 1.0 / math.tan(theta_t / 2.0)
    if fb <= 0.0 or ft <= 0.0:
        return 0.0
    candidates = [
        (rb * 0.88) / fb,
        (side * 0.44) / fb,
        (rt * 0.88) / ft,
        (side * 0.44) / ft,
        min(rb, rt, height / 2.0) * 0.8,
    ]
    return max(0.0, min(candidates))


def inspect_mesh(mesh: Mesh) -> FilletInfo:
    if mesh.kind == "rounded":
        base_kind = mesh.params.get("base_kind", "")
        base_params = dict(mesh.params.get("base_params", {}))
        current = float(mesh.params.get("radius", 0.0))
    elif mesh.kind in SUPPORTED_KINDS:
        base_kind = mesh.kind
        base_params = dict(mesh.params)
        current = 0.0
    else:
        if mesh.kind in ("sphere", "torus"):
            message = "该实体本身已是光滑曲面。"
        elif mesh.kind == "compound" or mesh.kind == "leaf":
            message = "圆角目前支持长方体、圆柱、圆锥和圆台实体。"
        else:
            message = "当前版本暂不支持该实体的圆角。"
        return FilletInfo(False, message=message)

    if base_kind == "box":
        w = float(base_params.get("width", 80.0))
        h = float(base_params.get("height", 60.0))
        d = float(base_params.get("depth", 80.0))
        max_radius = max(0.0, min(w, h, d) * 0.45)
    elif base_kind in ("cylinder", "frustum"):
        rb, rt, height, _side = _lathe_geometry(base_params)
        max_radius = _max_lathe_fillet(rb, rt, height)
    elif base_kind == "cone":
        rb = float(base_params.get("radius", 38.0))
        height = float(base_params.get("height", 72.0))
        side = math.hypot(rb, height)
        max_radius = max(0.0, min(rb * 0.35, height * 0.3, side * 0.25))
    else:
        return FilletInfo(False, message="This solid does not support rounding in this build.")

    if max_radius < 0.15:
        return FilletInfo(False, message="This solid is too thin to round further.")
    current = clamp(current, 0.0, max_radius)
    return FilletInfo(True, base_kind, base_params, max_radius, current)


def _orient_faces(vertices: list[Vec3], faces: list[list[int]], center: Vec3 = (0.0, 0.0, 0.0)) -> list[list[int]]:
    oriented: list[list[int]] = []
    for face in faces:
        if len(face) < 3:
            continue
        a = vertices[face[0]]
        b = vertices[face[1]]
        c = vertices[face[2]]
        normal = v_cross(v_sub(b, a), v_sub(c, a))
        centroid = (
            sum(vertices[i][0] for i in face) / len(face),
            sum(vertices[i][1] for i in face) / len(face),
            sum(vertices[i][2] for i in face) / len(face),
        )
        if normal[0] * (centroid[0] - center[0]) + normal[1] * (centroid[1] - center[1]) + normal[2] * (centroid[2] - center[2]) < 0:
            face = list(reversed(face))
        oriented.append(face)
    return oriented


def _resize_to_bounds(vertices: list[Vec3], target: Vec3) -> list[Vec3]:
    if not vertices:
        return vertices
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    lo = (min(xs), min(ys), min(zs))
    hi = (max(xs), max(ys), max(zs))
    center = tuple((lo[i] + hi[i]) / 2.0 for i in range(3))
    size = tuple(max(1e-9, hi[i] - lo[i]) for i in range(3))
    sx, sy, sz = target[0] / size[0], target[1] / size[1], target[2] / size[2]
    out = []
    for x, y, z in vertices:
        out.append(
            (
                (x - center[0]) * sx,
                (y - center[1]) * sy,
                (z - center[2]) * sz,
            )
        )
    return out


def _sdf_rounded_box(p: Vec3, hx: float, hy: float, hz: float, r: float) -> float:
    qx = abs(p[0]) - (hx - r)
    qy = abs(p[1]) - (hy - r)
    qz = abs(p[2]) - (hz - r)
    outside = math.sqrt(max(qx, 0.0) ** 2 + max(qy, 0.0) ** 2 + max(qz, 0.0) ** 2)
    inside = min(max(qx, qy, qz), 0.0)
    return outside + inside - r


def _ray_surface_radius(sdf, direction: Vec3, start_hi: float, iterations: int = 30) -> float:
    lo = 0.0
    hi = max(1.0, start_hi)
    for _ in range(64):
        if sdf(v_mul(direction, hi)) > 0.0:
            break
        hi *= 1.7
    for _ in range(iterations):
        mid = (lo + hi) / 2.0
        if sdf(v_mul(direction, mid)) > 0.0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2.0


def build_rounded_box(params: dict, radius: float) -> Mesh:
    w = float(params.get("width", 80.0))
    h = float(params.get("height", 60.0))
    d = float(params.get("depth", 80.0))
    max_r = min(w, h, d) * 0.49
    r = clamp(radius, 0.0, max_r)
    if r <= 1e-5:
        return make_primitive("box", {"width": w, "height": h, "depth": d})
    hx, hy, hz = w / 2.0, h / 2.0, d / 2.0
    segments = 56
    rings = 28
    max_extent = math.sqrt(hx * hx + hy * hy + hz * hz) + r + 1.0

    def sdf(p: Vec3) -> float:
        return _sdf_rounded_box(p, hx, hy, hz, r)

    vertices: list[Vec3] = []
    # Top pole.
    top = (0.0, 1.0, 0.0)
    vertices.append(v_mul(top, _ray_surface_radius(sdf, top, max_extent)))
    top_index = 0
    rows: list[list[int]] = []
    for i in range(1, rings):
        theta = math.pi * i / rings
        sin_t, cos_t = math.sin(theta), math.cos(theta)
        row: list[int] = []
        for j in range(segments):
            phi = 2.0 * math.pi * j / segments
            direction = (sin_t * math.cos(phi), cos_t, sin_t * math.sin(phi))
            row.append(len(vertices))
            vertices.append(v_mul(direction, _ray_surface_radius(sdf, direction, max_extent)))
        rows.append(row)
    bottom = (0.0, -1.0, 0.0)
    bottom_index = len(vertices)
    vertices.append(v_mul(bottom, _ray_surface_radius(sdf, bottom, max_extent)))

    faces: list[list[int]] = []
    first = rows[0]
    for j in range(segments):
        j2 = (j + 1) % segments
        faces.append([top_index, first[j], first[j2]])
    for i in range(len(rows) - 1):
        a = rows[i]
        b = rows[i + 1]
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append([a[j], b[j], b[j2], a[j2]])
    last = rows[-1]
    for j in range(segments):
        j2 = (j + 1) % segments
        faces.append([bottom_index, last[j2], last[j]])

    vertices = _resize_to_bounds(vertices, (w, h, d))
    faces = _orient_faces(vertices, faces)
    return Mesh(
        vertices,
        faces,
        "rounded",
        {"base_kind": "box", "base_params": dict(params), "radius": r},
    )


def _arc_points(
    center: tuple[float, float],
    radius: float,
    a0: float,
    a1: float,
    steps: int = 12,
) -> list[tuple[float, float]]:
    delta = (a1 - a0) % (2.0 * math.pi)
    if delta > math.pi:
        delta -= 2.0 * math.pi
    pts = []
    for i in range(steps + 1):
        t = i / steps
        angle = a0 + delta * t
        pts.append((center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius))
    return pts


def _fillet_corner(
    prev: tuple[float, float],
    curr: tuple[float, float],
    nxt: tuple[float, float],
    radius: float,
) -> list[tuple[float, float]]:
    if radius <= 1e-6:
        return [curr]
    theta, u_in, u_out = _corner_angle(prev, curr, nxt)
    if theta < 1e-4 or theta > math.pi - 1e-4:
        return [curr]
    tangent = radius / math.tan(theta / 2.0)
    bis = _normalize((u_in[0] + u_out[0], u_in[1] + u_out[1]))
    center_dist = radius / math.sin(theta / 2.0)
    center = (curr[0] + bis[0] * center_dist, curr[1] + bis[1] * center_dist)
    tin = (curr[0] + u_in[0] * tangent, curr[1] + u_in[1] * tangent)
    tout = (curr[0] + u_out[0] * tangent, curr[1] + u_out[1] * tangent)
    a0 = math.atan2(tin[1] - center[1], tin[0] - center[0])
    a1 = math.atan2(tout[1] - center[1], tout[0] - center[0])
    pts = _arc_points(center, radius, a0, a1, 12)
    pts[0] = tin
    pts[-1] = tout
    return pts


def _rounded_cone_profile(radius: float, height: float, fillet: float) -> list[tuple[float, float]]:
    """Round the base rim and the apex of a cone.

    The apex fillet is a sphere cap tangent to the conical side. Unlike a
    cylinder rim this slightly lowers the overall cone height and trims the
    sharp base rim, which is the expected CAD fillet behaviour.
    """
    a = (0.0, -height / 2.0)
    b = (radius, -height / 2.0)
    t = (0.0, height / 2.0)
    side_len = math.hypot(radius, height)
    yc = height / 2.0 - fillet * side_len / radius
    # Keep the cap above the base with a small margin.
    yc = max(yc, -height / 2.0 + fillet + 0.05)
    top = (0.0, yc + fillet)
    d = ((-radius) / side_len, height / side_len)
    proj = radius * radius + height * (yc + height / 2.0)
    proj /= side_len
    tangent = (b[0] + d[0] * proj, b[1] + d[1] * proj)
    a0 = math.atan2(tangent[1] - yc, tangent[0])
    a1 = math.pi / 2.0
    cap = _arc_points((0.0, yc), fillet, a0, a1, 14)
    cap[0] = tangent
    cap[-1] = top
    profile: list[tuple[float, float]] = [a]
    profile.extend(_fillet_corner(a, b, t, fillet))
    # The side line is implicit between the bottom fillet tangent and the cap
    # tangent; append the cap arc (its first point is the side tangent).
    profile.extend(cap)
    clean: list[tuple[float, float]] = []
    for point in profile:
        if not clean or _distance2(point, clean[-1]) > 1e-7:
            clean.append(point)
    return clean


def _rounded_lathe_profile(rb: float, rt: float, height: float, radius: float) -> list[tuple[float, float]]:
    a = (0.0, -height / 2.0)
    b = (rb, -height / 2.0)
    t = (rt, height / 2.0)
    c = (0.0, height / 2.0)
    points: list[tuple[float, float]] = [a]
    points.extend(_fillet_corner(a, b, t, radius))
    points.extend(_fillet_corner(b, t, c, radius))
    points.append(c)
    # Remove consecutive duplicates.
    clean: list[tuple[float, float]] = []
    for p in points:
        if not clean or _distance2(p, clean[-1]) > 1e-7:
            clean.append(p)
    return clean


def build_rounded_lathe(params: dict, radius: float) -> Mesh:
    rb, rt, height, side = _lathe_geometry(params)
    max_r = _max_lathe_fillet(rb, rt, height)
    r = clamp(radius, 0.0, max_r)
    if r <= 1e-5:
        return make_primitive("frustum" if abs(rb - rt) > 1e-9 else "cylinder", dict(params))
    profile = _rounded_lathe_profile(rb, rt, height, r)
    segments = 56
    vertices: list[Vec3] = []
    levels: list[tuple[bool, int | list[int]]] = []
    for rho, y in profile:
        if rho < 1e-5:
            levels.append((True, len(vertices)))
            vertices.append((0.0, y, 0.0))
        else:
            ring: list[int] = []
            for j in range(segments):
                a = 2.0 * math.pi * j / segments
                ring.append(len(vertices))
                vertices.append((rho * math.cos(a), y, rho * math.sin(a)))
            levels.append((False, ring))

    faces: list[list[int]] = []
    for i in range(len(levels) - 1):
        ca, ba = levels[i]
        cb, bb = levels[i + 1]
        if ca and cb:
            continue
        if ca:
            center = ba
            ring = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([center, ring[j], ring[j2]])  # type: ignore[index]
        elif cb:
            ring = ba
            center = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([ring[j], center, ring[j2]])  # type: ignore[index]
        else:
            ring_a = ba
            ring_b = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([ring_a[j], ring_b[j], ring_b[j2], ring_a[j2]])  # type: ignore[index]
    # Preserve the original outer dimensions exactly.
    vertices = _resize_to_bounds(vertices, (2.0 * max(rb, rt), height, 2.0 * max(rb, rt)))
    # For a frustum, x/z extents are the max radius; fine.
    faces = _orient_faces(vertices, faces)
    base_kind = "frustum" if abs(rb - rt) > 1e-9 else "cylinder"
    return Mesh(
        vertices,
        faces,
        "rounded",
        {"base_kind": base_kind, "base_params": dict(params), "radius": r},
    )


def build_rounded_cone(params: dict, radius: float) -> Mesh:
    base_radius = float(params.get("radius", 38.0))
    height = float(params.get("height", 72.0))
    side = math.hypot(base_radius, height)
    max_r = max(0.0, min(base_radius * 0.35, height * 0.3, side * 0.25))
    r = clamp(radius, 0.0, max_r)
    if r <= 1e-5:
        return make_primitive("cone", dict(params))
    profile = _rounded_cone_profile(base_radius, height, r)
    segments = 56
    vertices: list[Vec3] = []
    levels: list[tuple[bool, int | list[int]]] = []
    for rho, y in profile:
        if rho < 1e-5:
            levels.append((True, len(vertices)))
            vertices.append((0.0, y, 0.0))
        else:
            ring: list[int] = []
            for j in range(segments):
                a = 2.0 * math.pi * j / segments
                ring.append(len(vertices))
                vertices.append((rho * math.cos(a), y, rho * math.sin(a)))
            levels.append((False, ring))
    faces: list[list[int]] = []
    for i in range(len(levels) - 1):
        ca, ba = levels[i]
        cb, bb = levels[i + 1]
        if ca and cb:
            continue
        if ca:
            center = ba
            ring = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([center, ring[j], ring[j2]])  # type: ignore[index]
        elif cb:
            ring = ba
            center = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([ring[j], center, ring[j2]])  # type: ignore[index]
        else:
            ring_a = ba
            ring_b = bb
            for j in range(segments):
                j2 = (j + 1) % segments
                faces.append([ring_a[j], ring_b[j], ring_b[j2], ring_a[j2]])  # type: ignore[index]
    faces = _orient_faces(vertices, faces)
    return Mesh(
        vertices,
        faces,
        "rounded",
        {"base_kind": "cone", "base_params": dict(params), "radius": r},
    )


def build_rounded_mesh(info: FilletInfo, radius: float) -> Mesh:
    if not info.supported:
        return Mesh([], [], "rounded", {})
    if info.base_kind == "box":
        return build_rounded_box(info.base_params, radius)
    if info.base_kind == "cone":
        return build_rounded_cone(info.base_params, radius)
    return build_rounded_lathe(info.base_params, radius)


def base_mesh_for(info: FilletInfo) -> Mesh:
    if not info.supported:
        return Mesh([], [], "box", {})
    return make_primitive(info.base_kind, dict(info.base_params))
