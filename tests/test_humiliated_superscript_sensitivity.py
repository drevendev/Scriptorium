"""Counterfactual tests; no literary source or attribution claim."""
import json
import unittest
from unittest.mock import patch

from scriptorium import humiliated_diagnostic as diag
from scriptorium import humiliated_superscript_sensitivity as sensitivity
from test_humiliated_diagnostic import _wikitext


class SuperscriptSensitivityTests(unittest.TestCase):
    def test_exact_deletion_preserves_unmarked_numbers_and_underlining(self):
        raw = _wikitext().replace(
            "Читатель слышит историю",
            "Читатель<sup>2</sup> слышит <u>3</u> историю 4",
            1,
        ).replace("Буданова. ", "<sup>9</sup> Буданова. ", 1)
        canonical = diag.extract_literary_body(raw)
        variant = sensitivity._counterfactual(raw, canonical, {3: 1})
        self.assertEqual(variant, canonical.replace("Читатель2", "Читатель", 1))
        self.assertIn("3 историю 4", variant)
        self.assertEqual(len(canonical) - len(variant), 1)

    def test_wrong_section_and_projection_refused(self):
        raw = _wikitext().replace("Читатель", "Читатель<sup>2</sup>", 1)
        canonical = diag.extract_literary_body(raw)
        with self.assertRaisesRegex(ValueError, "inventory drift"):
            sensitivity._counterfactual(raw, canonical, {4: 1})
        with self.assertRaisesRegex(ValueError, "projection differs"):
            sensitivity._counterfactual(raw, canonical + "x", {3: 1})

    def test_non_decimal_multidigit_and_nested_refused(self):
        for tagged in ("<sup>а</sup>", "<sup>12</sup>", "<sup> </sup>",
                       "<u><sup>2</sup></u>", "<sup><sup>2</sup></sup>"):
            with self.subTest(tagged=tagged):
                raw = _wikitext().replace("Читатель", "Читатель" + tagged, 1)
                canonical = diag.extract_literary_body(raw)
                with self.assertRaises(ValueError):
                    sensitivity._counterfactual(raw, canonical, {3: 1})

    def test_metric_rows_signed_delta_null_and_no_prose(self):
        metadata, rows = sensitivity._metric_rows("Слово2. И ещё слово!", "Слово. И ещё слово!")
        by_id = {row["metric_id"]: row for row in rows}
        self.assertEqual(len(rows), 29)
        self.assertEqual(by_id["fantlab.general.characters"]["delta"], -1)
        self.assertIsNone(by_id["fantlab.vocabulary.uasz_10000"]["delta"])
        self.assertNotIn("Слово", json.dumps([metadata, rows], ensure_ascii=False))
        for row in rows:
            if row["delta"] is not None:
                self.assertEqual(row["delta"], row["counterfactual"] - row["canonical"])

    def test_pin_failure_prevents_metrics(self):
        with patch.object(sensitivity.audit, "_pinned_body",
                          side_effect=ValueError("body pin mismatch")), \
                patch.object(sensitivity, "_metric_rows") as metrics:
            with self.assertRaisesRegex(ValueError, "body pin mismatch"):
                sensitivity.build_sensitivity()
            metrics.assert_not_called()


if __name__ == "__main__":
    unittest.main()
