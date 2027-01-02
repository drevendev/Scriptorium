import json
import unittest
from collections import Counter

from scriptorium.dersu_rendered_cite_inventory import compare_graph, compare_group_membership, render
from scriptorium.dersu_modern_cite_structure import scan


COUNTS = {"ref_definitions": 2, "ref_uses": 1,
          "distinct_ref_groups_including_default": 2}
HTML = (
    '<div><sup class="reference" id="cite_ref-1"><a href="#cite_note-1">1</a></sup>'
    '<sup class="reference" id="cite_ref-2"><a href="#cite_note-1">1</a></sup>'
    '<sup class="reference" id="cite_ref-3"><a href="#cite_note-2">2</a></sup>'
    '<ol class="references"><li id="cite_note-1">'
    '<a href="#cite_ref-1">a</a><a href="#cite_ref-2">b</a>PRIVATE_PAYLOAD</li></ol>'
    '<ol class="references"><li id="cite_note-2"><a href="#cite_ref-3">c</a></li></ol></div>'
)


class RenderedInventoryTest(unittest.TestCase):
    def test_many_markers_one_note(self):
        report = compare_graph(HTML, COUNTS)
        self.assertEqual(report["status"], "CARDINALITIES_MATCH")
        self.assertEqual(report["notes_with_multiple_markers"], 1)
        self.assertEqual(report["observed"]["repeat_edges"], 1)
        self.assertEqual(report["list_item_counts"], [1, 1])
        self.assertEqual(report["group_identity"], "NOT_RUN")
        self.assertNotIn("PRIVATE_PAYLOAD", json.dumps(report))
        self.assertNotIn("cite_ref-", json.dumps(report))

    def test_balanced_graph_with_wrong_counts_is_not_match(self):
        report = compare_graph(HTML, {**COUNTS, "ref_uses": 2})
        self.assertEqual(report["status"], "CARDINALITIES_DIFFER")
        self.assertEqual(report["delta"]["markers"], -1)
        self.assertEqual(report["delta"]["repeat_edges"], -1)

    def test_broken_edges_refused(self):
        for html in (
            HTML.replace('<a href="#cite_ref-2">b</a>', ''),
            HTML.replace('id="cite_ref-2"', 'id="cite_ref-1"'),
            HTML.replace('href="#cite_note-2"', 'href="#cite_note-99"'),
            HTML.replace('id="cite_note-2"', 'hidden id="cite_note-2"'),
            HTML.replace('<a href="#cite_ref-1">a</a>', '<a href="#cite_ref-1">a</a>' * 2),
        ):
            with self.subTest():
                self.assertEqual(compare_graph(html, COUNTS)["status"], "GRAPH_NOT_QUALIFIED")

    def test_empty_control_not_a_nonempty_match(self):
        empty = dict.fromkeys(COUNTS, 0)
        self.assertEqual(compare_graph("<div></div>", empty)["status"], "EMPTY_CONTROL")
        self.assertEqual(compare_graph("<div></div>", COUNTS)["status"], "CARDINALITIES_DIFFER")

    def test_render_identity_and_dependency_metadata(self):
        row = {"revision_id": 7, "page_id": 8, "title": "Synthetic"}
        result = {"revid": 7, "pageid": 8, "title": "Synthetic", "text": HTML,
                  "templates": [{"ns": 10, "title": "Synthetic template"}]}
        self.assertEqual(render(row, query=lambda _: {"parse": result}), (HTML, 1))
        for change in ({"revid": 9}, {"pageid": 9}, {"title": "Wrong"},
                       {"templates": [{"ns": True, "title": "Wrong"}]}):
            with self.subTest():
                with self.assertRaises(ValueError):
                    render(row, query=lambda _: {"parse": {**result, **change}})


class RenderedGroupTest(unittest.TestCase):
    def setUp(self):
        self.html = HTML.replace(">1</a></sup>", ">[1]</a></sup>").replace(
            ">2</a></sup>", ">[изд. 1]</a></sup>")
        self.expected = {"": Counter(definitions=1, uses=1),
                         "изд.": Counter(definitions=1)}

    def compare(self, html, expected=None):
        return compare_group_membership(html, self.expected if expected is None else expected,
                                        compare_graph(html, COUNTS))

    def test_exact_groups_and_repeated_marker(self):
        report = self.compare(self.html)
        self.assertEqual(report["status"], "GROUP_LIST_MEMBERSHIP_MATCH")
        self.assertEqual(report["matched_groups"], 2)
        self.assertEqual(report["individual_note_identity"], "NOT_RUN")
        for private in ("изд.", "cite_note-", "PRIVATE_PAYLOAD"):
            self.assertNotIn(private, json.dumps(report, ensure_ascii=False))

    def test_same_total_wrong_group(self):
        wrong = self.html.replace("[изд. 1]", "[other 1]")
        self.assertEqual(compare_graph(wrong, COUNTS)["status"], "CARDINALITIES_MATCH")
        self.assertEqual(self.compare(wrong)["status"], "GROUP_CARDINALITIES_DIFFER")

    def test_conflicting_repeat_and_malformed_label(self):
        self.assertEqual(self.compare(self.html.replace("[1]", "[other 1]", 1))["status"],
                         "NOTE_LABEL_CONFLICT")
        self.assertEqual(self.compare(self.html.replace("[изд. 1]", "[?]"))["status"],
                         "UNPARSED_MARKER_LABEL")

    def test_mixed_list_with_matching_total(self):
        html = self.html.replace('</li></ol><ol class="references"><li', '</li><li')
        html = html.replace('</ol></div>', '</ol><ol class="references"></ol></div>')
        self.assertEqual(compare_graph(html, COUNTS)["status"], "CARDINALITIES_MATCH")
        self.assertEqual(self.compare(html)["status"], "LIST_MEMBERSHIP_NOT_QUALIFIED")

    def test_private_scan_inventory_is_not_serialized(self):
        source = '<ref name="x">PRIVATE_PAYLOAD</ref><ref name="x"/><ref group="изд.">secret</ref>'
        private = {}
        result = scan(source, group_inventory=private)
        self.assertEqual(result, scan(source))
        self.assertEqual(private, self.expected)
        self.assertNotIn("PRIVATE_PAYLOAD", json.dumps(result))
        self.assertNotIn("изд.", json.dumps(result, ensure_ascii=False))

    def test_empty_control(self):
        empty = dict.fromkeys(COUNTS, 0)
        self.assertEqual(compare_group_membership("<div></div>", {}, compare_graph("<div></div>", empty))["status"],
                         "EMPTY_CONTROL")
