import unittest

from scriptorium.morphology_diagnostic import (
    DIAGNOSTIC_SCHEMA,
    build_fantlab_pos_accounting,
    classify_runtime_candidates,
    decompose_runtime_candidates,
)


class MorphologyDiagnosticTests(unittest.TestCase):
    def test_reason_partition_is_mutually_exclusive_and_source_free(self):
        rows = (
            ("A",),
            (),
            ("N",),
            ("N", "V"),
            ("POSL",),
            ("A", "ADJ_SHORT"),
            ("A", "V"),
        )
        artifact = decompose_runtime_candidates(rows)

        self.assertEqual(artifact["schema_version"], DIAGNOSTIC_SCHEMA)
        self.assertEqual(artifact["token_count"], 7)
        self.assertEqual(artifact["defined_count"], 1)
        self.assertEqual(artifact["undefined_count"], 6)
        self.assertEqual(
            artifact["undefined_reason_counts"],
            {
                "no_analysis": 1,
                "runtime_n_only": 1,
                "runtime_n_mixed": 1,
                "extra_runtime_only": 1,
                "extra_runtime_mixed": 1,
                "direct_cross_bucket_ambiguity": 1,
            },
        )
        self.assertEqual(artifact["known_conservative_policy_blocked_count"], 5)
        self.assertEqual(artifact["provider_no_analysis_count"], 1)
        self.assertEqual(
            artifact["unresolved_runtime_pos_token_presence"]["N"],
            2,
        )
        self.assertEqual(
            artifact["unresolved_runtime_pos_token_presence"]["POSL"],
            1,
        )
        self.assertEqual(
            artifact["unresolved_runtime_pos_token_presence"]["ADJ_SHORT"],
            1,
        )
        self.assertEqual(
            artifact["undefined_direct_bucket_token_presence_counts"],
            {"adjective": 2, "verb": 2},
        )
        self.assertEqual(
            artifact["direct_ambiguity_bucket_presence_counts"],
            {"adjective": 1, "verb": 1},
        )
        self.assertEqual(
            artifact["direct_ambiguity_bucket_set_counts"],
            {"adjective|verb": 1},
        )

    def test_classifier_does_not_turn_same_bucket_duplicates_into_ambiguity(self):
        self.assertEqual(classify_runtime_candidates(("A", "A")), "defined")
        self.assertEqual(classify_runtime_candidates(("N", "N")), "runtime_n_only")
        self.assertEqual(
            classify_runtime_candidates(("ADJ_SHORT", "PARTICIPLE_SHORT")),
            "extra_runtime_only",
        )

    def test_unknown_or_blank_runtime_values_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "unknown runtime POS"):
            classify_runtime_candidates(("NEW_POS",))
        with self.assertRaisesRegex(ValueError, "non-empty strings"):
            classify_runtime_candidates(("",))

    def test_scalar_candidate_containers_are_not_missing_or_defined_analyses(self):
        for invalid in ("", "A", "ADV", b"", b"A", bytearray(), bytearray(b"A"),
                        memoryview(b""), memoryview(b"A")):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    classify_runtime_candidates(invalid)
                with self.assertRaises(TypeError):
                    decompose_runtime_candidates([invalid])
                with self.assertRaises(TypeError):
                    decompose_runtime_candidates(invalid)
        for invalid in (("N", 3), (3, "N"), ("A", None)):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    classify_runtime_candidates(invalid)
                with self.assertRaises(ValueError):
                    decompose_runtime_candidates([invalid])
        rows = (("ADV",), (), ("N", "V"), ("A", "A"))
        self.assertEqual(decompose_runtime_candidates(iter(map(iter, rows))),
                         decompose_runtime_candidates(rows))

    def test_fantlab_accounting_records_only_integer_partition_deltas(self):
        expected = {
            "words": 100,
            "defined_pos_words": 75,
            "undefined_pos_words": 25,
        }
        pos = {
            "input": {"word_count": 110},
            "metrics": {
                "defined": {"count": 60},
                "undefined": {"count": 50},
            },
        }
        accounting = build_fantlab_pos_accounting(expected, pos)
        self.assertEqual(accounting["word_count"]["delta"], 10)
        self.assertEqual(accounting["defined_pos_words"]["delta"], -15)
        self.assertEqual(accounting["undefined_pos_words"]["delta"], 25)
        self.assertTrue(accounting["source_match_required_for_attribution"])

    def test_inconsistent_reference_or_scriptorium_partition_fails_closed(self):
        expected = {
            "words": 100,
            "defined_pos_words": 75,
            "undefined_pos_words": 24,
        }
        pos = {
            "input": {"word_count": 100},
            "metrics": {
                "defined": {"count": 75},
                "undefined": {"count": 25},
            },
        }
        with self.assertRaisesRegex(ValueError, "FantLab defined/undefined"):
            build_fantlab_pos_accounting(expected, pos)

        expected["undefined_pos_words"] = 25
        pos["metrics"]["undefined"]["count"] = 24
        with self.assertRaisesRegex(ValueError, "Scriptorium defined/undefined"):
            build_fantlab_pos_accounting(expected, pos)


    def test_fantlab_pos_accounting_rejects_negative_counts(self):
        # Valid partitions must not turn corrupt negative evidence into a
        # plausible delta just because the three numbers still sum up.
        for side, field in (
            ("reference", "words"),
            ("reference", "defined_pos_words"),
            ("reference", "undefined_pos_words"),
            ("scriptorium", "word_count"),
            ("scriptorium", "defined"),
            ("scriptorium", "undefined"),
        ):
            with self.subTest(side=side, field=field):
                expected = {"words": 4, "defined_pos_words": 3, "undefined_pos_words": 1}
                pos = {
                    "input": {"word_count": 4},
                    "metrics": {"defined": {"count": 2}, "undefined": {"count": 2}},
                }
                if side == "reference":
                    expected[field] = -1
                elif field == "word_count":
                    pos["input"]["word_count"] = -1
                else:
                    pos["metrics"][field]["count"] = -1
                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    build_fantlab_pos_accounting(expected, pos)

        # A negative defined count can be hidden by a matching excess
        # undefined count. Internal sum checks alone did not reject it.
        expected = {"words": 4, "defined_pos_words": -1, "undefined_pos_words": 5}
        pos = {
            "input": {"word_count": 4},
            "metrics": {"defined": {"count": -1}, "undefined": {"count": 5}},
        }
        with self.assertRaisesRegex(ValueError, "non-negative integer"):
            build_fantlab_pos_accounting(expected, pos)

    def test_zero_pos_partition_is_valid_and_noninteger_counts_fail(self):
        expected = {"words": 0, "defined_pos_words": 0, "undefined_pos_words": 0}
        pos = {
            "input": {"word_count": 0},
            "metrics": {"defined": {"count": 0}, "undefined": {"count": 0}},
        }
        report = build_fantlab_pos_accounting(expected, pos)
        self.assertEqual(report["defined_pos_words"], {"expected": 0, "actual": 0, "delta": 0})
        self.assertEqual(report["undefined_pos_words"], {"expected": 0, "actual": 0, "delta": 0})
        for invalid in (True, 0.0, "0", None):
            with self.subTest(invalid=invalid):
                expected["words"] = invalid
                with self.assertRaisesRegex(ValueError, "non-negative integer"):
                    build_fantlab_pos_accounting(expected, pos)
                expected["words"] = 0


if __name__ == "__main__":
    unittest.main()
