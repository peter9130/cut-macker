"""Holes and simple threads.

A hole is a cylinder (optionally counterbored / countersunk, optionally
threaded) that gets subtracted from a solid with the existing CSG kernel.  A
thread is modelled as a helical triangular ridge; adding it to the tool means
subtracting it from the part (a tapped hole), and adding it to a plain cylinder
gives an external thread.

Everything here is pure geometry: the same helpers back the UI panels and the
MCP server.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .csg import boolean_mesh
from .geometry import Mesh, Object3D, Vec3, cylinder


@dataclass(frozen=True)
class Hole:
    """Hole description in the object's local XZ plane, drilled along -Y."""

    x: float = 0.0
    z: float = 0.0
    diameter: float = 10.0
    depth: float = 0.0  # 0 → through hole
    sink: str = ""  # "", "counterbore", "countersink"
    sink_diameter: float = 0.0
    sink_depth: float = 0.0
    thread_pitch: float = 0.0  # > 0 → tapped thread
    thread_height: float | None = None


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


def _thread_bump(phase: float, duty: float = 0.5) -> float:
    """Trapezoid bump in [0, 1] for a helical thread cross-section."""
    x = phase % (2.0 * math.pi)
    turn = 2.0 * math.pi * duty
    ramp = turn * 0.18
    if x < ramp:
        return x / ramp
    if x < turn - ramp:
        return 1.0
    if x < turn:
        return (turn - x) / ramp
    return 0.0


def threaded_cylinder(
    radius: float,
    height: float,
    pitch: float = 2.0,
    thread_height: float | None = None,
    internal: bool = False,
    segments: int = 64,
    per_turn: int = 12,
) -> Mesh:
    """A cylinder whose wall carries a helical thread.

    Building the thread into the surface keeps the mesh watertight in one pass —
    no CSG union with hundreds of coplanar faces (which makes the BSP kernel
    recurse forever).  ``internal=True`` makes a bore tool: subtracting it
    leaves a tapped hole.
    """
    radius = max(0.5, float(radius))
    height = max(1.0, float(height))
    pitch = max(0.2, float(pitch))
    depth = max(0.15, float(thread_height) if thread_height else min(pitch * 0.6, radius * 0.45))
    segments = max(16, min(160, int(segments)))
    turns = height / pitch
    steps = max(4, int(round(turns * max(4, min(48, per_turn)))))
    sign = -1.0 if internal else 1.0

    vertices: list[Vec3] = []
    for i in range(steps + 1):
        y = -height / 2.0 + height * i / steps
        base_phase = 2.0 * math.pi * (y + height / 2.0) / pitch
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            bump = _thread_bump(angle + base_phase)
            r = radius + sign * depth * bump
            vertices.append((r * math.cos(angle), y, r * math.sin(angle)))

    faces: list[list[int]] = []
    for i in range(steps):
        for j in range(segments):
            k = (j + 1) % segments
            faces.append([i * segments + j, (i + 1) * segments + j, (i + 1) * segments + k, i * segments + k])

    bottom_center = len(vertices)
    vertices.append((0.0, -height / 2.0, 0.0))
    top_center = len(vertices)
    vertices.append((0.0, height / 2.0, 0.0))
    for j in range(segments):
        k = (j + 1) % segments
        faces.append([bottom_center, j, k])
        faces.append([top_center, steps * segments + k, steps * segments + j])

    if _signed_volume(vertices, faces) < 0:
        faces = [list(reversed(face)) for face in faces]
    return Mesh(
        vertices,
        faces,
        "thread",
        {"radius": radius, "height": height, "pitch": pitch, "internal": internal},
    )


def _world(mesh: Mesh, offset: Vec3) -> list[Vec3]:
    return [(v[0] + offset[0], v[1] + offset[1], v[2] + offset[2]) for v in mesh.vertices]


def hole_tool(hole: Hole, depth: float, top_y: float, segments: int = 32) -> tuple[Mesh, Vec3]:
    """Build the cutting tool for one hole; top of the hole sits at ``top_y``."""
    radius = max(0.2, float(hole.diameter) / 2.0)
    depth = max(0.5, float(depth))
    main = cylinder(radius, depth, segments=segments)
    # cylinder() is centred on its own origin; the hole must hang below top_y.
    offset: Vec3 = (hole.x, top_y - depth / 2.0, hole.z)
    tool = main
    tool_center = offset

    if hole.thread_pitch and hole.thread_pitch > 0:
        tool = threaded_cylinder(
            radius,
            depth,
            hole.thread_pitch,
            hole.thread_height,
            internal=True,
            segments=segments,
        )
        tool_center = offset

    if hole.sink and hole.sink_diameter > hole.diameter and hole.sink_depth > 0:
        sink_radius = float(hole.sink_diameter) / 2.0
        if hole.sink == "countersink":
            cone_height = max(0.2, float(hole.sink_depth))
            sink = cylinder(
                sink_radius,
                cone_height,
                top_radius=radius,
                segments=segments,
            )
        else:
            sink = cylinder(sink_radius, max(0.2, float(hole.sink_depth)), segments=segments)
        sink_center: Vec3 = (hole.x, top_y - float(hole.sink_depth) / 2.0, hole.z)
        tool, tool_center = boolean_mesh(
            tool,
            _world(tool, tool_center),
            sink,
            _world(sink, sink_center),
            "union",
        )

    return tool, tool_center


def drill_holes(
    obj: Object3D,
    holes: list[Hole],
    through_extra: float = 2.0,
    segments: int = 32,
) -> tuple[Mesh, Vec3]:
    """Subtract every hole from ``obj``; returns the new mesh and its centre."""
    if not holes:
        raise ValueError("没有要打的孔")
    mesh = obj.mesh
    lo, hi = obj.world_bounds()
    top_y = hi[1]
    height = max(1.0, hi[1] - lo[1])
    world = obj.world_vertices()
    result = mesh
    center: Vec3 = obj.position

    for hole in holes:
        depth = float(hole.depth) if hole.depth and hole.depth > 0 else height + through_extra
        tool, tool_center = hole_tool(hole, depth, top_y, segments)
        # Hole coordinates are local to the object: shift by the object's
        # position so the tool lands where the user expects.
        shifted = (tool_center[0] + obj.position[0], tool_center[1], tool_center[2] + obj.position[2])
        result, center = boolean_mesh(
            result,
            world,
            tool,
            _world(tool, shifted),
            "subtract",
        )
        world = _world(result, center)
    return result, center


def threaded_rod(
    radius: float = 6.0,
    length: float = 40.0,
    pitch: float = 2.0,
    thread_height: float | None = None,
    segments: int = 64,
) -> tuple[Mesh, Vec3]:
    """A cylinder with an external helical thread, as one watertight mesh."""
    mesh = threaded_cylinder(radius, length, pitch, thread_height, internal=False, segments=segments)
    return mesh, (0.0, 0.0, 0.0)
