"""Source-free synthetic controls for note participation."""
import json
import unittest
from unittest.mock import patch

from scriptorium.veresaev_doctor_note_participation import (
    audit, match_payload, observe_route,
)
from scriptorium.veresaev_doctor_rendered_scope import digest


def fixture(notes):
    return ('<div class="prp-pages-output"><p>Body only.'
            '<sup class="reference">1</sup></p><ol class="references">'
            + "".join(f'<li id="cite_note-{i}"><span class="mw-cite-backlink">↑</span>'
                      f'<span class="reference-text">{note}</span></li>'
                      for i, note in enumerate(notes))
            + '</ol></div>')


class NoteParticipationTests(unittest.TestCase):
    def test_partition_and_literal_matching(self):
        row = observe_route(fixture(["Editorial  payload. (editor)", "Print citation."]),
                            "Body only.", ["Editorial payload.", "Print citation."], 2)
        self.assertEqual(row["body_chunks_emitted_during_note_items"], 0)
        self.assertTrue(row["distinct_matched_note_items"])
        self.assertEqual([p["status"] for p in row["payloads"]], ["UNIQUE_NOTE_PAYLOAD"] * 2)
        self.assertEqual([p["body_payload_occurrences"] for p in row["payloads"]], [0, 0])
        self.assertNotIn("Editorial", json.dumps(row))
        self.assertNotIn("citation", json.dumps(row))

    def test_negative_controls(self):
        for html in (fixture(["x"]) + '<li id="cite_note-0">x</li>',
                     fixture(["x"]).replace("</li>", ""),
                     fixture(["x"]).replace("Body only.", "Different."),
                     fixture(["x"]).replace('class="reference-text"', 'class="mw-error"')):
            with self.subTest(case=html):
                with self.assertRaisesRegex(ValueError, "ROUTE_PARTITION"):
                    observe_route(html, "Body only.", ["x"], 1)
        for payload, items in (("abc", ["abc", "abc"]), ("aaa", ["aaaa"]),
                               ("abc", ["unrelated"])):
            self.assertEqual(match_payload(payload, items, "")["status"],
                             "NOTE_PAYLOAD_NOT_UNIQUE_OR_MISSING")
        self.assertEqual(match_payload("''book''", ["book"], "")["status"],
                         "LITERAL_MARKUP_UNSUPPORTED")
        self.assertEqual(match_payload("sample", ["sample"], "sample")["body_payload_occurrences"], 1)
        row = observe_route(fixture(["first second"]), "Body only.", ["first", "second"], 1)
        self.assertFalse(row["distinct_matched_note_items"])

    def test_baseline_and_source_refusal(self):
        selected = ["Body only."] * 23
        rows = [{} for _ in selected]
        with patch("scriptorium.veresaev_doctor_note_participation._pins") as pins:
            report = audit(selected, {}, rows, {}, pinned_fetcher=lambda _: {})
            self.assertEqual(report["status"], "BASELINE_DRIFT")
            pins.assert_not_called()
        baseline = {}
        expected = {}
        for key, parts in (("with_s0_candidate", selected), ("without_s0_counterfactual", selected[1:])):
            value = "\n\n".join(parts)
            expected[key] = (len(value), digest(value))
            baseline[key] = {"sha256": digest(value)}
        with patch("scriptorium.veresaev_doctor_note_participation.BASELINES", expected):
            self.assertEqual(audit(selected, baseline, rows, {}, pinned_fetcher=lambda _: {})["status"],
                             "PAGE_FETCH_OR_DIGEST_REFUSED")
