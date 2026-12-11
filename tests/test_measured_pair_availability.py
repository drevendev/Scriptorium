"""Offline comparison coverage is a partition of the pinned metric rows."""
from collections import Counter
from itertools import permutations
import json
import unittest
from scriptorium.measured_pair import build_comparison, packaged_snapshot, render_html, render_markdown


class MeasuredPairAvailabilityTests(unittest.TestCase):
    def test_all_ordered_pairs(self):
        raw = packaged_snapshot()
        keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
        for left, right in permutations(keys, 2):
            with self.subTest(left=left, right=right):
                report = build_comparison(raw, left, right)
                counts = Counter((r["left_status"] == "MEASURED", r["right_status"] == "MEASURED")
                                 for r in report["rows"])
                deltas = sum(r["delta_right_minus_left"] is not None for r in report["rows"])
                self.assertEqual(sum(counts.values()), 29)
                expected = (f"Из 29 показателей: в обоих изданиях — {counts[True, True]}; "
                            f"только в левом — {counts[True, False]}; только в правом — {counts[False, True]}; "
                            f"ни в одном — {counts[False, False]}. Числовых разностей — {deltas}.")
                for rendered in (render_markdown(report), render_html(report)):
                    self.assertEqual(rendered.count(expected), 1)

    def test_zero_and_missing(self):
        report = build_comparison(packaged_snapshot(), "anna", "beketova")
        row = next(r for r in report["rows"] if r["left_value"] is not None and r["right_value"] is None)
        row["left_value"] = "0"
        expected = "Из 29 показателей: в обоих изданиях — 10; только в левом — 13; только в правом — 1; ни в одном — 5. Числовых разностей — 7."
        for rendered in (render_markdown(report), render_html(report)):
            self.assertIn(expected, rendered)
        row["left_value"] = None
        row["left_status"] = "NOT_RUN"
        expected = "Из 29 показателей: в обоих изданиях — 10; только в левом — 12; только в правом — 1; ни в одном — 6. Числовых разностей — 7."
        for rendered in (render_markdown(report), render_html(report)):
            self.assertIn(expected, rendered)
