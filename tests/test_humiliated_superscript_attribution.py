"""Synthetic controls for exact, source-free superscript comparison."""
import json
import unittest
from unittest.mock import patch

from scriptorium import humiliated_superscript_attribution as attribution

LEFT = "A sufficiently long unique left context "
RIGHT = " a sufficiently long unique right context."
BODY = LEFT + "2" + RIGHT
POS = len(LEFT)
FOOTER = "Собрание сочинений в 15 томах. Л.: Наука. Ленинградское отделение, 1989. Т. 4."


class SuperscriptAttributionTests(unittest.TestCase):
    def test_exact_markup_plain_digit_and_removal(self):
        for reference, spans, expected in (
            (BODY, [(POS, POS+1)], "SUPERSCRIPT_CONTEXT_MATCH"),
            (BODY, [], "DIGIT_CONTEXT_MATCH_MARKUP_UNVERIFIED"),
            (LEFT + RIGHT, [], "REMOVED_CONTEXT_MATCH"),
            ("other", [], "NO_EXACT_CONTEXT_MATCH"),
            (BODY + BODY, [], "AMBIGUOUS_COMPARATOR_CONTEXT"),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(attribution.compare_event(BODY, POS, POS+1, reference, spans), expected)

    def test_repeat_and_short_source_refused(self):
        self.assertEqual(attribution.compare_event(BODY+BODY, POS, POS+1, BODY, []),
                         "AMBIGUOUS_SOURCE_CONTEXT")
        self.assertEqual(attribution.compare_event("a2b", 1, 2, BODY, []), "INSUFFICIENT_CONTEXT")

    def test_scope_and_actual_sup_position(self):
        html = ("<head><title>Глава I</title></head><nav>Elsewhere</nav>"
                "<h3>Глава I</h3><p>" + LEFT + "<sup>2</sup>" + RIGHT +
                "</p><script>hidden</script><footer>" + FOOTER + "</footer>")
        body, spans = attribution.comparator(html, "Глава I")
        self.assertEqual(len(spans), 1)
        self.assertEqual(body[spans[0][0]:spans[0][1]], "2")
        self.assertNotIn("hidden", body)
        self.assertNotIn("Elsewhere", body)
        self.assertEqual(attribution.compare_event(BODY, POS, POS+1, body, spans),
                         "SUPERSCRIPT_CONTEXT_MATCH")
        for changed in (html.replace("1989", "1991"), html + "<h3>Глава I</h3>",
                        html.replace("<sup>2</sup>", "<sup><sup>2</sup></sup>")):
            with self.assertRaises(ValueError):
                attribution.comparator(changed, "Глава I")

    def test_punctuation_fold_preserves_lexical_boundaries_and_codepoints(self):
        fold = attribution._fold_punctuation
        self.assertEqual(fold("слово—слово,  ё Ё 123 +"), "слово слово ё Ё 123 +")
        self.assertNotEqual(fold("слово—слово"), fold("словослово"))
        self.assertNotEqual(fold("ё"), fold("е"))
        self.assertNotEqual(fold("слово2"), fold("слово 2"))

    def test_folded_contexts_distinguish_markup_removal_and_lexical_difference(self):
        left = "A sufficiently long unique left, context "
        body = left + "2" + RIGHT
        ref_left = left.replace(",", ";")
        reference = ref_left + "2" + RIGHT
        pos = len(left)
        span = [(len(ref_left), len(ref_left) + 1)]
        self.assertEqual(attribution.compare_event(body, pos, pos+1, reference, span),
                         "NO_EXACT_CONTEXT_MATCH")
        def compare(ref, spans=()):
            return attribution.compare_event(body, pos, pos+1, ref, spans,
                                             normalize=attribution._fold_punctuation)
        self.assertEqual(compare(reference, span), "SUPERSCRIPT_CONTEXT_MATCH")
        self.assertEqual(compare(reference), "DIGIT_CONTEXT_MATCH_MARKUP_UNVERIFIED")
        self.assertEqual(compare(ref_left + RIGHT), "REMOVED_CONTEXT_MATCH")
        self.assertEqual(compare(reference.replace("unique left", "unique lost")), "NO_EXACT_CONTEXT_MATCH")
        self.assertEqual(compare(reference + reference), "AMBIGUOUS_COMPARATOR_CONTEXT")

    def test_followup_pins_prior_exact_result_and_refuses_changed_witness(self):
        comp = {"status": "AVAILABLE", "response_sha256": attribution._PRIOR_COMPARATOR_SHA256[3],
                "text": BODY, "spans": [(POS, POS+1)]}
        def result(exact, ordinal=2):
            return attribution._followup_result(3, ordinal, exact, comp, BODY, POS, POS+1)
        self.assertEqual(result("NO_EXACT_CONTEXT_MATCH"), "FOLDED_SUPERSCRIPT_CONTEXT_MATCH")
        self.assertIsNone(result("SUPERSCRIPT_CONTEXT_MATCH", 1))
        with self.assertRaisesRegex(ValueError, "PRIOR_EXACT_RESULT_DRIFT"):
            result("SUPERSCRIPT_CONTEXT_MATCH")
        comp["response_sha256"] = "0" * 64
        self.assertEqual(result("NO_EXACT_CONTEXT_MATCH"), "NOT_RUN_COMPARATOR_DRIFT")
        comp = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
        self.assertEqual(result("NOT_RUN_ROBOTS_DISALLOWED"), "NOT_RUN_ROBOTS_DISALLOWED")

    def test_followup_receipt_rejects_missing_or_duplicate_events(self):
        rows = [{"section_ordinal": s, "event_ordinal": n,
                 "result": "NOT_RUN_COMPARATOR_DRIFT"} for s, n in sorted(attribution._PRIOR_UNMATCHED)]
        receipt = attribution.followup_receipt(rows)
        self.assertEqual(receipt["result_counts"], {"NOT_RUN_COMPARATOR_DRIFT": 19})
        self.assertEqual(receipt["prior_artifact_id"], 15539491554)
        self.assertFalse(receipt["canonical_body_changed"])
        for invalid in (rows[:-1], rows[:-1] + rows[:1]):
            with self.assertRaisesRegex(ValueError, "FOLLOWUP_INVENTORY"):
                attribution.followup_receipt(invalid)

    def test_note_paragraph_requires_actual_leading_sup_and_full_line(self):
        line = "1 Пример перевода (франц.)."
        canonical = "Рассказ\n" + line + "\nПродолжение"
        pos = len("Рассказ\n")
        def compare(paragraph):
            blocks = []
            ref, spans = attribution.comparator(
                "<h3>Глава I</h3>" + paragraph + "<footer>" + FOOTER + "</footer>",
                "Глава I", note_blocks=blocks)
            comp = {"status": "AVAILABLE", "response_sha256":
                    attribution._PRIOR_COMPARATOR_SHA256[3],
                    "text": ref, "spans": spans, "note_blocks": blocks}
            return attribution._note_result(3, comp, canonical, pos, pos+1)
        shape = "LINE_LEADING_TRANSLATION_GLOSS"
        self.assertEqual(compare("<p><sup>1</sup> Пример перевода (франц.).</p>"),
                         (shape, "NOTE_PARAGRAPH_EXACT_MATCH"))
        for paragraph in ("<p>1 Пример перевода (франц.).</p>",
                          "<p>before <sup>1</sup> Пример перевода (франц.).</p>",
                          "<p><sup>1</sup> Пример перевода (франц.). Лишнее</p>",
                          "<p><sup>1</sup> Другой перевод (франц.).</p>"):
            self.assertEqual(compare(paragraph), (shape, "NO_NOTE_PARAGRAPH_MATCH"))
        self.assertEqual(compare("<p><sup>1</sup> Пример перевода (франц.).</p>" * 2),
                         (shape, "AMBIGUOUS_COMPARATOR_NOTE"))

    def test_layout_separates_label_spacing_and_uses_actual_boundaries(self):
        canonical = "Рассказ\n1 Пример перевода (нем.).\nПродолжение"
        pos = len("Рассказ\n")
        def compare(html, source=canonical):
            blocks = []
            text, spans = attribution.comparator(
                "<h3>Глава I</h3>" + html + "<footer>" + FOOTER + "</footer>",
                "Глава I", layout_blocks=blocks)
            comp = {"status": "AVAILABLE", "response_sha256":
                    attribution._PRIOR_COMPARATOR_SHA256[3],
                    "text": text, "spans": spans, "layout_blocks": blocks}
            return attribution._layout_result(3, comp, source, pos, pos+1)
        for html in ("<p><sup>1</sup>Пример перевода (нем.).</p>",
                     "<div><hr><sup>1</sup>Пример перевода (нем.).<br>Дальше</div>"):
            with self.subTest(html=html):
                row = compare(html)
                self.assertEqual(row["layout_result"], "EXACT_PAYLOAD_MATCH")
                self.assertEqual(row["exact_payload_matches"], 1)
                self.assertIsNotNone(row["matched_edges"])
                self.assertNotIn("Пример", json.dumps(row, ensure_ascii=False))
        for html in ("<p>1 Пример перевода (нем.).</p>",
                     "<p>before <sup>1</sup>Пример перевода (нем.).</p>",
                     "<p><sup>1</sup>Пример перевода (нем.). Лишнее</p>",
                     "<p><sup>2</sup>Пример перевода (нем.).</p>",
                     "<p><sup>1</sup>Пример перевода (нем.).<sup>2</sup></p>"):
            with self.subTest(html=html):
                self.assertNotIn(compare(html)["layout_result"],
                                 ("EXACT_PAYLOAD_MATCH", "FOLDED_PAYLOAD_MATCH"))
        note = "<p><sup>1</sup>Пример перевода (нем.).</p>"
        self.assertEqual(compare(note * 2)["layout_result"], "AMBIGUOUS_COMPARATOR_GLOSS")
        self.assertEqual(compare(note, canonical + "\n1 Пример перевода (нем.).")
                         ["layout_result"], "AMBIGUOUS_SOURCE_GLOSS")
        self.assertEqual(compare(note.replace("Пример перевода", "Пример, перевода"))
                         ["layout_result"], "FOLDED_PAYLOAD_MATCH")

    def test_layout_refuses_drift_and_missing_boundaries(self):
        body = "1 Пример (нем.)."
        comp = {"status": "AVAILABLE", "response_sha256": "0"*64}
        self.assertEqual(attribution._layout_result(3, comp, body, 0, 1)
                         ["layout_result"], "NOT_RUN_COMPARATOR_DRIFT")
        comp["response_sha256"] = attribution._PRIOR_COMPARATOR_SHA256[3]
        self.assertEqual(attribution._layout_result(3, comp, body, 0, 1)
                         ["layout_result"], "NOT_RUN_LAYOUT_UNAVAILABLE")

    def test_layout_receipt_requires_complete_event_inventory(self):
        rows = [{"section_ordinal": s, "event_ordinal": n,
                 "layout_result": "NOT_APPLICABLE"}
                for s, count in attribution.sensitivity._EXPECTED.items()
                for n in range(1, count + 1)]
        receipt = attribution.layout_receipt(rows)
        self.assertEqual(receipt["result_counts"], {"NOT_APPLICABLE": 35})
        self.assertFalse(receipt["source_text_included"])
        self.assertFalse(receipt["canonical_body_changed"])
        for invalid in (rows[:-1], rows[:-1] + rows[:1]):
            with self.assertRaisesRegex(ValueError, "LAYOUT_INVENTORY"):
                attribution.layout_receipt(invalid)


    def test_inline_locus_independent_unique_sides(self):
        left = "Beginning with a unique descriptive clause"
        right = "a distinctly different following sentence."
        body = left + "2" + right
        def compare(ref, spans, source=body):
            comp = {"status": "AVAILABLE", "response_sha256":
                    attribution._PRIOR_COMPARATOR_SHA256[38],
                    "text": ref, "spans": spans}
            return attribution._inline_locus(38, comp, source, len(left), len(left)+1)
        for ref, label, expected in (
            (left + "2" + right, True, "TWO_SIDED_MARKED_LEAD"),
            (left + "3" + right, False, "TWO_SIDED_MARKED_LEAD"),
            (left + "2" + "unrelated ending", True, "LEFT_MARKED_LEAD"),
        ):
            with self.subTest(expected=expected, label=label):
                row = compare(ref, [(len(left), len(left)+1)])
                self.assertEqual(row["locus_result"], expected)
                self.assertIs(row["candidate_same_label"], label)
                self.assertNotIn(left, json.dumps(row))
        self.assertEqual(compare(body, [])["locus_result"], "NO_UNIQUE_MARKED_ANCHOR")
        self.assertEqual(compare(body + body, [(len(left), len(left)+1),
                         (len(body)+len(left), len(body)+len(left)+1)])
                         ["locus_result"], "NO_UNIQUE_MARKED_ANCHOR")
        conflicting = left + "2 unrelated." + " separate words 3" + right
        second = conflicting.index("3")
        self.assertEqual(compare(conflicting, [(len(left), len(left)+1), (second, second+1)])
                         ["locus_result"], "CONFLICTING_MARKED_ANCHORS")
        self.assertEqual(compare(body, [(len(left), len(left)+1)], body+body)
                         ["locus_result"], "NO_UNIQUE_MARKED_ANCHOR")
        with self.assertRaisesRegex(ValueError, "INLINE_COMPARATOR_SPAN"):
            compare(body, [(len(left), len(left)+1)] * 2)

    def test_inline_locus_drift_and_insufficient_context(self):
        comp = {"status": "AVAILABLE", "response_sha256": "0"*64}
        self.assertEqual(attribution._inline_locus(38, comp, BODY, POS, POS+1)
                         ["locus_result"], "NOT_RUN_COMPARATOR_DRIFT")
        comp = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
        self.assertEqual(attribution._inline_locus(38, comp, BODY, POS, POS+1)
                         ["locus_result"], "NOT_RUN_ROBOTS_DISALLOWED")
        comp = {"status": "AVAILABLE", "response_sha256":
                attribution._PRIOR_COMPARATOR_SHA256[38], "text": BODY, "spans": []}
        self.assertEqual(attribution._inline_locus(38, comp, "a2b", 1, 2)
                         ["locus_result"], "INSUFFICIENT_ANCHOR")
        with self.assertRaisesRegex(ValueError, "INLINE_SOURCE_SHAPE_DRIFT"):
            attribution._inline_locus(38, comp, "2 Пример (нем.).", 0, 1)

    def test_inline_locus_receipt_exact_inventory(self):
        rows = [{"section_ordinal": s, "event_ordinal": n,
                 "locus_result": "NO_UNIQUE_MARKED_ANCHOR"}
                for s, n in sorted(attribution._INLINE_TARGETS)]
        receipt = attribution.inline_locus_receipt(rows)
        self.assertEqual(receipt["result_counts"], {"NO_UNIQUE_MARKED_ANCHOR": 2})
        self.assertFalse(receipt["canonical_body_changed"])
        self.assertFalse(receipt["source_text_included"])
        for bad in (rows[:1], rows[:1]*2):
            with self.assertRaisesRegex(ValueError, "INLINE_LOCUS_INVENTORY"):
                attribution.inline_locus_receipt(bad)

    def test_note_line_and_comparator_drift(self):
        shape, line = attribution._note_line("слово1 далее", 5, 6)
        self.assertEqual((shape, line), ("INLINE", None))
        self.assertEqual(attribution._note_line("1 обычная строка", 0, 1)[0],
                         "LINE_LEADING_OTHER")
        canonical = "1 Пример (нем.).\n"
        comp = {"status": "AVAILABLE", "response_sha256": "0"*64}
        self.assertEqual(attribution._note_result(3, comp, canonical, 0, 1),
                         ("LINE_LEADING_TRANSLATION_GLOSS", "NOT_RUN_COMPARATOR_DRIFT"))
        with self.assertRaisesRegex(ValueError, "NOTE_EVENT_SHAPE"):
            attribution._note_line("word", 0, 1)

    def test_note_receipt_inventory_and_no_source(self):
        rows = [{"section_ordinal": s, "event_ordinal": n,
                 "source_shape": "INLINE", "note_result": "NOT_APPLICABLE"}
                for s, count in attribution.sensitivity._EXPECTED.items()
                for n in range(1, count+1)]
        receipt = attribution.note_receipt(rows)
        self.assertEqual(receipt["shape_counts"], {"INLINE": 35})
        self.assertFalse(receipt["source_text_included"])
        self.assertFalse(receipt["canonical_body_changed"])
        for invalid in (rows[:-1], rows[:-1]+rows[:1]):
            with self.assertRaisesRegex(ValueError, "NOTE_INVENTORY"):
                attribution.note_receipt(invalid)

    def test_receipt_only_fixed_fields_and_unavailable(self):
        targets = {3: attribution._TARGETS[3]}
        comp = {3: {"status": "AVAILABLE", "text": BODY, "spans": [(POS, POS+1)],
                    "response_sha256": "a" * 64}}
        with patch.object(attribution, "_TARGETS", targets), \
                patch.object(attribution.sensitivity, "_EXPECTED", {3: 1}), \
                patch.object(attribution.audit, "_pinned_body", return_value=("raw", BODY)), \
                patch.object(attribution.sensitivity, "_counterfactual"), \
                patch.object(attribution.audit, "_projection_events", return_value=[(3, "sup", POS, POS+1)]):
            result = attribution.build_receipt(comparator_fetcher=lambda: comp)
            self.assertEqual(result["result_counts"], {"SUPERSCRIPT_CONTEXT_MATCH": 1})
            self.assertNotIn(LEFT, json.dumps(result))
            self.assertFalse(result["canonical_body_changed"])
            self.assertEqual(result["editorial_authorship"], "UNKNOWN")
            comp[3] = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
            result = attribution.build_receipt(comparator_fetcher=lambda: comp)
            self.assertEqual(result["events"][0]["result"], "NOT_RUN_ROBOTS_DISALLOWED")
            self.assertIsNone(result["events"][0]["response_sha256"])


if __name__ == "__main__":
    unittest.main()
