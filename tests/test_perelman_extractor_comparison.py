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
        self.assertEqual(run.call_count, 3)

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
