"""Pattern and alignment geometry tests."""

from __future__ import annotations

import unittest

from cutmacker.geometry import Object3D, make_primitive
from cutmacker.patterns import (
    aligned_positions,
    circular_copies,
    mirrored_copies,
    rectangular_copies,
    selection_center,
)


def box(name: str = "box", at=(0, 10, 0)):
    return Object3D(name, make_primitive("box", {"width": 20, "height": 20, "depth": 20}), position=at)


class PatternTests(unittest.TestCase):
    def test_rectangular_copies(self):
        copies = rectangular_copies([box()], 3, 2, 30, 40)
        self.assertEqual(len(copies), 5)
        self.assertEqual({c.position for c in copies}, {(30, 10, 0), (60, 10, 0), (0, 10, 40), (30, 10, 40), (60, 10, 40)})
        self.assertEqual(len({c.id for c in copies}), len(copies))

    def test_circular_copies(self):
        copies = circular_copies([box()], 4, 360, center=(0, 0))
        self.assertEqual(len(copies), 3)
        angles = sorted(round(c.rotation[1]) for c in copies)
        self.assertEqual(angles, [90, 180, 270])

    def test_mirror_bakes_reversed_faces(self):
        original = box()
        copies = mirrored_copies([original], "x")
        self.assertEqual(len(copies), 1)
        mirrored = copies[0]
        self.assertEqual(mirrored.mesh.kind, "mirrored")
        self.assertEqual(len(mirrored.mesh.vertices), len(original.mesh.vertices))
        self.assertEqual(mirrored.mesh.faces[0], list(reversed(original.mesh.faces[0])))

    def test_alignment(self):
        a = box("a", at=(0, 10, 0))
        b = box("b", at=(50, 10, 0))
        positions = aligned_positions([a, b], 0, "min")
        self.assertAlmostEqual(positions[a.id][0], 0.0)
        self.assertAlmostEqual(positions[b.id][0], 0.0)
        centered = aligned_positions([a, b], 0, "center")
        self.assertAlmostEqual(centered[a.id][0], 25.0)
        self.assertAlmostEqual(centered[b.id][0], 25.0)
        self.assertEqual(selection_center([a, b]), (25.0, 0.0))


if __name__ == "__main__":
    unittest.main()
