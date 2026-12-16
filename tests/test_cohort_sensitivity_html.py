"""Offline cohort HTML: actual bundled values and CLI refusal boundaries."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium.cohort_sensitivity import main


SNAPSHOT = Path(__file__).resolve().parents[1] / "scriptorium/data/evidence-snapshot.json"


class CohortHtmlTests(unittest.TestCase):
    def invoke(self, *args):
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["--snapshot", str(SNAPSHOT), *args]), 0)
        return buf.getvalue()

    def test_html_matches_every_summary_and_fold(self):
        report = json.loads(self.invoke())
        html = self.invoke("--format", "html")
        self.assertEqual(html, self.invoke("--format", "html"))
        self.assertIn("8 measured Russian originals", html)
        self.assertIn("mix incompatible profiles", html)
        self.assertIn("not confidence intervals", html)
        self.assertIn(report["snapshot_sha256"], html)
        self.assertEqual(html.count('class="metric"'), 5)
        self.assertEqual(html.count("<details>"), 5)
        self.assertEqual(html.count('<th scope="row">'), 105)
        for metric in report["metrics"]:
            for field in ("mean_per_work", "mean_per_author_group"):
                self.assertIn(f"{metric[field]:.6f}", html)
            for field in ("leave_one_work_out_means", "leave_one_author_group_out_means"):
                for value in metric[field].values():
                    self.assertIn(f"{value:.6f}", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("https://", html)

    def test_corrected_html_discloses_exclusion_and_matches_receipt(self):
        report = json.loads(self.invoke("--corrected-profiles"))
        html = self.invoke("--corrected-profiles", "--format", "html")
        self.assertEqual(html, self.invoke("--corrected-profiles", "--format", "html"))
        self.assertIn("7 measured Russian originals", html)
        self.assertIn("Anna Karenina is explicitly excluded", html)
        self.assertIn("This changes membership, not measurements.", html)
        self.assertIn(report["source_snapshot_git_blob_sha1"], html)
        self.assertIn(report["corrected_snapshot_git_blob_sha1"], html)
        self.assertIn(report["snapshot_sha256"], html)
        self.assertEqual(html.count('<th scope="row">'), 95)
        for metric in report["metrics"]:
            for key in ("mean_per_work", "mean_per_author_group"):
                self.assertIn(f"{metric[key]:.6f}", html)
            for key in ("leave_one_work_out_means", "leave_one_author_group_out_means"):
                for value in metric[key].values():
                    self.assertIn(f"{value:.6f}", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("https://", html)

    def test_current_html_and_cli_refusal(self):
        evidence = SNAPSHOT.parents[2] / "benchmarks/fantlab/work270306-current-profile-diagnostic.json"
        args = ("--current-anna-receipt", str(evidence))
        report = json.loads(self.invoke(*args))
        html = self.invoke(*args, "--format", "html")
        self.assertEqual(html, self.invoke(*args, "--format", "html"))
        self.assertIn("Current v3: eight compatible works", html)
        self.assertIn("8 measured Russian originals", html)
        self.assertIn(report["current_snapshot_git_blob_sha1"], html)
        self.assertIn(report["anna_current_receipt_git_blob_sha1"], html)
        self.assertEqual(html.count('<th scope="row">'), 105)
        for metric in report["metrics"]:
            for key in ("mean_per_work", "mean_per_author_group"):
                self.assertIn(f"{metric[key]:.6f}", html)
            for key in ("leave_one_work_out_means", "leave_one_author_group_out_means"):
                for value in metric[key].values():
                    self.assertIn(f"{value:.6f}", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("https://", html)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_bytes(evidence.read_bytes() + b" ")
            out = Path(tmp) / "report.html"
            for flags in (("--current-anna-receipt", str(bad)),
                          (*args, "--corrected-profiles")):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main(["--snapshot", str(SNAPSHOT), *flags, "--output", str(out)])
                self.assertFalse(out.exists())

    def test_exclusive_destination_and_invalid_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.html"
            self.invoke("--format", "html", "--output", str(out))
            before = out.read_bytes()
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                self.invoke("--format", "html", "--output", str(out))
            self.assertEqual(out.read_bytes(), before)
            snap = deepcopy(json.loads(SNAPSHOT.read_bytes()))
            snap["books"] = [b for b in snap["books"] if b["key"] != "anna"]
            invalid = Path(tmp) / "invalid.json"
            invalid.write_text(json.dumps(snap), encoding="utf-8")
            dest = Path(tmp) / "invalid.html"
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["--snapshot", str(invalid), "--format", "html", "--output", str(dest)])
            self.assertFalse(dest.exists())
