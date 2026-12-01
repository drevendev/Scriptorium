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
