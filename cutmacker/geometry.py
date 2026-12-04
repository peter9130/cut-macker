"""Pure-python geometry kernel for Cut-Macker.

The app deliberately keeps the mesh model small and dependency-free so the
desktop shell stays portable.  Objects are lightweight primitive meshes with
an affine transform (position / rotation / scale).
"""

from __future__ import annotations

import colorsys
import copy
import json
import math
import struct
import uuid
from dataclasses import dataclass, field
from typing import Iterable, Sequence

Vec3 = tuple[float, float, float]
Color = str


# ---------------------------------------------------------------------------
# Vector helpers
# ---------------------------------------------------------------------------


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_length(a: Vec3) -> float:
    return math.sqrt(v_dot(a, a))


def v_norm(a: Vec3) -> Vec3:
    n = v_length(a)
    if n < 1e-12:
        return (0.0, 0.0, 1.0)
    return (a[0] / n, a[1] / n, a[2] / n)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


# ---------------------------------------------------------------------------
# Matrices (row-major 3x3, applied as R @ v)
# ---------------------------------------------------------------------------


def rot_x(deg: float) -> list[list[float]]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def rot_y(deg: float) -> list[list[float]]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def rot_z(deg: float) -> list[list[float]]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def mat_mul(a: Sequence[Sequence[float]], b: Sequence[Sequence[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat_vec(m: Sequence[Sequence[float]], v: Vec3) -> Vec3:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def euler_matrix(rotation: Vec3) -> list[list[float]]:
    """XYZ euler angles in degrees, applied X then Y then Z."""
    rx = rot_x(rotation[0])
    ry = rot_y(rotation[1])
    rz = rot_z(rotation[2])
    return mat_mul(rz, mat_mul(ry, rx))


# ---------------------------------------------------------------------------
# Mesh primitives
# ---------------------------------------------------------------------------


@dataclass
class Mesh:
    vertices: list[Vec3]
    faces: list[list[int]]
    kind: str = "custom"
    params: dict = field(default_factory=dict)

    def bounds(self) -> tuple[Vec3, Vec3]:
        if not self.vertices:
            return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        xs = [v[0] for v in self.vertices]
        ys = [v[1] for v in self.vertices]
        zs = [v[2] for v in self.vertices]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def size(self) -> Vec3:
        lo, hi = self.bounds()
        return (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])

    def merged(self, parts: Iterable[tuple[Mesh, Vec3, Vec3, Vec3]]) -> Mesh:
        """Bake transformed copies of ``parts`` into a new mesh.

        Each part is ``(mesh, scale, rotation_deg, translation)``.  This is
        useful for compound starter models (a succulent, a handle, ...).
        """
        verts: list[Vec3] = []
        faces: list[list[int]] = []
        for mesh, scale, rotation, translation in parts:
            offset = len(verts)
            m = euler_matrix(rotation)
            for v in mesh.vertices:
                sv = (v[0] * scale[0], v[1] * scale[1], v[2] * scale[2])
                rv = mat_vec(m, sv)
                verts.append(v_add(rv, translation))
            faces.extend([[i + offset for i in face] for face in mesh.faces])
        return Mesh(verts, faces, kind="compound", params={})


def box(width: float = 80.0, height: float = 60.0, depth: float = 80.0) -> Mesh:
    x, y, z = width / 2, height / 2, depth / 2
    verts = [
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]
    faces = [
        [4, 5, 6, 7],  # front +z
        [0, 3, 2, 1],  # back -z
        [1, 2, 6, 5],  # right +x
        [0, 4, 7, 3],  # left -x
        [3, 7, 6, 2],  # top +y
        [0, 1, 5, 4],  # bottom -y
    ]
    return Mesh(verts, faces, "box", {"width": width, "height": height, "depth": depth})


def cylinder(
    radius: float = 35.0,
    height: float = 60.0,
    top_radius: float | None = None,
    segments: int = 48,
) -> Mesh:
    top_radius = radius if top_radius is None else top_radius
    segments = max(8, int(segments))
    h = height / 2
    verts: list[Vec3] = []
    bottom: list[int] = []
    top: list[int] = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        c, s = math.cos(a), math.sin(a)
        bottom.append(len(verts))
        verts.append((radius * c, -h, radius * s))
        top.append(len(verts))
        verts.append((top_radius * c, h, top_radius * s))
    faces: list[list[int]] = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([bottom[i], top[i], top[j], bottom[j]])
    bc = len(verts)
    verts.append((0.0, -h, 0.0))
    tc = len(verts)
    verts.append((0.0, h, 0.0))
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([tc, top[j], top[i]])
        faces.append([bc, bottom[i], bottom[j]])
    kind = "cylinder" if abs(radius - top_radius) < 1e-9 else "frustum"
    return Mesh(
        verts,
        faces,
        kind,
        {"radius": radius, "height": height, "top_radius": top_radius, "segments": segments},
    )


def cone(radius: float = 38.0, height: float = 72.0, segments: int = 48) -> Mesh:
    segments = max(8, int(segments))
    h = height / 2
    verts: list[Vec3] = []
    ring: list[int] = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        ring.append(len(verts))
        verts.append((radius * math.cos(a), -h, radius * math.sin(a)))
    bc = len(verts)
    verts.append((0.0, -h, 0.0))
    apex = len(verts)
    verts.append((0.0, h, 0.0))
    faces: list[list[int]] = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([ring[i], apex, ring[j]])
        faces.append([bc, ring[i], ring[j]])
    return Mesh(verts, faces, "cone", {"radius": radius, "height": height, "segments": segments})


def sphere(radius: float = 38.0, rings: int = 20, segments: int = 36) -> Mesh:
    rings = max(4, int(rings))
    segments = max(8, int(segments))
    verts: list[Vec3] = []
    grid: list[list[int]] = []
    for i in range(rings + 1):
        theta = math.pi * i / rings
        sin_t, cos_t = math.sin(theta), math.cos(theta)
        row: list[int] = []
        for j in range(segments):
            phi = 2 * math.pi * j / segments
            row.append(len(verts))
            verts.append((radius * sin_t * math.cos(phi), radius * cos_t, radius * sin_t * math.sin(phi)))
        grid.append(row)
    faces: list[list[int]] = []
    for i in range(rings):
        for j in range(segments):
            j2 = (j + 1) % segments
            if i == 0:
                faces.append([grid[i][j], grid[i + 1][j2], grid[i + 1][j]])
            elif i == rings - 1:
                faces.append([grid[i][j], grid[i][j2], grid[i + 1][j]])
            else:
                faces.append([grid[i][j], grid[i][j2], grid[i + 1][j2], grid[i + 1][j]])
    return Mesh(verts, faces, "sphere", {"radius": radius, "rings": rings, "segments": segments})


def torus(
    major_radius: float = 42.0,
    minor_radius: float = 11.0,
    major_segments: int = 48,
    minor_segments: int = 16,
) -> Mesh:
    major_segments = max(8, int(major_segments))
    minor_segments = max(6, int(minor_segments))
    verts: list[Vec3] = []
    grid: list[list[int]] = []
    for i in range(major_segments):
        u = 2 * math.pi * i / major_segments
        row: list[int] = []
        for j in range(minor_segments):
            v = 2 * math.pi * j / minor_segments
            rr = major_radius + minor_radius * math.cos(v)
            row.append(len(verts))
            verts.append((rr * math.cos(u), minor_radius * math.sin(v), rr * math.sin(u)))
        grid.append(row)
    faces: list[list[int]] = []
    for i in range(major_segments):
        i2 = (i + 1) % major_segments
        for j in range(minor_segments):
            j2 = (j + 1) % minor_segments
            faces.append([grid[i][j], grid[i][j2], grid[i2][j2], grid[i2][j]])
    return Mesh(
        verts,
        faces,
        "torus",
        {
            "major_radius": major_radius,
            "minor_radius": minor_radius,
            "major_segments": major_segments,
            "minor_segments": minor_segments,
        },
    )


def succulent_leaf(
    length: float = 46.0,
    width: float = 18.0,
    thickness: float = 4.6,
    segments: int = 14,
    rings: int = 9,
    arch: float = 0.12,
) -> Mesh:
    """A plump, pointed leaf with a soft arch along its length.

    The long axis is Z (tip at +Z), width is X and thickness is Y. The
    resulting mesh is watertight and intended to be baked into a rosette.
    """
    segments = max(8, int(segments))
    rings = max(4, int(rings))
    verts: list[Vec3] = []
    rows: list[list[int]] = []
    for i in range(rings):
        # Skip exact endpoints so we can cap them with a single pointed vertex.
        t = -1.0 + 2.0 * (i + 0.5) / rings
        env = max(0.06, math.cos(t * math.pi / 2.0) ** 0.58)
        y_arch = -arch * length * 0.16 * (1.0 - t * t)
        row: list[int] = []
        for j in range(segments):
            theta = 2.0 * math.pi * j / segments
            # Slightly flatter underside than topside.
            st = math.sin(theta)
            sy = st * (1.0 if st >= 0 else 0.82)
            row.append(len(verts))
            verts.append(
                (
                    width * 0.5 * env * math.cos(theta),
                    thickness * 0.5 * env * sy + y_arch,
                    length * 0.5 * t,
                )
            )
        rows.append(row)
    base = len(verts)
    verts.append((0.0, 0.0, -length * 0.5))
    tip = len(verts)
    verts.append((0.0, -arch * length * 0.02, length * 0.5))
    faces: list[list[int]] = []
    for i in range(rings - 1):
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append([rows[i][j], rows[i][j2], rows[i + 1][j2], rows[i + 1][j]])
    # Pointed caps.
    for j in range(segments):
        j2 = (j + 1) % segments
        faces.append([base, rows[0][j2], rows[0][j]])
        faces.append([tip, rows[-1][j], rows[-1][j2]])
    return Mesh(verts, faces, "leaf", {"length": length, "width": width, "thickness": thickness})


def pyramid(base: float = 64.0, height: float = 74.0) -> Mesh:
    x = base / 2
    y = height / 2
    verts = [
        (-x, -y, -x),
        (x, -y, -x),
        (x, -y, x),
        (-x, -y, x),
        (0.0, y, 0.0),
    ]
    faces = [
        [0, 1, 2],
        [0, 2, 3],
        [0, 4, 1],
        [1, 4, 2],
        [2, 4, 3],
        [3, 4, 0],
    ]
    return Mesh(verts, faces, "pyramid", {"base": base, "height": height})


PRIMITIVES = {
    "box": ("长方体", box, "box"),
    "cylinder": ("圆柱", cylinder, "cylinder"),
    "sphere": ("球体", sphere, "sphere"),
    "cone": ("圆锥", cone, "cone"),
    "torus": ("圆环", torus, "torus"),
    "pyramid": ("棱锥", pyramid, "pyramid"),
}


def make_primitive(kind: str, params: dict | None = None) -> Mesh:
    params = dict(params or {})
    if kind == "box":
        return box(params.get("width", 80), params.get("height", 60), params.get("depth", 80))
    if kind in ("cylinder", "frustum"):
        return cylinder(
            params.get("radius", 35),
            params.get("height", 60),
            params.get("top_radius"),
            params.get("segments", 48),
        )
    if kind == "sphere":
        return sphere(params.get("radius", 38), params.get("rings", 20), params.get("segments", 36))
    if kind == "cone":
        return cone(params.get("radius", 38), params.get("height", 72), params.get("segments", 48))
    if kind == "torus":
        return torus(
            params.get("major_radius", 42),
            params.get("minor_radius", 11),
            params.get("major_segments", 48),
            params.get("minor_segments", 16),
        )
    if kind == "pyramid":
        return pyramid(params.get("base", 64), params.get("height", 74))
    raise ValueError(f"Unknown primitive: {kind}")


# ---------------------------------------------------------------------------
# Scene objects
# ---------------------------------------------------------------------------


DEFAULT_OBJECT_COLOR = "#C9B7EC"


def new_id() -> str:
    return uuid.uuid4().hex[:10]


@dataclass
class Object3D:
    name: str
    mesh: Mesh
    position: Vec3 = (0.0, 0.0, 0.0)
    rotation: Vec3 = (0.0, 0.0, 0.0)
    scale: Vec3 = (1.0, 1.0, 1.0)
    color: Color = DEFAULT_OBJECT_COLOR
    visible: bool = True
    locked: bool = False
    id: str = field(default_factory=new_id)

    def clone(self, offset: Vec3 = (12.0, 0.0, 12.0)) -> "Object3D":
        obj = copy.deepcopy(self)
        obj.id = new_id()
        obj.name = f"{self.name} 副本"
        obj.position = v_add(self.position, offset)
        return obj

    def world_matrix(self) -> tuple[list[list[float]], Vec3, Vec3]:
        m = euler_matrix(self.rotation)
        return m, self.scale, self.position

    def world_vertices(self) -> list[Vec3]:
        m, (sx, sy, sz), pos = self.world_matrix()
        out: list[Vec3] = []
        for v in self.mesh.vertices:
            sv = (v[0] * sx, v[1] * sy, v[2] * sz)
            rv = mat_vec(m, sv)
            out.append((rv[0] + pos[0], rv[1] + pos[1], rv[2] + pos[2]))
        return out

    def world_bounds(self) -> tuple[Vec3, Vec3]:
        verts = self.world_vertices()
        if not verts:
            return self.position, self.position
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        zs = [v[2] for v in verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def footprint(self) -> tuple[float, float, float, float]:
        lo, hi = self.world_bounds()
        return lo[0], lo[2], hi[0], hi[2]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.mesh.kind,
            "params": self.mesh.params,
            "vertices": self.mesh.vertices,
            "faces": self.mesh.faces,
            "position": list(self.position),
            "rotation": list(self.rotation),
            "scale": list(self.scale),
            "color": self.color,
            "visible": self.visible,
            "locked": self.locked,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Object3D":
        # Primitive params recreate clean meshes; vertices are a fallback for
        # future custom meshes.
        try:
            mesh = make_primitive(data["kind"], data.get("params", {}))
        except Exception:
            mesh = Mesh(
                [tuple(v) for v in data.get("vertices", [])],
                data.get("faces", []),
                data.get("kind", "custom"),
                data.get("params", {}),
            )
        return cls(
            id=data.get("id", new_id()),
            name=data.get("name", "对象"),
            mesh=mesh,
            position=tuple(data.get("position", (0, 0, 0))),
            rotation=tuple(data.get("rotation", (0, 0, 0))),
            scale=tuple(data.get("scale", (1, 1, 1))),
            color=data.get("color", DEFAULT_OBJECT_COLOR),
            visible=bool(data.get("visible", True)),
            locked=bool(data.get("locked", False)),
        )


class Scene:
    def __init__(self) -> None:
        self.objects: list[Object3D] = []
        self.sketches: list[dict] = []
        # Parametric state: named parameters and the feature log that rebuilds
        # the solids whenever a parameter changes.
        self.params: dict = {}
        self.features: list[dict] = []
        self.selected_ids: set[str] = set()
        self.name = "未命名"
        self.dirty = False
        self._counter = 0

    # -- selection ---------------------------------------------------------
    @property
    def selected(self) -> list[Object3D]:
        return [o for o in self.objects if o.id in self.selected_ids]

    @property
    def primary(self) -> Object3D | None:
        for obj in self.objects:
            if obj.id in self.selected_ids:
                return obj
        return None

    def select(self, obj: Object3D | None, additive: bool = False) -> None:
        if obj is None:
            if not additive:
                self.selected_ids.clear()
            return
        if additive:
            if obj.id in self.selected_ids:
                self.selected_ids.remove(obj.id)
            else:
                self.selected_ids.add(obj.id)
        else:
            self.selected_ids = {obj.id}

    def select_all(self) -> None:
        self.selected_ids = {o.id for o in self.objects if o.visible}

    # -- object management -------------------------------------------------
    def next_name(self, base: str) -> str:
        self._counter += 1
        existing = {o.name for o in self.objects}
        if base not in existing:
            return base
        n = 2
        while f"{base} {n}" in existing:
            n += 1
        return f"{base} {n}"

    def add(
        self,
        obj: Object3D,
        select: bool = True,
        position: Vec3 | None = None,
    ) -> Object3D:
        if position is not None:
            obj.position = position
        if not obj.name or obj.name in {o.name for o in self.objects}:
            obj.name = self.next_name(obj.name or "对象")
        self.objects.append(obj)
        if select:
            self.selected_ids = {obj.id}
        self.dirty = True
        return obj

    def add_primitive(
        self,
        kind: str,
        color: str = DEFAULT_OBJECT_COLOR,
        at: Vec3 | None = None,
        params: dict | None = None,
        name: str | None = None,
    ) -> Object3D:
        mesh = make_primitive(kind, params)
        size = mesh.size()
        if at is None:
            at = (0.0, size[1] / 2.0, 0.0)
        obj = Object3D(
            name=name or self.next_name(PRIMITIVES.get(kind, (kind.title(),))[0]),
            mesh=mesh,
            position=at,
            color=color,
        )
        return self.add(obj)

    def remove(self, ids: Iterable[str]) -> None:
        doomed = set(ids)
        if not doomed:
            return
        self.objects = [o for o in self.objects if o.id not in doomed]
        self.selected_ids -= doomed
        self.dirty = True

    def duplicate(self, ids: Iterable[str] | None = None) -> list[Object3D]:
        ids = set(ids if ids is not None else self.selected_ids)
        copies: list[Object3D] = []
        for obj in list(self.objects):
            if obj.id in ids:
                c = obj.clone()
                c.name = self.next_name(obj.name)
                self.objects.append(c)
                copies.append(c)
        if copies:
            self.selected_ids = {c.id for c in copies}
            self.dirty = True
        return copies

    def find(self, obj_id: str) -> Object3D | None:
        for obj in self.objects:
            if obj.id == obj_id:
                return obj
        return None

    def visible_objects(self) -> list[Object3D]:
        return [o for o in self.objects if o.visible]

    def bounds(self, only_visible: bool = True) -> tuple[Vec3, Vec3] | None:
        objects = self.visible_objects() if only_visible else self.objects
        if not objects:
            return None
        mins = [math.inf, math.inf, math.inf]
        maxs = [-math.inf, -math.inf, -math.inf]
        for obj in objects:
            lo, hi = obj.world_bounds()
            for i in range(3):
                mins[i] = min(mins[i], lo[i])
                maxs[i] = max(maxs[i], hi[i])
        return (mins[0], mins[1], mins[2]), (maxs[0], maxs[1], maxs[2])

    # -- history / serialisation ------------------------------------------
    def snapshot(self) -> dict:
        return {
            "name": self.name,
            "objects": [o.to_dict() for o in self.objects],
            "sketches": copy.deepcopy(self.sketches),
            "params": copy.deepcopy(self.params),
            "features": copy.deepcopy(self.features),
            "selected_ids": sorted(self.selected_ids),
            "_counter": self._counter,
        }

    def restore(self, state: dict) -> None:
        self.objects = [Object3D.from_dict(d) for d in state.get("objects", [])]
        self.sketches = copy.deepcopy(state.get("sketches", []))
        self.params = copy.deepcopy(state.get("params", {}))
        self.features = copy.deepcopy(state.get("features", []))
        self.name = state.get("name", "未命名")
        self._counter = state.get("_counter", 0)
        live = {o.id for o in self.objects}
        saved_selection = set(state.get("selected_ids", [])) & live
        self.selected_ids = saved_selection
        self.dirty = True

    def to_dict(self) -> dict:
        return {
            "format": "cut-macker",
            "version": 1,
            "name": self.name,
            "units": "mm",
            "objects": [o.to_dict() for o in self.objects],
            "sketches": copy.deepcopy(self.sketches),
            "params": copy.deepcopy(self.params),
            "features": copy.deepcopy(self.features),
        }

    def load_dict(self, data: dict) -> None:
        self.name = data.get("name", "未命名")
        self.objects = [Object3D.from_dict(d) for d in data.get("objects", [])]
        self.sketches = copy.deepcopy(data.get("sketches", []))
        self.params = copy.deepcopy(data.get("params", {}))
        self.features = copy.deepcopy(data.get("features", []))
        self.selected_ids.clear()
        self._counter = len(self.objects)
        self.dirty = False

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)
        self.name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        self.dirty = False

    @classmethod
    def open(cls, path: str) -> "Scene":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("format") != "cut-macker":
            raise ValueError("Not a Cut-Macker project")
        scene = cls()
        scene.load_dict(data)
        return scene


class History:
    """Small snapshot based undo stack (stable, easy to reason about)."""

    def __init__(self, scene: Scene, limit: int = 80) -> None:
        self.scene = scene
        self.limit = limit
        self._undo: list[dict] = []
        self._redo: list[dict] = []
        self._pending: dict | None = None

    def begin(self) -> None:
        self._pending = self.scene.snapshot()

    def commit(self) -> None:
        if self._pending is None:
            return
        self._undo.append(self._pending)
        if len(self._undo) > self.limit:
            self._undo.pop(0)
        self._redo.clear()
        self._pending = None
        self.scene.dirty = True

    def cancel(self) -> None:
        self._pending = None

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self.scene.snapshot())
        self.scene.restore(self._undo.pop())
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self.scene.snapshot())
        self.scene.restore(self._redo.pop())
        return True

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)


# ---------------------------------------------------------------------------
# STL export
# ---------------------------------------------------------------------------


def export_stl(scene: Scene, path: str) -> int:
    """Write a binary STL.  Objects are converted from Y-up to Z-up."""
    triangles: list[tuple[Vec3, Vec3, Vec3]] = []
    for obj in scene.visible_objects():
        verts = obj.world_vertices()
        # Y-up (x, y, z) -> Z-up (x, -z, y), preserving triangle winding.
        verts = [(v[0], -v[2], v[1]) for v in verts]
        for face in obj.mesh.faces:
            if len(face) < 3:
                continue
            v0 = verts[face[0]]
            for k in range(1, len(face) - 1):
                triangles.append((v0, verts[face[k]], verts[face[k + 1]]))
    with open(path, "wb") as fh:
        fh.write(b"Cut-Macker binary STL".ljust(80, b" "))
        fh.write(struct.pack("<I", len(triangles)))
        for a, b, c in triangles:
            n = v_norm(v_cross(v_sub(b, a), v_sub(c, a)))
            fh.write(struct.pack("<3f", *n))
            fh.write(struct.pack("<3f", *a))
            fh.write(struct.pack("<3f", *b))
            fh.write(struct.pack("<3f", *c))
            fh.write(struct.pack("<H", 0))
    return len(triangles)


# ---------------------------------------------------------------------------
# Colour utilities
# ---------------------------------------------------------------------------


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_to_hex(rgb: Sequence[float]) -> str:
    return "#%02X%02X%02X" % tuple(int(clamp(c, 0, 255)) for c in rgb)


def shade_hex(value: str, factor: float, tint: tuple[float, float, float] = (0, 0, 0)) -> str:
    r, g, b = hex_to_rgb(value)
    return rgb_to_hex((r * factor + tint[0], g * factor + tint[1], b * factor + tint[2]))


def mix_hex(a: str, b: str, t: float) -> str:
    ar, ag, ab = hex_to_rgb(a)
    br, bg, bb = hex_to_rgb(b)
    return rgb_to_hex((ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t))


def with_alpha(value: str, alpha: int) -> str:
    r, g, b = hex_to_rgb(value)
    return f"rgba({r},{g},{b},{alpha})"


# ---------------------------------------------------------------------------
# Sample model — a lavender succulent, built entirely from primitives
# ---------------------------------------------------------------------------


def build_sample_scene() -> Scene:
    scene = Scene()
    scene.name = "薰衣草多肉"

    # Ceramic pot: baked frustum + rounded rim, one object.
    body_h = 62.0
    pot_body = make_primitive(
        "frustum",
        {"radius": 38.0, "top_radius": 55.0, "height": body_h, "segments": 52},
    )
    # Make the pot genuinely open so the soil surface reads cleanly from above.
    pot_body.faces = [
        face
        for face in pot_body.faces
        if not all(abs(pot_body.vertices[i][1] - body_h / 2.0) < 1e-6 for i in face)
    ]
    rim = make_primitive("torus", {"major_radius": 53.0, "minor_radius": 5.0, "major_segments": 48, "minor_segments": 10})
    foot = make_primitive("cylinder", {"radius": 30.0, "height": 7.0, "segments": 52})
    pot_mesh = pot_body.merged(
        [
            (foot, (1, 1, 1), (0, 0, 0), (0, 3.5, 0)),
            (pot_body, (1, 1, 1), (0, 0, 0), (0, 7.0 + body_h / 2.0, 0)),
            (rim, (1, 1, 1), (0, 0, 0), (0, 7.0 + body_h + 1.0, 0)),
        ]
    )
    pot_mesh.kind = "compound"
    pot = Object3D(name="陶瓷花盆", mesh=pot_mesh, position=(0, 7, 0), color="#C9B7EC")
    scene.add(pot, select=False)

    # Soil surface, nestled just inside the rim.
    soil = Object3D(
        name="培养土",
        mesh=make_primitive("cylinder", {"radius": 50.0, "height": 4.0, "segments": 52}),
        position=(0, 78.0, 0),
        color="#6E5A68",
    )
    scene.add(soil, select=False)

    # A generous rosette of succulent leaves, baked into one compound mesh.
    # Build the rosette in tiers so each ring can carry its own subtle green.
    tiers = [
        ("外层叶片", "#8FA58D", [(9, 30.0, 89.0, 54.0, 19.0, 5.0, -20.0)]),
        ("中层叶片", "#9BAF94", [(8, 22.0, 100.0, 42.0, 16.0, 4.5, -38.0)]),
        (
            "内层叶心",
            "#A9BDA1",
            [
                (6, 12.0, 110.0, 30.0, 12.5, 3.8, -55.0),
                (3, 2.0, 118.0, 20.0, 9.0, 3.2, -74.0),
            ],
        ),
    ]
    for tier_index, (tier_name, tier_color, specs) in enumerate(tiers):
        parts: list[tuple[Mesh, Vec3, Vec3, Vec3]] = []
        for count, radial, height, length, width, thickness, tilt in specs:
            for i in range(count):
                seed = tier_index * 17.3 + i * 3.7
                j1 = (math.sin(seed * 12.9898 + 78.233) * 43758.5453) % 1.0
                j2 = (math.sin(seed * 7.233 + 19.19) * 24634.6345) % 1.0
                j3 = (math.sin(seed * 4.898 + 3.17) * 96321.113) % 1.0
                j4 = (math.sin(seed * 9.111 + 7.71) * 56432.917) % 1.0
                angle = 360.0 * i / count + (count * 11.7) + (j1 - 0.5) * 7.0
                rad = math.radians(angle)
                center = (
                    radial * math.sin(rad) * (0.92 + j2 * 0.16),
                    height + (j3 - 0.5) * 3.2,
                    radial * math.cos(rad) * (0.92 + j2 * 0.16),
                )
                leaf_mesh = succulent_leaf(
                    length * (0.93 + j4 * 0.14),
                    width * (0.92 + j3 * 0.16),
                    thickness,
                    arch=0.15,
                )
                rot = (tilt + (j2 - 0.5) * 8.0, angle, (j4 - 0.5) * 9.0)
                parts.append((leaf_mesh, (1, 1, 1), rot, center))
        foliage = Object3D(
            name=tier_name,
            mesh=Mesh([], [], kind="compound"),
            position=(0, 0, 0),
            color=tier_color,
        )
        foliage.mesh = Mesh([], [], kind="compound").merged(parts)
        foliage.mesh.kind = "compound"
        scene.add(foliage, select=False)

    # Small ceramic tray underneath.
    tray = Object3D(
        name="托盘",
        mesh=make_primitive(
            "frustum",
            {"radius": 66.0, "top_radius": 72.0, "height": 7.0, "segments": 56},
        ),
        position=(0, 3.5, 0),
        color="#E3D8F3",
    )
    scene.add(tray, select=False)

    # Nice cleanup order in the scene list.
    scene.objects = [tray, pot, soil] + [o for o in scene.objects if o not in (tray, pot, soil)]
    scene.dirty = False
    return scene


def object_count_text(scene: Scene) -> str:
    count = len(scene.objects)
    return f"{count} 个对象"
