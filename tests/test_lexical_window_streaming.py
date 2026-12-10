"""Streaming complete windows retain coverage and aggregate-only reports."""
from itertools import product
import tracemalloc
import unittest
from unittest.mock import patch

from scriptorium.lexical_windows import build_report, summarize
from scriptorium.vocabulary import _iter_rolling_unique_counts, rolling_unique_dictionary_counts


class LexicalWindowStreamingTests(unittest.TestCase):
    def test_one_shot_windows_match_independent_oracle(self):
        for n in range(6):
            for tokens in product("abc", repeat=n):
                for size in range(1, n + 2):
                    for dictionary in (None, set(), {"a", "c"}):
                        expected = [len(set(tokens[i:i+size]) if dictionary is None else
                                        set(tokens[i:i+size]) & dictionary)
                                    for i in range(n-size+1)]
                        actual = list(_iter_rolling_unique_counts(iter(tokens), size,
                                                                   dictionary_lexemes=dictionary))
                        self.assertEqual(actual, expected)
                    summary = summarize(iter(tokens), size, include_dispersion=True)
                    counts = [len(set(tokens[i:i+size])) for i in range(n-size+1)]
                    self.assertEqual(summary["sum_distinct_forms"], sum(counts))
                    self.assertEqual(summary["dispersion"]["sum_squared_distinct_forms"],
                                     sum(x*x for x in counts))

    def test_oversized_dictionary_window_remains_missing(self):
        self.assertEqual(rolling_unique_dictionary_counts(("a",), 10**30, {"a"}), ())

    def test_short_witness_keeps_whole_input_counts(self):
        with patch("scriptorium.vocabulary.vocabulary_lexemes", side_effect=AssertionError):
            report = build_report("Ёж е\u0308ж кот", "", 4,
                                  include_random_baseline=True, include_dispersion=True)
        self.assertEqual(report["left"]["word_tokens"], 3)
        self.assertEqual(report["left"]["distinct_forms"], 2)
        self.assertEqual(report["left"]["summary"]["window_count"], 0)
        self.assertIsNone(report["random_baseline"]["left"]["expected_distinct_forms"])
        self.assertEqual(report["right"]["word_tokens"], 0)

    def test_repeated_text_peak_allocation_is_bounded(self):
        if tracemalloc.is_tracing():
            self.skipTest("requires isolated allocation tracing")
        text = "кот пёс " * 50000
        tracemalloc.start()
        try:
            report = build_report(text, "", 100, include_random_baseline=True,
                                  include_dispersion=True)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(report["left"]["word_tokens"], 100000)
        self.assertEqual(report["left"]["summary"]["window_count"], 99901)
        self.assertEqual(report["left"]["summary"]["mean_distinct_forms"], 2.0)
        self.assertLess(peak, 4 * 1024 * 1024)
