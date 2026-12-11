"""Keep dense lexical hyphens out of the punctuation scanner's retained state."""
from itertools import product
import tracemalloc
import unittest

from scriptorium.metrics import (
    _iter_token_internal_ascii_hyphen_offsets,
    _token_internal_ascii_hyphen_offsets,
    punctuation_counts,
)
from scriptorium.text import normalize_text, word_tokens


class PunctuationHyphenStreamingTests(unittest.TestCase):
    def test_ordered_offsets_and_dash_count_match_token_oracle(self):
        fragments = ("", "а-б-в", "а--б", "12-34", "e\u0301-x", "а_б", "а’-б", "²-Ⅳ", "а—б", "?!", "-")
        for left, separator, right in product(fragments, ("", " ", "\r\n", "-"), fragments):
            text = left + separator + right
            offsets = tuple(
                token.start + i for token in word_tokens(text)
                for i, char in enumerate(token.text) if char == "-"
            )
            self.assertEqual(tuple(_iter_token_internal_ascii_hyphen_offsets(text)), offsets)
            self.assertEqual(_token_internal_ascii_hyphen_offsets(text), frozenset(offsets))
            self.assertEqual(punctuation_counts(text)["dash"],
                             sum(c in "-‐‑‒–—" for c in normalize_text(text)) - len(offsets))

    def test_dense_lexical_hyphens_do_not_require_offset_set(self):
        text = "a-b-c - d?! " * 50000
        tracemalloc.start()
        try:
            counts = punctuation_counts(text)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(counts["dash"], 50000)
        self.assertEqual(counts["question_exclamation"], 50000)
        self.assertEqual(sum(counts.values()), 100000)
        self.assertLess(peak, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
