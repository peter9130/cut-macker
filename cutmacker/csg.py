"""Small BSP-based CSG kernel for closed triangle/polygon meshes.

The implementation follows the classic csg.js BSP approach.  It works on
convex polygons and is intended for solid primitives and boolean results.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geometry import Mesh, Vec3

EPS = 1e-5
COPLANAR, FRONT, BACK, SPANNING = 0, 1, 2, 3


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _len(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _norm(a: Vec3) -> Vec3 | None:
    length = _len(a)
    if length < 1e-12:
        return None
    return (a[0] / length, a[1] / length, a[2] / length)


def _lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


@dataclass
class Plane:
    normal: Vec3
    w: float

    @classmethod
    def from_polygon(cls, points: list[Vec3]) -> "Plane | None":
        if len(points) < 3:
            return None
        normal = None
        for i in range(1, len(points) - 1):
            n = _cross(_sub(points[i], points[0]), _sub(points[i + 1], points[0]))
            n = _norm(n)
            if n is not None:
                normal = n
                break
        if normal is None:
            return None
        return cls(normal, _dot(normal, points[0]))

    def flip(self) -> None:
        self.normal = _mul(self.normal, -1.0)
        self.w = -self.w

    def split_polygon(
        self,
        polygon: list[Vec3],
        coplanar_front: list[list[Vec3]],
        coplanar_back: list[list[Vec3]],
        front: list[list[Vec3]],
        back: list[list[Vec3]],
    ) -> None:
        types: list[int] = []
        polygon_type = 0
        for vertex in polygon:
            t = _dot(self.normal, vertex) - self.w
            typ = BACK if t < -EPS else FRONT if t > EPS else COPLANAR
            polygon_type |= typ
            types.append(typ)
        if polygon_type == COPLANAR:
            pnormal = None
            for i in range(1, len(polygon) - 1):
                pnormal = _norm(_cross(_sub(polygon[i], polygon[0]), _sub(polygon[i + 1], polygon[0])))
                if pnormal is not None:
                    break
            same = pnormal is not None and _dot(self.normal, pnormal) > 0.0
            (coplanar_front if same else coplanar_back).append(polygon)
        elif polygon_type == FRONT:
            front.append(polygon)
        elif polygon_type == BACK:
            back.append(polygon)
        elif polygon_type == SPANNING:
            f: list[Vec3] = []
            b: list[Vec3] = []
            for i, vi in enumerate(polygon):
                j = (i + 1) % len(polygon)
                ti = types[i]
                tj = types[j]
                vj = polygon[j]
                if ti != BACK:
                    f.append(vi)
                if ti != FRONT:
                    b.append(vi)
                if (ti | tj) == SPANNING:
                    denom = _dot(self.normal, _sub(vj, vi))
                    if abs(denom) > 1e-12:
                        t = (self.w - _dot(self.normal, vi)) / denom
                        v = _lerp(vi, vj, t)
                        f.append(v)
                        b.append(v)
            if len(f) >= 3:
                front.append(f)
            if len(b) >= 3:
                back.append(b)


class Polygon:
    __slots__ = ("vertices", "plane")

    def __init__(self, vertices: list[Vec3], plane: Plane | None = None) -> None:
        self.vertices = vertices
        self.plane = plane or Plane.from_polygon(vertices)

    def flip(self) -> None:
        self.vertices = list(reversed(self.vertices))
        if self.plane:
            self.plane.flip()

    def clone(self) -> "Polygon":
        plane = Plane(self.plane.normal, self.plane.w) if self.plane else None
        return Polygon(list(self.vertices), plane)


class Node:
    __slots__ = ("plane", "front", "back", "polygons")

    def __init__(self, polygons: list[Polygon] | None = None) -> None:
        self.plane: Plane | None = None
        self.front: Node | None = None
        self.back: Node | None = None
        self.polygons: list[Polygon] = []
        if polygons:
            self.build(polygons)

    def invert(self) -> None:
        for polygon in self.polygons:
            polygon.flip()
        if self.plane:
            self.plane.flip()
        if self.front:
            self.front.invert()
        if self.back:
            self.back.invert()
        self.front, self.back = self.back, self.front

    def clip_polygons(self, polygons: list[Polygon]) -> list[Polygon]:
        if self.plane is None:
            return list(polygons)
        front: list[Polygon] = []
        back: list[Polygon] = []
        for polygon in polygons:
            if polygon.plane is None:
                continue
            cf: list[list[Vec3]] = []
            cb: list[list[Vec3]] = []
            ff: list[list[Vec3]] = []
            bb: list[list[Vec3]] = []
            self.plane.split_polygon(polygon.vertices, cf, cb, ff, bb)
            for pts in cf:
                p = Polygon(pts)
                if p.plane:
                    front.append(p)
            for pts in cb:
                p = Polygon(pts)
                if p.plane:
                    back.append(p)
            for pts in ff:
                p = Polygon(pts)
                if p.plane:
                    front.append(p)
            for pts in bb:
                p = Polygon(pts)
                if p.plane:
                    back.append(p)
        if self.front:
            front = self.front.clip_polygons(front)
        if self.back:
            back = self.back.clip_polygons(back)
        else:
            back = []
        return front + back

    def clip_to(self, bsp: "Node") -> None:
        self.polygons = bsp.clip_polygons(self.polygons)
        if self.front:
            self.front.clip_to(bsp)
        if self.back:
            self.back.clip_to(bsp)

    def all_polygons(self) -> list[Polygon]:
        result = list(self.polygons)
        if self.front:
            result.extend(self.front.all_polygons())
        if self.back:
            result.extend(self.back.all_polygons())
        return result

    def build(self, polygons: list[Polygon]) -> None:
        if not polygons:
            return
        if self.plane is None:
            self.plane = polygons[0].plane
        if self.plane is None:
            return
        front: list[Polygon] = []
        back: list[Polygon] = []
        for polygon in polygons:
            if polygon.plane is None:
                continue
            cf: list[list[Vec3]] = []
            cb: list[list[Vec3]] = []
            ff: list[list[Vec3]] = []
            bb: list[list[Vec3]] = []
            self.plane.split_polygon(polygon.vertices, cf, cb, ff, bb)
            for pts in cf:
                p = Polygon(pts)
                if p.plane:
                    self.polygons.append(p)
            for pts in cb:
                p = Polygon(pts)
                if p.plane:
                    self.polygons.append(p)
            for pts in ff:
                p = Polygon(pts)
                if p.plane:
                    front.append(p)
            for pts in bb:
                p = Polygon(pts)
                if p.plane:
                    back.append(p)
        if front:
            if self.front is None:
                self.front = Node()
            self.front.build(front)
        if back:
            if self.back is None:
                self.back = Node()
            self.back.build(back)


def _mesh_polygons(mesh: Mesh, world_vertices: list[Vec3]) -> list[Polygon]:
    polygons: list[Polygon] = []
    for face in mesh.faces:
        pts: list[Vec3] = []
        for index in face:
            if 0 <= index < len(world_vertices):
                p = world_vertices[index]
                if not pts or _len(_sub(p, pts[-1])) > 1e-9:
                    pts.append(p)
        if len(pts) > 2 and _len(_sub(pts[0], pts[-1])) < 1e-9:
            pts.pop()
        if len(pts) < 3:
            continue
        polygon = Polygon(pts)
        if polygon.plane is not None:
            polygons.append(polygon)
    return polygons


def _polygons_mesh(polygons: list[Polygon]) -> tuple[Mesh, Vec3]:
    if not polygons:
        raise ValueError("布尔结果为空")
    vertices: list[Vec3] = []
    faces: list[list[int]] = []
    index_by_key: dict[tuple[float, float, float], int] = {}

    def index_of(p: Vec3) -> int:
        key = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
        if key not in index_by_key:
            index_by_key[key] = len(vertices)
            vertices.append(p)
        return index_by_key[key]

    for polygon in polygons:
        ids: list[int] = []
        for p in polygon.vertices:
            idx = index_of(p)
            if not ids or ids[-1] != idx:
                ids.append(idx)
        if len(ids) > 2 and ids[0] == ids[-1]:
            ids.pop()
        if len(ids) >= 3:
            faces.append(ids)
    if not vertices or not faces:
        raise ValueError("布尔结果为空")
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in vertices]
    return Mesh(local, faces, "boolean", {"algorithm": "bsp"}), center


def boolean_mesh(
    mesh_a: Mesh,
    world_a: list[Vec3],
    mesh_b: Mesh,
    world_b: list[Vec3],
    operation: str,
) -> tuple[Mesh, Vec3]:
    """Return (mesh, center) for union/subtract/intersect in world space."""
    polygons_a = _mesh_polygons(mesh_a, world_a)
    polygons_b = _mesh_polygons(mesh_b, world_b)
    if not polygons_a or not polygons_b:
        raise ValueError("布尔运算需要封闭实体")
    a = Node(polygons_a)
    b = Node(polygons_b)
    op = operation.lower()
    if op == "union":
        a.clip_to(b)
        b.clip_to(a)
        b.invert()
        b.clip_to(a)
        b.invert()
        a.build(b.all_polygons())
        result = a.all_polygons()
    elif op == "subtract":
        a.invert()
        a.clip_to(b)
        b.clip_to(a)
        b.invert()
        b.clip_to(a)
        b.invert()
        a.build(b.all_polygons())
        a.invert()
        result = a.all_polygons()
    elif op == "intersect":
        a.invert()
        b.clip_to(a)
        b.invert()
        a.clip_to(b)
        b.clip_to(a)
        a.build(b.all_polygons())
        a.invert()
        result = a.all_polygons()
    else:
        raise ValueError(f"不支持的布尔操作: {operation}")
    return _polygons_mesh(result)
