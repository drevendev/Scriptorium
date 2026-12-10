"""Installed cohort entry point: pinned default and explicit snapshot remain distinct."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium.cli import main
from scriptorium.measured_pair import packaged_snapshot


class CohortWeightingCliTests(unittest.TestCase):
    def invoke(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(list(args)), 0)
        return output.getvalue()

    def test_default_matches_explicit_snapshot_in_both_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "snapshot.json"
            snapshot.write_bytes(packaged_snapshot())
            for fmt in ("json", "html"):
                with self.subTest(format=fmt):
                    actual = self.invoke("cohort-weighting", "--format", fmt)
                    explicit = self.invoke("cohort-weighting", "--snapshot", str(snapshot), "--format", fmt)
                    self.assertEqual(actual, explicit)
            result = json.loads(self.invoke("cohort-weighting"))
            self.assertEqual(len(result["works"]), 8)
            self.assertEqual(len(result["metrics"]), 5)
            self.assertFalse(result["scientific_boundary"]["public_release_ready"])
            self.assertIn("cohort-weighting", self.invoke("--help"))

    def test_changed_bundle_is_refused_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "report.json"
            with patch("scriptorium.measured_pair.packaged_snapshot", return_value=packaged_snapshot() + b"\n"):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                    main(["cohort-weighting", "--output", str(dest)])
                self.assertEqual(exc.exception.code, 2)
            self.assertFalse(dest.exists())

    def test_explicit_input_never_falls_back_and_output_is_create_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "snapshot.json"
            snapshot.write_bytes(packaged_snapshot())
            dest = Path(tmp) / "report.html"
            with patch("scriptorium.measured_pair.packaged_snapshot", side_effect=AssertionError("unexpected default")):
                self.invoke("cohort-weighting", "--snapshot", str(snapshot), "--format", "html", "--output", str(dest))
                before = dest.read_bytes()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main(["cohort-weighting", "--snapshot", str(snapshot), "--format", "html", "--output", str(dest)])
                self.assertEqual(dest.read_bytes(), before)
                snapshot.write_text("{}", encoding="utf-8")
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main(["cohort-weighting", "--snapshot", str(snapshot)])
