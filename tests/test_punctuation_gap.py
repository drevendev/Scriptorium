"""Fixed-event denominator diagnostics are descriptive, pinned and reproducible."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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

    def test_hyperboloid_scope(self):
        from scriptorium.punctuation_gap import HYPERBOLOID_PATH, HYPERBOLOID_BLOB
        from scriptorium.punctuation_gap_html import render_html
        report = build_report(ROOT, hyperboloid=True)
        self.assertEqual(report, build_report(hyperboloid=True))
        self.assertEqual(report["summary"], {"NARROWER": 9, "WIDER": 3, "UNCHANGED": 2})
        self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
        self.assertFalse(report["corpus_admission"])
        self.assertEqual(report["m2_source_matched_pass_count"], 0)
        work, = report["works"]
        self.assertEqual(work["receipt_git_blob"], HYPERBOLOID_BLOB)
        self.assertEqual(work["receipt_path"], HYPERBOLOID_PATH)
        self.assertEqual((work["native_words"], work["fantlab_displayed_words"]), (71921, 69126))
        self.assertEqual(tuple(r["scriptorium_events"] for r in work["rows"]),
                         (561, 9002, 3162, 1042, 197, 54, 148, 5873, 560, 46, 0, 902, 25, 0))
        self.assertEqual(work["rows"][2]["absolute_gap_change"], "WIDER")
        self.assertEqual(work["rows"][2]["fixed_event_rate"], "45.742557")
        self.assertEqual(render_html(report).count('<th scope="row">'), 14)
        self.assertIn("2026-12-30", render_markdown(report))
        with self.assertRaises(ValueError):
            build_report(ROOT, extended=True, hyperboloid=True)

    def test_hyperboloid_refuses_drift(self):
        from scriptorium.punctuation_gap import HYPERBOLOID_PATH, HYPERBOLOID_BLOB, _hyperboloid_work
        for key, bad in (("ci_head", "unbound"), ("source_text_committed", True),
                         ("m2_parity_admissible", True), ("schema_profile", "unknown")):
            data = _read_pinned(ROOT, HYPERBOLOID_PATH, HYPERBOLOID_BLOB)
            data[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                _hyperboloid_work(data)
        data = _read_pinned(ROOT, HYPERBOLOID_PATH, HYPERBOLOID_BLOB)
        row = next(r for r in data["metric_rows"] if r["id"] == "fantlab.punctuation.dash.per_1000_words")
        row["reference"] = "99.99"
        with self.assertRaisesRegex(ValueError, "conflicts"):
            _hyperboloid_work(data)
        row["reference"] = None
        data["metric_rows"].append(row.copy())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _hyperboloid_work(data)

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

    def test_html_report_preserves_all_rows_and_provenance(self):
        from html import escape
        from scriptorium.punctuation_gap_html import render_html, _FIELDS
        for extended, count in ((False, 42), (True, 84)):
            report = build_report(ROOT, extended=extended)
            html = render_html(report)
            self.assertEqual(html, render_html(report))
            self.assertEqual(html.count('<th scope="row">'), count)
            self.assertEqual(html.count('tabindex="0"'), len(report["works"]))
            self.assertIn("Diagnostic only", html)
            self.assertIn("M2 source-matched passes: 0", html)
            self.assertIn("Body SHA-256 (raw)", html)
            self.assertNotIn("<script", html)
            for work in report["works"]:
                self.assertIn(work["receipt_git_blob"], html)
                self.assertIn(work["body_sha256"], html)
                for row in work["rows"]:
                    expected = '<tr><th scope="row">' + escape(row["mark"]) + '</th>'
                    expected += ''.join(
                        '<td>' + escape(str(row[key]), quote=True) + '</td>'
                        for key, _ in _FIELDS[1:]
                    ) + '</tr>'
                    self.assertIn(expected, html)
            if extended:
                self.assertIn("Separate reference observed 2026-12-29", html)

    def test_html_escapes_text_and_cli_refuses_overwrite(self):
        from scriptorium.punctuation_gap import main
        from scriptorium.punctuation_gap_html import render_html
        report = build_report(ROOT)
        report["works"][0]["title"] = '<em>Unsafe & title</em>'
        html = render_html(report)
        self.assertIn("&lt;em&gt;Unsafe &amp; title&lt;/em&gt;", html)
        self.assertNotIn("<em>Unsafe", html)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.html"
            args = ["--root", str(ROOT), "--extended", "--format", "html", "--output", str(output)]
            self.assertEqual(main(args), 0)
            expected = render_html(build_report(ROOT, extended=True)).encode("utf-8")
            self.assertEqual(output.read_bytes(), expected)
            with self.assertRaises(SystemExit) as exc:
                main(args)
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), expected)

    def test_packaged_receipts_match_checkout_and_reports(self):
        from importlib.resources import files
        receipts = [(path, blob) for _, _, path, blob, _, _ in WITNESSES]
        receipts += [(path, blob) for _, path, blob, _, _, _, _ in ADDITIONAL_REFERENCES.values()]
        for path, blob in receipts:
            with self.subTest(path=path):
                self.assertEqual(files("scriptorium").joinpath("data", Path(path).name).read_bytes(),
                                 (ROOT / path).read_bytes())
                self.assertEqual(_read_pinned(None, path, blob), _read_pinned(ROOT, path, blob))
        for extended in (False, True):
            self.assertEqual(build_report(extended=extended), build_report(ROOT, extended=extended))

    def test_packaged_drift_missing_and_explicit_root_fail_closed(self):
        from scriptorium.punctuation_gap import main
        _, _, path, digest, _, _ = WITNESSES[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "data" / Path(path).name
            candidate.parent.mkdir()
            with patch("scriptorium.punctuation_gap.files", return_value=root):
                with self.assertRaises(FileNotFoundError):
                    _read_pinned(None, path, digest)
                candidate.write_bytes((ROOT / path).read_bytes() + b" ")
                with self.assertRaisesRegex(ValueError, "blob drift"):
                    _read_pinned(None, path, digest)
                candidate.write_bytes(b"x" * 2_000_001)
                with self.assertRaisesRegex(ValueError, "size limit"):
                    _read_pinned(None, path, digest)
            # Explicit root must not silently fall back to valid bundled evidence.
            output = root / "refused.json"
            with self.assertRaises(SystemExit) as exc:
                main(["--root", str(root), "--format", "json", "--output", str(output)])
            self.assertEqual(exc.exception.code, 2)
            self.assertFalse(output.exists())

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
