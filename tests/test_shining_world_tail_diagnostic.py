import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scriptorium.shining_world_route_comparison import compare_directories


class LiteralTailDiagnosticTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.left = Path(directory.name) / "left"
        self.right = Path(directory.name) / "right"
        self.left.mkdir()
        self.right.mkdir()
        for n in range(1, 35):
            for path in (self.left, self.right):
                (path / f"{n:02d}.txt").write_text("PRIVATE_SENTINEL", encoding="utf-8")

    def compare(self, left, right, ordinal=17):
        for path, body in ((self.left, left), (self.right, right)):
            (path / f"{ordinal:02d}.txt").write_text(body, encoding="utf-8")
        return compare_directories(self.left, self.right, tail_diagnostic=True)

    def test_exact_hypothesis_preserves_original_results(self):
        report = self.compare("PRIVATE_SENTINEL/span>.\n Конец", "PRIVATE_SENTINEL. Конец")
        v1 = compare_directories(self.left, self.right)
        v2 = compare_directories(self.left, self.right, route_summary=True)
        self.assertEqual(report["chapters"], v1["chapters"])
        self.assertEqual(report["route_summary"], v2["route_summary"])
        self.assertEqual(report["route_summary"]["continuous_minus_individual_chars"], 6)
        self.assertEqual(report["chapters"][16]["status"], "DIFFERS")
        self.assertEqual(report["literal_tail_diagnostic"], {
            "ordinal": 17, "scope": "COLLAPSED_PROJECTIONS_ONLY",
            "status": "MATCHES_SINGLE_LITERAL_DELETION", "continuous_literal_count": 1,
            "individual_literal_count": 0, "continuous_first_literal_before_period": True,
            "other_differing_chapter_count": 0, "html_cause": "NOT_VERIFIED",
            "correction_applied": False,
        })
        self.assertTrue(report["schema"].endswith("-v3"))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(report))
        self.assertEqual(report["source_identity"], "NOT_VERIFIED")
        self.assertEqual(report["rights"], "NOT_VERIFIED")
        self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
        self.assertNotIn("literal_tail_diagnostic", v2)
        self.assertNotIn("literal_tail_diagnostic", v1)

    def test_unexplained_variants(self):
        for left, right in (("a/span>. b!", "a. b?"), ("a/span> b", "a b"),
                            ("a/span>./span>", "a."), ("a. b", "a/span>. b"),
                            ("a/xxxx>. b", "a. b"), ("a/span>. b/span>", "a. b/span>")):
            with self.subTest(left=left, right=right):
                row = self.compare(left, right)["literal_tail_diagnostic"]
                self.assertEqual(row["status"], "UNEXPLAINED_DIFFERENCE")
                self.assertFalse(row["correction_applied"])

    def test_other_chapter_and_equal_tail(self):
        report = self.compare("a/span>.", "a.", ordinal=18)
        self.assertEqual(report["literal_tail_diagnostic"]["status"], "NO_COLLAPSED_DIFFERENCE")
        self.assertEqual(report["literal_tail_diagnostic"]["other_differing_chapter_count"], 1)
        report = self.compare("a/span>.", "a/span>.")
        self.assertEqual(report["literal_tail_diagnostic"]["status"], "NO_COLLAPSED_DIFFERENCE")
        self.assertEqual(report["literal_tail_diagnostic"]["continuous_literal_count"], 1)
        report = self.compare("a/span>.", "a.")
        self.assertEqual(report["literal_tail_diagnostic"]["other_differing_chapter_count"], 1)

    def test_cli_and_refusal(self):
        expected = self.compare("a/span>.", "a.")
        args = [sys.executable, "-m", "scriptorium.shining_world_route_comparison",
                str(self.left), str(self.right), "--tail-diagnostic"]
        first = subprocess.check_output(args)
        self.assertEqual(json.loads(first), expected)
        self.assertEqual(first, subprocess.check_output(args))
        (self.right / "34.txt").unlink()
        run = subprocess.run(args, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, b"")
        self.assertNotIn(b"PRIVATE_SENTINEL", run.stderr)


if __name__ == "__main__":
    unittest.main()
