"""Preserve sentence-v1 offsets and scalar length aggregation."""
from itertools import product
import tracemalloc
import unittest
from unittest.mock import patch

from scriptorium import dialogue, metrics, text as text_module

from scriptorium.dialogue import dialogue_spans, narration_spans
from scriptorium.metrics import _sentence_totals, analyze_deterministic_metrics
from scriptorium.text import TextSpan, _iter_sentence_spans, sentence_spans


class StreamingSentenceTests(unittest.TestCase):
    def test_explicit_offsets_and_empty_tail(self):
        text = " \r\nе\u0308!\u00a0«Да?»\nХвост  "
        expected = (TextSpan("ё!", 2, 4), TextSpan("«Да?»", 5, 10),
                    TextSpan("Хвост", 11, 16))
        self.assertEqual(sentence_spans(text), expected)
        self.assertEqual(tuple(_iter_sentence_spans(text)), expected)
        self.assertEqual(_sentence_totals([" \t\r\n", ""]), (0, 0))
        with self.assertRaises(TypeError):
            tuple(_iter_sentence_spans(None))

    def test_scalar_values_match_materialized_spans(self):
        fragments = ("", "а.", "е\u0308!", "«Да?»", "— Да! — сказал он.",
                     "а...б", "?!»", "…", "хвост")
        for left, separator, right in product(fragments, ("", " ", "\r\n"), fragments):
            text = left + separator + right
            groups = (("fantlab.general.mean_sentence_length_chars", sentence_spans(text)),
                      ("fantlab.dialogue.mean_narration_sentence_length_chars",
                       tuple(s for p in narration_spans(text) for s in sentence_spans(p.text))),
                      ("fantlab.dialogue.mean_dialogue_sentence_length_chars",
                       tuple(s for p in dialogue_spans(text) for s in sentence_spans(p.text))))
            metrics = analyze_deterministic_metrics(text)["metrics"]
            self.assertEqual(metrics["scriptorium.general.sentences"]["value"], len(groups[0][1]))
            for key, spans in groups:
                expected = sum(len(s.text) for s in spans) / len(spans) if spans else None
                self.assertEqual(metrics[key]["value"], expected)

    def test_scalar_analysis_normalizes_structure_only_once(self):
        fixtures = ("", " \r\n\t", "е\u0308!\r\n— Да! — сказал он.\rХвост",
                    "\u0301а.\u00a0\r\n각?\n— 𐐀-Ⅳ!\u202f",
                    "Ёж — ёж.\r\n" * 1001)
        for source in fixtures:
            with self.subTest(length=len(source)):
                expected = analyze_deterministic_metrics(source)
                with patch.object(metrics, "normalize_text", wraps=text_module.normalize_text) as normalize, \
                     patch.object(text_module, "normalize_text", side_effect=AssertionError("re-normalized structure")), \
                     patch.object(dialogue, "normalize_text", side_effect=AssertionError("re-normalized paragraph")):
                    actual = analyze_deterministic_metrics(source)
                normalize.assert_called_once_with(source)
                self.assertEqual(actual, expected)
                normalized = text_module.normalize_text(source)
                self.assertEqual(tuple(text_module._iter_word_tokens_normalized(normalized)),
                                 text_module.word_tokens(source))
                self.assertEqual(tuple(text_module._iter_sentence_spans_normalized(normalized)),
                                 text_module.sentence_spans(source))
                self.assertEqual(tuple(dialogue._iter_paragraph_spans_normalized(normalized)),
                                 dialogue.paragraph_spans(source))

    def test_scalar_sentence_totals_do_not_retain_spans(self):
        text = "Да. " * 50000
        tracemalloc.start()
        try:
            result = _sentence_totals((text,))
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(result, (150000, 50000))
        self.assertLess(peak, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
