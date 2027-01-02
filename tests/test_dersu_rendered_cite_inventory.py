import json
import unittest

from scriptorium.dersu_rendered_cite_inventory import compare_graph, render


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
