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

    def test_refused_markup_inventory_is_counts_only(self):
        for payload, expected in (
            ("''private''", {"apostrophe_runs_2": 2}),
            ("'''private'''", {"apostrophe_runs_3": 2}),
            ("'''''private'''''", {"apostrophe_runs_5": 2}),
            ("''''private''''''", {"apostrophe_runs_other": 2}),
            ("{{private}} [[private]] [private] <private> &private",
             {"template_open_pairs": 1, "template_close_pairs": 1,
              "link_open_pairs": 1, "link_close_pairs": 1,
              "opening_brackets": 3, "closing_brackets": 3,
              "opening_angles": 1, "closing_angles": 1, "ampersands": 1}),
            ("", {}),
        ):
            with self.subTest(expected=expected):
                row = match_payload(payload, ["private"], "private")
                self.assertEqual(row["status"], "LITERAL_MARKUP_UNSUPPORTED")
                self.assertIsNone(row["body_payload_occurrences"])
                self.assertIsNone(row["note_item_matches"])
                self.assertIsNone(row["note_payload_occurrences"])
                counts = row["literal_markup_counts"]
                self.assertEqual({k: v for k, v in counts.items() if v}, expected)
                self.assertEqual(len(counts), 13)
                self.assertNotIn("private", json.dumps(row))
        literal = match_payload("writer's note", ["writer's note"], "")
        self.assertEqual(literal["status"], "UNIQUE_NOTE_PAYLOAD")
        self.assertNotIn("literal_markup_counts", literal)

    def test_paired_italic_projection_and_duplicate_controls(self):
        for payload, plain in (
            ("''Book'' citation.", "Book citation."),
            ("''One'', ''Two''.", "One, Two."),
            ("''writer's title''", "writer's title"),
        ):
            with self.subTest(payload=payload):
                row = match_payload(payload, [plain], plain, project_italics=True)
                self.assertEqual(row["status"], "UNIQUE_NOTE_PAYLOAD")
                self.assertEqual(row["comparison"], "PAIRED_ITALIC_DELIMITERS_ONLY")
                self.assertEqual(row["body_payload_occurrences"], 1)
                self.assertNotIn(plain, json.dumps(row))
                duplicate = match_payload(payload, [plain, plain], "", project_italics=True)
                self.assertEqual(duplicate["status"], "NOTE_PAYLOAD_NOT_UNIQUE_OR_MISSING")
        for payload in ("''unclosed", "'''bold'''", "''one'' ''two",
                        "'' ''", "'' padded ''", "word''joined''", "''joined''word",
                        "''a\nb''", "''a'' {{t}}", "''a'' [link]", "''a'' &amp;",
                        "''a'' ''b'' ''c''", "''''ambiguous''''", "''a'' | b"):
            with self.subTest(payload=payload):
                row = match_payload(payload, ["a"], "", project_italics=True)
                self.assertEqual(row["status"], "LITERAL_MARKUP_UNSUPPORTED")
                self.assertIsNone(row["body_payload_occurrences"])
        row = observe_route(fixture(["<i>Book</i> citation.", "<i>Other</i>."]),
                            "Body only.", ["''Book'' citation.", "''Other''."], 2)
        self.assertTrue(row["distinct_matched_note_items"])
        self.assertEqual([p["status"] for p in row["payloads"]], ["UNIQUE_NOTE_PAYLOAD"] * 2)
        self.assertEqual([p["body_payload_occurrences"] for p in row["payloads"]], [0, 0])
        duplicate = observe_route(fixture(["<i>Book</i> citation."]), "Body only.",
                                  ["''Book'' citation.", "Book citation."], 1)
        self.assertFalse(duplicate["distinct_matched_note_items"])

    def test_pinned_o1_spacing_projection(self):
        payload = "Test {{опечатка|abc d|ab cd|О1}} ''Book''."
        plain = "Test ab cd Book."
        row = match_payload(payload, [plain], plain, project_typo_spacing=True)
        self.assertEqual(row["status"], "UNIQUE_NOTE_PAYLOAD")
        self.assertEqual(row["comparison"], "PINNED_O1_SPACING_AND_ITALICS")
        self.assertEqual(row["body_payload_occurrences"], 1)
        self.assertNotIn(plain, json.dumps(row))
        self.assertEqual(match_payload(payload, [plain, plain], "",
                                       project_typo_spacing=True)["status"],
                         "NOTE_PAYLOAD_NOT_UNIQUE_OR_MISSING")
        self.assertEqual(match_payload(payload, ["Test abc d Book."], "",
                                       project_typo_spacing=True)["status"],
                         "NOTE_PAYLOAD_NOT_UNIQUE_OR_MISSING")
        self.assertEqual(match_payload(payload, [plain], "",
                                       project_italics=True)["status"],
                         "LITERAL_MARKUP_UNSUPPORTED")
        for bad in (
            payload.replace("О1", "О2"), payload.replace("ab cd", "ab ce"),
            payload.replace("ab cd", "abc d"), payload.replace("ab cd", "ab  cd"),
            payload.replace("опечатка", "unknown"), payload.replace("Test ", "Test"),
            payload.replace("}} ", "}}"), payload + " {{other}}",
            payload.replace("''Book''", "'''Book'''"), payload.replace("''Book''", "Book"),
            payload.replace("Test ", "Test | "), payload.replace("Test ", "Test\n"),
            payload.replace("Test ", "''Test'' "),
        ):
            with self.subTest(case=bad):
                row = match_payload(bad, [plain], "", project_typo_spacing=True)
                self.assertEqual(row["status"], "LITERAL_MARKUP_UNSUPPORTED")
                self.assertIsNone(row["body_payload_occurrences"])
                self.assertNotIn("Book", json.dumps(row))
        scoped = observe_route(fixture([plain, "Other."]), "Body only.",
                               [payload, payload], 2, project_first_spacing_typo=True)
        self.assertEqual([p["status"] for p in scoped["payloads"]],
                         ["UNIQUE_NOTE_PAYLOAD", "LITERAL_MARKUP_UNSUPPORTED"])
        self.assertEqual(scoped["payloads"][0]["body_payload_occurrences"], 0)
        duplicate = observe_route(fixture([plain]), "Body only.",
                                  [payload, plain], 1, project_first_spacing_typo=True)
        self.assertFalse(duplicate["distinct_matched_note_items"])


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

    def test_complete_sample_receipt(self):
        from hashlib import sha1
        selected = ["Body only."] * 23
        rows = [{} for _ in selected]
        notes = {1: ["Latin gloss."], 6: ["French gloss."],
                 8: ["Ref one.", "Ref two.", "Ref three."]}
        html = {i: fixture(items + (["Unrelated."] * 56 if i == 8 else []))
                for i, items in notes.items()}
        notes[8][0] = "{{опечатка|abc d|ab cd|О1}} ''Book''."
        # The projection requires whitespace on both sides of the template.
        notes[8][0] = "Test " + notes[8][0]
        html[8] = fixture(["Test ab cd Book.", "Ref two.", "Ref three."] + ["Unrelated."] * 56)
        pins = []
        sources = {}
        for page, ordinal in ((170, 1), (221, 6), (246, 8)):
            title = f"Synthetic page {page}"
            sources[title] = f"Synthetic raw {page}"
            pins.append(dict(physical_page=page, ordinal=ordinal, title=title,
                             revision_id=page, mediawiki_sha1=sha1(sources[title].encode()).hexdigest()))
            rows[ordinal] = dict(revision_id=ordinal, html_sha256=digest(html[ordinal]),
                                 body_sha256=digest(selected[ordinal]))
        baseline = {}
        expected = {}
        for key, parts in (("with_s0_candidate", selected), ("without_s0_counterfactual", selected[1:])):
            value = "\n\n".join(parts)
            expected[key] = (len(value), digest(value))
            baseline[key] = {"sha256": digest(value)}
        with (patch("scriptorium.veresaev_doctor_note_participation.BASELINES", expected),
              patch("scriptorium.veresaev_doctor_note_participation._pins", return_value=pins),
              patch("scriptorium.veresaev_doctor_note_participation._payloads",
                    side_effect=lambda pin, raw: notes[pin["ordinal"]])):
            result = audit(selected, baseline, rows, html, pinned_fetcher=lambda _: sources)
            self.assertEqual(result["status"], "SAMPLED_NOTE_PAYLOADS_OBSERVED")
            self.assertEqual(sum(len(r["payloads"]) for r in result["routes"]), 5)
            self.assertEqual(result["routes"][2]["payloads"][0]["comparison"],
                             "PINNED_O1_SPACING_AND_ITALICS")
            self.assertTrue(all(p["body_payload_occurrences"] == 0
                                for r in result["routes"] for p in r["payloads"]))
            self.assertEqual(sum(r["rendered_note_items"] for r in result["routes"]), 61)
            self.assertFalse(result["corpus_admitted"])
            self.assertNotIn("Latin gloss", json.dumps(result))
            bad = dict(sources)
            bad[pins[0]["title"]] += "drift"
            self.assertEqual(audit(selected, baseline, rows, html, pinned_fetcher=lambda _: bad)["status"],
                             "PAGE_FETCH_OR_DIGEST_REFUSED")
            changed = dict(html)
            changed[6] += "drift"
            self.assertEqual(audit(selected, baseline, rows, changed, pinned_fetcher=lambda _: sources)["status"],
                             "SAMPLED_SCOPE_REFUSED")
