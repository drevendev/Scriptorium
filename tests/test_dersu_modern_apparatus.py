import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scriptorium.dersu_modern_apparatus import audit, describe

MANIFEST = Path(__file__).resolve().parents[1] / "corpus/dersu-modern-source-revisions.json"


def identity(text, ordinal=1):
    return {"ordinal": ordinal, "revision_id": 123 + ordinal,
            "title": f"synthetic-{ordinal}",
            "mediawiki_sha1": hashlib.sha1(text.encode("utf-8")).hexdigest()}


class DersuApparatusTests(unittest.TestCase):
    def test_literal_inventory_and_privacy(self):
        source = ("== Примечания автора ==\n"
                  "<ref group='a'>PRIVATE_SENTINEL</ref><ref name='a'/>\n"
                  "=== Примечания издательства и редактора ===\n"
                  "{{unknown|PRIVATE_SENTINEL}}<references group='a'/>\n"
                  "<!-- <ref> -->")
        row = describe(identity(source), source)
        self.assertEqual(row["literal_heading_count"], 2)
        self.assertEqual(row["author_note_heading"], 1)
        self.assertEqual(row["publisher_editor_note_heading"], 1)
        self.assertEqual(row["publisher_note_heading"], 0)
        self.assertEqual(row["ref_start_or_self_closing_tokens"], 3)
        self.assertEqual(row["ref_self_closing_tokens"], 1)
        self.assertEqual(row["ref_group_attribute_tokens"], 1)
        self.assertEqual(row["ref_end_tokens"], 1)
        self.assertEqual(row["references_start_tokens"], 1)
        self.assertEqual(row["template_open_delimiters"], 1)
        self.assertEqual(row["comment_open_delimiters"], 1)
        self.assertEqual(row["raw_codepoints"], len(source))
        self.assertEqual(row["raw_utf8_bytes"], len(source.encode("utf-8")))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(row))

    def test_heading_variants_are_not_guessed(self):
        source = "== Примечания ==\n== Примечания издательства ==\n== Other ==\n"
        row = describe(identity(source), source)
        self.assertEqual(row["literal_heading_count"], 3)
        self.assertEqual(row["generic_note_heading"], 1)
        self.assertEqual(row["publisher_note_heading"], 1)
        self.assertEqual(row["author_note_heading"], 0)

    def test_digest_refusal(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            describe(identity("original"), "changed")

    def test_inventory_order_and_holds(self):
        source = "PRIVATE_SENTINEL"
        rows = [identity(source, i) for i in range(31)]
        with patch("scriptorium.dersu_modern_apparatus.load_receipt", return_value=rows):
            def fetcher(requested):
                self.assertEqual(requested, rows[1:])
                return {row["title"]: source for row in reversed(requested)}
            result = audit(b"synthetic", fetcher=fetcher)
        self.assertEqual(result["verified_raw_chapters"], 30)
        self.assertEqual([r["ordinal"] for r in result["chapters"]], list(range(1, 31)))
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertEqual(result["editorial_rights"], "UNVERIFIED")
        self.assertFalse(result["corpus_admitted"])
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))

    def test_exact_receipt_and_source_refusal(self):
        raw = MANIFEST.read_bytes()
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            audit(raw + b" ", fetcher=lambda _: self.fail("unexpected fetch"))
        for case in ("missing", "extra", "modified", "provider"):
            with self.subTest(case=case):
                def fetcher(rows):
                    result = {row["title"]: "PRIVATE_SENTINEL" for row in rows}
                    if case == "missing":
                        result.pop(rows[0]["title"])
                    elif case == "extra":
                        result["extra"] = "PRIVATE_SENTINEL"
                    elif case == "provider":
                        raise ValueError("PRIVATE_SENTINEL")
                    return result
                with self.assertRaises(ValueError) as caught:
                    audit(raw, fetcher=fetcher)
                self.assertNotIn("PRIVATE_SENTINEL", str(caught.exception))
