"""Loft between the last two closed sketch profiles."""

from __future__ import annotations

import math

from .geometry import Mesh, Vec3
from .sketch import SketchProfile, ensure_ccw, triangulate


def _resample(points: list[tuple[float, float]], count: int = 48) -> list[tuple[float, float]]:
    pts = ensure_ccw(points)
    if len(pts) < 3:
        raise ValueError("轮廓无效")
    edges: list[float] = []
    perimeter = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        length = math.hypot(q[0] - p[0], q[1] - p[1])
        edges.append(length)
        perimeter += length
    if perimeter < 1e-9:
        raise ValueError("轮廓周长过小")
    out: list[tuple[float, float]] = []
    step = perimeter / count
    edge_index = 0
    edge_start = 0.0
    for k in range(count):
        target = k * step
        while edge_index < len(pts) - 1 and edge_start + edges[edge_index] < target:
            edge_start += edges[edge_index]
            edge_index += 1
        p = pts[edge_index]
        q = pts[(edge_index + 1) % len(pts)]
        length = edges[edge_index] or 1e-12
        t = (target - edge_start) / length
        out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def loft_profiles(bottom: SketchProfile, top: SketchProfile, height: float, segments: int = 48) -> tuple[Mesh, Vec3]:
    height = max(0.1, float(height))
    segments = max(12, min(96, int(segments)))
    b = _resample(bottom.points, segments)
    t = _resample(top.points, segments)
    if not b or not t:
        raise ValueError("放样轮廓为空")
    # Align top seam with the nearest bottom sample; choose the winding that
    # keeps the quads from twisting.
    best = min(range(segments), key=lambda i: math.hypot(t[i][0] - b[0][0], t[i][1] - b[0][1]))
    t = t[best:] + t[:best]
    # Compare the directions of the first edges to avoid a twisted loop.
    def edge_angle(points):
        return math.atan2(points[1][1] - points[0][1], points[1][0] - points[0][0])
    diff = (edge_angle(t) - edge_angle(b) + math.pi) % (2 * math.pi) - math.pi
    if abs(diff) > math.pi / 2:
        t = [t[0]] + list(reversed(t[1:]))
    vertices: list[Vec3] = []
    for x, z in b:
        vertices.append((x, 0.0, z))
    for x, z in t:
        vertices.append((x, height, z))
    faces: list[list[int]] = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append([i, j, segments + j, segments + i])
    # Caps from ear clipping. Reverse bottom to face downward.
    for tri in triangulate(b):
        faces.append([tri[2], tri[1], tri[0]])
    for tri in triangulate(t):
        faces.append([segments + tri[0], segments + tri[1], segments + tri[2]])
    # Normalize orientation through signed volume.
    total = 0.0
    for face in faces:
        for k in range(1, len(face) - 1):
            a, bb, c = vertices[face[0]], vertices[face[k]], vertices[face[k + 1]]
            total += (
                a[0] * (bb[1] * c[2] - bb[2] * c[1])
                - a[1] * (bb[0] * c[2] - bb[2] * c[0])
                + a[2] * (bb[0] * c[1] - bb[1] * c[0])
            ) / 6.0
    if total < 0:
        faces = [list(reversed(f)) for f in faces]
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    center = ((min(xs) + max(xs)) / 2, height / 2.0, (min(zs) + max(zs)) / 2)
    local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in vertices]
    return Mesh(local, faces, "loft", {"height": height, "segments": segments}), center
