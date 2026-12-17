"""Synthetic rendered-scope controls; no source prose."""
import json
import unittest
from unittest.mock import patch
from hashlib import sha256

from scriptorium.veresaev_doctor_rendered_scope import (
    NOTE_CONTROLS, capture, inspect_dependencies, inspect_html,
    residual_comparison, page293_residual, edge_template_pairs, edge_projection,
)
from scriptorium.veresaev_doctor_page_inventory import RANGES
from scriptorium.veresaev_doctor_route_scope import SCAN, identities


def route_rows():
    rows = identities()
    for row, bounds in zip(rows, RANGES, strict=True):
        key = sha256(f"s{row['ordinal']}".encode()).hexdigest()
        row.update(single_literal_candidate=True, selectors=[
            {"candidate_range": list(bounds),
             "section_label_sha256": {"fromsection": key, "tosection": key}}])
    return rows


def fixture(notes=0):
    items = "".join(f'<li id="cite_note-{i}">Synthetic note.</li>' for i in range(notes))
    return ('<div class="prp-pages-output"><p>Synthetic body.'
            '<sup class="reference">1</sup></p></div>'
            '<ol class="references">' + items + '</ol>')


class RenderedScopeTests(unittest.TestCase):
    def test_partition_and_privacy(self):
        row, body = inspect_html(fixture(2))
        self.assertEqual(body, "Synthetic body.")
        self.assertEqual(row["body_characters"], len(body))
        self.assertEqual(row["note_item_count"], 2)
        self.assertEqual(row["notes_characters"], len("Synthetic note.\nSynthetic note."))
        self.assertNotIn("Synthetic", json.dumps(row))

    def test_refusals(self):
        for html, code in [
            ("<p>Text</p>", "BODY_CONTAINER_COUNT"),
            ('<div class="prp-pages-output"></div>', "EMPTY_BODY"),
            ('<div class="prp-pages-output">Text', "UNBALANCED_HTML"),
            ('<div class="prp-pages-output">{{unknown}}</div>', "UNEXPANDED_BRACES"),
            (fixture() + '<span class="mw-error">private</span>', "PARSER_ERROR"),
            (fixture(1) + '<li id="cite_note-0">private</li>', "DUPLICATE_NOTE_ID"),
        ]:
            with self.subTest(code=code):
                row, body = inspect_html(html)
                self.assertEqual(row["status"], code)
                self.assertIsNone(body)
                self.assertIsNone(row["body_characters"])
                self.assertNotIn("private", json.dumps(row))

    def test_page293_mixed_interior_diagnostic(self):
        old = "Alpha old spelling, punctuation! " * 4
        new = "Beta new spelling, punctuation? " * 4
        body = "Before {{ВАР| prefix " + old + " | prefix " + new + " After"
        row = residual_comparison(body, (old, new))
        self.assertEqual(row["status"], "BOTH_PINNED_INTERIORS_IN_ORDER")
        self.assertEqual(row["interior_unique_matches"], [True, True])
        self.assertFalse(row["edge_templates_and_render_equivalence_verified"])
        self.assertNotIn("Alpha", json.dumps(row))
        self.assertNotIn("Beta", json.dumps(row))
        for bad in (
            body + "}}", body + "|", body + old,
            body.replace(old, new), body.replace("!", "."),
            "Before {{ВАР|" + new + "|" + old,
            old + " {{ВАР|" + new + "|",
        ):
            with self.subTest(case=len(bad)):
                self.assertEqual(residual_comparison(bad, (old, new))["status"],
                                 "NOT_ESTABLISHED")
        self.assertEqual(residual_comparison(body.replace(" ", "\n"), (old, new))["status"],
                         "BOTH_PINNED_INTERIORS_IN_ORDER")
        with self.assertRaisesRegex(ValueError, "RESIDUAL_INTERIOR_SHAPE"):
            residual_comparison(body, ("tiny", new))
        with self.assertRaisesRegex(ValueError, "RESIDUAL_PAGE_DIGEST"):
            page293_residual(fixture(), pinned_fetcher=lambda rows: {
                row["title"]: "wrong source bytes" for row in rows})
        with self.assertRaisesRegex(ValueError, "RESIDUAL_PAGE_INVENTORY"):
            page293_residual(fixture(), pinned_fetcher=lambda rows: {})


    def test_page293_edge_projection_preserves_modern_render(self):
        old = "Alpha old spelling, punctuation! " * 4
        new = "Beta new spelling, punctuation? " * 4
        leading = (("old", "word"), ("new", "word"))
        trailing = (("old", "tail"), ("new", "tail"))
        left = "{{ВАР|{{перенос2|x|y}} other {{перенос|old|word}}| other {{перенос|new|word}}}}"
        right = "{{ВАР|{{перенос2|old|tail}} other|{{перенос2|new|tail}} other}}"
        self.assertEqual(edge_template_pairs(left, leading=False), leading)
        self.assertEqual(edge_template_pairs(right, leading=True), trailing)
        body = "Before {{ВАР|oldword " + old + " | newword " + new + "\nnewtail: After"
        def project(value, lp=leading, rp=trailing):
            return edge_projection(value, (old, new), leading, trailing,
                                   left_pairs=lp, right_pairs=rp)
        row = project(body)
        self.assertEqual(row["status"], "REVIEW_ONLY_MODERN_RENDER_PROJECTION")
        expected = "Before newword " + new + "\nnewtail: After"
        self.assertEqual(row["candidate"]["sha256"], sha256(expected.encode()).hexdigest())
        self.assertEqual(row["candidate"]["characters_including_spaces"], len(expected))
        self.assertEqual(row["candidate"]["removed_characters"], len(body) - len(expected))
        self.assertNotIn("Alpha", json.dumps(row))
        self.assertNotIn("Beta", json.dumps(row))
        self.assertNotIn("newtail", json.dumps(row))
        for bad in (body.replace("oldword", "wrongword"),
                    body.replace(" | ", " oldtail | "),
                    body.replace("newtail:", "newtailx:"),
                    body.replace("newtail:", "oldtail:"),
                    body.replace("newword ", "new word "),
                    body.replace("newword ", "newword"),
                    body.replace("Before ", "Before"),
                    body.replace("newtail:", "newtail newtail:").replace("newtail newtail:", "newtailnewtail:"),
                    body + old):
            with self.subTest(case=len(bad)):
                self.assertIsNone(project(bad)["candidate"])
        self.assertIsNone(project(body, lp=tuple(reversed(leading)))["candidate"])
        self.assertIsNone(project(body, rp=tuple(reversed(trailing)))["candidate"])
        with self.assertRaisesRegex(ValueError, "NEIGHBOR_VAR_SEPARATOR"):
            edge_template_pairs(right.replace(" other|", " other|extra|", 1), leading=True)
        with self.assertRaisesRegex(ValueError, "NEIGHBOR_EDGE_SHAPE"):
            edge_template_pairs(right.replace("{{перенос2|old|tail}}", "missing"), leading=True)

    def test_dependency_discrepancies(self):
        row = inspect_dependencies(
            [{"ns": 104, "title": f"Страница:{SCAN}/165"},
             {"ns": 104, "title": f"Страница:{SCAN}/167"},
             {"ns": 104, "title": "Страница:Other/2"}], {165, 166})
        self.assertEqual(row["missing_candidate_scans"], [166])
        self.assertEqual(row["unexpected_reported_scans"], [167])
        self.assertEqual(row["other_page_dependency_count"], 1)
        self.assertFalse(row["reported_coverage_matches"])
        with self.assertRaises(ValueError):
            inspect_dependencies([{"ns": True, "title": "bad"}], {165})

    def test_complete_and_partial_capture(self):
        rows = route_rows()
        by_rev = {str(r["revision_id"]): r for r in rows}

        def query(params):
            r = by_rev[params["oldid"]]
            n = r["ordinal"]
            first, last = RANGES[n]
            return {"parse": {"title": r["title"], "revid": r["revision_id"],
                              "pageid": r["page_id"], "text": fixture(NOTE_CONTROLS.get(n, 0)),
                              "templates": [{"ns": 104, "title": f"Страница:{SCAN}/{i}"}
                                            for i in range(first, last + 1)]}}

        result = capture(rows, query=query)
        self.assertEqual(result["reported_coverage_match_count"], 23)
        self.assertEqual(result["known_note_control_match_count"], 10)
        self.assertEqual(result["rendered_candidate_count"], 23)
        self.assertEqual(result["with_s0_candidate"]["characters_including_spaces"],
                         23 * len("Synthetic body.") + 22 * 2)
        self.assertEqual(result["without_s0_counterfactual"]["characters_including_spaces"],
                         22 * len("Synthetic body.") + 21 * 2)
        self.assertIsNone(result["review_only_modern_composite"])
        self.assertFalse(result["corpus_admitted"])
        self.assertEqual(result["qualified_character_threshold"], "NOT_RUN")
        self.assertNotIn("Synthetic", json.dumps(result))

        def partial(params):
            payload = query(params)
            if by_rev[params["oldid"]]["ordinal"] == 22:
                payload["parse"]["text"] = "<p>Other</p>"
            return payload

        result = capture(rows, query=partial)
        self.assertEqual(result["rendered_candidate_count"], 22)
        self.assertIsNone(result["with_s0_candidate"])
        self.assertIsNone(result["without_s0_counterfactual"])

        def drift(params):
            payload = query(params)
            payload["parse"]["pageid"] += 1
            return payload

        with self.assertRaisesRegex(ValueError, "RENDER_IDENTITY"):
            capture(rows, query=drift)
        rows[0]["revision_id"] += 1
        with self.assertRaisesRegex(ValueError, "ROUTE_PIN_DRIFT"):
            capture(rows, query=query)


    def test_review_only_composite_isolated_and_fail_closed(self):
        rows = route_rows()
        by_rev = {str(r["revision_id"]): r for r in rows}
        old = "Alpha old spelling, punctuation! " * 4
        new = "Beta new spelling, punctuation? " * 4
        leading = (("old", "word"), ("new", "word"))
        trailing = (("old", "tail"), ("new", "tail"))
        mixed = "Before {{ВАР|oldword " + old + " | newword " + new + " newtail: After"
        # HTML cleaning collapses the fixture's adjacent spaces.
        mixed = " ".join(mixed.split())
        html = fixture(2).replace("Synthetic body.", mixed)
        edges = edge_projection(mixed, (old, new), leading, trailing,
                                left_pairs=leading, right_pairs=trailing)
        self.assertEqual(edges["status"], "REVIEW_ONLY_MODERN_RENDER_PROJECTION")
        expected = "Before newword " + new + " newtail: After"
        expected = " ".join(expected.split())
        accepted = edges["candidate"]
        self.assertEqual(accepted["sha256"], sha256(expected.encode()).hexdigest())

        def query(params):
            r = by_rev[params["oldid"]]
            n = r["ordinal"]
            first, last = RANGES[n]
            return {"parse": {"title": r["title"], "revid": r["revision_id"],
                              "pageid": r["page_id"],
                              "text": html if n == 14 else fixture(NOTE_CONTROLS.get(n, 0)),
                              "templates": [{"ns": 104, "title": f"Страница:{SCAN}/{i}"}
                                            for i in range(first, last + 1)]}}

        module = "scriptorium.veresaev_doctor_rendered_scope"
        with patch(module + ".ACCEPTED_XIV_PROJECTION", accepted), patch(
            module + ".page293_residual", return_value={"edge_projection_diagnostic": edges}
        ):
            result = capture(rows, query=query, pinned_fetcher=lambda _: {})
            self.assertEqual(result["rendered_candidate_count"], 22)
            self.assertEqual(result["routes"][14]["status"], "UNEXPANDED_BRACES")
            self.assertIsNone(result["with_s0_candidate"])
            self.assertIsNone(result["without_s0_counterfactual"])
            lane = result["review_only_modern_composite"]
            self.assertEqual(lane["status"], "REVIEW_ONLY_MODERN_RENDER_COMPOSITE")
            parts = ["Synthetic body."] * 23
            parts[14] = expected
            for key, selected in (("with_s0_candidate", parts),
                                  ("without_s0_counterfactual", parts[1:])):
                joined = "\n\n".join(selected)
                self.assertEqual(lane[key]["sha256"], sha256(joined.encode()).hexdigest())
                self.assertEqual(lane[key]["characters_including_spaces"], len(joined))
            self.assertEqual(lane["qualified_character_threshold"], "NOT_RUN")
            self.assertFalse(result["corpus_admitted"])
            self.assertNotIn("Alpha", json.dumps(result))
            self.assertNotIn("Beta", json.dumps(result))

            for bad_case in ("coverage", "notes", "second_refusal", "projection_drift"):
                def bad_query(params):
                    payload = query(params)
                    n = by_rev[params["oldid"]]["ordinal"]
                    if n == 1 and bad_case == "coverage":
                        payload["parse"]["templates"].pop()
                    if n == 1 and bad_case == "notes":
                        payload["parse"]["text"] = fixture(0)
                    if n == 22 and bad_case == "second_refusal":
                        payload["parse"]["text"] = "<p>Other</p>"
                    if n == 14 and bad_case == "projection_drift":
                        payload["parse"]["text"] = html.replace("Before", "Beyond")
                    return payload
                with self.subTest(case=bad_case):
                    refused = capture(rows, query=bad_query, pinned_fetcher=lambda _: {})
                    self.assertIsNone(refused["review_only_modern_composite"])

        # Even a successful fresh edge proof cannot replace the accepted pin.
        with patch(module + ".page293_residual",
                   return_value={"edge_projection_diagnostic": edges}):
            self.assertIsNone(capture(rows, query=query, pinned_fetcher=lambda _: {})[
                "review_only_modern_composite"])


    def test_terminal_sensitivity_preserves_prefix_and_is_source_free(self):
        from scriptorium.veresaev_doctor_terminal_scope import sensitivity, terminal_parts
        prefix = "Synthetic opening.\n\n"
        narrative = "Synthetic narrative."
        date = "\u200e1895—1900 г."
        body = narrative + "\n" + date + "\n* * *"
        self.assertEqual(terminal_parts(body), (narrative, date, "* * *"))
        receipt = sensitivity(prefix, body)
        scopes = receipt["scopes"]
        for key, value in (
            ("baseline", prefix + body),
            ("without_ornament", prefix + narrative + "\n" + date),
            ("without_date_and_ornament", prefix + narrative),
        ):
            self.assertEqual(scopes[key]["raw_sha256"], sha256(value.encode()).hexdigest())
            self.assertEqual(scopes[key]["raw_characters"], len(value))
        self.assertEqual(scopes["without_ornament"]["delta_from_baseline"][
            "fantlab.general.characters"]["value"], -6)
        self.assertEqual(scopes["without_ornament"]["delta_from_baseline"][
            "fantlab.punctuation.dash.per_1000_words"]["raw_count"], 0)
        self.assertEqual(scopes["without_date_and_ornament"]["delta_from_baseline"][
            "fantlab.punctuation.dash.per_1000_words"]["raw_count"], -1)
        self.assertEqual(scopes["without_date_and_ornament"]["delta_from_baseline"][
            "fantlab.punctuation.period.per_1000_words"]["raw_count"], -1)
        self.assertIsNone(scopes["without_date_and_ornament"]["delta_from_baseline"][
            "fantlab.vocabulary.active_dictionary"]["value"])
        self.assertNotIn("Synthetic", json.dumps(receipt))
        for bad in (body + "\nextra", body.replace("1900", "1901"),
                    body.replace("* * *", "***"), body.replace("narrative.", "narrative"),
                    body.replace("\n* * *", " * * *")):
            self.assertIsNone(sensitivity(prefix, bad))

    def test_terminal_date_only_matches_observed_cleaned_shape(self):
        from scriptorium.veresaev_doctor_terminal_scope import sensitivity, terminal_parts
        prefix = "Synthetic opening.\n\n"
        narrative = "Synthetic narrative."
        date = "\u200e1895—1900 г."
        body = narrative + "\n" + date
        self.assertEqual(len(date), 13)
        self.assertEqual(terminal_parts(body), (narrative, date, None))
        receipt = sensitivity(prefix, body)
        self.assertEqual(receipt["ornament_status"], "ABSENT_IN_CLEANED_CHAPTER")
        self.assertEqual(receipt["ornament_line_characters"], 0)
        self.assertEqual(receipt["removed_separator_characters"], 1)
        scopes = receipt["scopes"]
        baseline, noop, removed = (scopes[key] for key in
            ("baseline", "without_ornament", "without_date_and_ornament"))
        self.assertEqual(noop, baseline)
        self.assertEqual(removed["raw_characters"], baseline["raw_characters"] - 14)
        self.assertEqual(removed["raw_sha256"], sha256((prefix + narrative).encode()).hexdigest())
        self.assertEqual(removed["delta_from_baseline"][
            "fantlab.punctuation.dash.per_1000_words"]["raw_count"], -1)
        self.assertEqual(removed["delta_from_baseline"][
            "fantlab.punctuation.period.per_1000_words"]["raw_count"], -1)
        self.assertNotIn("Synthetic", json.dumps(receipt))
        for bad in (body + "\nextra", body.replace("1900", "1901"),
                    body.replace("\u200e", ""), body.replace("\u200e", "\u200f"),
                    body.replace("narrative.", "narrative"),
                    "* " + body, date + "\n" + body, body + "\n***"):
            self.assertIsNone(sensitivity(prefix, bad))

    def test_terminal_shape_refusal_is_bounded_and_source_free(self):
        from scriptorium.veresaev_doctor_terminal_scope import observe_terminal_shape
        body = "Secret narrative.\n" * 6 + "\u200e1895—1900 г."
        observation = observe_terminal_shape(body)
        self.assertEqual(observation["line_count"], 7)
        self.assertEqual(len(observation["last_lines_in_order"]), 4)
        self.assertEqual(observation["exact_date_line_count"], 1)
        self.assertEqual(observation["exact_ornament_line_count"], 0)
        self.assertEqual(observation["body_asterisks"], 0)
        self.assertTrue(observation["last_lines_in_order"][-1]["exact_date"])
        self.assertEqual(observation["last_lines_in_order"][-1]["lrm"], 1)
        self.assertNotIn("Secret", json.dumps(observation))
        different = observe_terminal_shape("Narrative.\n1895 – 1900 г.\n** *")
        self.assertFalse(different["last_lines_in_order"][-2]["exact_date"])
        self.assertTrue(different["last_lines_in_order"][-2]["date_digits_match"])
        self.assertTrue(different["last_lines_in_order"][-1]["only_three_stars_ignoring_space_and_format"])
        self.assertFalse(different["last_lines_in_order"][-1]["exact_ornament"])

    def test_terminal_diagnostic_refuses_unmatched_source_suffix(self):
        from hashlib import sha1
        from unittest.mock import patch
        from scriptorium import veresaev_doctor_terminal_scope as terminal

        raw = "Synthetic pinned input."
        tail = "Synthetic narrative.\n1895—1900 г.\n* * *"
        selected = ["Synthetic."] * 22 + [tail]
        baselines = {}
        report = {}
        for key, items in (("with_s0_candidate", selected),
                           ("without_s0_counterfactual", selected[1:])):
            joined = "\n\n".join(items)
            digest = sha256(joined.encode()).hexdigest()
            baselines[key] = (len(joined), digest)
            report[key] = {"characters_including_spaces": len(joined), "sha256": digest}
        anchors = {345: (1, 2, "2026-12-17T00:00:00Z", sha1(raw.encode()).hexdigest())}
        def fetch(pins):
            return {pins[0]["title"]: raw}
        with patch.object(terminal, "BASELINES", baselines), \
                patch.object(terminal, "ANCHORS", anchors), \
                patch.object(terminal, "page_tail_evidence",
                             return_value={"modern_suffix_unique_before_date": False}), \
                patch.object(terminal, "sensitivity") as measure:
            result = terminal.terminal_diagnostic(selected, report, pinned_fetcher=fetch)
        self.assertEqual(result["status"], "PAGE_SUFFIX_NOT_ESTABLISHED")
        self.assertIsNone(result["sensitivity"])
        measure.assert_not_called()

    def test_terminal_page_literal_evidence_and_baseline_refusal(self):
        from scriptorium.veresaev_doctor_terminal_scope import (
            page_tail_evidence, terminal_diagnostic,
        )
        narrative = "Synthetic " + "different narrative words " * 4 + "ending."
        raw = ("<noinclude>header</noinclude>{{ВАР|Old spelling. 1895—1900 г.|"
               + narrative + "\n{{right|1895—1900 г.}}}}\n"
               '<section end="s22"/><noinclude>footer</noinclude>')
        evidence = page_tail_evidence(raw, narrative)
        self.assertEqual(evidence["literal_date_occurrences_by_branch"], [1, 1])
        self.assertTrue(evidence["modern_suffix_unique_before_date"])
        self.assertEqual(evidence["full_page_render_equivalence"], "NOT_RUN")
        self.assertNotIn("Synthetic", json.dumps(evidence))
        self.assertFalse(page_tail_evidence(raw, "Unrelated " * 10)["modern_suffix_unique_before_date"])
        with self.assertRaisesRegex(ValueError, "PAGE_SCOPE"):
            page_tail_evidence(raw.replace('end="s22"', 'end="s21"'), narrative)
        result = terminal_diagnostic(["Synthetic."] * 23, {}, pinned_fetcher=None)
        self.assertEqual(result["status"], "BASELINE_DRIFT")
        self.assertIsNone(result["sensitivity"])
        self.assertFalse(result["corpus_admitted"])


if __name__ == "__main__":
    unittest.main()
