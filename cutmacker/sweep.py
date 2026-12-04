"""Sweep a closed sketch profile along a 3D path.

The profile is a closed polyline in its sketch plane; the path is a polyline in
world space.  Rings are placed along the path with parallel-transport frames so
the profile does not spin as the path bends, then quads stitch consecutive
rings and the ends are capped by ear clipping.
"""

from __future__ import annotations

import math

from .geometry import Mesh, Vec3, v_add, v_cross, v_length, v_norm, v_sub
from .sketch import SketchProfile, ensure_ccw, triangulate


def _resample_path(points: list[Vec3], steps: int) -> list[Vec3]:
    cleaned: list[Vec3] = []
    for p in points:
        v = (float(p[0]), float(p[1]), float(p[2]))
        if not cleaned or v_length(v_sub(v, cleaned[-1])) > 1e-6:
            cleaned.append(v)
    if len(cleaned) < 2:
        raise ValueError("扫掠路径至少需要两个不同的点")

    lengths: list[float] = []
    total = 0.0
    for a, b in zip(cleaned, cleaned[1:]):
        d = v_length(v_sub(b, a))
        lengths.append(d)
        total += d
    if total < 1e-6:
        raise ValueError("扫掠路径长度过小")

    steps = max(2, min(240, int(steps)))
    out: list[Vec3] = []
    seg = 0
    walked = 0.0
    for i in range(steps):
        target = total * i / (steps - 1)
        while seg < len(lengths) - 1 and walked + lengths[seg] < target:
            walked += lengths[seg]
            seg += 1
        t = 0.0 if lengths[seg] < 1e-12 else (target - walked) / lengths[seg]
        a, b = cleaned[seg], cleaned[seg + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t))
    return out


def _tangent(path: list[Vec3], i: int) -> Vec3:
    if len(path) == 1:
        return (0.0, 1.0, 0.0)
    if i == 0:
        d = v_sub(path[1], path[0])
    elif i == len(path) - 1:
        d = v_sub(path[-1], path[-2])
    else:
        d = v_sub(path[i + 1], path[i - 1])
    return v_norm(d)


def _rotate_between(vector: Vec3, a: Vec3, b: Vec3) -> Vec3:
    """Rotate ``vector`` by the minimal rotation that takes ``a`` to ``b``."""
    axis = v_cross(a, b)
    axis_len = v_length(axis)
    dot = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))
    angle = math.acos(dot)
    if axis_len < 1e-9 or angle < 1e-9:
        return vector
    axis = (axis[0] / axis_len, axis[1] / axis_len, axis[2] / axis_len)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    # Rodrigues' rotation formula.
    cross = v_cross(axis, vector)
    dot_av = axis[0] * vector[0] + axis[1] * vector[1] + axis[2] * vector[2]
    return (
        vector[0] * cos_a + cross[0] * sin_a + axis[0] * dot_av * (1 - cos_a),
        vector[1] * cos_a + cross[1] * sin_a + axis[1] * dot_av * (1 - cos_a),
        vector[2] * cos_a + cross[2] * sin_a + axis[2] * dot_av * (1 - cos_a),
    )


def _frames(path: list[Vec3]) -> list[tuple[Vec3, Vec3, Vec3]]:
    tangents = [_tangent(path, i) for i in range(len(path))]
    first = tangents[0]
    helper = (0.0, 1.0, 0.0) if abs(first[1]) < 0.9 else (1.0, 0.0, 0.0)
    normal = v_norm(v_cross(first, helper))
    if v_length(normal) < 1e-6:
        normal = (1.0, 0.0, 0.0)
    frames: list[tuple[Vec3, Vec3, Vec3]] = []
    for i, tangent in enumerate(tangents):
        if i:
            normal = _rotate_between(normal, tangents[i - 1], tangent)
        normal = v_norm(v_sub(normal, tuple(tangent[k] * (normal[k] * tangent[k]) for k in range(3))))
        if v_length(normal) < 1e-6:
            normal = v_norm(v_cross(tangent, (0.0, 1.0, 0.0)))
        binormal = v_norm(v_cross(tangent, normal))
        frames.append((normal, binormal, tangent))
    return frames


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


def sweep_profile(
    profile: SketchProfile,
    path: list[Vec3],
    steps: int = 48,
    closed_path: bool = False,
) -> tuple[Mesh, Vec3]:
    """Sweep ``profile`` along ``path``; returns a centred mesh and its centre."""
    points = ensure_ccw(profile.points)
    if len(points) < 3:
        raise ValueError("轮廓至少需要三个点")
    if len(path) < 2:
        raise ValueError("扫掠路径至少需要两个点")

    walk = _resample_path(path, steps)
    if closed_path:
        walk = walk[:-1] + [walk[0]]
    frames = _frames(walk)

    ring = len(points)
    vertices: list[Vec3] = []
    for origin, (normal, binormal, _tangent) in zip(walk, frames):
        for u, v in points:
            vertices.append(
                (
                    origin[0] + normal[0] * u + binormal[0] * v,
                    origin[1] + normal[1] * u + binormal[1] * v,
                    origin[2] + normal[2] * u + binormal[2] * v,
                )
            )

    faces: list[list[int]] = []
    rings = len(walk)
    for i in range(rings - 1):
        for j in range(ring):
            k = (j + 1) % ring
            faces.append([i * ring + j, i * ring + k, (i + 1) * ring + k, (i + 1) * ring + j])

    if not closed_path:
        # Caps: ear clipping in profile space, reversed on the start ring.
        for tri in triangulate(points):
            faces.append([tri[2], tri[1], tri[0]])
        last = (rings - 1) * ring
        for tri in triangulate(points):
            faces.append([last + tri[0], last + tri[1], last + tri[2]])

    if _signed_volume(vertices, faces) < 0:
        faces = [list(reversed(face)) for face in faces]

    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    center: Vec3 = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    local = [(v[0] - center[0], v[1] - center[1], v[2] - center[2]) for v in vertices]
    mesh = Mesh(
        local,
        faces,
        "sweep",
        {"steps": rings, "closed_path": bool(closed_path), "profile_points": len(points)},
    )
    return mesh, center
