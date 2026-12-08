"""Preserve v1 dialogue separator matches and diagnostic output on Unicode text."""

import itertools
import random
import re
import unittest
from unittest.mock import patch

from scriptorium import dialogue, dialogue_diagnostic
from scriptorium.text import TextSpan, normalize_text


LEGACY = re.compile(r"\s+[—–-]\s+")


class DialogueSeparatorEquivalenceTests(unittest.TestCase):
    def assert_matches_equal(self, text):
        normalized = normalize_text(text)
        for paragraph in dialogue.dialogue_spans(normalized):
            start = paragraph.start + 1
            while start < paragraph.end and normalized[start].isspace():
                start += 1
            expected = [m.span() for m in LEGACY.finditer(normalized, start, paragraph.end)]
            for module in (dialogue, dialogue_diagnostic):
                self.assertEqual(
                    [m.span() for m in module._INTERNAL_SEPARATOR_RE.finditer(
                        normalized, start, paragraph.end
                    )],
                    expected,
                )

    def test_exhaustive_short_separator_spans(self):
        for size in range(7):
            for chars in itertools.product("а ,—–-\t", repeat=size):
                self.assert_matches_equal("— " + "".join(chars) + "я")

    def test_seeded_unicode_layout_and_public_outputs(self):
        rng = random.Random(756)
        alphabet = "аé\u0301!,—–-\t\u00a0\u2028\u0085\x0b\u2003\r\n"
        for _ in range(2000):
            text = "  — " + "".join(rng.choices(alphabet, k=rng.randrange(200))) + "я"
            self.assert_matches_equal(text)
            actual = dialogue.author_remark_spans(text)
            report = dialogue_diagnostic.analyze_dialogue_policy(text)
            with patch.object(dialogue, "_INTERNAL_SEPARATOR_RE", LEGACY), patch.object(
                dialogue_diagnostic, "_INTERNAL_SEPARATOR_RE", LEGACY
            ):
                self.assertEqual(actual, dialogue.author_remark_spans(text))
                self.assertEqual(report, dialogue_diagnostic.analyze_dialogue_policy(text))

    def test_long_failed_whitespace_run(self):
        text = "— а" + " " * 130_000 + "я"
        self.assertEqual(dialogue.author_remark_spans(text), ())
        report = dialogue_diagnostic.analyze_dialogue_policy(text)
        self.assertEqual(report["structure"]["internal_separator_count"], 0)

    def test_long_valid_unicode_separator_and_alternation(self):
        text = "— а," + "\u00a0" * 130_000 + "— я — конец"
        self.assertEqual(dialogue.author_remark_spans(text), (TextSpan("я", 130006, 130007),))
        report = dialogue_diagnostic.analyze_dialogue_policy(text)
        self.assertEqual(report["structure"]["internal_separator_count"], 2)
        self.assertEqual(report["structure"]["speech_boundary_author_remark_span_count"], 1)
        self.assertEqual(report["character_counts"]["current_v1_author_remark_non_whitespace"], 1)
        self.assertEqual(report["character_counts"]["speech_boundary_author_remark_non_whitespace"], 1)
