from collections import Counter
import json
import random
from hashlib import sha256
import unittest

from scriptorium.morphology import (
    FANTLAB_POS_BUCKETS,
    MAX_POSITION,
    POS_MAPPING_CONTRACT,
    POS_PROFILE,
    POS_SCHEMA_VERSION,
    _sentence_bucket_rows,
    _sequence_counts,
    analyze_pos_metrics,
    resolve_runtime_pos,
)
from scriptorium.text import NORMALIZATION_PROFILE, TextSpan


class MorphologyMetricTests(unittest.TestCase):
    def test_resolution_is_conservative(self):
        self.assertEqual(resolve_runtime_pos(["A"]), "adjective")
        self.assertEqual(resolve_runtime_pos(["A", "A"]), "adjective")
        self.assertIsNone(resolve_runtime_pos([]))
        self.assertIsNone(resolve_runtime_pos(["A", "V"]))
        self.assertIsNone(resolve_runtime_pos(["N"]))
        self.assertIsNone(resolve_runtime_pos(["POSL"]))
        self.assertIsNone(resolve_runtime_pos(["UNKNOWN"]))
        with self.assertRaises(TypeError):
            resolve_runtime_pos(["A", 3])

    def test_scalar_candidate_containers_and_hidden_invalid_members_fail_closed(self):
        for invalid in ("", "A", "ADV", b"", b"A", bytearray(), bytearray(b"A"),
                        memoryview(b""), memoryview(b"A"), ("N", 3), (3, "N"),
                        ("UNKNOWN", False), ("A", None)):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    resolve_runtime_pos(invalid)
                with self.assertRaises(TypeError):
                    analyze_pos_metrics("слово", [invalid], runtime_profile="fixture")
        for invalid in ("", "A", b"", b"A", bytearray(), memoryview(b"")):
            for text in ("", "слово"):
                with self.subTest(invalid=invalid, text=text):
                    with self.assertRaises(TypeError):
                        analyze_pos_metrics(text, invalid, runtime_profile="fixture")

    def test_candidate_generators_preserve_order_multiplicity_and_artifact(self):
        rows = (("ADV",), ("N", "V"), ("A", "A"), ())
        text = "один два три четыре."
        expected = analyze_pos_metrics(text, rows, runtime_profile="fixture")
        self.assertEqual(analyze_pos_metrics(text, (iter(row) for row in rows),
                                             runtime_profile="fixture"), expected)
        self.assertEqual(resolve_runtime_pos(iter(("ADV",))), "adverb")
        self.assertIsNone(resolve_runtime_pos(iter(("N", "V"))))
        self.assertIsNone(resolve_runtime_pos(iter(())))

    def test_runtime_digest_matches_canonical_json_across_batch_boundaries(self):
        # Include unknown Unicode codes, escaped text, ambiguous order and duplicates.
        variants = ((), ("N",), ("A", "A"), ("V", "N"), ("неизвестно", 'quote"slash\\newline\n'))
        for size in (0, 1, 1023, 1024, 1025, 2048, 2049):
            with self.subTest(size=size):
                rows = tuple(variants[i % len(variants)] for i in range(size))
                expected = sha256(json.dumps(
                    rows, ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")).hexdigest()
                artifact = analyze_pos_metrics(
                    "слово " * size, (iter(row) for row in rows), runtime_profile="fixture"
                )
                self.assertEqual(artifact["runtime_analysis_sha256"], expected)
                self.assertEqual(artifact["input"]["word_count"], size)

    def test_batch_alignment_and_invalid_tail_fail_closed(self):
        for words, rows in ((1024, 1025), (1025, 1024), (0, 1)):
            with self.subTest(words=words, rows=rows):
                with self.assertRaisesRegex(ValueError, "exactly one row"):
                    analyze_pos_metrics(
                        "слово " * words, (iter(("A",)) for _ in range(rows)),
                        runtime_profile="fixture",
                    )
        for invalid in ("A", ("N", 3)):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    analyze_pos_metrics(
                        "слово " * 1025,
                        (iter(("A",)) if i < 1024 else invalid for i in range(1025)),
                        runtime_profile="fixture",
                    )

    def test_digest_preserves_order_and_multiplicity(self):
        rows = (("N", "V"), ("A", "A"))
        candidates = (rows, (("V", "N"), rows[1]), (rows[0], ("A",)))
        hashes = set()
        for candidate in candidates:
            artifact = analyze_pos_metrics("а б.", candidate, runtime_profile="fixture")
            hashes.add(artifact["runtime_analysis_sha256"])
        self.assertEqual(len(hashes), len(candidates))

    def test_empty_input_keeps_undefined_rates_null(self):
        artifact = analyze_pos_metrics("", [], runtime_profile="fixture")
        self.assertEqual(artifact["input"], {"word_count": 0, "sentence_count": 0})
        self.assertEqual(artifact["metrics"]["defined"]["count"], 0)
        self.assertEqual(artifact["metrics"]["undefined"]["count"], 0)
        self.assertIsNone(artifact["metrics"]["defined"]["percent_of_words"])
        self.assertIsNone(
            artifact["metrics"]["bigrams"]["adjective"]["verb"]["per_1000_words"]
        )
        self.assertIsNone(artifact["metrics"]["positions"]["1"]["verb"]["percent"])

    def test_distribution_counts_only_consensus_direct_mappings(self):
        artifact = analyze_pos_metrics(
            "Красный бежит быстро спорно число после.",
            [["A"], ["V", "V"], ["ADV"], ["A", "V"], ["N"], ["POSL"]],
            runtime_profile="fixture",
        )
        metrics = artifact["metrics"]
        self.assertEqual(metrics["defined"]["count"], 3)
        self.assertEqual(metrics["undefined"]["count"], 3)
        self.assertEqual(metrics["defined"]["percent_of_words"], 50.0)
        self.assertEqual(metrics["buckets"]["adjective"]["count"], 1)
        self.assertEqual(metrics["buckets"]["verb"]["count"], 1)
        self.assertEqual(metrics["buckets"]["adverb"]["count"], 1)
        self.assertAlmostEqual(
            metrics["buckets"]["adjective"]["percent_of_defined"], 100 / 3
        )
        self.assertIsNone(metrics["service_words"]["count"])
        self.assertEqual(metrics["service_words"]["status"], "unresolved")

    def test_bigrams_are_sentence_bounded_and_use_total_words_denominator(self):
        artifact = analyze_pos_metrics(
            "Красный бежит. Тихий спит.",
            [["A"], ["V"], ["A"], ["V"]],
            runtime_profile="fixture",
        )
        bigrams = artifact["metrics"]["bigrams"]
        self.assertEqual(bigrams["adjective"]["verb"]["raw_count"], 2)
        self.assertEqual(bigrams["adjective"]["verb"]["per_1000_words"], 500.0)
        self.assertEqual(bigrams["verb"]["adjective"]["raw_count"], 0)
        self.assertEqual(bigrams["verb"]["adjective"]["per_1000_words"], 0.0)

    def test_unresolved_token_breaks_bigram(self):
        artifact = analyze_pos_metrics(
            "Красный число спит.",
            [["A"], ["N"], ["V"]],
            runtime_profile="fixture",
        )
        bigrams = artifact["metrics"]["bigrams"]
        self.assertEqual(bigrams["adjective"]["verb"]["raw_count"], 0)

    def test_position_probability_uses_all_sentences_as_denominator(self):
        artifact = analyze_pos_metrics(
            "Красный. Тихий спит.",
            [["A"], ["A"], ["V"]],
            runtime_profile="fixture",
        )
        positions = artifact["metrics"]["positions"]
        self.assertEqual(positions["1"]["adjective"]["raw_count"], 2)
        self.assertEqual(positions["1"]["adjective"]["percent"], 100.0)
        self.assertEqual(positions["2"]["verb"]["raw_count"], 1)
        self.assertEqual(positions["2"]["verb"]["percent"], 50.0)
        self.assertEqual(positions["3"]["verb"]["percent"], 0.0)

    def test_positions_stop_at_twenty(self):
        text = " ".join(f"слово{i}" for i in range(21)) + "."
        artifact = analyze_pos_metrics(text, [["A"]] * 21, runtime_profile="fixture")
        positions = artifact["metrics"]["positions"]
        self.assertEqual(len(positions), MAX_POSITION)
        self.assertEqual(positions["20"]["adjective"]["percent"], 100.0)
        self.assertNotIn("21", positions)

    def test_sequence_counts_match_independent_sentence_reference(self):
        # Expected slots are explicit, not computed by either alignment implementation.
        variants = ((("A",), "adjective"), (("V",), "verb"),
                    (("ADV",), "adverb"), (("N",), None),
                    (("A", "V"), None), ((), None))
        rng = random.Random(20261219)
        cases = [[], [0], [1], [0, 1, 0, 20, 21, 0], [45]]
        cases += [[rng.randrange(31) for _ in range(rng.randrange(1, 12))]
                  for _ in range(35)]
        for lengths in cases:
            with self.subTest(lengths=lengths):
                rows = [[rng.choice(variants) for _ in range(length)] for length in lengths]
                text = " ".join(" ".join(["слово"] * length) + "." if length else "!"
                                for length in lengths)
                candidates = [codes for row in rows for codes, _ in row]
                slots = [[slot for _, slot in row] for row in rows]
                artifact = analyze_pos_metrics(text, candidates, runtime_profile="fixture")
                words = sum(lengths)
                self.assertEqual(artifact["input"], {"word_count": words, "sentence_count": len(lengths)})
                pairs = Counter((first, second) for row in slots
                                for first, second in zip(row, row[1:])
                                if first is not None and second is not None)
                for first in FANTLAB_POS_BUCKETS:
                    for second in FANTLAB_POS_BUCKETS:
                        count = pairs[first, second]
                        self.assertEqual(artifact["metrics"]["bigrams"][first][second],
                                         {"raw_count": count,
                                          "per_1000_words": count * 1000.0 / words if words else None})
                for position in range(MAX_POSITION):
                    counts = Counter(row[position] for row in slots if position < len(row))
                    for bucket in FANTLAB_POS_BUCKETS:
                        count = counts[bucket]
                        self.assertEqual(artifact["metrics"]["positions"][str(position + 1)][bucket],
                                         {"raw_count": count,
                                          "percent": count * 100.0 / len(lengths) if lengths else None})

    def test_shared_alignment_preserves_empty_rows_and_refusals(self):
        sentences = (TextSpan("!", 0, 1), TextSpan("а", 2, 3), TextSpan("!", 4, 5))
        self.assertEqual(_sentence_bucket_rows((TextSpan("а", 2, 3),), sentences, ("verb",)),
                         ((), ("verb",), ()))
        malformed = (
            ((TextSpan("а", 2, 3),), (), "not covered"),
            ((TextSpan("абв", 0, 3),), (TextSpan("аб", 0, 2),), "crosses"),
            ((TextSpan("а", 0, 1),), (TextSpan("б", 1, 2),), "crosses"),
        )
        for words, spans, message in malformed:
            for aggregate in (_sentence_bucket_rows, _sequence_counts):
                with self.subTest(aggregate=aggregate.__name__, message=message):
                    with self.assertRaisesRegex(ValueError, message):
                        aggregate(words, spans, ("verb",))

    def test_alignment_and_runtime_profile_are_required(self):
        with self.assertRaises(ValueError):
            analyze_pos_metrics("одно два", [["A"]], runtime_profile="fixture")
        with self.assertRaises(ValueError):
            analyze_pos_metrics("", [], runtime_profile="  ")

    def test_artifact_identity_and_matrix_shape_are_deterministic(self):
        first = analyze_pos_metrics(
            "Красный бежит.", [["A"], ["V"]], runtime_profile="fixture"
        )
        second = analyze_pos_metrics(
            "Красный бежит.", [["A"], ["V"]], runtime_profile="fixture"
        )
        self.assertEqual(first, second)
        self.assertEqual(first["schema_version"], POS_SCHEMA_VERSION)
        self.assertEqual(first["profile"], POS_PROFILE)
        self.assertEqual(first["text_profile"], NORMALIZATION_PROFILE)
        self.assertEqual(first["mapping_contract"], POS_MAPPING_CONTRACT)
        self.assertEqual(tuple(first["metrics"]["buckets"]), FANTLAB_POS_BUCKETS)
        self.assertEqual(len(first["metrics"]["bigrams"]), 17)
        self.assertTrue(
            all(len(row) == 17 for row in first["metrics"]["bigrams"].values())
        )

    def test_text_identity_distinguishes_segmentation_with_same_runtime_matrix(self):
        candidates = [["A"], ["V"], ["A"], ["V"]]
        first = analyze_pos_metrics("А Б. В Г.", candidates, runtime_profile="fixture")
        second = analyze_pos_metrics("А. Б В Г.", candidates, runtime_profile="fixture")

        self.assertEqual(first["runtime_analysis_sha256"], second["runtime_analysis_sha256"])
        self.assertEqual(first["input"], {"word_count": 4, "sentence_count": 2})
        self.assertEqual(second["input"], first["input"])
        self.assertEqual(first["text_profile"], NORMALIZATION_PROFILE)
        self.assertEqual(second["text_profile"], NORMALIZATION_PROFILE)
        self.assertNotEqual(first["normalized_sha256"], second["normalized_sha256"])
        self.assertEqual(first["metrics"]["bigrams"]["adjective"]["verb"]["raw_count"], 2)
        self.assertEqual(second["metrics"]["bigrams"]["adjective"]["verb"]["raw_count"], 1)
        self.assertEqual(second["metrics"]["bigrams"]["verb"]["adjective"]["raw_count"], 1)


if __name__ == "__main__":
    unittest.main()
