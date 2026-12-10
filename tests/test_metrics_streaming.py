"""Scalar token aggregates must preserve the text-v1 token contract."""
from itertools import product
import tracemalloc
import unittest

from scriptorium.metrics import (
    _token_internal_ascii_hyphen_offsets,
    analyze_deterministic_metrics,
    punctuation_counts,
)
from scriptorium.text import normalize_text, word_tokens


class StreamingMetricTests(unittest.TestCase):
    def test_scalar_values_match_materialized_tokens(self):
        fragments = ("", "а-б", "е\u0308", "12-34", "– а", "а--б", "а’б", "_", "!?")
        for left, separator, right in product(fragments, ("", " ", "\r\n"), fragments):
            text = left + separator + right
            tokens = word_tokens(text)
            offsets = frozenset(
                token.start + i for token in tokens
                for i, char in enumerate(token.text) if char == "-"
            )
            metrics = analyze_deterministic_metrics(text)["metrics"]
            self.assertEqual(metrics["fantlab.general.words"]["value"], len(tokens))
            self.assertEqual(metrics["fantlab.general.mean_word_length_chars"]["value"],
                             sum(len(token.text) for token in tokens) / len(tokens) if tokens else None)
            self.assertEqual(_token_internal_ascii_hyphen_offsets(text), offsets)
            self.assertEqual(punctuation_counts(text)["dash"],
                             sum(c in "-‐‑‒–—" for c in normalize_text(text)) - len(offsets))

    def test_sparse_hyphen_scan_does_not_retain_word_spans(self):
        text = "word " * 50000 + "а-б"
        tracemalloc.start()
        try:
            offsets = _token_internal_ascii_hyphen_offsets(text)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(offsets, frozenset({250001}))
        self.assertLess(peak, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
