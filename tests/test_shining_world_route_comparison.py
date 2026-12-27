import json
from pathlib import Path
import tempfile
import unittest

from scriptorium.shining_world_route_comparison import (
    MAX_BYTES, compare_chapter, compare_directories,
)


class RouteComparisonTests(unittest.TestCase):
    def test_exact_and_whitespace(self):
        self.assertEqual(compare_chapter(b"abc", b"abc")["status"], "EXACT_BYTES")
        row = compare_chapter("слово\n  текст".encode(), "слово текст".encode())
        self.assertEqual(row["status"], "WHITESPACE_EQUIVALENT")
        self.assertNotEqual(row["continuous_projection_sha256"], row["individual_projection_sha256"])
        self.assertEqual(row["continuous_residual_span_chars"], 0)

    def test_literal_tail_and_other_differences_are_not_cleaned(self):
        row = compare_chapter(b"alpha/span>. omega", b"alpha. omega")
        self.assertEqual(row["status"], "DIFFERS")
        self.assertEqual(row["continuous_residual_span_chars"], 6)
        self.assertEqual(row["individual_residual_span_chars"], 0)
        self.assertEqual(compare_chapter(b"a 137 b", b"a b")["status"], "DIFFERS")
        row = compare_chapter(b"aXbYc", b"aPbQc")
        self.assertEqual(row["continuous_residual_span_chars"], 3)
        self.assertEqual(row["individual_residual_span_chars"], 3)

    def test_refusals(self):
        for bad in (b"", b" \n", b"\xff", b"a" * (MAX_BYTES + 1)):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                compare_chapter(bad, b"ok")

    def test_complete_ordered_source_free_inventory(self):
        with tempfile.TemporaryDirectory() as root:
            left, right = Path(root) / "left", Path(root) / "right"
            left.mkdir()
            right.mkdir()
            for i in range(1, 35):
                name = f"{i:02d}.txt"
                (left / name).write_bytes(b"PRIVATE_SENTINEL")
                (right / name).write_bytes(b"PRIVATE_SENTINEL" + (b"!" if i == 17 else b""))
            report = compare_directories(left, right)
            self.assertEqual(report["status_counts"], {
                "EXACT_BYTES": 33, "WHITESPACE_EQUIVALENT": 0, "DIFFERS": 1,
            })
            self.assertEqual([r["ordinal"] for r in report["chapters"]], list(range(1, 35)))
            self.assertNotIn("PRIVATE_SENTINEL", json.dumps(report))
            (right / "34.txt").unlink()
            with self.assertRaisesRegex(ValueError, "CHAPTER_INVENTORY"):
                compare_directories(left, right)
            (right / "34.txt").write_bytes(b"ok")
            (right / "35.txt").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "CHAPTER_INVENTORY"):
                compare_directories(left, right)


if __name__ == "__main__":
    unittest.main()
