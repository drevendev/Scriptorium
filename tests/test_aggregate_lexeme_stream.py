"""Aggregate lexical analysis must not retain an input-length token sequence."""
from random import Random
import unittest
from unittest.mock import patch

from scriptorium.lexical_contrast import build_lexical_contrast
from scriptorium.lexical_richness import build_report
from scriptorium.lexical_windows import build_report as build_windows
from scriptorium.text import _iter_word_tokens, normalize_text, word_tokens
from scriptorium.vocabulary import (
    _iter_vocabulary_lexemes, _iter_vocabulary_lexemes_normalized,
    analyze_vocabulary, normalize_lexeme, vocabulary_lexemes,
)


class AggregateLexemeStreamTests(unittest.TestCase):
    def test_lazy_stream_matches_materialized_public_contract(self):
        random = Random(9217)
        fragments = ("КОТ", "ёж", "е\u0308ж", "\r\n", "—", "rock’n’roll",
                     "_", "²", "Ⅷ", "ß", "а-б", "!", "\t", "123",
                     "가", "𐐀", "İ", "а\u0301", "\r")
        fixtures = ["", " \r\n", "КОТ кот Е\u0308Ж ёж rock’n’roll рок-н-ролл 123"]
        fixtures.extend(" ".join(random.choices(fragments, k=n)) for n in range(80))
        for source in fixtures:
            with self.subTest(length=len(source)):
                spans = _iter_word_tokens(source)
                self.assertIs(iter(spans), spans)
                tokens = tuple(spans)
                self.assertEqual(tokens, word_tokens(source))
                normalized = normalize_text(source)
                for token in tokens:
                    self.assertEqual(token.text, normalized[token.start:token.end])
                expected = tuple(normalize_lexeme(token.text) for token in tokens)
                stream = _iter_vocabulary_lexemes(source)
                self.assertIs(iter(stream), stream)
                self.assertEqual(tuple(stream), expected)
                self.assertEqual(tuple(_iter_vocabulary_lexemes_normalized(normalized)), expected)
                self.assertEqual(vocabulary_lexemes(source), expected)
                self.assertEqual(analyze_vocabulary(source)["unique_words"], len(set(expected)))

    def test_aggregate_paths_and_dictionary_boundary(self):
        left = "КОТ кот Ёж е\u0308ж " * 1000
        right = "кот пёс лиса " * 1000
        with patch("scriptorium.vocabulary.vocabulary_lexemes",
                   side_effect=AssertionError("materialized all forms")):
            vocabulary = analyze_vocabulary(left)
            self.assertEqual(vocabulary["unique_words"], 2)
            self.assertIsNone(vocabulary["uasz_3000"])
            report = build_report(left, right, (1, 2, 4001))
            self.assertEqual(report["left"]["word_tokens"], 4000)
            self.assertEqual(report["right"]["distinct_forms"], 3)
            self.assertIsNone(report["rows"][-1]["right_minus_left_expected_forms"])
            contrast = build_lexical_contrast(left, right, left_edition_id="a", right_edition_id="b")
            self.assertEqual(contrast["left"]["word_tokens"], 4000)
            self.assertEqual(contrast["right"]["distinct_forms"], 3)
        dictionary = analyze_vocabulary(left, dictionary_words=["кот"], dictionary_profile="fixture")
        self.assertEqual(dictionary["active_dictionary"], 1)
        self.assertEqual(dictionary["active_nondictionary"], 1)
        self.assertEqual(dictionary["uasz_3000"], 1)
        self.assertIsNone(dictionary["uasz_10000"])

    def test_lexical_reports_reuse_normalized_input_without_spans(self):
        from scriptorium import lexical_contrast, lexical_richness, lexical_windows

        left = "КОТ е\u0308ж\r\nStraße rock’n’roll ²"
        right = "кот ёж STRASSE\r𐐀 가"
        def previous(normalized):
            return (normalize_lexeme(token.text) for token in word_tokens(normalized))

        calls = (
            (lexical_contrast, lambda: build_lexical_contrast(
                left, right, left_edition_id="left", right_edition_id="right")),
            (lexical_richness, lambda: build_report(left, right, (1, 2, 20))),
            (lexical_windows, lambda: build_windows(
                left, right, 2, include_random_baseline=True, include_dispersion=True)),
        )
        for module, call in calls:
            with self.subTest(module=module.__name__):
                stream_target = ("scriptorium.vocabulary._iter_vocabulary_lexemes_normalized"
                                 if module is lexical_richness
                                 else module.__name__ + "._iter_vocabulary_lexemes_normalized")
                with patch(stream_target, side_effect=previous):
                    expected = call()
                normalizer_target = ("scriptorium.text.normalize_text"
                                     if module is lexical_richness
                                     else module.__name__ + ".normalize_text")
                with patch(normalizer_target, wraps=normalize_text) as normalizer, \
                     patch("scriptorium.vocabulary.normalize_text",
                           side_effect=AssertionError("redundant normalization")), \
                     patch("scriptorium.text.TextSpan",
                           side_effect=AssertionError("unnecessary token span")):
                    actual = call()
                self.assertEqual(normalizer.call_count, 2)
                self.assertEqual(actual, expected)
        with patch("scriptorium.text.TextSpan",
                   side_effect=AssertionError("unnecessary token span")):
            self.assertEqual(vocabulary_lexemes(left),
                             ("кот", "ёж", "strasse", "rock’n’roll", "²"))

    def test_invalid_input_is_refused_before_iteration(self):
        for value in (None, b"word", 123):
            for function in (_iter_word_tokens, _iter_vocabulary_lexemes, word_tokens, vocabulary_lexemes):
                with self.subTest(function=function.__name__, kind=type(value).__name__):
                    with self.assertRaises(TypeError):
                        function(value)
