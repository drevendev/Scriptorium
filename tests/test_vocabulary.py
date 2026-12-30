import unittest
import json
from scriptorium import analyze_uasz_dynamics, UASZ_DYNAMICS_PROFILE
from random import Random
from unittest.mock import patch

from scriptorium.metrics import analyze_deterministic_metrics
from scriptorium.vocabulary import (
    VOCABULARY_PROFILE,
    analyze_vocabulary,
    dictionary_lexemes_sha256,
    mean_unique_dictionary_words,
    normalize_dictionary_lexemes,
    normalize_lexeme,
    rolling_unique_dictionary_counts,
    vocabulary_lexemes,
)


class VocabularyTests(unittest.TestCase):
    def test_lexical_identity_is_nfc_text_token_plus_casefold(self):
        lexemes = vocabulary_lexemes(
            "Кот кот КОТ Ёж е\u0308ж рок-н-ролл РОК-Н-РОЛЛ"
        )

        self.assertEqual(
            lexemes,
            ("кот", "кот", "кот", "ёж", "ёж", "рок-н-ролл", "рок-н-ролл"),
        )
        self.assertEqual(normalize_lexeme("е\u0308ж"), "ёж")

    def test_unique_words_work_without_dictionary_dependency(self):
        result = analyze_vocabulary("Кот кот Пёс дракон")

        self.assertEqual(result["profile"], VOCABULARY_PROFILE)
        self.assertEqual(result["unique_words"], 3)
        self.assertIsNone(result["dictionary_dependency"])
        self.assertIsNone(result["active_dictionary"])
        self.assertIsNone(result["active_nondictionary"])
        self.assertIsNone(result["uasz_3000"])
        self.assertIsNone(result["uasz_10000"])
        self.assertIsNone(result["uasz_100000"])

    def test_dictionary_arguments_are_an_all_or_nothing_dependency(self):
        with self.assertRaisesRegex(ValueError, "requires dictionary_words"):
            analyze_vocabulary("Кот", dictionary_profile="test-v1")
        with self.assertRaisesRegex(ValueError, "require a non-empty"):
            analyze_vocabulary("Кот", dictionary_words=["кот"])
        with self.assertRaisesRegex(ValueError, "require a non-empty"):
            analyze_vocabulary("Кот", dictionary_words=["кот"], dictionary_profile="  ")

    def test_dictionary_profile_rejects_nontext_and_invalid_utf8_before_consuming_words(self):
        def untouched():
            self.fail("consumed dictionary before validating profile")
            yield ""

        for analyze in (analyze_vocabulary, analyze_deterministic_metrics):
            for text in ("", "Кот"):
                for invalid in (b"dict", bytearray(b"dict"), 42, True, []):
                    with self.subTest(analyzer=analyze.__name__, text=text,
                                      profile_type=type(invalid).__name__):
                        with self.assertRaisesRegex(TypeError, "dictionary_profile must be str"):
                            analyze(text, dictionary_words=untouched(),
                                    dictionary_profile=invalid)
                for invalid in ("bad\ud800", "\udfff"):
                    with self.subTest(analyzer=analyze.__name__, text=text,
                                      profile=repr(invalid)):
                        with self.assertRaisesRegex(ValueError, "valid UTF-8 text"):
                            analyze(text, dictionary_words=untouched(),
                                    dictionary_profile=invalid)

    def test_valid_unicode_dictionary_profile_retains_trimmed_identity(self):
        for text in ("", "Кот"):
            for words in ([], ["кот"]):
                with self.subTest(text=text, words=words):
                    expected = analyze_vocabulary(
                        text, dictionary_words=words, dictionary_profile="словарь-v1"
                    )
                    self.assertEqual(analyze_vocabulary(
                        text, dictionary_words=iter(words), dictionary_profile="  словарь-v1  "
                    ), expected)
                    self.assertEqual(expected["dictionary_dependency"]["profile"],
                                     "словарь-v1")
                    self.assertEqual(analyze_deterministic_metrics(
                        text, dictionary_words=words, dictionary_profile="  словарь-v1  "
                    )["dependencies"]["vocabulary_dictionary"],
                                     expected["dictionary_dependency"])

    def test_scalar_and_nonstring_dictionary_inputs_are_refused(self):
        for invalid in (
            "кот", "", b"cat", b"", bytearray(b"cat"), bytearray(),
            memoryview(b"cat"), memoryview(b""), [42], ["кот", None],
        ):
            with self.subTest(kind=type(invalid).__name__):
                with self.assertRaises(TypeError):
                    normalize_dictionary_lexemes(invalid)
                with self.assertRaises(TypeError):
                    dictionary_lexemes_sha256(invalid)
                for text in ("", "Кот к о т"):
                    with self.assertRaises(TypeError):
                        analyze_vocabulary(
                            text, dictionary_words=invalid, dictionary_profile="test"
                        )
                    with self.assertRaises(TypeError):
                        analyze_deterministic_metrics(
                            text, dictionary_words=invalid, dictionary_profile="test"
                        )

    def test_explicit_collection_and_one_shot_iterable_keep_lexeme_identity(self):
        for words in ([], ["кот"], ["КОТ", "кот", "е\u0308ж", "ёж", "  "]):
            expected = analyze_vocabulary(
                "Кот к о т Ёж", dictionary_words=words, dictionary_profile="test"
            )
            for factory in (list, tuple, set, frozenset, iter):
                with self.subTest(words=words, factory=factory):
                    self.assertEqual(normalize_dictionary_lexemes(factory(words)),
                                     normalize_dictionary_lexemes(words))
                    self.assertEqual(dictionary_lexemes_sha256(factory(words)),
                                     dictionary_lexemes_sha256(words))
                    self.assertEqual(analyze_vocabulary(
                        "Кот к о т Ёж", dictionary_words=factory(words),
                        dictionary_profile="test"
                    ), expected)
        self.assertEqual(analyze_vocabulary(
            "Кот к о т", dictionary_words=["кот"], dictionary_profile="test"
        )["active_dictionary"], 1)

    def test_dictionary_partition_and_digest_are_reproducible(self):
        dictionary = normalize_dictionary_lexemes(["ПЁС", "кот", "КОТ", "  "])
        result = analyze_vocabulary(
            "Кот кот Пёс дракон",
            dictionary_words=["ПЁС", "кот", "КОТ", "  "],
            dictionary_profile="test-dictionary-v1",
        )

        self.assertEqual(result["unique_words"], 3)
        self.assertEqual(result["active_dictionary"], 2)
        self.assertEqual(result["active_nondictionary"], 1)
        self.assertEqual(
            result["dictionary_dependency"],
            {
                "profile": "test-dictionary-v1",
                "normalized_lexemes_sha256": dictionary_lexemes_sha256(dictionary),
                "lexeme_count": 2,
            },
        )
        self.assertEqual(
            dictionary_lexemes_sha256(dictionary),
            dictionary_lexemes_sha256(reversed(sorted(dictionary))),
        )

    def test_dictionary_digest_matches_original_canonical_json_across_batches(self):
        from hashlib import sha256

        random = Random(437)
        alphabet = (
            "а", "Ё", "𐐷", "e\u0301", "é", '"', "\\", "\n",
            "\x00", "\t", "\u2028", ",", "[", "]", "",
        )
        for length in (0, 1, 2, 20, 1023, 1024, 1025, 2048, 2049, 8000):
            words = [
                "".join(random.choices(alphabet, k=6)) + str(i)
                for i in range(length)
            ]
            words += words[:10]
            random.shuffle(words)
            expected = sha256(json.dumps(
                sorted(set(words)), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")).hexdigest()
            for factory in (list, tuple, set, frozenset, iter):
                with self.subTest(length=length, factory=factory):
                    self.assertEqual(dictionary_lexemes_sha256(factory(words)), expected)

    def test_dictionary_digest_serializes_bounded_batches(self):
        from hashlib import sha256

        words = [f"слово{i:06d}" for i in range(4097)]
        expected = sha256(json.dumps(
            words, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")).hexdigest()
        original_dumps = json.dumps
        batch_lengths = []

        def observe_batch(value, **kwargs):
            batch_lengths.append(len(value))
            return original_dumps(value, **kwargs)

        with patch("scriptorium.vocabulary.json.dumps", side_effect=observe_batch):
            self.assertEqual(dictionary_lexemes_sha256(iter(words)), expected)
        self.assertEqual(sum(batch_lengths), len(words))
        self.assertTrue(all(0 < size <= 1024 for size in batch_lengths))

    def test_dictionary_digest_reuses_validated_plain_frozenset(self):
        from hashlib import sha256

        for words in (frozenset(), frozenset(("ёж", "кот", "e\u0301", '"')),
                      frozenset(f"слово{i:06d}" for i in range(4097))):
            expected = sha256(json.dumps(
                sorted(words), ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")).hexdigest()
            with patch("scriptorium.vocabulary._iter_dictionary_words",
                       side_effect=AssertionError("redundant deduplication")):
                self.assertEqual(dictionary_lexemes_sha256(words), expected)

    def test_dictionary_digest_frozenset_fallback_preserves_validation(self):
        class CustomFrozen(frozenset):
            def __iter__(self):
                return iter(("а", "а", "б"))

        class CustomString(str):
            pass

        self.assertEqual(dictionary_lexemes_sha256(CustomFrozen()),
                         dictionary_lexemes_sha256(["а", "б"]))
        self.assertEqual(dictionary_lexemes_sha256(frozenset((CustomString("а"), "б"))),
                         dictionary_lexemes_sha256(["а", "б"]))
        with self.assertRaisesRegex(TypeError, "dictionary words must be str"):
            dictionary_lexemes_sha256(frozenset(("а", 42)))
        with self.assertRaises(UnicodeEncodeError):
            dictionary_lexemes_sha256(frozenset(("\ud800",)))

    def test_dictionary_digest_keeps_single_pass_and_strict_utf8(self):
        class OneShot:
            started = False

            def __iter__(self):
                if self.started:
                    raise AssertionError("dictionary consumed twice")
                self.started = True
                return iter(("ёж", "кот", "ёж"))

        self.assertEqual(
            dictionary_lexemes_sha256(OneShot()),
            dictionary_lexemes_sha256(["кот", "ёж"]),
        )
        with self.assertRaises(UnicodeEncodeError):
            dictionary_lexemes_sha256(
                [f"а{i:06d}" for i in range(1025)] + ["\ud800"]
            )

    def test_dictionary_normalization_freezes_one_shot_unicode_stream(self):
        class OneShot:
            started = False

            def __iter__(self):
                if self.started:
                    raise AssertionError("dictionary consumed twice")
                self.started = True
                return iter((" ЁЖ ", "е\u0308ж", " ", "\t", "Straße",
                             "STRASSE", "кот", "КОТ", "е"))

        normalized = normalize_dictionary_lexemes(OneShot())
        self.assertIs(type(normalized), frozenset)
        self.assertEqual(normalized, frozenset(("ёж", "strasse", "кот", "е")))
        self.assertEqual(dictionary_lexemes_sha256(normalized),
                         dictionary_lexemes_sha256(["ёж", "strasse", "кот", "е"]))

    def test_dictionary_normalization_refuses_late_bad_member_and_stream_failure(self):
        with self.assertRaisesRegex(TypeError, "dictionary words must be str"):
            normalize_dictionary_lexemes(iter(("кот", 42)))

        def interrupted():
            yield "кот"
            raise RuntimeError("source failure")

        with self.assertRaisesRegex(RuntimeError, "source failure"):
            normalize_dictionary_lexemes(interrupted())

    def test_dictionary_normalization_preserves_member_stopiteration(self):
        for method in ("strip", "casefold"):
            with self.subTest(method=method):
                failure = StopIteration("member normalization failure")

                class BrokenStrip(str):
                    def strip(self):
                        raise failure

                class BrokenFold(str):
                    def strip(self):
                        return self

                    def casefold(self):
                        raise failure

                def words():
                    yield "кот"
                    yield (BrokenStrip if method == "strip" else BrokenFold)("x")
                    self.fail("consumed input past normalization failure")

                with self.assertRaises(StopIteration) as raised:
                    normalize_dictionary_lexemes(words())
                self.assertIs(raised.exception, failure)

    def test_dictionary_normalization_distinguishes_exhaustion_and_source_errors(self):
        class BrokenSource:
            def __iter__(self):
                raise StopIteration("source iteration failure")

        class BrokenMember(str):
            def strip(self):
                raise RuntimeError("explicit member failure") from StopIteration("cause")

        class CustomMember(str):
            def strip(self):
                return "ПЁС"

        self.assertEqual(normalize_dictionary_lexemes(iter(("кот", " "))),
                         frozenset(("кот",)))
        self.assertEqual(normalize_dictionary_lexemes(iter((CustomMember("x"), "КОТ"))),
                         frozenset(("пёс", "кот")))
        with self.assertRaisesRegex(RuntimeError, "generator raised StopIteration") as raised:
            normalize_dictionary_lexemes(BrokenSource())
        self.assertIsInstance(raised.exception.__cause__, StopIteration)
        with self.assertRaisesRegex(RuntimeError, "explicit member failure") as raised:
            normalize_dictionary_lexemes(iter(("кот", BrokenMember("x"))))
        self.assertIsInstance(raised.exception.__cause__, StopIteration)

    def test_dictionary_unicode_composition_has_one_identity_and_digest(self):
        composed = normalize_dictionary_lexemes(["ёж"])
        decomposed = normalize_dictionary_lexemes(["е\u0308ж"])

        self.assertEqual(composed, decomposed)
        self.assertEqual(dictionary_lexemes_sha256(composed), dictionary_lexemes_sha256(decomposed))

    def test_decomposed_dictionary_lexeme_matches_equivalent_text_token(self):
        result = analyze_vocabulary(
            "Ёж волк",
            dictionary_words=["е\u0308ж"],
            dictionary_profile="unicode-test-v1",
        )

        self.assertEqual(result["unique_words"], 2)
        self.assertEqual(result["active_dictionary"], 1)
        self.assertEqual(result["active_nondictionary"], 1)

    def test_rolling_windows_advance_one_token_without_rebuilding_sets(self):
        lexemes = ("a", "b", "c", "c")
        dictionary = frozenset({"a", "b", "c"})

        self.assertEqual(
            rolling_unique_dictionary_counts(lexemes, 2, dictionary),
            (2, 2, 1),
        )
        self.assertAlmostEqual(
            mean_unique_dictionary_words(lexemes, 2, dictionary),
            5 / 3,
        )

    def test_window_edges_require_a_complete_window(self):
        dictionary = frozenset({"a", "b", "c"})

        self.assertEqual(
            rolling_unique_dictionary_counts(("a", "a", "b"), 3, dictionary),
            (2,),
        )
        self.assertEqual(
            rolling_unique_dictionary_counts(("a", "b"), 3, dictionary),
            (),
        )
        self.assertIsNone(
            mean_unique_dictionary_words(("a", "b"), 3, dictionary)
        )
        with self.assertRaisesRegex(ValueError, "positive"):
            rolling_unique_dictionary_counts(("a",), 0, dictionary)

    def test_streaming_scalar_matches_materialized_series_for_boundary_windows(self):
        random = Random(1945)
        for length in (0, 1, 2, 3, 8, 17, 1000):
            lexemes = tuple(
                random.choice(("а", "б", "в", "нет", "проза"))
                for _ in range(length)
            )
            for dictionary in (
                frozenset(), frozenset({"а", "б"}), frozenset(lexemes)
            ):
                for window in (1, 2, 3, 7, 10, 3000):
                    with self.subTest(
                        length=length, dictionary_size=len(dictionary),
                        window_size=window
                    ):
                        counts = rolling_unique_dictionary_counts(
                            lexemes, window, dictionary
                        )
                        expected = sum(counts) / len(counts) if counts else None
                        self.assertEqual(
                            mean_unique_dictionary_words(
                                lexemes, window, dictionary
                            ),
                            expected,
                        )

    def test_long_work_mean_does_not_materialize_window_series(self):
        lexemes = ("а", "б", "а", "нет") * 25000
        with patch(
            "scriptorium.vocabulary.rolling_unique_dictionary_counts",
            side_effect=AssertionError("materialized all windows"),
        ):
            self.assertEqual(
                mean_unique_dictionary_words(
                    lexemes, 3000, frozenset({"а", "б"})
                ),
                2.0,
            )

    def test_invalid_mean_window_rejected_like_public_series(self):
        for function in (
            rolling_unique_dictionary_counts, mean_unique_dictionary_words
        ):
            for window in (0, -2):
                with self.subTest(function=function.__name__, window=window):
                    with self.assertRaisesRegex(ValueError, "positive"):
                        function(("а",), window, {"а"})

    def test_dictionary_window_preconditions_are_independent_of_coverage(self):
        for function in (
            rolling_unique_dictionary_counts, mean_unique_dictionary_words
        ):
            for tokens in ((), ("а",), ("а", "б"), ("а", "б", "а")):
                for invalid in (None, "аб", ["а"], {"а": 1}, 42):
                    with self.subTest(function=function.__name__, length=len(tokens),
                                      dependency=type(invalid).__name__):
                        with self.assertRaisesRegex(TypeError, "explicit set"):
                            function(tokens, 2, invalid)
                for size in (True, False, 0, -1, 1.5, "2"):
                    with self.subTest(function=function.__name__, length=len(tokens),
                                      size=size):
                        with self.assertRaisesRegex(ValueError, "positive integer"):
                            function(tokens, size, {"а"})

    def test_explicit_empty_dictionary_preserves_missing_vs_zero(self):
        for dictionary in (set(), frozenset()):
            self.assertEqual(rolling_unique_dictionary_counts(("а",), 2, dictionary), ())
            self.assertIsNone(mean_unique_dictionary_words(("а",), 2, dictionary))
            self.assertEqual(rolling_unique_dictionary_counts(("а", "б"), 2, dictionary), (0,))
            self.assertEqual(mean_unique_dictionary_words(("а", "б"), 2, dictionary), 0.0)

    def test_metric_artifact_records_dictionary_dependency_and_uasz_3000(self):
        text = " ".join(("а", "б") * 1500)
        artifact = analyze_deterministic_metrics(
            text,
            dictionary_words=["а", "б"],
            dictionary_profile="tiny-test-v1",
        )
        metrics = artifact["metrics"]
        dependency = artifact["dependencies"]["vocabulary_dictionary"]

        self.assertEqual(metrics["fantlab.vocabulary.unique_words"]["value"], 2)
        self.assertEqual(metrics["fantlab.vocabulary.active_dictionary"]["value"], 2)
        self.assertEqual(metrics["fantlab.vocabulary.active_nondictionary"]["value"], 0)
        self.assertEqual(metrics["fantlab.vocabulary.uasz_3000"]["value"], 2.0)
        self.assertIsNone(metrics["fantlab.vocabulary.uasz_10000"]["value"])
        self.assertEqual(dependency["profile"], "tiny-test-v1")
        self.assertEqual(dependency["lexeme_count"], 2)
        self.assertRegex(dependency["normalized_lexemes_sha256"], r"^[0-9a-f]{64}$")


    def test_uasz_dynamics_exact_windows_and_scalar_agreement(self):
        text = "Ёж " + "кот " * 2998 + "вне вне пёс"
        words = ["е\u0308ж", "КОТ", "пёс"]
        result = analyze_uasz_dynamics(
            text, dictionary_words=iter(words), dictionary_profile=" словарь "
        )
        self.assertEqual(result["profile"], UASZ_DYNAMICS_PROFILE)
        self.assertEqual(result["compatibility"], "inferred")
        self.assertEqual(result["word_count"], 3002)
        self.assertEqual(result["window_size_words"], 3000)
        self.assertEqual(result["step_words"], 1)
        self.assertEqual(result["first_window_start_word_index"], 0)
        self.assertEqual(result["window_count"], 3)
        self.assertEqual(result["counts"], [2, 1, 2])
        scalar = analyze_vocabulary(
            text, dictionary_words=words, dictionary_profile="словарь"
        )
        self.assertEqual(result["mean"], scalar["uasz_3000"])
        self.assertEqual(result["dictionary_dependency"], scalar["dictionary_dependency"])
        self.assertEqual(json.loads(json.dumps(result, ensure_ascii=False)), result)

    def test_uasz_dynamics_short_empty_and_unlisted(self):
        for length in (0, 2999, 3000, 3001):
            with self.subTest(length=length):
                result = analyze_uasz_dynamics(
                    "кот " * length, dictionary_words=[], dictionary_profile="empty"
                )
                count = max(0, length - 2999)
                self.assertEqual(result["word_count"], length)
                self.assertEqual(result["window_count"], count)
                self.assertEqual(result["counts"], [0] * count)
                self.assertEqual(result["mean"], 0.0 if count else None)
                self.assertEqual(result["first_window_start_word_index"], 0 if count else None)

    def test_uasz_dynamics_matches_independent_naive_windows(self):
        random = Random(12012)
        tokens = [random.choice(("кот", "пёс", "ёж", "вне")) for _ in range(3100)]
        tokens[:25] = ["ёж"] * 25
        tokens[-100:] = ["пёс"] * 100
        words = ["кот", "пёс"]
        result = analyze_uasz_dynamics(
            " ".join(tokens), dictionary_words=words, dictionary_profile="test"
        )
        expected = [len(set(tokens[i:i+3000]) & set(words)) for i in range(101)]
        self.assertEqual(result["counts"], expected)

    def test_uasz_dynamics_requires_valid_dependency(self):
        for profile in (None, "", " ", "bad\ud800"):
            with self.subTest(profile=repr(profile)):
                with self.assertRaises(ValueError):
                    analyze_uasz_dynamics("", dictionary_words=[], dictionary_profile=profile)
        with self.assertRaises(TypeError):
            analyze_uasz_dynamics("", dictionary_words=[], dictionary_profile=b"test")
        with self.assertRaises(TypeError):
            analyze_uasz_dynamics("", dictionary_words="кот", dictionary_profile="test")
        with self.assertRaises(ValueError):
            analyze_uasz_dynamics("", dictionary_words=None, dictionary_profile="test")


if __name__ == "__main__":
    unittest.main()
