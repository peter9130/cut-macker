"""Named parameters and their expression evaluator."""

from __future__ import annotations

import math
import unittest

from cutmacker.params import ParameterError, ParameterSet


class ParameterTests(unittest.TestCase):
    def test_numbers_and_expressions(self):
        params = ParameterSet({"width": 60, "wall": 2, "inner": "width - 2 * wall"})
        self.assertEqual(params.value("width"), 60.0)
        self.assertEqual(params.value("inner"), 56.0)
        self.assertEqual(params.number("(width - wall) / 2"), 29.0)

    def test_functions_and_constants(self):
        params = ParameterSet({"r": 5})
        self.assertAlmostEqual(params.number("pi * r ** 2"), math.pi * 25, places=6)
        self.assertAlmostEqual(params.number("sqrt(r*r + 0)"), 5.0)
        self.assertEqual(params.number("max(1, r, 3)"), 5.0)
        self.assertAlmostEqual(params.number("round(2 * pi, 3)"), 6.283)

    def test_expressions_reference_other_parameters(self):
        params = ParameterSet()
        params.set("a", 10)
        params.set("b", "a * 2")
        params.set("c", "b + a")
        self.assertEqual(params.value("c"), 30.0)
        params.set("a", 1)
        self.assertEqual(params.value("c"), 3.0)  # cache invalidated

    def test_errors(self):
        params = ParameterSet({"a": 1})
        with self.assertRaises(ParameterError):
            params.value("missing")
        with self.assertRaises(ParameterError):
            params.number("a / 0")
        with self.assertRaises(ParameterError):
            params.number("2 +")
        with self.assertRaises(ParameterError):
            params.number("__import__('os')")
        with self.assertRaises(ParameterError):
            params.number("open('x')")
        with self.assertRaises(ParameterError):
            params.number(True)
        with self.assertRaises(ParameterError):
            params.set("bad name!", 1)
        with self.assertRaises(ParameterError):
            params.set("ok", " ")

    def test_cycle_detection(self):
        params = ParameterSet()
        params.set("a", "b + 1")
        params.set("b", "a + 1")
        with self.assertRaises(ParameterError):
            params.value("a")

    def test_table_reports_broken_entries(self):
        params = ParameterSet({"good": 4, "bad": "unknown + 1"})
        rows = {row["name"]: row for row in params.table()}
        self.assertEqual(rows["good"]["value"], 4.0)
        self.assertIsNone(rows["bad"]["value"])
        self.assertIn("未定义", rows["bad"]["error"])

    def test_delete_and_clear(self):
        params = ParameterSet({"a": 1, "b": 2})
        self.assertTrue(params.delete("a"))
        self.assertFalse(params.delete("a"))
        self.assertEqual(params.names(), ["b"])
        params.clear()
        self.assertEqual(len(params), 0)


if __name__ == "__main__":
    unittest.main()
