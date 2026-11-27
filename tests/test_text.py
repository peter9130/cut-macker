"""Text solid geometry tests that do not require a GUI."""

from __future__ import annotations

import unittest

from cutmacker.text import build_text_from_contours


def volume(mesh, center) -> float:
    total = 0.0
    for face in mesh.faces:
        for k in range(1, len(face) - 1):
            a = (mesh.vertices[face[0]][0] + center[0], mesh.vertices[face[0]][1] + center[1], mesh.vertices[face[0]][2] + center[2])
            b = (mesh.vertices[face[k]][0] + center[0], mesh.vertices[face[k]][1] + center[1], mesh.vertices[face[k]][2] + center[2])
            c = (mesh.vertices[face[k + 1]][0] + center[0], mesh.vertices[face[k + 1]][1] + center[1], mesh.vertices[face[k + 1]][2] + center[2])
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6.0
    return total


class TextGeometryTests(unittest.TestCase):
    def test_square_with_hole(self):
        outer = [(0, 0), (20, 0), (20, 20), (0, 20)]
        hole = [(5, 5), (15, 5), (15, 15), (5, 15)]
        mesh, center = build_text_from_contours([outer, hole], 4)
        self.assertEqual(mesh.kind, "text")
        self.assertAlmostEqual(volume(mesh, center), (20 * 20 - 10 * 10) * 4, delta=1.0)
        self.assertGreater(len(mesh.faces), 10)

    def test_empty_contours(self):
        with self.assertRaises(ValueError):
            build_text_from_contours([], 4)


if __name__ == "__main__":
    unittest.main()
