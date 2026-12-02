import contextlib
import io
import itertools
import json
import math
from pathlib import Path
import tempfile
import unittest

from scriptorium.lexical_richness import build_report, expected_distinct, main, render_markdown


class LexicalRichnessTests(unittest.TestCase):
    def test_exact_combinatorial_oracle(self):
        for k in range(1, 5):
            for frequencies in itertools.product(range(1, 5), repeat=k):
                total = sum(frequencies)
                for m in range(1, total + 1):
                    denominator = math.comb(total, m)
                    expected = sum(1 - (math.comb(total-f, m) if total-f >= m else 0)
                                   / denominator for f in frequencies)
                    self.assertLessEqual(abs(expected_distinct(frequencies, m)-expected), 5.00001e-7)

    def test_boundaries_and_large_skew(self):
        self.assertEqual(expected_distinct([1000000, 1], 100000), 1.1)
        self.assertEqual(expected_distinct([1, 1, 1], 2), 2)
        self.assertEqual(expected_distinct([5], 5), 1)
        self.assertIsNone(expected_distinct([], 1))
        self.assertIsNone(expected_distinct([1, 1], 3))
        for bad in (0, -1, True, 1.5, 100001):
            with self.assertRaises(ValueError):
                expected_distinct([2], bad)
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                expected_distinct([bad], 1)

    def test_equal_token_comparison_and_missingness(self):
        left = "Кот кот кот кот"
        right = "КОТ ёж Е\u0308Ж пёс"
        report = build_report(left, right, (4, 2, 5))
        self.assertEqual(report["right"]["distinct_forms"], 3)
        self.assertEqual(report["left"]["word_tokens"], 4)
        self.assertEqual([r["sample_word_tokens"] for r in report["rows"]], [2, 4, 5])
        self.assertEqual(report["rows"][0]["right_expected_distinct_forms"], 1.833333)
        self.assertEqual(report["rows"][1]["right_minus_left_expected_forms"], 2)
        self.assertIsNone(report["rows"][2]["right_minus_left_expected_forms"])
        self.assertFalse(report["public_release_ready"])
        self.assertFalse(report["left"]["meets_300000_character_floor"])
        self.assertNotIn("Кот", json.dumps(report, ensure_ascii=False))
        self.assertNotIn("пёс", render_markdown(report))
        self.assertIn("NOT_RUN", render_markdown(report))
        self.assertEqual(report, build_report(left, right, (5, 4, 2)))
        reversed_report = build_report(right, left, (4, 2, 5))
        self.assertEqual(reversed_report["rows"][1]["right_minus_left_expected_forms"], -2)

    def test_asymmetric_coverage_and_invalid_sizes(self):
        row = build_report("", "один два", (2,))["rows"][0]
        self.assertIsNone(row["left_expected_distinct_forms"])
        self.assertEqual(row["right_expected_distinct_forms"], 2)
        self.assertIsNone(row["right_minus_left_expected_forms"])
        self.assertEqual(row["status"], "INSUFFICIENT_TOKENS")
        for sizes in ((), (1, 1), (False,), tuple(range(1, 12))):
            with self.assertRaises(ValueError):
                build_report("a", "b", sizes)

    def test_module_cli_create_only_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, output = (root / name for name in ("left.txt", "right.txt", "report.json"))
            left.write_text("SECRETWORD SECRETWORD", encoding="utf-8")
            right.write_text("PRIVATEWORD DIFFERENTWORD", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "json", "--output", str(output)]
            self.assertEqual(main(args), 0)
            original = output.read_bytes()
            self.assertNotIn(b"SECRETWORD", original)
            self.assertNotIn(b"PRIVATEWORD", original)
            self.assertEqual(json.loads(original)["rows"][0]["right_minus_left_expected_forms"], 1)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(output.read_bytes(), original)
            right.write_bytes(b"\xff")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(left), str(right)])
