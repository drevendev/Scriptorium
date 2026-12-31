"""Offline regressions for the independent Bely/Tolstoy lexical bridge."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from scriptorium import bely_tolstoy_lexical_pair as target

TRACES = Path(__file__).resolve().parents[1] / "corpus/candidates/source-edition-traces"


def read(name):
    return json.loads((TRACES / name).read_text(encoding="utf-8"))


def identity(text):
    raw = text.encode("utf-8")
    return {"character_count_including_spaces": len(text),
            "utf8_byte_count": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "normalized_sha256": hashlib.sha256(raw).hexdigest()}


class CrossAuthorPairTests(unittest.TestCase):
    def setUp(self):
        self.left = "берёза " * 8 + "снег " * 2
        self.right = "луч " * 7 + "снег " * 3
        self.a, self.b = identity(self.left), identity(self.right)
        self.dove = read("bely-silver-dove-ru.revisions.json")
        self.rev = read("tolstoy-hyperboloid-garin-wikisource-ru.revision.json")
        self.body = read("tolstoy-hyperboloid-garin-wikisource-ru.body.json")

    def test_frequency_opt_in_binds_counts_and_preserves_base(self):
        left = " ".join(["берёза"] + ["снег"] * 2 + ["луч"] * 5 + ["ветер"] * 10 + ["море"] * 11)
        right = "кот " * 12 + "пёс"
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b)
        enriched = target._assemble(left, right, a, b, include_frequency=True)
        sidecar = enriched.pop("lexical_frequency_bands")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.FREQUENCY_SCHEMA)
        self.assertFalse(sidecar["source_text_included"])
        self.assertFalse(sidecar["per_form_data_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        self.assertEqual(sidecar["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        result = sidecar["lexical_frequency"]
        self.assertFalse(result["public_release_ready"])
        self.assertEqual(result["corpus_admission"], "NOT_VERIFIED")
        for side, pinned in (("left", a), ("right", b)):
            self.assertEqual(sidecar["source_evidence"][side],
                             {**baseline["source_evidence"][side], "raw_sha256": pinned["raw_sha256"]})
            self.assertEqual(result[side]["word_tokens"], baseline["lexical_contrast"][side]["word_tokens"])
            self.assertEqual(result[side]["distinct_forms"], baseline["lexical_contrast"][side]["distinct_forms"])
        self.assertEqual([x["distinct_forms"] for x in result["left"]["bands"]], [1, 1, 1, 1, 1])
        self.assertEqual([x["word_tokens"] for x in result["left"]["bands"]], [1, 2, 5, 10, 11])
        self.assertEqual([x["word_tokens"] for x in result["right"]["bands"]], [1, 0, 0, 0, 12])
        self.assertEqual(result["left"]["word_tokens"], 29)
        for word in ("берёза", "снег", "луч", "ветер", "море", "кот", "пёс"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))

    def test_frequency_refuses_drift_and_alias(self):
        real = target.build_frequency(self.left, self.right)
        for side, field, value in (("left", "word_tokens", 999),
                                   ("right", "distinct_forms", 999),
                                   ("left", "normalized_sha256", "0" * 64),
                                   ("right", "characters_including_spaces", 999),
                                   ("left", "meets_300000_character_floor", True)):
            altered = {**real, side: {**real[side], field: value}}
            with self.subTest(side=side, field=field), patch.object(target, "build_frequency", return_value=altered):
                with self.assertRaisesRegex(ValueError, "frequency witness differs"):
                    target._assemble(self.left, self.right, self.a, self.b, include_frequency=True)
        for field in ("normalization_profile", "vocabulary_profile"):
            with patch.object(target, "build_frequency", return_value={**real, field: "wrong"}):
                with self.assertRaisesRegex(ValueError, "frequency profile differs"):
                    target._assemble(self.left, self.right, self.a, self.b, include_frequency=True)
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit):
                target.main(["--dove-manifest", "d.json", "--garin-revision", "g.json",
                             "--garin-body", "b.json", "--output", "same.json",
                             "--frequency-output", "./same.json"])
            build.assert_not_called()

    def test_numeric_only_deterministic_result(self):
        result = target._assemble(self.left, self.right, self.a, self.b)
        self.assertEqual(result, target._assemble(self.left, self.right, self.a, self.b))
        self.assertEqual(result["schema_version"], target.SCHEMA)
        self.assertFalse(result["source_text_included"])
        self.assertFalse(result["m2_parity_admissible"])
        self.assertEqual(result["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        report = result["lexical_contrast"]
        self.assertEqual(report["status"], "COMPARABLE")
        self.assertFalse(report["public_release_ready"])
        self.assertEqual(report["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(result["source_evidence"]["left"]["revision_id"], 5588003)
        self.assertEqual(result["source_evidence"]["right"]["revision_id"], 5014458)
        for word in ("берёза", "снег", "луч"):
            self.assertNotIn(word, json.dumps(result, ensure_ascii=False))

    def test_richness_is_opt_in_and_preserves_original_report(self):
        left = "берёза " * 120
        right = "луч " * 60 + "снег " * 60
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b)
        enriched = target._assemble(left, right, a, b, include_richness=True)
        sidecar = enriched.pop("equal_token_richness")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.RICHNESS_SCHEMA)
        self.assertFalse(sidecar["source_text_included"])
        self.assertFalse(sidecar["per_form_data_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        self.assertEqual(sidecar["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        for side, revision, edition, pinned in (
            ("left", 5588003, target.LEFT_EDITION, a),
            ("right", 5014458, target.RIGHT_EDITION, b),
        ):
            evidence = sidecar["source_evidence"][side]
            self.assertEqual(evidence["revision_id"], revision)
            self.assertEqual(evidence["edition_id"], edition)
            self.assertEqual(evidence["raw_sha256"], pinned["raw_sha256"])
            self.assertEqual(evidence["normalized_sha256"], pinned["normalized_sha256"])
        report = sidecar["lexical_richness"]
        self.assertFalse(report["public_release_ready"])
        self.assertEqual(report["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(report["rows"][0]["left_expected_distinct_forms"], 1)
        self.assertEqual(report["rows"][0]["right_expected_distinct_forms"], 2)
        self.assertEqual(report["rows"][0]["right_minus_left_expected_forms"], 1)
        self.assertEqual(report["rows"][1]["status"], "INSUFFICIENT_TOKENS")
        self.assertIsNone(report["rows"][1]["right_minus_left_expected_forms"])
        for word in ("берёза", "снег", "луч"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))

    def test_richness_rejects_witness_or_profile_drift(self):
        real = target.build_richness(self.left, self.right)
        for side, field, value in (
            ("left", "word_tokens", 999),
            ("right", "distinct_forms", 999),
            ("right", "normalized_sha256", "0" * 64),
            ("left", "characters_including_spaces", 999),
            ("right", "meets_300000_character_floor", True),
        ):
            altered = {**real, side: {**real[side], field: value}}
            with self.subTest(side=side, field=field), \
                    patch.object(target, "build_richness", return_value=altered):
                with self.assertRaisesRegex(ValueError, "witness differs"):
                    target._assemble(self.left, self.right, self.a, self.b,
                                     include_richness=True)
        for field in ("normalization_profile", "vocabulary_profile"):
            with patch.object(target, "build_richness",
                              return_value={**real, field: "wrong"}):
                with self.assertRaisesRegex(ValueError, "profile differs"):
                    target._assemble(self.left, self.right, self.a, self.b,
                                     include_richness=True)

    def test_cli_rejects_aliased_outputs_before_replay(self):
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit) as exc:
                target.main(["--dove-manifest", "d.json", "--garin-revision", "g.json",
                             "--garin-body", "b.json", "--output", "same.json",
                             "--richness-output", "./same.json"])
            self.assertEqual(exc.exception.code, 2)
            build.assert_not_called()

    def test_contiguous_windows_preserve_baseline_and_bind_witnesses(self):
        left = "берёза " * 1001
        right = "луч снег " * 501
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b, include_richness=True)
        enriched = target._assemble(left, right, a, b, include_richness=True,
                                    include_windows=True)
        sidecar = enriched.pop("contiguous_lexical_windows")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.WINDOWS_SCHEMA)
        self.assertFalse(sidecar["per_window_data_included"])
        self.assertFalse(sidecar["per_form_data_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        for side, pinned in (("left", a), ("right", b)):
            self.assertEqual(sidecar["source_evidence"][side]["raw_sha256"], pinned["raw_sha256"])
        report = sidecar["lexical_windows"]
        self.assertEqual(report["left"]["summary"]["window_count"], 2)
        self.assertEqual(report["right"]["summary"]["window_count"], 3)
        self.assertEqual(report["right_minus_left_mean_forms"], 1)
        for word in ("берёза", "снег", "луч"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))
        with patch.object(target, "build_windows", return_value={
                **report, "left": {**report["left"], "word_tokens": 999}}):
            with self.assertRaisesRegex(ValueError, "windows witness differs"):
                target._assemble(left, right, a, b, include_windows=True)

    def test_window_dispersion_opt_in_preserves_reviewed_summary(self):
        left = "кот " * 1000 + "ёж " * 2
        right = "ветер снег " * 501
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b, include_windows=True)
        enriched = target._assemble(left, right, a, b, include_windows=True,
                                    include_window_dispersion=True)
        report = enriched["contiguous_lexical_windows"]["lexical_windows"]
        self.assertEqual(report.pop("dispersion_profile"), "scriptorium-window-population-dispersion-v1")
        self.assertEqual(report["left"]["summary"].pop("dispersion"), {
            "sum_squared_distinct_forms": 9, "population_sd_distinct_forms": 0.471405})
        self.assertEqual(report["right"]["summary"].pop("dispersion"), {
            "sum_squared_distinct_forms": 12, "population_sd_distinct_forms": 0.0})
        self.assertEqual(enriched, baseline)
        for word in ("кот", "ёж", "ветер", "снег"):
            self.assertNotIn(word, json.dumps(enriched, ensure_ascii=False))
        short = target._assemble(left, "ветер", a, identity("ветер"),
                                 include_windows=True, include_window_dispersion=True)
        self.assertEqual(short["contiguous_lexical_windows"]["lexical_windows"]["right"]["summary"]["dispersion"],
                         {"sum_squared_distinct_forms": 0, "population_sd_distinct_forms": None})
        for options in ({"include_window_dispersion": True},
                        {"include_windows": True, "include_window_dispersion": 1}):
            with self.assertRaisesRegex(ValueError, "requires contiguous windows"):
                target._assemble(left, right, a, b, **options)

    def test_window_dispersion_cli_requires_output_before_replay(self):
        common = ["--dove-manifest", "d.json", "--garin-revision", "g.json",
                    "--garin-body", "b.json", "--output", "contrast.json"]
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit) as exc:
                target.main(common + ["--window-dispersion"])
            self.assertEqual(exc.exception.code, 2)
            build.assert_not_called()

    def test_windows_output_alias_refused(self):
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit):
                target.main(["--dove-manifest", "d.json", "--garin-revision", "g.json",
                             "--garin-body", "b.json", "--output", "same.json",
                             "--windows-output", "./same.json"])
            build.assert_not_called()

    def test_dash_comparison_opt_in_preserves_existing_reports(self):
        left = "— берёза — снег.\n\n— кот-пёс"
        right = "луч—ветер.\n— снег"
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b)
        enriched = target._assemble(left, right, a, b, include_dash_positions=True)
        sidecar = enriched.pop("dash_position_comparison")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.DASH_SCHEMA)
        self.assertFalse(sidecar["source_text_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        for side, total, leading, excluded in (("left", 3, 2, 1), ("right", 2, 0, 0)):
            row = sidecar["works"][side]
            self.assertEqual(row["inventory"]["counted_dash_total"], total)
            self.assertEqual(row["inventory"]["counted_by_position"]["paragraph_leading"], leading)
            self.assertEqual(row["inventory"]["excluded_token_internal_ascii_hyphens"], excluded)
            self.assertAlmostEqual(row["native_denominator"]["nonleading_per_1000_words"],
                                   (total-leading)*1000/row["word_count"])
            self.assertEqual(row["native_denominator"]["word_denominator"], row["word_count"])
            self.assertEqual(row["displayed_word_denominator_sensitivity"]["word_denominator"],
                             target.DASH_REFERENCES[side][0])
        for word in ("берёза", "кот-пёс", "ветер"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))
        with patch.object(target, "PUNCTUATION_PROFILE", "wrong"):
            with self.assertRaisesRegex(ValueError, "profile drift"):
                target._assemble(left, right, a, b, include_dash_positions=True)
        with patch.object(target, "dash_position_counts", return_value={"counted_dash_total": 999}):
            with self.assertRaisesRegex(ValueError, "baseline drift"):
                target._assemble(left, right, a, b, include_dash_positions=True)

    def test_dash_output_alias_refused_before_replay(self):
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit):
                target.main(["--dove-manifest", "d.json", "--garin-revision", "g.json",
                             "--garin-body", "b.json", "--output", "same.json",
                             "--dash-output", "./same.json"])
            build.assert_not_called()

    def test_word_boundaries_are_independent_and_source_free(self):
        left = "кот-пёс луч’снег 123 А.Б. море‐ветер"
        right = "— берёза снег"
        a, b = identity(left), identity(right)
        baseline = target._assemble(left, right, a, b, include_dash_positions=True)
        enriched = target._assemble(left, right, a, b, include_dash_positions=True,
                                    include_word_boundaries=True)
        sidecar = enriched.pop("word_boundary_comparison")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.BOUNDARY_SCHEMA)
        self.assertFalse(sidecar["source_text_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        self.assertEqual(sidecar["source_evidence"], baseline["source_evidence"])
        for side, pinned in (("left", a), ("right", b)):
            row = sidecar["works"][side]
            probe = row["probe"]
            self.assertEqual(probe["normalized_sha256"], pinned["normalized_sha256"])
            self.assertEqual(row["dash_inventory"], baseline["dash_position_comparison"]["works"][side]["inventory"])
            self.assertEqual(len(probe["variants"]), 7)
            for variant in probe["variants"]:
                self.assertEqual(row["signed_word_gaps"][variant["id"]],
                                 variant["word_count"] - target.DASH_REFERENCES[side][0])
        variants = {v["id"]: v["delta_from_current_words"] for v in sidecar["works"]["left"]["probe"]["variants"]}
        self.assertEqual(variants, {"current_scriptorium_text_v1": 0, "split_ascii_hyphen": 1,
                         "split_straight_apostrophe": 0, "split_curly_apostrophe": 1,
                         "join_unicode_hyphens": -1, "merge_dotted_initialisms": -1,
                         "exclude_numeric_only": -1})
        for word in ("кот-пёс", "берёза", "луч", "море"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))

    def test_word_boundary_drift_and_output_alias_refused(self):
        probe = target.analyze_boundary_probe(self.left)
        for altered in ({**probe, "normalized_sha256": "0" * 64},
                        {**probe, "observed_boundaries": {**probe["observed_boundaries"],
                                                        "internal_ascii_hyphens": 999}}):
            with patch.object(target, "analyze_boundary_probe", return_value=altered):
                with self.assertRaisesRegex(ValueError, "word-boundary witness drift"):
                    target._assemble(self.left, self.right, self.a, self.b, include_word_boundaries=True)
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit):
                target.main(["--dove-manifest", "d.json", "--garin-revision", "g.json",
                             "--garin-body", "b.json", "--output", "same.json",
                             "--boundary-output", "./same.json"])
            build.assert_not_called()

    def test_body_drift_and_identical_text(self):
        with self.assertRaisesRegex(ValueError, "identity drift"):
            target._assemble(self.left, self.right + "!", self.a, self.b)
        with self.assertRaisesRegex(ValueError, "not comparable"):
            target._assemble(self.left, self.left, self.a, self.a)
        with self.assertRaisesRegex(ValueError, "not comparable"):
            target._assemble(self.left, self.right, self.a,
                             {**self.b, "normalized_sha256": "0" * 64})

    def test_both_canonical_pins_checked_before_network(self):
        for left, right, body in (
            ({**self.dove, "legal_basis": "unknown"}, self.rev, self.body),
            (self.dove, {**self.rev, "legal_basis": "unknown"}, self.body),
            (self.dove, self.rev, {**self.body, "literary_body_identity": {
                **self.body["literary_body_identity"], "raw_sha256": "0" * 64}}),
        ):
            with self.subTest(left=left["legal_basis"], right=right["legal_basis"]):
                a, b = Mock(), Mock()
                with self.assertRaises(ValueError):
                    target.build_pinned_pair(left, right, body, dove_fetcher=a, garin_fetcher=b)
                a.assert_not_called()
                b.assert_not_called()

    def test_failed_left_replay_prevents_right_fetch(self):
        a, b = Mock(return_value={}), Mock()
        with self.assertRaisesRegex(ValueError, "source inventory"):
            target.build_pinned_pair(self.dove, self.rev, self.body,
                                     dove_fetcher=a, garin_fetcher=b)
        a.assert_called_once()
        b.assert_not_called()

    def test_unverified_receipt_prevents_analysis(self):
        with patch.object(target.dove.freeze, "replay_manifest", return_value={}), \
                patch.object(target, "_assemble") as assemble:
            b = Mock()
            with self.assertRaisesRegex(ValueError, "replay evidence drift"):
                target.build_pinned_pair(self.dove, self.rev, self.body, garin_fetcher=b)
            b.assert_not_called()
            assemble.assert_not_called()


if __name__ == "__main__":
    unittest.main()
