"""Differential checks for the punctuation-v2 scanner fast path."""
import itertools
import random
import unittest

from scriptorium.metrics import (
    PUNCTUATION_KEYS,
    _MULTI_PUNCTUATION,
    _SINGLE_PUNCTUATION,
    _token_internal_ascii_hyphen_offsets,
    punctuation_counts,
)
from scriptorium.text import normalize_text


def reference_counts(text):
    """Previous character-by-character v2 scan, retained as an independent oracle."""
    normalized = normalize_text(text)
    lexical_ascii_hyphens = _token_internal_ascii_hyphen_offsets(normalized)
    counts = {key: 0 for key in PUNCTUATION_KEYS}
    index = 0
    while index < len(normalized):
        for key, token in _MULTI_PUNCTUATION:
            if normalized.startswith(token, index):
                counts[key] += 1
                index += len(token)
                break
        else:
            if normalized[index] == "-" and index in lexical_ascii_hyphens:
                index += 1
                continue
            key = _SINGLE_PUNCTUATION.get(normalized[index])
            if key is not None:
                counts[key] += 1
            index += 1
    return counts


class PunctuationScanEquivalenceTests(unittest.TestCase):
    def test_exhaustive_short_compound_and_hyphen_sequences(self):
        for length in range(6):
            for chars in itertools.product("!?….−-а ", repeat=length):
                text = "".join(chars)
                self.assertEqual(punctuation_counts(text), reference_counts(text), repr(text))

    def test_seeded_unicode_and_layout_sequences(self):
        rng = random.Random(193)
        alphabet = "аёе\u0308—–‐‑‒-!?….\r\n\t«»\"“”„()：:;,123²_’'\u00a0🙂"
        for _ in range(1000):
            text = "".join(rng.choices(alphabet, k=rng.randrange(200)))
            self.assertEqual(punctuation_counts(text), reference_counts(text), repr(text))

    def test_long_sparse_and_lexical_hyphen_inputs(self):
        for unit in (
            "Свет погас. — Здесь тихо!.. «Да», — ответил он.\n",
            "Кто-то пришёл, кто-то ушёл... — Да?! 12-34.\n",
        ):
            text = (unit * (600000 // len(unit) + 1))[:600000]
            self.assertEqual(punctuation_counts(text), reference_counts(text))

    def test_empty_and_nonpunctuation_controls(self):
        for text in ("", "слово", "е\u0308\r\n", "−)🙂", "кто-то"):
            self.assertEqual(punctuation_counts(text), dict.fromkeys(PUNCTUATION_KEYS, 0))


if __name__ == "__main__":
    unittest.main()
