from hashlib import sha256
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


    def test_route_summary_threshold_and_digest(self):
        with tempfile.TemporaryDirectory() as root:
            left, right = Path(root) / "left", Path(root) / "right"
            left.mkdir()
            right.mkdir()
            # 33 single-character chapters + 33 separators + a long final chapter.
            # Unicode character count must not be confused with UTF-8 byte length.
            bodies = ["я"] * 33 + ["б" * 299934]
            for ordinal, body in enumerate(bodies, 1):
                name = f"{ordinal:02d}.txt"
                (left / name).write_bytes((" \n" + body + "\t").encode())
                (right / name).write_bytes((body[:-1] if ordinal == 34 else body).encode())
            old = compare_directories(left, right)
            self.assertNotIn("route_summary", old)
            self.assertTrue(old["schema"].endswith("-v1"))
            report = compare_directories(left, right, route_summary=True)
            self.assertTrue(report["schema"].endswith("-v2"))
            self.assertEqual(report["chapters"], old["chapters"])
            summary = report["route_summary"]
            self.assertEqual(summary["continuous_minus_individual_chars"], 1)
            for route, expected, size in (
                ("continuous", " ".join(bodies), 300000),
                ("individual", " ".join(bodies)[:-1], 299999),
            ):
                self.assertEqual(summary[route], {
                    "joined_collapsed_chars": size,
                    "joined_collapsed_utf8_sha256": sha256(expected.encode()).hexdigest(),
                    "projection_meets_size_threshold": size == 300000,
                })
            self.assertEqual(report["rights"], "NOT_VERIFIED")
            self.assertEqual(report["source_identity"], "NOT_VERIFIED")
            self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
            self.assertEqual(report, compare_directories(left, right, route_summary=True))
            self.assertNotIn(bodies[-1], json.dumps(report, ensure_ascii=False))

    def test_route_summary_equal_length_different_order(self):
        with tempfile.TemporaryDirectory() as root:
            left, right = Path(root) / "left", Path(root) / "right"
            left.mkdir()
            right.mkdir()
            for ordinal in range(1, 35):
                name = f"{ordinal:02d}.txt"
                (left / name).write_bytes(f"{ordinal:02d}".encode())
                (right / name).write_bytes(f"{35 - ordinal:02d}".encode())
            summary = compare_directories(left, right, route_summary=True)["route_summary"]
            self.assertEqual(summary["continuous_minus_individual_chars"], 0)
            self.assertNotEqual(summary["continuous"]["joined_collapsed_utf8_sha256"],
                                summary["individual"]["joined_collapsed_utf8_sha256"])
            (right / "34.txt").unlink()
            with self.assertRaisesRegex(ValueError, "CHAPTER_INVENTORY"):
                compare_directories(left, right, route_summary=True)


if __name__ == "__main__":
    unittest.main()
