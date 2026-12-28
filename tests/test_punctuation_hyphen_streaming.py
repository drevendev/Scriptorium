"""Keep dense lexical hyphens out of the punctuation scanner's retained state."""
from itertools import product
import tracemalloc
import unittest
from unittest.mock import patch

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

    def test_local_neighbors_preserve_unicode_word_body_contract(self):
        alphabet = "а1_-’\u0308\r\n²—"
        for size in range(5):
            for chars in product(alphabet, repeat=size):
                text = "".join(chars)
                expected = tuple(
                    token.start + i for token in word_tokens(text)
                    for i, char in enumerate(token.text) if char == "-"
                )
                self.assertEqual(
                    tuple(_iter_token_internal_ascii_hyphen_offsets(text)), expected
                )

        # Unicode number categories, non-BMP letters, marks, and joiners.
        text = "𐐀-Ⅳ ²-٣ 一-四 е\u0308-x а\u200d-б а- б а--б"
        expected = tuple(
            token.start + i for token in word_tokens(text)
            for i, char in enumerate(token.text) if char == "-"
        )
        with patch("scriptorium.metrics._iter_word_tokens_normalized",
                   side_effect=AssertionError("unexpected word scan")):
            self.assertEqual(
                tuple(_iter_token_internal_ascii_hyphen_offsets(text)), expected
            )
            self.assertEqual(punctuation_counts(text)["dash"],
                             normalize_text(text).count("-") - len(expected))

    def test_punctuation_uses_one_normalization_and_no_offset_stream(self):
        text = "е\u0308-x\r\n— Кто-то - здесь?!"
        with patch("scriptorium.metrics.normalize_text", wraps=normalize_text) as normalize:
            with patch("scriptorium.metrics._iter_token_internal_ascii_hyphen_offsets",
                       side_effect=AssertionError("unexpected duplicate hyphen scan")):
                counts = punctuation_counts(text)
        normalize.assert_called_once_with(text)
        self.assertEqual(counts["dash"], 2)
        self.assertEqual(counts["question_exclamation"], 1)
        self.assertEqual(sum(counts.values()), 3)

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
