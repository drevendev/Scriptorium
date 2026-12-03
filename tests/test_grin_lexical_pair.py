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
