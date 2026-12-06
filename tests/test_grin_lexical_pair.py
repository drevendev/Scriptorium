"""No-network positive/negative regressions for the pinned Grin lexical bridge."""
import hashlib
import json
import unittest
from unittest.mock import patch

from scriptorium import grin_lexical_pair as target


def identity(text):
    raw = text.encode("utf-8")
    return {
        "character_count_including_spaces": len(text),
        "utf8_byte_count": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "normalized_sha256": hashlib.sha256(raw).hexdigest(),
    }


class GrinLexicalPairTests(unittest.TestCase):
    def setUp(self):
        self.road = "кот " * 8 + "ёж " * 4
        self.waves = "ветер " * 7 + "кот " * 2
        self.a = identity(self.road)
        self.b = identity(self.waves)

    def test_verified_bodies_emit_source_free_extension(self):
        result = target._assemble(self.road, self.waves, self.a, self.b)
        self.assertEqual(result["schema_version"], target.SCHEMA)
        self.assertEqual(result["status"], "FROZEN_PUBLIC_DOMAIN_PAIR_DIAGNOSTIC")
        self.assertFalse(result["source_text_included"])
        self.assertFalse(result["m2_parity_admissible"])
        self.assertEqual(result["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        self.assertFalse(result["lexical_contrast"]["public_release_ready"])
        self.assertEqual(result["lexical_contrast"]["status"], "COMPARABLE")
        source_free = json.dumps(result, ensure_ascii=False)
        for secret in ("ёж", "кот", "ветер"):
            self.assertNotIn(secret, source_free)
        self.assertEqual(result["source_evidence"]["left"]["normalized_sha256"],
                         self.a["normalized_sha256"])

    def test_richness_is_opt_in_and_preserves_original_report(self):
        road = "кот " * 120
        waves = "ветер " * 60 + "ёж " * 60
        a, b = identity(road), identity(waves)
        baseline = target._assemble(road, waves, a, b)
        enriched = target._assemble(road, waves, a, b, include_richness=True)
        sidecar = enriched.pop("equal_token_richness")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.RICHNESS_SCHEMA)
        self.assertFalse(sidecar["source_text_included"])
        self.assertFalse(sidecar["per_form_data_included"])
        self.assertFalse(sidecar["m2_parity_admissible"])
        self.assertEqual(sidecar["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        self.assertEqual(sidecar["source_evidence"]["left"]["edition_id"], target.ROAD_EDITION)
        self.assertEqual(sidecar["source_evidence"]["right"]["raw_sha256"], b["raw_sha256"])
        report = sidecar["lexical_richness"]
        self.assertFalse(report["public_release_ready"])
        self.assertEqual(report["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(report["rows"][0]["left_expected_distinct_forms"], 1)
        self.assertEqual(report["rows"][0]["right_expected_distinct_forms"], 2)
        self.assertEqual(report["rows"][0]["right_minus_left_expected_forms"], 1)
        self.assertIsNone(report["rows"][1]["right_minus_left_expected_forms"])
        for word in ("кот", "ветер", "ёж"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))

    def test_richness_rejects_witness_or_profile_drift(self):
        real = target.build_richness(self.road, self.waves)
        for side, field, value in (("left", "word_tokens", 999),
                                   ("right", "distinct_forms", 999),
                                   ("right", "normalized_sha256", "0" * 64)):
            altered = {**real, side: {**real[side], field: value}}
            with patch.object(target, "build_richness", return_value=altered):
                with self.assertRaisesRegex(ValueError, "witness differs"):
                    target._assemble(self.road, self.waves, self.a, self.b,
                                     include_richness=True)
        with patch.object(target, "build_richness",
                          return_value={**real, "vocabulary_profile": "wrong"}):
            with self.assertRaisesRegex(ValueError, "profile differs"):
                target._assemble(self.road, self.waves, self.a, self.b,
                                 include_richness=True)

    def test_contiguous_windows_preserve_baseline_and_bind_witnesses(self):
        road = "кот " * 1001
        waves = "ветер ёж " * 501
        a, b = identity(road), identity(waves)
        baseline = target._assemble(road, waves, a, b, include_richness=True)
        enriched = target._assemble(road, waves, a, b, include_richness=True,
                                    include_windows=True)
        sidecar = enriched.pop("contiguous_lexical_windows")
        self.assertEqual(enriched, baseline)
        self.assertEqual(sidecar["schema_version"], target.WINDOWS_SCHEMA)
        self.assertEqual(sidecar["source_evidence"], baseline["equal_token_richness"]["source_evidence"])
        for flag in ("source_text_included", "per_form_data_included",
                     "per_window_data_included", "m2_parity_admissible"):
            self.assertFalse(sidecar[flag])
        self.assertEqual(sidecar["public_reader_release"], "REQUIRES_SEPARATE_REVIEW")
        report = sidecar["lexical_windows"]
        self.assertEqual(report["left"]["summary"]["window_count"], 2)
        self.assertEqual(report["left"]["summary"]["sum_distinct_forms"], 2)
        self.assertEqual(report["right"]["summary"]["window_count"], 3)
        self.assertEqual(report["right"]["summary"]["sum_distinct_forms"], 6)
        self.assertEqual(report["right_minus_left_mean_forms"], 1)
        for word in ("кот", "ветер", "ёж"):
            self.assertNotIn(word, json.dumps(sidecar, ensure_ascii=False))
        windows_only = target._assemble(road, waves, a, b, include_windows=True)
        self.assertEqual(windows_only.pop("contiguous_lexical_windows"), sidecar)
        self.assertEqual(windows_only, target._assemble(road, waves, a, b))

    def test_windows_reject_drift_and_preserve_missingness(self):
        real = target.build_windows(self.road, self.waves)
        result = target._assemble(self.road, self.waves, self.a, self.b,
                                  include_windows=True)["contiguous_lexical_windows"]
        for side in ("left", "right"):
            summary = result["lexical_windows"][side]["summary"]
            self.assertEqual(summary["status"], "INSUFFICIENT_TOKENS")
            self.assertEqual(summary["window_count"], 0)
            self.assertIsNone(summary["mean_distinct_forms"])
        self.assertIsNone(result["lexical_windows"]["right_minus_left_mean_forms"])
        for side, field, value in (("left", "word_tokens", 999),
                                   ("right", "distinct_forms", 999),
                                   ("right", "normalized_sha256", "0" * 64),
                                   ("left", "characters_including_spaces", 999),
                                   ("right", "meets_300000_character_floor", True)):
            altered = {**real, side: {**real[side], field: value}}
            with self.subTest(side=side, field=field), patch.object(
                    target, "build_windows", return_value=altered):
                with self.assertRaisesRegex(ValueError, "windows witness differs"):
                    target._assemble(self.road, self.waves, self.a, self.b,
                                     include_windows=True)
        for field in ("normalization_profile", "vocabulary_profile"):
            with patch.object(target, "build_windows", return_value={**real, field: "wrong"}):
                with self.assertRaisesRegex(ValueError, "windows profile differs"):
                    target._assemble(self.road, self.waves, self.a, self.b,
                                     include_windows=True)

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
        common = ["--road-revision", "r.json", "--road-body", "b.json",
                    "--waves-source", "w.json", "--waves-body", "wb.json",
                    "--output", "contrast.json"]
        with patch.object(target, "build_pinned_pair") as build:
            with self.assertRaises(SystemExit) as exc:
                target.main(common + ["--window-dispersion"])
            self.assertEqual(exc.exception.code, 2)
            build.assert_not_called()

    def test_windows_alias_refused_before_replay(self):
        common = ["--road-revision", "r.json", "--road-body", "b.json",
                  "--waves-source", "w.json", "--waves-body", "wb.json",
                  "--output", "contrast.json"]
        for extra in (["--windows-output", "./contrast.json"],
                      ["--richness-output", "r-rich.json", "--windows-output", "./r-rich.json"],
                      ["--html-output", "r.html", "--windows-output", "./r.html"]):
            with self.subTest(extra=extra), patch.object(target, "build_pinned_pair") as build:
                with self.assertRaises(SystemExit) as exc:
                    target.main(common + extra)
                self.assertEqual(exc.exception.code, 2)
                build.assert_not_called()

    def test_modified_body_or_claimed_digest_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "identity drift"):
            target._assemble(self.road + "!", self.waves, self.a, self.b)
        with self.assertRaisesRegex(ValueError, "not comparable"):
            target._assemble(self.road, self.waves,
                             {**self.a, "normalized_sha256": "0" * 64}, self.b)
        with self.assertRaisesRegex(ValueError, "identity drift"):
            target._assemble(self.road, self.waves,
                             {**self.a, "utf8_byte_count": 1}, self.b)

    def test_identical_books_are_not_reported_as_two_book_contrast(self):
        with self.assertRaisesRegex(ValueError, "not comparable"):
            target._assemble(self.road, self.road, self.a, self.a)

    def test_unverified_rights_fail_before_network(self):
        with (patch.object(target.road_diagnostic, "_validate_pins"),
              patch.object(target.waves, "validate_manifest"),
              patch.object(target.road, "replay_body_manifest") as road_network,
              patch.object(target.waves, "replay_manifest") as waves_network):
            with self.assertRaisesRegex(ValueError, "rights"):
                target.build_pinned_pair({"legal_basis": "not_checked"}, {},
                                         {"legal_basis": "public_domain_original_russian_work_with_wikisource_reuse_terms"},
                                         {"corpus_admission": {"general_calibration_profile_admissible": True}})
            road_network.assert_not_called()
            waves_network.assert_not_called()


if __name__ == "__main__":
    unittest.main()
