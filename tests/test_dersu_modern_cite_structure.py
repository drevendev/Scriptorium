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


    def test_literal_note_list_candidates_match_exact_chapter_groups(self):
        source = ("Text<ref group='PRIVATE_GROUP'>PRIVATE_TEXT</ref><ref>default</ref>\n"
                  "== Примечания автора ==\n{{примечания}}\n"
                  "== Примечания издательства ==\n{{Примечания|group=PRIVATE_GROUP}}\n"
                  "{{Примечания|group=other}}\n")
        old = scan(source)
        result = scan(source, template_candidates=True)
        counts = result.pop("note_list_template_candidates")
        self.assertEqual(result, old)
        self.assertEqual(counts["standalone_template_candidates"], 3)
        self.assertEqual(counts["missing_literal_list_groups_with_candidate"], 2)
        self.assertEqual(counts["missing_literal_list_groups_without_candidate"], 0)
        self.assertEqual(counts["candidate_groups_without_literal_ref"], 1)
        self.assertEqual(counts["author_heading_candidates"], 1)
        self.assertEqual(counts["publisher_heading_candidates"], 2)
        self.assertNotIn("PRIVATE", json.dumps(counts))

    def test_template_candidate_negative_scope_and_shape(self):
        source = ("Text<ref group='g'>x\n{{Примечания|group=g}}\n</ref>\n"
                  "<!--\n{{Примечания|group=g}}\n-->\n"
                  "<nowiki>\n{{Примечания|group=g}}\n</nowiki>\n"
                  "{{wrapper|\n{{Примечания|group=g}}\n}}\n"
                  "{{Примечания|group=g|3}}\n"
                  "{{Примечания|group=g<!--hidden-->}}\n"
                  "{{Примечания|group={{dynamic}}}}\n"
                  "{{Примечания|group=G}}\n")
        counts = scan(source, template_candidates=True)["note_list_template_candidates"]
        self.assertEqual(counts["standalone_template_candidates"], 1)
        self.assertEqual(counts["unsupported_candidate_lines"], 3)
        self.assertEqual(counts["nested_or_uncertain_candidate_lines"], 1)
        self.assertEqual(counts["missing_literal_list_groups_with_candidate"], 0)
        self.assertEqual(counts["missing_literal_list_groups_without_candidate"], 1)
        self.assertEqual(counts["candidate_groups_without_literal_ref"], 1)

    def test_duplicate_and_conflicting_heading_candidates(self):
        source = ("<ref group=g>x</ref>\n== Примечания автора ==\n"
                  "{{Примечания|group=g}}\n== Примечания издательства ==\n"
                  "{{Примечания|group=g}}\n")
        counts = scan(source, template_candidates=True)["note_list_template_candidates"]
        self.assertEqual(counts["missing_literal_list_groups_with_candidate"], 1)
        self.assertEqual(counts["groups_with_multiple_candidate_lists"], 1)
        self.assertEqual(counts["groups_with_conflicting_candidate_heading_labels"], 1)
        self.assertEqual(counts["distinct_candidate_groups_including_default"], 1)

    def test_unknown_brace_balance_does_not_match(self):
        source = "<ref>x</ref>\n{{{dynamic}}}\n{{Примечания}}\n"
        counts = scan(source, template_candidates=True)["note_list_template_candidates"]
        self.assertTrue(counts["lexical_brace_balance_uncertain"])
        self.assertEqual(counts["nested_or_uncertain_candidate_lines"], 1)
        self.assertEqual(counts["missing_literal_list_groups_without_candidate"], 1)

    def test_template_audit_is_separate_and_retains_holds(self):
        source = "<ref>x</ref>\n{{Примечания}}"
        row = {"ordinal": 1, "revision_id": 101, "title": "a",
               "mediawiki_sha1": hashlib.sha1(source.encode()).hexdigest()}
        with patch("scriptorium.dersu_modern_cite_structure.load_receipt", return_value=[{}, row]):
            result = audit(b"fixture", fetcher=lambda _: {"a": source}, template_candidates=True)
        self.assertEqual(result["profile"], "scriptorium-dersu-note-list-candidates-v1")
        self.assertEqual(result["chapters"][0]["counts"]["note_list_template_candidates"]
                         ["missing_literal_list_groups_with_candidate"], 1)
        self.assertEqual(result["rendered_scope"], "NOT_RUN")
        self.assertEqual(result["author_editor_attribution"], "UNVERIFIED")
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertFalse(result["corpus_admitted"])


    def test_quoted_group_candidate_preserves_v1_and_exact_inner_spelling(self):
        source = ("<ref group='PRIVATE.'>PRIVATE_TEXT</ref><ref>default</ref>\n"
                  "=== Примечания автора ===\n{{примечания}}\n"
                  "=== Примечания издательства и редактора ===\n"
                  '{{примечания|group="PRIVATE."}}\n')
        old = scan(source, template_candidates=True)
        result = scan(source, quoted_group_candidates=True)
        counts = result["note_list_template_candidates"].pop("quoted_group_candidates")
        self.assertEqual(result, old)
        self.assertEqual(counts["standalone_candidates"], 1)
        self.assertEqual(counts["previously_unmatched_groups_with_candidate"], 1)
        self.assertEqual(counts["remaining_unmatched_groups"], 0)
        self.assertEqual(counts["mixed_heading_candidates"], 1)
        self.assertNotIn("PRIVATE", json.dumps(counts))

    def test_quoted_group_candidate_refuses_other_shapes(self):
        source = ("<ref group='a.'>x</ref>\n"
                  '{{Примечания|group="A."}}\n'
                  '{{Примечания|group="a"}}\n'
                  "{{Примечания|group='a.'}}\n"
                  '{{Примечания|group="a."|title=x}}\n'
                  '{{Примечания|group="a."<!--hidden-->}}\n'
                  '{{Примечания|group="{{dynamic}}."}}\n'
                  '<nowiki>{{Примечания|group="a."}}</nowiki>\n'
                  '<!--\n{{Примечания|group="a."}}\n-->\n'
                  '<ref>\n{{Примечания|group="a."}}\n</ref>\n'
                  '{{wrapper|\n{{Примечания|group="a."}}\n}}\n')
        counts = scan(source, quoted_group_candidates=True)["note_list_template_candidates"]
        quoted = counts["quoted_group_candidates"]
        self.assertEqual(quoted["standalone_candidates"], 1)
        self.assertEqual(quoted["groups_without_literal_ref"], 1)
        self.assertEqual(quoted["previously_unmatched_groups_with_candidate"], 0)
        self.assertEqual(quoted["remaining_unmatched_groups"], 2)

    def test_quoted_group_candidate_duplicates_and_uncertain_context(self):
        source = ('<ref group="a.">x</ref>\n'
                  '{{Примечания|group="a."}}\n{{Примечания|group="a."}}\n'
                  '{{{uncertain}}}\n{{Примечания|group="a."}}\n')
        counts = scan(source, quoted_group_candidates=True)["note_list_template_candidates"]
        self.assertTrue(counts["lexical_brace_balance_uncertain"])
        self.assertEqual(counts["nested_or_uncertain_candidate_lines"], 1)
        quoted = counts["quoted_group_candidates"]
        self.assertEqual(quoted["standalone_candidates"], 2)
        self.assertEqual(quoted["distinct_groups"], 1)
        self.assertEqual(quoted["groups_with_multiple_quoted_candidates"], 1)
        self.assertEqual(quoted["previously_unmatched_groups_with_candidate"], 1)

    def test_quoted_group_audit_keeps_scientific_holds(self):
        source = '<ref group="a.">x</ref>\n{{Примечания|group="a."}}'
        row = {"ordinal": 1, "revision_id": 101, "title": "a",
               "mediawiki_sha1": hashlib.sha1(source.encode()).hexdigest()}
        with patch("scriptorium.dersu_modern_cite_structure.load_receipt", return_value=[{}, row]):
            result = audit(b"fixture", fetcher=lambda _: {"a": source}, quoted_group_candidates=True)
        self.assertEqual(result["profile"], "scriptorium-dersu-note-list-candidates-v2")
        self.assertEqual(result["chapters"][0]["counts"]["note_list_template_candidates"]
                         ["quoted_group_candidates"]["previously_unmatched_groups_with_candidate"], 1)
        self.assertEqual(result["rendered_scope"], "NOT_RUN")
        self.assertEqual(result["editorial_rights"], "UNVERIFIED")
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertFalse(result["corpus_admitted"])
