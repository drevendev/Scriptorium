import itertools
import unittest

from scriptorium.lexical_windows import build_report, summarize
from scriptorium.lexical_richness import expected_distinct


class LexicalWindowTests(unittest.TestCase):
    def test_exhaustive_small_window_oracle(self):
        for length in range(7):
            for tokens in itertools.product("abc", repeat=length):
                for size in range(1, length + 2):
                    expected = [len(set(tokens[i:i+size])) for i in range(length-size+1)]
                    actual = summarize(tokens, size)
                    self.assertEqual(actual["window_count"], len(expected))
                    self.assertEqual(actual["sum_distinct_forms"], sum(expected))
                    self.assertEqual(actual["min_distinct_forms"], min(expected, default=None))
                    self.assertEqual(actual["max_distinct_forms"], max(expected, default=None))
                    self.assertEqual(actual["mean_distinct_forms"],
                                     round(sum(expected)/len(expected), 6) if expected else None)
                    self.assertEqual(actual["status"], "OBSERVED" if expected else "INSUFFICIENT_TOKENS")

    def test_order_and_normalization(self):
        report = build_report("А а А Б б Б", "а б А Б а б", 2)
        self.assertEqual(expected_distinct([3, 3], 2), 1.6)
        self.assertEqual(report["left"]["summary"]["mean_distinct_forms"], 1.2)
        self.assertEqual(report["right"]["summary"]["mean_distinct_forms"], 2.0)
        self.assertEqual(report["right_minus_left_mean_forms"], 0.8)
        self.assertEqual(build_report("Ёж Е\u0308Ж", "еж ёж", 2)["left"]["distinct_forms"], 1)
        self.assertFalse(report["public_release_ready"])
        self.assertFalse(report["left"]["meets_300000_character_floor"])

    def test_missing_and_invalid_size(self):
        report = build_report("", "один два", 2)
        self.assertIsNone(report["left"]["summary"]["mean_distinct_forms"])
        self.assertEqual(report["right"]["summary"]["mean_distinct_forms"], 2)
        self.assertIsNone(report["right_minus_left_mean_forms"])
        for size in (0, -1, True, 1.5, 100001):
            with self.assertRaises(ValueError):
                summarize(("a",), size)
