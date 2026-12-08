"""Preserve text-v1 spans while avoiding quadratic failed punctuation scans."""

from itertools import product
import random
import re
import unittest

from scriptorium.text import TextSpan, normalize_text, sentence_spans


_LEGACY_END = re.compile(r'''[.!?…]+(?:["'»”’)\]]+)?(?=\s|$)''', re.UNICODE)


def legacy_spans(text: str) -> tuple[TextSpan, ...]:
    normalized = normalize_text(text)
    cursor = 0
    spans = []
    for end in [*(m.end() for m in _LEGACY_END.finditer(normalized)), len(normalized)]:
        part = normalized[cursor:end]
        if part.strip():
            left = cursor + len(part) - len(part.lstrip())
            right = cursor + len(part.rstrip())
            spans.append(TextSpan(normalized[left:right], left, right))
        cursor = end
    return tuple(spans)


class SentenceScanEquivalenceTests(unittest.TestCase):
    def test_exhaustive_short_strings(self):
        alphabet = (".", "!", "?", "…", "»", ")", " ", "а")
        for size in range(6):
            for chars in product(alphabet, repeat=size):
                text = "".join(chars)
                self.assertEqual(sentence_spans(text), legacy_spans(text), repr(text))

    def test_seeded_unicode_and_layout(self):
        rng = random.Random(755)
        alphabet = tuple(".!?…\"'»”’)]аЁ1\t\n\r \u00a0\u2028\u0308—")
        for _ in range(1000):
            text = "".join(rng.choices(alphabet, k=rng.randrange(200)))
            self.assertEqual(sentence_spans(text), legacy_spans(text), repr(text))

    def test_long_failed_run_and_later_valid_boundary(self):
        failed = ".!?…" * 25000 + "»)]" * 10000 + "слово."
        text = failed + " Да!"
        self.assertEqual(sentence_spans(text), (
            TextSpan(failed, 0, len(failed)),
            TextSpan("Да!", len(failed) + 1, len(text)),
        ))

    def test_long_successful_run_retains_closers_and_offsets(self):
        first = "!?.…" * 25000 + "»)]" * 10000
        text = " " + first + "\r\nКонец"
        self.assertEqual(sentence_spans(text), (
            TextSpan(first, 1, 1 + len(first)),
            TextSpan("Конец", 2 + len(first), 7 + len(first)),
        ))
