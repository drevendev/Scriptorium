"""Source-free controls for exact comparable note-wrapper text."""
import json
import unittest

from scriptorium.dersu_modern_cite_structure import scan
from scriptorium.dersu_rendered_cite_inventory import (
    compare_graph, compare_group_membership, compare_payloads, payload_report, markup_report, raw_markup_features, formatted_literal_payload, formatting_report, residual_report, shape_report, link_shape, raw_delimiter_shape,
)


def fixture(first="Alpha  sentinel.", second="Beta sentinel."):
    return ('<div><sup class="reference" id="cite_ref-1"><a href="#cite_note-1">[1]</a></sup>'
            '<sup class="reference" id="cite_ref-2"><a href="#cite_note-1">[1]</a></sup>'
            '<sup class="reference" id="cite_ref-3"><a href="#cite_note-2">[ed. 1]</a></sup>'
            '<ol class="references"><li id="cite_note-1"><a href="#cite_ref-1">a</a>'
            '<a href="#cite_ref-2">b</a><span class="reference-text">' + first + '</span></li></ol>'
            '<ol class="references"><li id="cite_note-2"><a href="#cite_ref-3">c</a>'
            '<span class="reference-text">' + second + '</span></li></ol></div>')


SOURCE = ('<!-- <ref>ignored</ref> --><nowiki><ref>ignored</ref></nowiki>'
          '<ref name="a">Alpha sentinel.</ref><ref name="a"/>'
          '<ref group="ed.">Beta sentinel.</ref>')


def compare(html, source=SOURCE, *, markup=None, formatted=False, residual=None, shapes=None):
    groups, payloads = {}, []
    counts = scan(source, group_inventory=groups, payload_inventory=payloads)
    graph = compare_graph(html, counts)
    return compare_payloads(html, payloads, compare_group_membership(html, groups, graph), markup=markup, formatted=formatted, residual=residual, shapes=shapes)


class PayloadSubsetTest(unittest.TestCase):
    def test_literal_collection_is_opt_in_and_counts_unchanged(self):
        payloads = []
        self.assertEqual(scan(SOURCE, payload_inventory=payloads), scan(SOURCE))
        self.assertEqual(payloads, [("", "Alpha sentinel."), ("ed.", "Beta sentinel.")])
        untouched = []
        with self.assertRaises(ValueError):
            scan(SOURCE + "<ref>", payload_inventory=untouched)
        self.assertEqual(untouched, [])

    def test_whitespace_and_repeated_marker(self):
        row = compare(fixture())
        self.assertEqual(row["unique_comparable_pairs"], 2)
        self.assertEqual(row["literal_comparable"], 2)
        self.assertEqual(row["rendered_comparable"], 2)
        self.assertEqual(row["individual_note_identity"], "NOT_VERIFIED")
        report = payload_report([{"payload_graph": row}])
        for private in ("sentinel", "ed.", "cite_note-"):
            self.assertNotIn(private, json.dumps(report))
        self.assertFalse(report["corpus_admitted"])

    def test_swapped_payloads_across_groups_do_not_match(self):
        row = compare(fixture("Beta sentinel.", "Alpha sentinel."))
        self.assertEqual(row["unique_comparable_pairs"], 0)
        self.assertEqual(row["literal_without_equal_comparable_wrapper"], 2)
        self.assertEqual(compare(fixture().replace("[ed. 1]", "[other 1]"))["status"],
                         "GROUP_GATE_NOT_QUALIFIED")

    def test_markup_hidden_duplicate_and_missing_wrapper_remain_unknown(self):
        for html in (
            fixture("<i>Alpha sentinel.</i>"),
            fixture().replace('class="reference-text"', 'class="reference-text" hidden', 1),
            fixture().replace('class="reference-text"', 'class="reference-text" style="display:none"', 1),
            fixture().replace('class="reference-text"', 'class="other"', 1),
            fixture().replace('Alpha  sentinel.</span>', 'Alpha sentinel.</span><span class="reference-text">Alpha sentinel.</span>', 1),
        ):
            with self.subTest():
                row = compare(html)
                self.assertEqual(row["unique_comparable_pairs"], 1)
                self.assertEqual(row["rendered_comparable"], 1)
                self.assertEqual(row["literal_without_equal_comparable_wrapper"], 1)
        row = compare(fixture(), SOURCE.replace("Alpha sentinel.", "''Alpha sentinel.''"))
        self.assertEqual(row["literal_unsupported"], 1)
        self.assertEqual(row["unique_comparable_pairs"], 1)

    def test_duplicate_comparable_payloads_in_one_group_are_ambiguous(self):
        html = fixture("same", "same").replace("[ed. 1]", "[2]").replace(
            '</li></ol><ol class="references"><li', '</li><li')
        source = SOURCE.replace(' group="ed."', '').replace(
            "Alpha sentinel.", "same").replace("Beta sentinel.", "same")
        row = compare(html, source)
        self.assertEqual(row["unique_comparable_pairs"], 0)
        self.assertEqual(row["ambiguous_literal_definitions"], 2)

    def test_empty_and_unbound_control(self):
        row = compare("<div></div>", "")
        self.assertEqual(row["status"], "EMPTY_CONTROL")
        self.assertEqual(row["unique_comparable_pairs"], 0)
        self.assertEqual(compare(fixture() + '<span class="reference-text">extra</span>')["status"],
                         "WRAPPER_STRUCTURE_NOT_QUALIFIED")

    def test_markup_flags_partition_and_preserve_earlier_result(self):
        source = SOURCE.replace("Alpha sentinel.", "''[[Alpha sentinel.]]''")
        html = fixture("<i><a>Alpha sentinel.</a></i>")
        markup = {}
        row = compare(html, source, markup=markup)
        self.assertEqual(row, compare(html, source))
        self.assertEqual(markup["raw_flag_combinations"], {"APOSTROPHE_PAIR+BRACKET": 1})
        self.assertEqual(markup["rendered_flag_combinations"], {"FORMATTING_CHILD+LINK_CHILD": 1})
        self.assertEqual(markup["raw_refusals"], row["literal_unsupported"])
        self.assertEqual(markup["rendered_refusals"], row["rendered_wrapper_unsupported"])
        report = markup_report([{"payload_graph": row, "markup": markup}])
        for private in ("sentinel", "ed.", "cite_note-"):
            self.assertNotIn(private, json.dumps(report))
        self.assertFalse(report["corpus_admitted"])

    def test_markup_flags_are_lexical_and_fixed(self):
        self.assertEqual(raw_markup_features("{{x|y}} & <z> [q] ''"),
                         {"BRACE", "PIPE", "AMPERSAND", "ANGLE", "BRACKET", "APOSTROPHE_PAIR"})
        self.assertEqual(raw_markup_features(" \t\n"), {"EMPTY"})
        self.assertEqual(raw_markup_features("ordinary text"), set())
        markup = {}
        compare(fixture("<!-- private --><u>Alpha sentinel.</u>").replace(
            'class="reference-text"', 'class="reference-text" style="color:red"', 1),
            markup=markup)
        self.assertEqual(markup["rendered_flag_combinations"],
                         {"COMMENT+FORMATTING_CHILD+WRAPPER_STYLE": 1})

    def test_markup_empty_missing_and_failed_gate(self):
        markup = {}
        compare(fixture().replace('class="reference-text"', 'class="other"', 1), markup=markup)
        self.assertEqual(markup["rendered_flag_combinations"], {"MISSING_OR_MULTIPLE_WRAPPERS": 1})
        markup = {}
        compare("<div></div>", "", markup=markup)
        self.assertEqual(markup["raw_refusals"], 0)
        self.assertEqual(markup["rendered_refusals"], 0)
        markup = {}
        compare(fixture().replace("[ed. 1]", "[other 1]"), markup=markup)
        self.assertEqual(markup, {})


    def test_simple_formatting_projection_is_opt_in(self):
        source = SOURCE.replace("Alpha sentinel.", "''Alpha'' '''sentinel.'''")
        html = fixture("<i>Alpha</i> <b>sentinel.</b>")
        before = compare(html, source)
        after = compare(html, source, formatted=True)
        self.assertEqual(before["unique_comparable_pairs"], 1)
        self.assertEqual(after["unique_comparable_pairs"], 2)
        self.assertEqual(before, compare(html, source))
        report = formatting_report([{"payload_graph": before, "formatted_payload_graph": after}])
        self.assertNotIn("sentinel", json.dumps(report))
        self.assertFalse(report["corpus_admitted"])

    def test_raw_formatting_refusals(self):
        for value in ("''open", "''a'''", "'''''a'''''", "''a\nb''",
                      "''a {{x}}''", "'' ''", "''a [[x]]''", "''a'''''b'''"):
            with self.subTest(value=value):
                self.assertIsNone(formatted_literal_payload(value))
        self.assertEqual(formatted_literal_payload("''a'' b's '''c'''"), "a b's c")
        self.assertEqual(formatted_literal_payload("a''b''c"), "abc")

    def test_rendered_formatting_refuses_attributes_and_other_children(self):
        source = SOURCE.replace("Alpha sentinel.", "''Alpha sentinel.''")
        for value in ('<i hidden>Alpha sentinel.</i>', '<i style="display:none">Alpha sentinel.</i>',
                      '<i class="unknown">Alpha sentinel.</i>', '<a>Alpha sentinel.</a>',
                      '<i>Alpha<!--x--> sentinel.</i>', '<i>Alpha<br> sentinel.</i>'):
            with self.subTest(value=value):
                row = compare(fixture(value), source, formatted=True)
                self.assertEqual(row["unique_comparable_pairs"], 1)

    def test_expanded_comparable_pool_preserves_duplicate_ambiguity(self):
        source = SOURCE.replace(' group="ed."', '').replace(
            "Alpha sentinel.", "same").replace("Beta sentinel.", "''same''")
        html = fixture("same", "<i>same</i>").replace("[ed. 1]", "[2]").replace(
            '</li></ol><ol class="references"><li', '</li><li')
        self.assertEqual(compare(html, source)["unique_comparable_pairs"], 1)
        expanded = compare(html, source, formatted=True)
        self.assertEqual(expanded["unique_comparable_pairs"], 0)
        self.assertEqual(expanded["ambiguous_literal_definitions"], 2)

    def test_residual_inventory_excludes_accepted_formatting(self):
        source = SOURCE.replace("Alpha sentinel.", "''Alpha sentinel.''").replace(
            "Beta sentinel.", "{{private|[[Beta sentinel.]]}}")
        html = fixture("<i>Alpha sentinel.</i>", "<i><a>Beta sentinel.</a><sup>2</sup></i>")
        before = compare(html, source, markup={})
        residual = {}
        after = compare(html, source, formatted=True, residual=residual)
        self.assertEqual(before["literal_unsupported"], 2)
        self.assertEqual(after, compare(html, source, formatted=True))
        self.assertEqual(after["unique_comparable_pairs"], 1)
        self.assertEqual(residual["raw_flag_combinations"], {"BRACE+BRACKET+PIPE": 1})
        self.assertEqual(residual["rendered_flag_combinations"],
                         {"FORMATTING_CHILD+LINK_CHILD+SUP_SUB_CHILD": 1})
        self.assertEqual(residual["raw_refusals"], after["literal_unsupported"])
        self.assertEqual(residual["rendered_refusals"], after["rendered_wrapper_unsupported"])
        self.assertEqual(residual["expansion_or_projection"], "SIMPLE_FORMATTING_ONLY")
        report = residual_report([{"payload_graph": before, "formatted_payload_graph": after,
                                   "residual": residual}])
        for private in ("sentinel", "ed.", "cite_note-", "private"):
            self.assertNotIn(private, json.dumps(report))
        self.assertFalse(report["corpus_admitted"])
        self.assertEqual(compare(html, source, markup={}), before)

    def test_residual_formatting_subtypes_and_missing_wrapper(self):
        residual = {}
        row = compare(fixture('<i class="unknown">Alpha sentinel.</i><u>x</u>'),
                      formatted=True, residual=residual)
        self.assertEqual(residual["rendered_flag_combinations"],
                         {"EMPHASIS_ATTRIBUTES+FORMATTING_CHILD+OTHER_FORMATTING_CHILD": 1})
        self.assertEqual(row["rendered_wrapper_unsupported"], 1)
        residual = {}
        row = compare(fixture().replace('class="reference-text"', 'class="other"', 1),
                      formatted=True, residual=residual)
        self.assertEqual(residual["rendered_flag_combinations"], {"MISSING_OR_MULTIPLE_WRAPPERS": 1})
        self.assertEqual(row["rendered_wrapper_missing_or_multiple"], 1)

    def test_residual_empty_failed_gate_and_unbalanced_apostrophes(self):
        residual = {}
        compare("<div></div>", "", formatted=True, residual=residual)
        self.assertEqual((residual["raw_refusals"], residual["rendered_refusals"]), (0, 0))
        residual = {}
        compare(fixture().replace("[ed. 1]", "[other 1]"), formatted=True, residual=residual)
        self.assertEqual(residual, {})
        with self.assertRaises(ValueError):
            compare(fixture(), residual={})
        residual = {}
        compare(fixture(), SOURCE.replace("Alpha sentinel.", "''open"),
                formatted=True, residual=residual)
        self.assertEqual(residual["raw_flag_combinations"], {"APOSTROPHE_PAIR": 1})

    def test_residual_shapes_partition_preserve_previous_receipts(self):
        source = SOURCE.replace("Alpha sentinel.", "{{private|[[Alpha sentinel.]]}}")
        html = fixture('<a href="/wiki/PRIVATE" title="private">Alpha</a> '
                       '<a href="https://example.invalid/private" class="external text">sentinel.</a>')
        shapes, residual, old_residual = {}, {}, {}
        row = compare(html, source, formatted=True, residual=residual, shapes=shapes)
        self.assertEqual(row, compare(html, source, formatted=True, residual=old_residual))
        self.assertEqual(residual, old_residual)
        self.assertEqual(shapes["raw_delimiter_shapes"],
                         {"BRACE_PAIR_ONE_EACH+BRACKET_PAIR_ONE_EACH+PIPE_ONE": 1})
        self.assertEqual(shapes["rendered_refused_notes_with_links"], 1)
        self.assertEqual(shapes["rendered_link_events"], 2)
        self.assertEqual(shapes["rendered_link_shapes"], {
            "ATTR_TITLE+WIKI_PATH_CANDIDATE": 1,
            "CLASS_EXTERNAL+CLASS_TEXT+NETWORK_TARGET": 1,
        })
        report = shape_report([{"payload_graph": row, "formatted_payload_graph": row,
                                "shapes": shapes}])
        for private in ("sentinel", "private", "PRIVATE", "example.invalid", "cite_note-"):
            self.assertNotIn(private, json.dumps(report))
        self.assertFalse(report["corpus_admitted"])

    def test_residual_shape_closed_categories(self):
        self.assertEqual(link_shape([("href", "#private"), ("class", "private"),
                                     ("data-private", "private"), ("hidden", None)]),
                         "ATTR_HIDDEN+FRAGMENT+OTHER_ATTRIBUTE+OTHER_CLASS")
        self.assertEqual(raw_delimiter_shape("{{x|[[y"), 
                         "BRACE_PAIR_COUNT_MISMATCH+BRACKET_PAIR_COUNT_MISMATCH+PIPE_ONE")
        self.assertEqual(raw_delimiter_shape("[x]"), "BRACKET_PAIR_SINGLE_ONLY+PIPE_ZERO")
        self.assertEqual(link_shape([]), "NO_TARGET")

    def test_residual_shape_empty_failed_gate_and_missing(self):
        shapes = {}
        compare("<div></div>", "", formatted=True, shapes=shapes)
        self.assertEqual((shapes["raw_refusals"], shapes["rendered_link_events"]), (0, 0))
        shapes = {}
        compare(fixture().replace("[ed. 1]", "[other 1]"), formatted=True, shapes=shapes)
        self.assertEqual(shapes, {})
        with self.assertRaises(ValueError):
            compare(fixture(), shapes={})
        shapes = {}
        compare(fixture('<a>Alpha sentinel.</a>').replace('class="reference-text"',
                'class="other"', 1), formatted=True, shapes=shapes)
        self.assertEqual(shapes["rendered_link_events"], 0)
