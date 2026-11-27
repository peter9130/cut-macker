"""3D text from Qt font outlines.

The glyph contours are extruded upward from the ground plane.  Holes in
letters are removed with the existing CSG kernel so the result remains a
valid solid for saving and STL export.
"""

from __future__ import annotations

import math

from PyQt6.QtGui import QFont, QPainterPath

from . import theme
from .csg import boolean_mesh
from .geometry import Mesh, Vec3
from .sketch import SketchProfile, ensure_ccw, extrude_profile

Point2 = tuple[float, float]


def _clean(points: list[Point2], tol: float = 1e-5) -> list[Point2]:
    out: list[Point2] = []
    for p in points:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > tol:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def _area(points: list[Point2]) -> float:
    if len(points) < 3:
        return 0.0
    total = 0.0
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        total += p[0] * q[1] - q[0] * p[1]
    return total / 2.0


def _point_in_polygon(p: Point2, polygon: list[Point2]) -> bool:
    inside = False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, zi = polygon[i]
        xj, zj = polygon[j]
        if (zi > p[1]) != (zj > p[1]):
            x = xi + (p[1] - zi) * (xj - xi) / ((zj - zi) or 1e-12)
            if p[0] < x:
                inside = not inside
        j = i
    return inside


def text_contours(text: str, target_height: float, font_family: str | None = None) -> list[list[Point2]]:
    if not text.strip():
        return []
    font = QFont(font_family or theme.ui_family())
    font.setPixelSize(220)
    path = QPainterPath()
    path.addText(0.0, 0.0, font, text)
    bounds = path.boundingRect()
    if bounds.width() <= 0 or bounds.height() <= 0:
        return []
    scale = max(0.01, float(target_height)) / bounds.height()
    cx = bounds.center().x()
    cy = bounds.center().y()
    contours: list[list[Point2]] = []
    for poly in path.toSubpathPolygons():
        if len(poly) < 3:
            continue
        pts = [((p.x() - cx) * scale, (p.y() - cy) * scale) for p in poly]
        pts = _clean(pts, 1e-4)
        if len(pts) >= 3 and abs(_area(pts)) > 1e-5:
            contours.append(pts)
    return contours


def build_text_from_contours(contours: list[list[Point2]], thickness: float) -> tuple[Mesh, Vec3]:
    """Build flat-on-ground text from already-positioned 2D contours (X,Z)."""
    thickness = max(0.1, float(thickness))
    cleaned: list[list[Point2]] = []
    for contour in contours:
        c = _clean(contour, 1e-5)
        if len(c) >= 3 and abs(_area(c)) > 1e-5:
            cleaned.append(c)
    if not cleaned:
        raise ValueError("文字轮廓为空")
    if len(cleaned) > 100 or sum(len(c) for c in cleaned) > 5000:
        raise ValueError("文字轮廓过于复杂，请缩短文字")
    depths: list[int] = []
    for i, contour in enumerate(cleaned):
        sample = contour[0]
        depth = 0
        for j, other in enumerate(cleaned):
            if i != j and _point_in_polygon(sample, other):
                depth += 1
        depths.append(depth)
    outer_ids = [i for i, d in enumerate(depths) if d % 2 == 0]
    hole_ids = [i for i, d in enumerate(depths) if d % 2 == 1]
    if not outer_ids:
        raise ValueError("找不到文字外轮廓")
    holes: dict[int, list[int]] = {i: [] for i in outer_ids}
    for h in hole_ids:
        sample = cleaned[h][0]
        candidates = [i for i in outer_ids if _point_in_polygon(sample, cleaned[i])]
        if not candidates:
            continue
        parent = min(candidates, key=lambda i: abs(_area(cleaned[i])))
        holes[parent].append(h)

    results: list[tuple[Mesh, Vec3]] = []
    for i in outer_ids:
        outer_mesh, outer_center = extrude_profile(SketchProfile(ensure_ccw(cleaned[i]), "text"), thickness)
        current_mesh, current_center = outer_mesh, outer_center
        for h in holes.get(i, []):
            hole_mesh, hole_center = extrude_profile(
                SketchProfile(ensure_ccw(cleaned[h]), "text"), thickness + 2.0
            )
            adjusted_center = (hole_center[0], thickness / 2.0, hole_center[2])
            outer_world = [
                (v[0] + current_center[0], v[1] + current_center[1], v[2] + current_center[2])
                for v in current_mesh.vertices
            ]
            hole_world = [
                (v[0] + adjusted_center[0], v[1] + adjusted_center[1], v[2] + adjusted_center[2])
                for v in hole_mesh.vertices
            ]
            current_mesh, current_center = boolean_mesh(
                current_mesh, outer_world, hole_mesh, hole_world, "subtract"
            )
        results.append((current_mesh, current_center))

    all_vertices: list[Vec3] = []
    all_faces: list[list[int]] = []
    for mesh, center in results:
        offset = len(all_vertices)
        for v in mesh.vertices:
            all_vertices.append((v[0] + center[0], v[1] + center[1], v[2] + center[2]))
        for face in mesh.faces:
            all_faces.append([idx + offset for idx in face])
    if not all_vertices or not all_faces:
        raise ValueError("文字结果为空")
    xs = [v[0] for v in all_vertices]
    ys = [v[1] for v in all_vertices]
    zs = [v[2] for v in all_vertices]
    center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in all_vertices]
    return Mesh(local, all_faces, "text", {"orientation": "flat", "thickness": thickness, "source": "font"}), center


def build_text_mesh(
    text: str,
    height: float = 20.0,
    thickness: float = 5.0,
    font_family: str | None = None,
) -> tuple[Mesh, Vec3]:
    contours = text_contours(text, height, font_family)
    if not contours:
        raise ValueError("文字为空或字体不支持该字符")
    mesh, center = build_text_from_contours(contours, thickness)
    mesh.params.update({"text": text, "char_height": height, "thickness": thickness})
    return mesh, center
