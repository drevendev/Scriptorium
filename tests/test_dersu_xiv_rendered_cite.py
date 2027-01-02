import json
import unittest

from scriptorium.dersu_xiv_rendered_cite import inspect_graph


def fixture():
    markers = "".join(
        f'<sup class="reference" id="cite_ref-{i}"><a href="#cite_note-{i}">[n]</a></sup>'
        for i in range(1, 5)
    )
    lists = "".join(
        '<ol class="references">' + "".join(
            f'<li id="cite_note-{i}"><a href="#cite_ref-{i}">↑</a>PRIVATE_PAYLOAD</li>'
            for i in group
        ) + "</ol>"
        for group in ((1, 2), (3, 4))
    )
    return "<div>" + markers + lists + "</div>"


class RenderedCiteTest(unittest.TestCase):
    def test_exact_reciprocal_graph_and_privacy(self):
        result = inspect_graph(fixture())
        self.assertEqual(result["status"], "GRAPH_MATCH")
        self.assertEqual(result["list_item_counts"], [2, 2])
        self.assertEqual(result["forward_edges"], 4)
        self.assertEqual(result["back_edges"], 4)
        self.assertNotIn("PRIVATE_PAYLOAD", json.dumps(result))
        self.assertNotIn("cite_note-", json.dumps(result))

    def test_refuse_dangling_duplicate_and_wrong_backlinks(self):
        for html in (
            fixture().replace('href="#cite_note-1"', 'href="#cite_note-99"'),
            fixture().replace('id="cite_ref-2"', 'id="cite_ref-1"'),
            fixture().replace('href="#cite_ref-1"', 'href="#cite_ref-2"'),
            fixture().replace('href="#cite_note-2"', 'href="#cite_note-1"'),
            fixture().replace('href="#cite_ref-4"', 'href="https://example.test/#cite_ref-4"'),
            fixture().replace('</ol><ol class="references">', ''),
            fixture().replace('<ol class="references">', '<ol>', 1),
            fixture().replace('class="reference" id="cite_ref-1"', 'class="reference" hidden id="cite_ref-1"'),
            fixture()[:-6],
        ):
            with self.subTest():
                self.assertEqual(inspect_graph(html)["status"], "GRAPH_NOT_QUALIFIED")

    def test_empty_graph_is_not_success(self):
        self.assertEqual(inspect_graph("<div></div>")["status"], "GRAPH_NOT_QUALIFIED")

    def test_encoded_local_fragment_matches(self):
        html = fixture().replace('href="#cite_note-1"', 'href="#cite_note-%31"')
        self.assertEqual(inspect_graph(html)["status"], "GRAPH_MATCH")
