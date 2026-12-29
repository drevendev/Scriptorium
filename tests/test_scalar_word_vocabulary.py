import unittest
from unittest.mock import patch

from scriptorium import metrics, vocabulary
from scriptorium.text import word_tokens


class SharedScalarTokenPassTests(unittest.TestCase):
    def test_general_and_vocabulary_share_one_token_pass(self):
        for text in ("", "Е\u0308ж\r\nёж Straße STRASSE 123.", "кто-то — кто - то."):
            for dictionary in (None, (), ("ЁЖ", "strasse", "кто-то")):
                with self.subTest(text=text, dictionary=dictionary):
                    kwargs = {} if dictionary is None else {
                        "dictionary_words": iter(dictionary), "dictionary_profile": "fixture-v1"
                    }
                    expected = vocabulary.analyze_vocabulary(text, **kwargs)
                    tokens = word_tokens(text)
                    if dictionary is not None:
                        kwargs["dictionary_words"] = iter(dictionary)
                    with patch.object(metrics, "_iter_word_tokens_normalized", wraps=metrics._iter_word_tokens_normalized) as shared, \
                         patch.object(vocabulary, "_iter_vocabulary_lexemes_normalized", side_effect=AssertionError("second vocabulary token pass")):
                        actual = metrics.analyze_deterministic_metrics(text, **kwargs)
                    # Punctuation-v2 scans lexical ASCII hyphens without word tokens.
                    self.assertEqual(shared.call_count, 1)
                    rows = actual["metrics"]
                    self.assertEqual(rows["fantlab.general.words"]["value"], len(tokens))
                    mean = sum(len(t.text) for t in tokens) / len(tokens) if tokens else None
                    self.assertEqual(rows["fantlab.general.mean_word_length_chars"]["value"], mean)
                    for key in ("unique_words", "active_dictionary", "active_nondictionary", "uasz_3000", "uasz_10000", "uasz_100000"):
                        self.assertEqual(rows[f"fantlab.vocabulary.{key}"]["value"], expected[key])
                    self.assertEqual(actual["dependencies"]["vocabulary_dictionary"], expected["dictionary_dependency"])

    def test_complete_book_length_windows_and_dictionary_refusals(self):
        # Three distinct surface forms; two dictionary forms in every full window.
        text = "Ёж Straße чужой " * 33334
        report = metrics.analyze_deterministic_metrics(
            text, dictionary_words=iter(("ёж", "STRASSE")), dictionary_profile="fixture-v1"
        )
        rows = report["metrics"]
        self.assertEqual(rows["fantlab.general.words"]["value"], 100002)
        self.assertEqual(rows["fantlab.general.mean_word_length_chars"]["value"], 13 / 3)
        self.assertEqual(rows["fantlab.vocabulary.unique_words"]["value"], 3)
        self.assertEqual(rows["fantlab.vocabulary.active_dictionary"]["value"], 2)
        self.assertEqual(rows["fantlab.vocabulary.active_nondictionary"]["value"], 1)
        for size in (3000, 10000, 100000):
            self.assertEqual(rows[f"fantlab.vocabulary.uasz_{size}"]["value"], 2.0)
        with self.assertRaises(ValueError):
            metrics.analyze_deterministic_metrics("", dictionary_words=[])
        with self.assertRaises(TypeError):
            metrics.analyze_deterministic_metrics("", dictionary_words="ёж", dictionary_profile="fixture-v1")


if __name__ == "__main__":
    unittest.main()
