"""Fixed-event denominator diagnostics are descriptive, pinned and reproducible."""
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium.punctuation_gap import (
    ADDITIONAL_REFERENCES, WITNESSES, _pairs, _rate_row, _read_pinned, _positive_words, build_report, render_markdown,
)

ROOT = Path(__file__).resolve().parents[1]


class PunctuationGapTests(unittest.TestCase):
    def test_retained_three_work_full_coverage(self):
        report = build_report(ROOT)
        self.assertEqual(report["summary"], {"NARROWER": 31, "WIDER": 8, "UNCHANGED": 3})
        self.assertEqual(report["m2_source_matched_pass_count"], 0)
        self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
        self.assertFalse(report["corpus_admission"])
        for work, expected in zip(report["works"], (10934, 34516, 2224), strict=True):
            self.assertEqual(len(work["rows"]), 14)
            row = next(r for r in work["rows"] if r["mark"] == "dash")
            self.assertEqual(row["scriptorium_events"], expected)
            self.assertEqual(row["absolute_gap_change"], "WIDER")
        self.assertEqual(report["works"][0]["rows"][1]["scriptorium_events"], 39411)
        self.assertEqual(report["works"][1]["rows"][1]["scriptorium_events"], 93339)
        self.assertEqual(report["works"][2]["rows"][1]["scriptorium_events"], 8014)
        self.assertIn("does not estimate actual FantLab event counts", render_markdown(report))
        self.assertEqual(json.dumps(report, ensure_ascii=False), json.dumps(build_report(ROOT), ensure_ascii=False))

    def test_extended_six_work_coverage(self):
        baseline = build_report(ROOT)
        report = build_report(ROOT, extended=True)
        self.assertEqual(report["works"][:3], baseline["works"])
        self.assertEqual(report["summary"], {"NARROWER": 61, "WIDER": 17, "UNCHANGED": 6})
        self.assertEqual(report["m2_source_matched_pass_count"], 0)
        self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
        self.assertFalse(report["corpus_admission"])
        for work, counts, expected in zip(
            report["works"][3:],
            ((2322,11302,3341,847,530,110,148,4181,515,78,3,985,3352,0),
             (1947,43976,9232,1806,2980,104,299,14063,2827,24,1,3860,569,0),
             (460,20412,5308,219,261,5,69,8236,907,9,1,748,287,0)),
            ((9,4,1),(10,3,1),(11,2,1)), strict=True,
        ):
            self.assertEqual(tuple(row["scriptorium_events"] for row in work["rows"]), counts)
            outcomes = [row["absolute_gap_change"] for row in work["rows"]]
            self.assertEqual(tuple(outcomes.count(x) for x in ("NARROWER","WIDER","UNCHANGED")), expected)
            self.assertEqual(work["rows"][2]["absolute_gap_change"], "WIDER")
            self.assertEqual(work["reference_observed_date"], "2026-12-29")
            self.assertIn(work["reference_observed_url"], render_markdown(report))
        self.assertEqual(report, build_report(ROOT, extended=True))

    def test_additional_reference_identity_and_conflict_refused(self):
        _, path, blob, _, _, _, _ = ADDITIONAL_REFERENCES["silver"]
        data = _read_pinned(ROOT, path, blob)
        data["fantlab"]["analysis_date"] = "2022-09-20"
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            _pairs("silver", data)
        data = _read_pinned(ROOT, path, blob)
        row = next(r for r in data["metric_rows"] if r["metric_id"] == "fantlab.punctuation.dash.per_1000_words")
        row["fantlab_display"] = "99.99"
        with self.assertRaisesRegex(ValueError, "conflicts"):
            _pairs("silver", data)

    def test_exact_rates_and_zero(self):
        row = _rate_row("comma", 20.0, "25", 100, 80)
        self.assertEqual(row["scriptorium_events"], 2)
        self.assertEqual(row["fixed_event_rate"], "25.000000")
        self.assertEqual(row["absolute_gap_change"], "NARROWER")
        self.assertEqual(_rate_row("dash", 0, "0", 10, 20)["absolute_gap_change"], "UNCHANGED")
        self.assertEqual(_rate_row("dash", 100, "100", 10, 20)["absolute_gap_change"], "WIDER")
        self.assertEqual(_rate_row("dash", 100, "100", 10, 10)["absolute_gap_change"], "UNCHANGED")

    def test_invalid_rate_and_denominator(self):
        for value in (True, 0, -1, "1.5", "0", float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _positive_words(value)
        for value in (True, -1, float("nan"), 20.1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _rate_row("comma", value, "25", 100, 80)
        with self.assertRaises(ValueError):
            _rate_row("comma", 20, None, 100, 80)

    def test_receipt_byte_pin(self):
        _, _, path, digest, _, _ = WITNESSES[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / path
            candidate.parent.mkdir(parents=True)
            candidate.write_bytes((ROOT / path).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "blob drift"):
                _read_pinned(root, path, digest)


if __name__ == "__main__":
    unittest.main()
