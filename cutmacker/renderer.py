"""Painter based 3D viewport.

A custom painter pipeline keeps Cut-Macker dependency-light (PyQt6 only) and
gives the illustration-like, softly lit look of the lavender design language.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from . import icons, theme
from .geometry import (
    Object3D,
    Scene,
    Vec3,
    clamp,
    hex_to_rgb,
    mix_hex,
    v_add,
    v_cross,
    v_dot,
    v_length,
    v_mul,
    v_norm,
    v_sub,
)

NEAR = 0.8


@dataclass
class Camera:
    target: Vec3 = (0.0, 64.0, 0.0)
    yaw: float = 32.0
    pitch: float = 28.0
    distance: float = 372.0
    fov: float = 36.0
    ortho: bool = False

    # -- basis -------------------------------------------------------------
    def eye(self) -> Vec3:
        cy, sy = math.cos(math.radians(self.yaw)), math.sin(math.radians(self.yaw))
        cp, sp = math.cos(math.radians(self.pitch)), math.sin(math.radians(self.pitch))
        direction = (sy * cp, sp, cy * cp)
        return v_add(self.target, v_mul(direction, self.distance))

    def basis(self) -> tuple[Vec3, Vec3, Vec3, Vec3]:
        eye = self.eye()
        forward = v_norm(v_sub(self.target, eye))
        world_up = (0.0, 1.0, 0.0)
        if abs(v_dot(forward, world_up)) > 0.9995:
            world_up = (0.0, 0.0, -1.0)
        right = v_norm(v_cross(forward, world_up))
        up = v_norm(v_cross(right, forward))
        return eye, forward, right, up

    def view_point(self, p: Vec3) -> Vec3:
        eye, forward, right, up = self.basis()
        rel = v_sub(p, eye)
        return (v_dot(rel, right), v_dot(rel, up), v_dot(rel, forward))

    def project_view(self, view: Vec3, width: float, height: float) -> QPointF:
        x, y, z = view
        cx, cy = width / 2.0, height / 2.0
        if self.ortho:
            focal = (height / 2.0) / math.tan(math.radians(self.fov) / 2.0)
            scale = focal / max(self.distance, 1.0)
            return QPointF(cx + x * scale, cy - y * scale)
        z = max(z, NEAR)
        focal = (height / 2.0) / math.tan(math.radians(self.fov) / 2.0)
        return QPointF(cx + x * focal / z, cy - y * focal / z)

    def project(self, p: Vec3, width: float, height: float) -> QPointF:
        return self.project_view(self.view_point(p), width, height)

    def depth(self, p: Vec3) -> float:
        eye, forward, _right, _up = self.basis()
        return v_dot(v_sub(p, eye), forward)

    def project_segment(
        self, a: Vec3, b: Vec3, width: float, height: float
    ) -> tuple[QPointF, QPointF] | None:
        va = self.view_point(a)
        vb = self.view_point(b)
        if va[2] < NEAR and vb[2] < NEAR:
            return None
        if va[2] < NEAR:
            t = (NEAR - va[2]) / (vb[2] - va[2])
            va = tuple(va[i] + (vb[i] - va[i]) * t for i in range(3))  # type: ignore[assignment]
        elif vb[2] < NEAR:
            t = (NEAR - vb[2]) / (va[2] - vb[2])
            vb = tuple(vb[i] + (va[i] - vb[i]) * t for i in range(3))  # type: ignore[assignment]
        return self.project_view(va, width, height), self.project_view(vb, width, height)

    def ray(self, x: float, y: float, width: float, height: float) -> tuple[Vec3, Vec3]:
        eye, forward, right, up = self.basis()
        cx, cy = width / 2.0, height / 2.0
        focal = (height / 2.0) / math.tan(math.radians(self.fov) / 2.0)
        if self.ortho:
            scale = focal / max(self.distance, 1.0)
            ox = (x - cx) / scale
            oy = -(y - cy) / scale
            origin = v_add(eye, v_add(v_mul(right, ox), v_mul(up, oy)))
            return origin, forward
        dx = (x - cx) / focal
        dy = -(y - cy) / focal
        direction = v_norm(v_add(forward, v_add(v_mul(right, dx), v_mul(up, dy))))
        return eye, direction

    def ground_hit(self, x: float, y: float, width: float, height: float) -> Vec3 | None:
        origin, direction = self.ray(x, y, width, height)
        if abs(direction[1]) < 1e-6:
            return None
        t = -origin[1] / direction[1]
        if t <= 0:
            return None
        point = v_add(origin, v_mul(direction, t))
        return point

    def fit(self, bounds: tuple[Vec3, Vec3] | None, width: float, height: float) -> None:
        if bounds is None:
            self.target = (0.0, 55.0, 0.0)
            self.distance = 360.0
            return
        lo, hi = bounds
        center = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
        radius = max(
            28.0,
            0.5 * v_length((hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])),
        )
        self.target = center
        visible_height = min(width, height)
        fov_rad = math.radians(self.fov)
        distance = (radius * 1.35) / math.tan(fov_rad / 2)
        # A little extra air around the subject.
        self.distance = clamp(distance * 1.18, 60.0, 2200.0)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@dataclass
class FaceBatch:
    points: QPolygonF
    depth: float
    color: QColor
    visible: bool


def _face_normal(a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    return v_norm(v_cross(v_sub(b, a), v_sub(c, a)))


def _edge_map(obj: Object3D) -> dict[tuple[int, int], list[int]]:
    cache = getattr(obj.mesh, "_edge_map", None)
    if cache is not None:
        return cache
    edges: dict[tuple[int, int], list[int]] = {}
    for fi, face in enumerate(obj.mesh.faces):
        count = len(face)
        for i in range(count):
            a, b = face[i], face[(i + 1) % count]
            key = (a, b) if a < b else (b, a)
            edges.setdefault(key, []).append(fi)
    setattr(obj.mesh, "_edge_map", edges)
    return edges


def _face_normals(obj: Object3D, world_verts: list[Vec3]) -> list[Vec3]:
    cache = getattr(obj.mesh, "_local_normals", None)
    if cache is not None:
        # Rotation preserves the outward direction for the uniform transforms
        # used here; non-uniform scale is accounted for by recomputing the
        # handful of faces in the object-space normal cache.
        pass
    normals: list[Vec3] = []
    for face in obj.mesh.faces:
        a = world_verts[face[0]]
        b = world_verts[face[1]]
        c = world_verts[face[2]]
        normals.append(_face_normal(a, b, c))
    return normals


def _soft_shadow(painter: QPainter, center: QPointF, radius: float, strength: int = 18) -> None:
    if radius < 2:
        return
    painter.save()
    painter.translate(center)
    painter.scale(1.0, 0.34)
    grad = QRadialGradient(QPointF(0, 0), radius)
    grad.setColorAt(0.0, QColor(66, 51, 86, strength))
    grad.setColorAt(0.55, QColor(66, 51, 86, int(strength * 0.4)))
    grad.setColorAt(1.0, QColor(66, 51, 86, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawEllipse(QPointF(0, 0), radius, radius)
    painter.restore()


def _nice_grid(distance: float) -> tuple[float, float, float]:
    if distance < 160:
        return 5.0, 25.0, 260.0
    if distance < 420:
        return 10.0, 50.0, 540.0
    if distance < 950:
        return 25.0, 100.0, 1200.0
    return 50.0, 250.0, 2400.0


def _format_mm(value: float) -> str:
    if abs(value - round(value)) < 0.05:
        return f"{int(round(value))}"
    return f"{value:.1f}"


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------


@dataclass
class RenderOptions:
    display_mode: str = "outlined"  # outlined | shaded | wireframe
    show_grid: bool = True
    show_shadows: bool = True
    background: str = "studio"
    show_empty_state: bool = True
    interactive: bool = False


class SceneRenderer:
    def __init__(self) -> None:
        self.options = RenderOptions()
        self.hover_id: str | None = None
        self.unit = "mm"
        self._unit_factor = 1.0
        self.active_tool = "select"
        self._object_cache: dict[str, tuple] = {}

    def invalidate_cache(self) -> None:
        self._object_cache.clear()

    def _object_geometry(self, obj: Object3D) -> tuple:
        key = (obj.position, obj.rotation, obj.scale, id(obj.mesh))
        cached = self._object_cache.get(obj.id)
        if cached is not None and cached[0] == key:
            return cached
        world = obj.world_vertices()
        normals = _face_normals(obj, world)
        lo = (min(v[0] for v in world), min(v[1] for v in world), min(v[2] for v in world))
        hi = (max(v[0] for v in world), max(v[1] for v in world), max(v[2] for v in world))
        entry = (key, world, normals, lo, hi)
        self._object_cache[obj.id] = entry
        return entry

    def set_units(self, unit: str) -> None:
        factors = {"mm": 1.0, "cm": 10.0, "in": 25.4}
        self.unit = unit if unit in factors else "mm"
        self._unit_factor = factors[self.unit]

    # -- public ------------------------------------------------------------
    def paint(self, painter: QPainter, rect: QRectF, camera: Camera, scene: Scene) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, not self.options.interactive)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        width, height = rect.width(), rect.height()
        painter.translate(rect.topLeft())
        self._paint_background(painter, width, height)
        if self.options.show_grid:
            self._paint_grid(painter, width, height, camera)
        if not scene.visible_objects():
            if self.options.show_empty_state:
                self._paint_empty_state(painter, width, height)
        else:
            if self.options.show_shadows and not self.options.interactive:
                self._paint_shadows(painter, width, height, camera, scene)
            self._paint_objects(painter, width, height, camera, scene)
            self._paint_selection(painter, width, height, camera, scene)
        painter.restore()

    def paint_view_cube(self, painter: QPainter, rect: QRectF, camera: Camera) -> list[tuple[QPolygonF, str]]:
        """Draw the orientation cube; returns clickable face polygons."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.translate(rect.center())
        size = min(rect.width(), rect.height()) * 0.315
        _, _forward, right, up = camera.basis()

        # A soft drop shadow under the cube.
        _soft_shadow(painter, QPointF(1, size * 0.95), size * 0.95, 14)

        corners = {
            (-1, -1, -1): None,
            (1, -1, -1): None,
            (1, 1, -1): None,
            (-1, 1, -1): None,
            (-1, -1, 1): None,
            (1, -1, 1): None,
            (1, 1, 1): None,
            (-1, 1, 1): None,
        }
        projected: dict[tuple[int, int, int], QPointF] = {}
        for key in corners:
            x, y, z = key
            # A tiny isometric tilt reads better than a full camera projection.
            v = (x * 0.92, y * 0.92, z * 0.92)
            sx = v_dot(v, right) * size + 0.0
            sy = -v_dot(v, up) * size + 0.0
            projected[key] = QPointF(sx, sy)

        faces = [
            ("FRONT", (0, 0, 1), [( -1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
            ("BACK", (0, 0, -1), [(1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)]),
            ("RIGHT", (1, 0, 0), [(1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1)]),
            ("LEFT", (-1, 0, 0), [(-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)]),
            ("TOP", (0, 1, 0), [(-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)]),
            ("BOTTOM", (0, -1, 0), [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)]),
        ]
        # Keep only faces pointing toward the viewer.
        visible: list[tuple[float, str, QPolygonF]] = []
        for label, normal, keys in faces:
            if v_dot(normal, _forward) >= -0.08:
                continue
            pts = [projected[k] for k in keys]
            # Skip sliver faces when close to edge-on.
            area = 0.0
            for i in range(4):
                p = pts[i]
                q = pts[(i + 1) % 4]
                area += p.x() * q.y() - q.x() * p.y()
            if abs(area) < 80:
                continue
            depth = v_dot(normal, _forward)
            visible.append((depth, label, QPolygonF(pts)))

        visible.sort(key=lambda row: row[0])
        result: list[tuple[QPolygonF, str]] = []
        face_colors = {
            "FRONT": ("#FCFBFD", "#CFC6DC"),
            "BACK": ("#F4F1F8", "#CFC6DC"),
            "RIGHT": ("#F1EDF6", "#C6BBD4"),
            "LEFT": ("#F6F3FA", "#CFC6DC"),
            "TOP": ("#FAF8FC", "#D4CADF"),
            "BOTTOM": ("#EFEAF4", "#C6BBD4"),
        }
        face_labels = {"FRONT": "前", "BACK": "后", "RIGHT": "右", "LEFT": "左", "TOP": "上", "BOTTOM": "下"}
        max_area = 0.0
        areas: list[float] = []
        for _depth, label, poly in visible:
            br = poly.boundingRect()
            area = max(1.0, br.width() * br.height())
            areas.append(area)
            max_area = max(max_area, area)
        for (depth, label, poly), area in zip(visible, areas):
            fill, border = face_colors[label]
            painter.setPen(QPen(QColor(border), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(QColor(fill))
            painter.drawPolygon(poly)
            result.append((poly, label))
            br = poly.boundingRect()
            # Only the dominant face carries a full label; the rest get a
            # compact initial so the cube stays legible at any orientation.
            text = face_labels.get(label, label)
            painter.setPen(QColor("#4B4357"))
            f = theme.font(8.2, QFont.Weight.Medium)
            painter.setFont(f)
            painter.drawText(
                QRectF(br.center().x() - 18, br.center().y() - 8, 36, 16),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )
        painter.restore()
        return result

    # -- background / grid -------------------------------------------------
    def _paint_background(self, painter: QPainter, width: float, height: float) -> None:
        grad = QLinearGradient(0, 0, 0, height)
        grad.setColorAt(0.0, QColor(theme.VIEW_BG_TOP))
        grad.setColorAt(1.0, QColor(theme.VIEW_BG_BOTTOM))
        painter.fillRect(QRectF(0, 0, width, height), grad)

    def _paint_grid(self, painter: QPainter, width: float, height: float, camera: Camera) -> None:
        minor, major, extent = _nice_grid(camera.distance)
        count = int(extent / minor)
        # Interactive frame: major lines only. The full grid (and labels)
        # returns as soon as the camera stops moving.
        interactive = self.options.interactive
        for i in range(-count, count + 1):
            value = i * minor
            if abs(value) < 0.001:
                continue
            is_major = abs(value / major - round(value / major)) < 0.001
            if interactive and not is_major:
                continue
            color = QColor(theme.GRID_MAJOR if is_major else theme.GRID_MINOR)
            color.setAlpha(195 if is_major else 135)
            pen = QPen(color, 1.05 if is_major else 0.85)
            seg = camera.project_segment((value, 0, -extent), (value, 0, extent), width, height)
            if seg:
                painter.setPen(pen)
                painter.drawLine(seg[0], seg[1])
            seg = camera.project_segment((-extent, 0, value), (extent, 0, value), width, height)
            if seg:
                painter.setPen(pen)
                painter.drawLine(seg[0], seg[1])

        # Axes on the ground.
        for a, b, color in [
            ((-extent, 0, 0), (extent, 0, 0), theme.GRID_AXIS_X),
            ((0, 0, -extent), (0, 0, extent), theme.GRID_AXIS_Z),
        ]:
            seg = camera.project_segment(a, b, width, height)
            if seg:
                c = QColor(color)
                c.setAlpha(170)
                painter.setPen(QPen(c, 1.35))
                painter.drawLine(seg[0], seg[1])

        # Quiet coordinate labels at major intervals.
        if not interactive:
            painter.setFont(theme.font(7.2, QFont.Weight.Medium))
        for value in range(int(-extent), int(extent) + 1, int(major * 4)) if not interactive else []:
            if value == 0:
                continue
            for point, align in [
                ((value, 0, 2.2), Qt.AlignmentFlag.AlignLeft),
                ((2.2, 0, value), Qt.AlignmentFlag.AlignLeft),
            ]:
                pt = camera.project(point, width, height)
                if 18 < pt.x() < width - 24 and 18 < pt.y() < height - 30:
                    c = QColor(theme.MUTED)
                    c.setAlpha(85)
                    painter.setPen(c)
                    painter.drawText(QRectF(pt.x() + 3, pt.y() - 8, 40, 12), align, str(value))

        # Origin marker.
        origin = camera.project((0, 0, 0), width, height)
        if -100 < origin.x() < width + 100 and -100 < origin.y() < height + 100:
            painter.setPen(QPen(QColor(255, 255, 255, 220), 3.5))
            painter.setBrush(QColor(theme.ACCENT))
            painter.drawEllipse(origin, 3.2, 3.2)

        # Axis labels near the positive ends.
        labels = [((extent * 0.96, 0, 0), "X", theme.GRID_AXIS_X), ((0, 0, extent * 0.96), "Z", theme.GRID_AXIS_Z)]
        painter.setFont(theme.font(9, QFont.Weight.DemiBold, letter_spacing=0.6))
        for point, label, color in labels:
            pt = camera.project(point, width, height)
            if 0 < pt.x() < width and 0 < pt.y() < height:
                painter.setPen(QColor(color))
                painter.drawText(QRectF(pt.x() + 6, pt.y() - 12, 24, 18), Qt.AlignmentFlag.AlignLeft, label)

    def _paint_axis_gizmo(self, painter: QPainter, width: float, height: float, camera: Camera) -> None:
        _, _forward, right, up = camera.basis()
        center = QPointF(54, height - 62)
        radius = 27.0
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 135))
        painter.drawEllipse(center, 38, 38)
        painter.setBrush(QColor(255, 255, 255, 185))
        painter.drawEllipse(center, 31, 31)

        axes = [
            ((1.0, 0.0, 0.0), "X", "#C889A4"),
            ((0.0, 1.0, 0.0), "Y", "#7FAF9A"),
            ((0.0, 0.0, 1.0), "Z", "#8A6AC9"),
        ]
        projected = []
        for vec, label, color in axes:
            dx = v_dot(vec, right)
            dy = -v_dot(vec, up)
            length = max(0.001, math.hypot(dx, dy))
            end = QPointF(center.x() + dx / length * radius, center.y() + dy / length * radius)
            projected.append((end, label, color, length))
        projected.sort(key=lambda item: item[3])
        painter.setFont(theme.font(8.3, QFont.Weight.Bold))
        for end, label, color, _length in projected:
            painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(center, end)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(end, 5.6, 5.6)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(
                QRectF(end.x() - 8, end.y() - 7, 16, 14),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
            painter.setPen(QColor(color))
        painter.restore()

    def _paint_shadows(
        self, painter: QPainter, width: float, height: float, camera: Camera, scene: Scene
    ) -> None:
        if not self.options.show_shadows:
            return
        shadows = []
        for obj in scene.visible_objects():
            if not obj.mesh.faces or obj.mesh.kind == "sketch":
                continue
            _key, _world, _normals, lo, hi = self._object_geometry(obj)
            ground_center = ((lo[0] + hi[0]) / 2, 0.0, (lo[2] + hi[2]) / 2)
            center = camera.project(ground_center, width, height)
            depth = camera.depth(ground_center)
            rx = max(8.0, abs(hi[0] - lo[0]) * 0.52)
            radius = rx * (height * 0.5 / math.tan(math.radians(camera.fov) / 2)) / max(depth, 20)
            radius *= 0.82
            shadows.append((depth, center, radius, obj))
        shadows.sort(key=lambda row: row[0], reverse=True)
        for _depth, center, radius, _obj in shadows:
            _soft_shadow(painter, center, radius * 0.8, 14)

    # -- objects -----------------------------------------------------------
    def _paint_objects(
        self, painter: QPainter, width: float, height: float, camera: Camera, scene: Scene
    ) -> None:
        eye, forward, right, up = camera.basis()
        focal = (height / 2.0) / math.tan(math.radians(camera.fov) / 2.0)
        ortho_scale = focal / max(camera.distance, 1.0)

        # Each drawable is (depth, order, kind, payload...).  Faces and edges
        # share one depth ordering so hidden outlines are properly covered.
        draw_items: list[tuple] = []
        wireframe = self.options.display_mode == "wireframe"

        for obj in scene.visible_objects():
            if not obj.mesh.faces or obj.mesh.kind == "sketch":
                continue
            _cache_key, world, normals, lo_b, hi_b = self._object_geometry(obj)
            screen: list[QPointF] = []
            depths: list[float] = []
            for p in world:
                rel = v_sub(p, eye)
                vx, vy, vz = v_dot(rel, right), v_dot(rel, up), v_dot(rel, forward)
                depths.append(vz)
                if vz < NEAR:
                    screen.append(QPointF(-10000, -10000))
                elif camera.ortho:
                    screen.append(QPointF(width / 2 + vx * ortho_scale, height / 2 - vy * ortho_scale))
                else:
                    screen.append(QPointF(width / 2 + vx * focal / vz, height / 2 - vy * focal / vz))

            obj_center = ((lo_b[0] + hi_b[0]) / 2, (lo_b[1] + hi_b[1]) / 2, (lo_b[2] + hi_b[2]) / 2)
            object_view = v_norm(v_sub(eye, obj_center))
            visible_flags: list[bool] = []
            face_depths: list[float] = []

            for fi, face in enumerate(obj.mesh.faces):
                if len(face) < 3:
                    visible_flags.append(False)
                    face_depths.append(1e30)
                    continue
                a = world[face[0]]
                b = world[face[1]]
                c = world[face[2]]
                n = normals[fi]
                # An anchor vertex is enough for backface culling and avoids
                # three per-face centroid sums on every frame.
                front = v_dot(n, v_sub(eye, world[face[0]])) > 0.0
                visible_flags.append(front)
                if all(depths[i] < NEAR for i in face):
                    visible_flags[-1] = False
                depth = sum(depths[i] for i in face) / len(face)
                face_depths.append(depth)
                if not front or depth < NEAR:
                    continue
                pts = [screen[i] for i in face]
                if any(pt.x() < -9000 for pt in pts):
                    continue
                poly = QPolygonF(pts)
                color = self._shade(obj, n, world[face[0]], eye, object_view)
                draw_items.append((depth, 0, "face", poly, color))

            if not (self.options.display_mode in ("outlined", "wireframe")):
                continue
            if self.options.interactive and self.options.display_mode != "wireframe":
                continue

            edge_color = QColor(mix_hex(obj.color, "#3B2C59", 0.55))
            edge_color.setAlpha(135 if not wireframe else 170)
            if obj.id in scene.selected_ids:
                edge_color = QColor(theme.SELECT)
                edge_color.setAlpha(225)
            silhouette_pen = QPen(
                edge_color,
                1.45 if obj.id in scene.selected_ids else 1.1,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            crease_color = QColor(edge_color)
            crease_color.setAlpha(85)
            crease_pen = QPen(crease_color, 0.9)

            for (ia, ib), adjacent in _edge_map(obj).items():
                f1 = adjacent[0]
                f2 = adjacent[1] if len(adjacent) > 1 else adjacent[0]
                v1 = visible_flags[f1] if f1 < len(visible_flags) else False
                v2 = visible_flags[f2] if f2 < len(visible_flags) else False
                if not wireframe and not (v1 or v2):
                    continue
                if wireframe:
                    silhouette = v1 != v2 or len(adjacent) == 1
                    crease = True
                else:
                    silhouette = (v1 != v2) or len(adjacent) == 1
                    crease = v_dot(normals[f1], normals[f2]) < 0.72
                    if not silhouette and not crease:
                        continue
                if screen[ia].x() < -9000 or screen[ib].x() < -9000:
                    continue
                edge_depth = (depths[ia] + depths[ib]) * 0.5 - 0.25
                pen = silhouette_pen if silhouette else crease_pen
                draw_items.append((edge_depth, 1, "edge", screen[ia], screen[ib], pen))

        draw_items.sort(key=lambda item: (item[0], item[1]), reverse=True)
        if self.options.interactive:
            painter.setPen(Qt.PenStyle.NoPen)
        for item in draw_items:
            depth, order, kind = item[0], item[1], item[2]
            if kind == "face" and not wireframe:
                _depth, _order, _kind, poly, color = item
                if not self.options.interactive:
                    painter.setPen(QPen(color, 0.9))
                painter.setBrush(color)
                painter.drawPolygon(poly)
            elif kind == "edge":
                _depth, _order, _kind, a, b, pen = item
                painter.setPen(pen)
                painter.drawLine(a, b)

    def _shade(self, obj: Object3D, normal: Vec3, centroid: Vec3, eye: Vec3, view_hint: Vec3 | None = None) -> QColor:
        key = v_norm((0.38, 0.82, 0.55))
        fill = v_norm((-0.62, 0.24, -0.42))
        rim = v_norm((0.2, 0.22, -0.85))
        n = normal
        diff = max(0.0, v_dot(n, key))
        fill_amt = max(0.0, v_dot(n, fill))
        rim_amt = max(0.0, v_dot(n, rim))
        ambient = 0.47
        fac = ambient + 0.44 * diff + 0.10 * fill_amt + 0.055 * rim_amt
        r, g, b = hex_to_rgb(obj.color)
        # Warm, lilac-tinted ambient instead of dead grey shadows.
        rr = r * fac + 15
        gg = g * fac + 11
        bb = b * fac + 21
        # Soft highlight.
        if view_hint is None:
            view = v_norm(v_sub(eye, centroid))
        else:
            view = view_hint
        half = v_norm((key[0] + view[0], key[1] + view[1], key[2] + view[2]))
        spec = (max(0.0, v_dot(n, half)) ** 26) * 28
        rr, gg, bb = rr + spec, gg + spec, bb + spec
        # Lift saturation slightly toward the lavender family.
        return QColor(
            int(clamp(rr, 0, 255)),
            int(clamp(gg, 0, 255)),
            int(clamp(bb, 0, 255)),
        )

    # -- selection ---------------------------------------------------------
    def _paint_selection(
        self, painter: QPainter, width: float, height: float, camera: Camera, scene: Scene
    ) -> None:
        if not scene.selected:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for obj in scene.selected:
            lo, hi = obj.world_bounds()
            corners = [
                (lo[0], lo[1], lo[2]),
                (hi[0], lo[1], lo[2]),
                (hi[0], hi[1], lo[2]),
                (lo[0], hi[1], lo[2]),
                (lo[0], lo[1], hi[2]),
                (hi[0], lo[1], hi[2]),
                (hi[0], hi[1], hi[2]),
                (lo[0], hi[1], hi[2]),
            ]
            projected = [camera.project(c, width, height) for c in corners]
            edges = [
                (0, 1), (1, 2), (2, 3), (3, 0),
                (4, 5), (5, 6), (6, 7), (7, 4),
                (0, 4), (1, 5), (2, 6), (3, 7),
            ]
            accent = QColor(theme.SELECT)
            painter.setPen(QPen(accent, 1.1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for a, b in edges:
                painter.drawLine(projected[a], projected[b])

            painter.setPen(QPen(QColor(theme.SELECT), 1))
            painter.setBrush(QColor(255, 255, 255, 250))
            for point in projected:
                painter.drawRect(QRectF(point.x() - 2.5, point.y() - 2.5, 5, 5))

            if self.active_tool in ("move", "rotate", "scale"):
                center = camera.project(
                    ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2),
                    width,
                    height,
                )
                painter.setPen(QPen(QColor(theme.SELECT), 1.2))
                painter.setBrush(QColor(255, 255, 255, 248))
                painter.drawRoundedRect(QRectF(center.x() - 10, center.y() - 10, 20, 20), 3, 3)
                icons.draw_icon(
                    painter,
                    self.active_tool,
                    theme.ACCENT_STRONG,
                    QRectF(center.x() - 7, center.y() - 7, 14, 14),
                )
        painter.restore()

    def _paint_empty_state(self, painter: QPainter, width: float, height: float) -> None:
        painter.save()
        center = QPointF(width / 2, height / 2 - 20)
        painter.setPen(QPen(QColor(theme.ACCENT_LINE), 1.2, Qt.PenStyle.DashLine))
        painter.setBrush(QColor(255, 255, 255, 70))
        painter.drawEllipse(center, 30, 30)
        painter.setPen(QColor(theme.ACCENT))
        icons.draw_icon(painter, "cube", theme.ACCENT, QRectF(center.x() - 12, center.y() - 12, 24, 24))
        painter.setPen(QColor(theme.TEXT))
        painter.setFont(theme.font(15, QFont.Weight.DemiBold))
        painter.drawText(
            QRectF(0, center.y() + 42, width, 24),
            Qt.AlignmentFlag.AlignCenter,
            "空白画布",
        )
        painter.setPen(QColor(theme.MUTED))
        painter.setFont(theme.font(11))
        painter.drawText(
            QRectF(0, center.y() + 66, width, 20),
            Qt.AlignmentFlag.AlignCenter,
            "从工具栏添加图元开始建模。",
        )
        painter.restore()
