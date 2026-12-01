"""Synthetic tests for the pinned inline-scope diagnostic."""
from hashlib import sha1, sha256
import json
import unittest
from unittest.mock import patch

from scriptorium import humiliated_diagnostic as diag
from scriptorium import humiliated_inline_audit as audit
from test_humiliated_diagnostic import _wikitext


class InlineAuditTests(unittest.TestCase):
    def test_nested_tags_and_commentary_scope(self):
        raw = _wikitext().replace(
            "Читатель слышит историю",
            "<u>Читатель <sup>12</sup> историю</u><sup> </sup>",
            1,
        ).replace("Буданова. ", "<sup>900</sup> Буданова. ", 1)
        canonical = diag.extract_literary_body(raw)
        rows = audit._inventory(raw, canonical)
        self.assertEqual(rows, [
            {"section_ordinal": 3, "tag": "sup", "structural_class": "DECIMAL",
             "occurrences": 1, "retained_characters": 2},
            {"section_ordinal": 3, "tag": "sup", "structural_class": "EMPTY_OR_SPACE",
             "occurrences": 1, "retained_characters": 1},
            {"section_ordinal": 3, "tag": "u", "structural_class": "MIXED",
             "occurrences": 1, "retained_characters": len("Читатель 12 историю")},
        ])
        self.assertNotIn("Читатель", json.dumps(rows, ensure_ascii=False))
        self.assertNotIn("900", json.dumps(rows))

    def test_no_tags_and_projection_drift(self):
        raw = _wikitext()
        canonical = diag.extract_literary_body(raw)
        self.assertEqual(audit._inventory(raw, canonical), [])
        with self.assertRaisesRegex(ValueError, "projection differs"):
            audit._inventory(raw, canonical + "x")

    def test_cross_chapter_formatting_is_not_silently_attributed(self):
        raw = _wikitext().replace("Читатель", "<sup>Читатель", 1)
        raw = raw.replace("=== Глава II ===\n", "=== Глава II ===\n</sup>", 1)
        canonical = diag.extract_literary_body(raw)
        with self.assertRaisesRegex(ValueError, "cross-section"):
            audit._inventory(raw, canonical)

    def test_actual_raw_digest_required_before_extraction(self):
        raw = _wikitext()
        data = {
            "title": diag.TITLE, "revision_id": diag.REVISION_ID,
            "page_id": 1016220, "revision_timestamp": "2025-08-29T08:05:37Z",
            "mediawiki_sha1": audit._SHA1, "wikitext_sha256": audit._RAW,
            "wikitext_character_count": len(raw), "wikitext_utf8_byte_count": len(raw.encode()),
            "wikitext": raw,
        }
        with patch.object(diag, "extract_literary_body") as extractor:
            with self.assertRaisesRegex(ValueError, "source pin mismatch"):
                audit.build_audit(fetcher=lambda **_: data)
            extractor.assert_not_called()

    def test_valid_raw_pins_do_not_waive_body_pin(self):
        raw = _wikitext()
        encoded = raw.encode()
        sha1_value, sha256_value = sha1(encoded).hexdigest(), sha256(encoded).hexdigest()
        data = {
            "title": diag.TITLE, "revision_id": diag.REVISION_ID,
            "page_id": 1016220, "revision_timestamp": "2025-08-29T08:05:37Z",
            "mediawiki_sha1": sha1_value, "wikitext_sha256": sha256_value,
            "wikitext_character_count": len(raw), "wikitext_utf8_byte_count": len(encoded),
            "wikitext": raw,
        }
        with patch.object(audit, "_SHA1", sha1_value), patch.object(audit, "_RAW", sha256_value):
            with self.assertRaisesRegex(ValueError, "body pin mismatch"):
                audit.build_audit(fetcher=lambda **_: data)


if __name__ == "__main__":
    unittest.main()
