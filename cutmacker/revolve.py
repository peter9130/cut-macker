"""Solid of revolution for a closed sketch profile on the ground plane."""

from __future__ import annotations

import math

from .geometry import Mesh, Vec3
from .sketch import SketchProfile, ensure_ccw


def _signed_volume(vertices: list[Vec3], faces: list[list[int]]) -> float:
    total = 0.0
    for face in faces:
        for k in range(1, len(face) - 1):
            a, b, c = vertices[face[0]], vertices[face[k]], vertices[face[k + 1]]
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


def revolve_profile(profile: SketchProfile, axis: str = "z", segments: int = 48) -> tuple[Mesh, Vec3]:
    pts = ensure_ccw(profile.points)
    if len(pts) < 3:
        raise ValueError("轮廓至少需要三个点")
    axis = "x" if str(axis).lower() == "x" else "z"
    segments = max(12, min(96, int(segments)))
    # For a Z-axis revolution the profile's X coordinate is the radius;
    # for an X-axis revolution its Z coordinate is the radius.
    radial = [p[0] for p in pts] if axis == "z" else [p[1] for p in pts]
    if all(r < -0.05 for r in radial):
        radial = [-r for r in radial]
    if not all(r > 0.05 for r in radial):
        raise ValueError("轮廓不能穿过旋转轴")
    axial = [p[1] for p in pts] if axis == "z" else [p[0] for p in pts]
    n = len(pts)
    vertices: list[Vec3] = []
    for r, h in zip(radial, axial):
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            if axis == "z":
                vertices.append((r * math.cos(angle), r * math.sin(angle), h))
            else:
                vertices.append((h, r * math.cos(angle), r * math.sin(angle)))
    faces: list[list[int]] = []
    for i in range(n):
        ni = (i + 1) % n
        for j in range(segments):
            nj = (j + 1) % segments
            faces.append([
                i * segments + j,
                ni * segments + j,
                ni * segments + nj,
                i * segments + nj,
            ])
    if _signed_volume(vertices, faces) < 0:
        faces = [list(reversed(f)) for f in faces]
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in vertices]
    return Mesh(local, faces, "revolved", {"axis": axis, "segments": segments, "profile": list(profile.points)}), center
