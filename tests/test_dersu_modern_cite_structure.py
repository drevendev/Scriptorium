import hashlib
import json
import unittest
from unittest.mock import patch

from scriptorium.dersu_modern_cite_structure import audit, scan


class CiteStructureTests(unittest.TestCase):
    def test_grouped_definition_use_and_heading(self):
        source = ("Text<ref group='PRIVATE_GROUP' name='PRIVATE_NAME'>PRIVATE_TEXT</ref>"
                  "<ref name='PRIVATE_NAME' group='PRIVATE_GROUP'/>"
                  "<ref>default</ref>\n== Примечания автора ==\n"
                  "<references group='PRIVATE_GROUP'/>\n== Other ==\n<references/>")
        row = scan(source)
        self.assertEqual(row["ref_definitions"], 2)
        self.assertEqual(row["ref_uses"], 1)
        self.assertEqual(row["grouped_refs"], 2)
        self.assertEqual(row["default_refs"], 1)
        self.assertEqual(row["author_heading_lists"], 1)
        self.assertEqual(row["other_heading_lists"], 1)
        self.assertEqual(row["named_uses_without_literal_definition"], 0)
        self.assertEqual(row["ref_groups_without_literal_list"], 0)
        self.assertNotIn("PRIVATE", json.dumps(row))

    def test_comments_opaque_and_note_headings(self):
        row = scan("<!-- <ref> --> <nowiki><ref/></nowiki>"
                   "<ref>\n== Примечания автора ==\n</ref>\n<references/>")
        self.assertEqual(row["comments"], 1)
        self.assertEqual(row["opaque_regions"], 1)
        self.assertEqual(row["ref_definitions"], 1)
        self.assertEqual(row["author_heading_lists"], 0)
        self.assertEqual(row["other_heading_lists"], 1)

    def test_group_identity_and_duplicate_definitions(self):
        row = scan("<ref name='a'>x</ref><ref name='a'>y</ref>"
                   "<ref name='a' group='g'/><references group='g'/>")
        self.assertEqual(row["duplicate_named_definition_keys"], 1)
        self.assertEqual(row["named_uses_without_literal_definition"], 1)
        self.assertEqual(row["ref_groups_without_literal_list"], 1)

    def test_paired_list(self):
        row = scan("<ref group='a' name='n'/>\n== Примечания издательства ==\n"
                   "<references group='a'><ref group='a' name='n'>x</ref></references>")
        self.assertEqual(row["definitions_inside_list"], 1)
        self.assertEqual(row["publisher_heading_lists"], 1)
        self.assertEqual(row["named_uses_without_literal_definition"], 0)

    def test_refusals(self):
        for source in ("<ref>", "</ref>", "<ref><ref>x</ref></ref>",
                       "<ref/>", "<ref group='a' group='b'>x</ref>",
                       "<ref name='a' follow='b'>x</ref>", "<!--",
                       "<nowiki>", "<references><ref group='x'>x</ref></references>",
                       "<references><references/></references>", "<ref name='a"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                scan(source)

    def test_audit_identity_and_refused_chapter(self):
        sources = {"a": "<ref>x</ref>", "b": "<ref>PRIVATE_SENTINEL"}
        rows = [{"ordinal": i, "revision_id": i+100, "title": k,
                 "mediawiki_sha1": hashlib.sha1(v.encode()).hexdigest()}
                for i, (k, v) in enumerate(sources.items(), 1)]
        with patch("scriptorium.dersu_modern_cite_structure.load_receipt", return_value=[{}, *rows]):
            result = audit(b"fixture", fetcher=lambda _: sources)
            self.assertEqual(result["parsed_chapters"], 1)
            self.assertEqual(result["chapters"][1]["reason"], "UNCLOSED_CITE")
            self.assertNotIn("counts", result["chapters"][1])
            self.assertEqual(result["size_threshold"], "NOT_RUN")
            self.assertFalse(result["corpus_admitted"])
            self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))
            with self.assertRaisesRegex(ValueError, "pinned cite inventory refused"):
                audit(b"fixture", fetcher=lambda _: {**sources, "a": "changed"})
