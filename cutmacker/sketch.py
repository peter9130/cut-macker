"""2D sketch geometry: simple closed profiles and extrusion to solids.

The sketch plane is the ground plane (XZ) for this build.  Profiles are
kept in world X/Z coordinates while drawing, then baked into a centered
Extruded mesh when committed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .geometry import Mesh, Object3D, Vec3, euler_matrix, mat_vec, v_sub

Point2 = tuple[float, float]


@dataclass
class SketchProfile:
    points: list[Point2]
    kind: str = "polyline"
    closed: bool = True
    label: str = "轮廓"

    @property
    def area(self) -> float:
        return abs(polygon_area(self.points))

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        xs = [p[0] for p in self.points]
        zs = [p[1] for p in self.points]
        return min(xs), min(zs), max(xs), max(zs)


def _clean_points(points: list[Point2]) -> list[Point2]:
    clean: list[Point2] = []
    for p in points:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append((float(p[0]), float(p[1])))
    if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-6:
        clean.pop()
    return clean


def polygon_area(points: list[Point2]) -> float:
    if len(points) < 3:
        return 0.0
    total = 0.0
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        total += p[0] * q[1] - q[0] * p[1]
    return total / 2.0


def ensure_ccw(points: list[Point2]) -> list[Point2]:
    pts = _clean_points(points)
    return pts if polygon_area(pts) >= 0 else list(reversed(pts))


def rectangle_profile(x1: float, z1: float, x2: float, z2: float) -> SketchProfile:
    ax, bx = sorted((x1, x2))
    az, bz = sorted((z1, z2))
    pts = ensure_ccw([(ax, az), (bx, az), (bx, bz), (ax, bz)])
    return SketchProfile(pts, "rectangle", label="矩形")


def circle_profile(cx: float, cz: float, radius: float, segments: int = 48) -> SketchProfile:
    segments = max(12, int(segments))
    pts = [
        (cx + radius * math.cos(2.0 * math.pi * i / segments), cz + radius * math.sin(2.0 * math.pi * i / segments))
        for i in range(segments)
    ]
    return SketchProfile(ensure_ccw(pts), "circle", label="圆形")


def polygon_profile(cx: float, cz: float, radius: float, sides: int = 6, rotation: float = math.pi / 2) -> SketchProfile:
    sides = max(3, int(sides))
    pts = [
        (cx + radius * math.cos(rotation + 2.0 * math.pi * i / sides), cz + radius * math.sin(rotation + 2.0 * math.pi * i / sides))
        for i in range(sides)
    ]
    return SketchProfile(ensure_ccw(pts), "polygon", label=f"{sides} 边形")


def _point_in_triangle(p: Point2, a: Point2, b: Point2, c: Point2, eps: float = 1e-8) -> bool:
    def cross(u: Point2, v: Point2, w: Point2) -> float:
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])

    d1 = cross(a, b, p)
    d2 = cross(b, c, p)
    d3 = cross(c, a, p)
    has_neg = d1 < -eps or d2 < -eps or d3 < -eps
    has_pos = d1 > eps or d2 > eps or d3 > eps
    return not (has_neg and has_pos)


def _is_convex(prev: Point2, curr: Point2, nxt: Point2) -> bool:
    return (curr[0] - prev[0]) * (nxt[1] - curr[1]) - (curr[1] - prev[1]) * (nxt[0] - curr[0]) > 1e-9


def is_convex_polygon(points: list[Point2]) -> bool:
    pts = ensure_ccw(points)
    if len(pts) < 3:
        return False
    for i in range(len(pts)):
        if not _is_convex(pts[i - 1], pts[i], pts[(i + 1) % len(pts)]):
            return False
    return True


def triangulate(points: list[Point2]) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation of a simple CCW polygon."""
    pts = ensure_ccw(points)
    n = len(pts)
    if n < 3:
        return []
    if n == 3:
        return [(0, 1, 2)]
    indices = list(range(n))
    triangles: list[tuple[int, int, int]] = []
    guard = 0
    while len(indices) > 3 and guard < n * n:
        guard += 1
        clipped = False
        m = len(indices)
        for i in range(m):
            ia = indices[(i - 1) % m]
            ib = indices[i]
            ic = indices[(i + 1) % m]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if not _is_convex(a, b, c):
                continue
            contains = False
            for j in indices:
                if j in (ia, ib, ic):
                    continue
                if _point_in_triangle(pts[j], a, b, c):
                    contains = True
                    break
            if contains:
                continue
            triangles.append((ia, ib, ic))
            indices.pop(i)
            clipped = True
            break
        if not clipped:
            break
    if len(indices) == 3:
        triangles.append((indices[0], indices[1], indices[2]))
    if not triangles:
        # Last-resort fan for degenerate / nearly-collinear input.
        triangles = [(0, i, i + 1) for i in range(1, n - 1)]
    return triangles


def extrude_profile(
    profile: SketchProfile,
    height: float,
    *,
    name_kind: str | None = None,
) -> tuple[Mesh, Vec3]:
    """Return a centered extruded mesh plus the object translation."""
    pts = ensure_ccw(profile.points)
    if len(pts) < 3 or profile.area < 1e-6 or height <= 0:
        raise ValueError("轮廓无效或高度必须大于 0")
    h = max(0.05, float(height))
    ax = sum(p[0] for p in pts) / len(pts)
    az = sum(p[1] for p in pts) / len(pts)
    local = [(p[0] - ax, p[1] - az) for p in pts]
    tris = triangulate(local)
    top_y, bottom_y = h / 2.0, -h / 2.0
    verts: list[Vec3] = []
    # bottom, then top
    verts.extend((x, bottom_y, z) for x, z in local)
    verts.extend((x, top_y, z) for x, z in local)
    n = len(local)
    faces: list[list[int]] = []
    if is_convex_polygon(local):
        # One n-gon cap avoids triangle seams on the flat top/bottom. STL
        # export fans the n-gon, which is exact for a convex polygon.
        faces.append(list(range(n)))
        faces.append([n + i for i in range(n - 1, -1, -1)])
    else:
        # Bottom cap faces -Y (CCW points give -Y with the original order).
        for i, j, k in tris:
            faces.append([i, j, k])
        # Top cap faces +Y (reversed).
        for i, j, k in tris:
            faces.append([n + i, n + k, n + j])
    # Sides, outward for CCW profile.
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, n + i, n + j, j])
    params = {
        "height": h,
        "plane": "ground",
        "profile": local,
        "profile_kind": profile.kind,
        "profile_label": profile.label,
    }
    return Mesh(verts, faces, "extruded", params), (ax, h / 2.0, az)


def move_profile(points: list[Point2], dx: float, dz: float) -> list[Point2]:
    return [(x + dx, z + dz) for x, z in points]


def make_sketch_object(profiles: list[SketchProfile], name: str = "草图") -> Object3D:
    """Create a selectable/transformable sketch object with no solid faces."""
    all_points = [p for profile in profiles for p in profile.points]
    if not all_points:
        raise ValueError("草图轮廓为空")
    xs = [p[0] for p in all_points]
    zs = [p[1] for p in all_points]
    cx = (min(xs) + max(xs)) / 2.0
    cz = (min(zs) + max(zs)) / 2.0
    stored_profiles = []
    vertices: list[Vec3] = []
    for profile in profiles:
        local = [(p[0] - cx, p[1] - cz) for p in profile.points]
        stored_profiles.append({
            "points": [[float(x), float(z)] for x, z in local],
            "kind": profile.kind,
            "closed": bool(profile.closed),
            "label": profile.label,
        })
        vertices.extend((x, 0.0, z) for x, z in local)
    mesh = Mesh(vertices, [], "sketch", {"profiles": stored_profiles})
    return Object3D(name=name, mesh=mesh, position=(cx, 0.0, cz))


def profiles_from_sketch_object(obj: Object3D) -> list[SketchProfile]:
    if obj.mesh.kind != "sketch":
        return []
    profiles: list[SketchProfile] = []
    for raw in obj.mesh.params.get("profiles", []):
        pts = [(float(p[0]), float(p[1])) for p in raw.get("points", []) if len(p) >= 2]
        if len(pts) >= 3:
            profiles.append(SketchProfile(pts, raw.get("kind", "polyline"), bool(raw.get("closed", True)), raw.get("label", "轮廓")))
    return profiles


def sketch_world_contours(obj: Object3D) -> list[list[Vec3]]:
    """Return the object's stored contours transformed into world space."""
    if obj.mesh.kind != "sketch":
        return []
    matrix = euler_matrix(obj.rotation)
    sx, sy, sz = obj.scale
    out: list[list[Vec3]] = []
    for profile in obj.mesh.params.get("profiles", []):
        contour: list[Vec3] = []
        for p in profile.get("points", []):
            local = (float(p[0]) * sx, 0.0, float(p[1]) * sz)
            rotated = mat_vec(matrix, local)
            contour.append((
                rotated[0] + obj.position[0],
                rotated[1] + obj.position[1],
                rotated[2] + obj.position[2],
            ))
        if len(contour) >= 3:
            out.append(contour)
    return out


def sketch_world_profiles(obj: Object3D) -> list[SketchProfile]:
    profiles = []
    for contour in sketch_world_contours(obj):
        profiles.append(SketchProfile([(p[0], p[2]) for p in contour], "polyline", True, "草图轮廓"))
    return profiles
