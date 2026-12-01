import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from scriptorium import perelman_extractor_comparison as subject


class ExtractorComparisonTests(unittest.TestCase):
    warning = b"Syntax Warning: Invalid Font Weight\n" * 15

    @staticmethod
    def response(text, stderr=b"", code=0):
        return subprocess.CompletedProcess([], code, text, stderr)

    def test_warned_interior_scope_keeps_disagreement_separate_from_accuracy(self):
        with patch.object(subject, "process", side_effect=[
            self.response("Тѣстъ   опытъ".encode(), self.warning),
            self.response("Тестъ опытъ".encode()),
        ]) as run:
            result = subject.compare_page(Path("PRIVATE.pdf"), 59)
        self.assertEqual(result["agreement"], "CANONICAL_DIFFERS")
        self.assertEqual(result["between_extractor_character_edits"], 1)
        self.assertEqual(result["between_extractor_word_edits"], 1)
        self.assertEqual(result["poppler"]["warning_classes"], {subject.FONT_CLASS: 15})
        self.assertEqual(result["reference_status"], "NOT_RUN")
        self.assertIsNone(result["reference_errors"])
        self.assertNotIn("опыт", json.dumps(result, ensure_ascii=False))
        self.assertEqual(run.call_args_list[0].args[0][2:5], ["59", "-l", "59"])
        self.assertEqual(run.call_args_list[1].args[0][-1], "59")

    def test_quiet_control_empty_is_not_accuracy(self):
        with patch.object(subject, "process", side_effect=[self.response(b" \n"), self.response(b"")]):
            result = subject.compare_page(Path("PRIVATE.pdf"), 202)
        self.assertEqual(result["agreement"], "BOTH_EMPTY")
        self.assertEqual(result["between_extractor_character_edits"], 0)
        self.assertIsNone(result["reference_errors"])

    def test_refuse_unexpected_warning_exit_or_invalid_utf8(self):
        for response in [
            self.response(b"PRIVATE", b"Permission Error: PRIVATE"),
            self.response(b"PRIVATE", self.warning, 1),
            self.response(b"PRIVATE", self.warning + b"Syntax Warning: PRIVATE\n"),
            self.response(b"PRIVATE", self.warning[:-1] + b"X"),
            self.response(b"\xff", self.warning),
            self.response(b"X" * (subject.MAX_CANONICAL + 1), self.warning),
        ]:
            with self.subTest(response_code=response.returncode):
                with patch.object(subject, "process", return_value=response):
                    with self.assertRaises(ValueError) as exc:
                        subject.extract(Path("PRIVATE.pdf"), 59, "poppler")
                    self.assertNotIn("PRIVATE", str(exc.exception))
        with patch.object(subject, "process", return_value=self.response(b"PRIVATE", self.warning)):
            for engine in ("poppler", "mupdf"):
                with self.assertRaises(ValueError):
                    subject.extract(Path("PRIVATE.pdf"), 202, engine)

    def test_carrier_and_scope_refused_before_extractor(self):
        with patch.object(subject, "process") as run:
            with self.assertRaises(ValueError):
                subject.extract(Path("PRIVATE.pdf"), 60, "poppler")
            run.assert_not_called()
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value={"byte_count": 1}), \
             patch.object(subject, "_version") as version:
            with self.assertRaises(ValueError):
                subject.compare(Path("PRIVATE.pdf"))
            version.assert_not_called()

    def test_encrypted_carrier_refused_before_mupdf(self):
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value=subject.CARRIER), \
             patch.object(subject, "_version", return_value="24.02.0"), \
             patch.object(subject, "_run", return_value="Pages: 223\nEncrypted: yes\n"), \
             patch.object(subject, "process") as run:
            with self.assertRaises(ValueError):
                subject.compare(Path("PRIVATE.pdf"))
            run.assert_not_called()


    def test_cli_refusal_identifies_actual_engine_page_and_safe_warning_counts(self):
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value=subject.CARRIER), \
             patch.object(subject, "_version", return_value="24.02.0"), \
             patch.object(subject, "_run", return_value="Pages: 223\nEncrypted: no\n"), \
             patch.object(subject, "process", side_effect=[
                 self.response(b"", b"mutool version 1.23.10\n"),
                 self.response(b"Control text\n", subject.ICC_STDERR),
                 self.response(b"PRIVATE_PROSE", self.warning),
                 self.response(b"PRIVATE_PROSE", b"warning: PRIVATE_FONT\n"),
             ]) as run, redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            with self.assertRaises(SystemExit) as exc:
                subject.main(["PRIVATE.pdf"])
        self.assertEqual(exc.exception.code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("PRIVATE", err.getvalue())
        diagnostic = json.loads(err.getvalue().split("no receipt generated. ", 1)[1])
        self.assertEqual(diagnostic, {
            "stage": "extraction", "reason": "WARNING_SURFACE_MISMATCH",
            "engine": "mupdf", "physical_page": 59, "exit_code": 0,
            "stderr_present": True, "warning_classes": {"UNKNOWN_PROVIDER_LINE": 1},
        })
        self.assertEqual(run.call_count, 4)

    def test_extraction_failure_codes_keep_provider_bytes_private(self):
        cases = [
            (self.response(b"PRIVATE", self.warning, 3), "NONZERO_EXIT", 3, {subject.FONT_CLASS: 15}),
            (self.response(b"\xffPRIVATE", self.warning), "INVALID_UTF8", 0, {subject.FONT_CLASS: 15}),
            (self.response(b"X" * (subject.MAX_CANONICAL + 1), self.warning), "SIZE_CAP", 0, {subject.FONT_CLASS: 15}),
            (subprocess.TimeoutExpired(["PRIVATE"], 90, output=b"PRIVATE", stderr=b"PRIVATE"), "TIMEOUT", None, {"UNKNOWN_PROVIDER_LINE": 1}),
            (OSError("PRIVATE"), "EXECUTION_ERROR", None, None),
        ]
        for response, reason, code, counts in cases:
            with self.subTest(reason=reason), patch.object(subject, "process", side_effect=[response]):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.extract(Path("PRIVATE.pdf"), 59, "poppler")
                d = exc.exception.diagnostic
                self.assertEqual((d["stage"], d["engine"], d["physical_page"]), ("extraction", "poppler", 59))
                self.assertEqual((d["reason"], d["exit_code"], d["warning_classes"]), (reason, code, counts))
                self.assertNotIn("PRIVATE", json.dumps(d))

    def test_metadata_and_version_refusal_are_distinct(self):
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value=subject.CARRIER):
            with patch.object(subject, "_version", return_value="PRIVATE"):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.compare(Path("PRIVATE.pdf"))
                self.assertEqual((exc.exception.diagnostic["stage"], exc.exception.diagnostic["reason"],
                                  exc.exception.diagnostic["engine"]), ("tool_version", "VERSION_MISMATCH", "pdfinfo"))
                self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))
            with patch.object(subject, "_version", return_value="24.02.0"), \
                 patch.object(subject, "_run", return_value="Pages: 223\nEncrypted: PRIVATE\n"):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.compare(Path("PRIVATE.pdf"))
                self.assertEqual(exc.exception.diagnostic["reason"], "ENCRYPTION_GATE")
                self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))
            with patch.object(subject, "_version", return_value="24.02.0"), \
                 patch.object(subject, "_run", side_effect=subject.PdfPreflightFailure(
                     "metadata", "STDERR_WARNING", "PRIVATE", exit_code=0, stderr_present=True)):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.compare(Path("PRIVATE.pdf"))
                self.assertEqual(exc.exception.diagnostic["reason"], "STDERR_WARNING")
                self.assertTrue(exc.exception.diagnostic["stderr_present"])
                self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))

    def test_exact_icc_requires_fresh_control(self):
        icc = subject.ICC_STDERR
        with patch.object(subject, "process", return_value=self.response(b"Sample", icc)):
            with self.assertRaises(subject.ComparisonFailure):
                subject.extract(Path("PRIVATE.pdf"), 59, "mupdf")
            text, metadata = subject.extract(Path("PRIVATE.pdf"), 59, "mupdf",
                                             icc_control_verified=True)
            self.assertEqual(text, "Sample")
            self.assertEqual(metadata["warning_classes"], {subject.ICC_CLASS: 1})
        for bad in (b"", icc + icc, icc + b"PRIVATE\n", b"PRIVATE\n" + icc,
                    icc[:-1], b" " + icc, icc.replace(b"\n", b"\r\n")):
            with self.subTest(stderr_length=len(bad)), patch.object(
                    subject, "process", return_value=self.response(b"PRIVATE", bad)):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.extract(Path("PRIVATE.pdf"), 59, "mupdf", icc_control_verified=True)
                self.assertEqual(exc.exception.diagnostic["reason"], "WARNING_SURFACE_MISMATCH")
                self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))

    def test_control_must_match_text_exit_and_exact_warning(self):
        good = self.response(b"Control text\n", subject.ICC_STDERR)
        with patch.object(subject, "process", return_value=good) as run:
            receipt = subject.verify_mupdf_control()
            self.assertEqual(receipt, {"synthetic_text_exact": True, "exact_sole_icc_warning": True,
                                       "exit_code": 0, "version": "1.23.10"})
            self.assertEqual(run.call_args.args[0][:5], ["mutool", "draw", "-q", "-F", "txt"])
        for bad in (self.response(b"PRIVATE", subject.ICC_STDERR),
                    self.response(b"Control text", b""),
                    self.response(b"Control text", subject.ICC_STDERR * 2),
                    self.response(b"Control text", subject.ICC_STDERR + b"PRIVATE\n"),
                    self.response(b"Control text", subject.ICC_STDERR, 1)):
            with patch.object(subject, "process", return_value=bad):
                with self.assertRaises(subject.ComparisonFailure) as exc:
                    subject.verify_mupdf_control()
                self.assertEqual(exc.exception.diagnostic["stage"], "warning_control")
                self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))

    def test_version_and_control_gate_precede_carrier_extraction(self):
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value=subject.CARRIER), \
             patch.object(subject, "_version", return_value="24.02.0"), \
             patch.object(subject, "_run", return_value="Pages: 223\nEncrypted: no\n"):
            for responses, stage in [
                ([self.response(b"", b"mutool version 1.23.11\n")], "tool_version"),
                ([self.response(b"", b"mutool version 1.23.10\n"),
                  self.response(b"PRIVATE", subject.ICC_STDERR)], "warning_control"),
            ]:
                with patch.object(subject, "process", side_effect=responses) as run:
                    with self.assertRaises(subject.ComparisonFailure) as exc:
                        subject.compare(Path("PRIVATE.pdf"))
                    self.assertEqual(exc.exception.diagnostic["stage"], stage)
                    self.assertEqual(run.call_count, len(responses))
                    self.assertNotIn("PRIVATE", json.dumps(exc.exception.diagnostic))

    def test_full_candidate_replay_has_five_scoped_rows_and_no_accuracy(self):
        responses = [self.response(b"", b"mutool version 1.23.10\n"),
                     self.response(b"Control text", subject.ICC_STDERR)]
        for page in subject.PAGES:
            responses.extend([self.response(b"Sample", self.warning if page in subject.WARNED else b""),
                              self.response(b"Sample", subject.ICC_STDERR)])
        with patch.object(subject.Path, "resolve", return_value=Path("PRIVATE.pdf")), \
             patch.object(subject, "file_identity", return_value=subject.CARRIER), \
             patch.object(subject, "_version", return_value="24.02.0"), \
             patch.object(subject, "_run", return_value="Pages: 223\nEncrypted: no\n"), \
             patch.object(subject, "process", side_effect=responses) as run:
            receipt = subject.compare(Path("PRIVATE.pdf"))
        self.assertEqual(run.call_count, 12)
        self.assertEqual([row["physical_page"] for row in receipt["pages"]], list(subject.PAGES))
        self.assertTrue(receipt["mupdf_warning_control"]["exact_sole_icc_warning"])
        self.assertTrue(all(row["mupdf"]["warning_classes"] == {subject.ICC_CLASS: 1}
                            for row in receipt["pages"]))
        self.assertEqual(receipt["accuracy_status"], "NOT_RUN")
        self.assertEqual(receipt["strict_text_layer_qualification"], "NOT_QUALIFIED")
        self.assertFalse(receipt["admitted_for_calibration"])
        self.assertFalse(receipt["m2_parity_admissible"])
        self.assertNotIn("Sample", json.dumps(receipt))
