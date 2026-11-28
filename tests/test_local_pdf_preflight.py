"""Local PDF preflight regressions using synthetic provider responses."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import hashlib
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scriptorium.local_pdf_preflight import file_identity, main, preflight


class LocalPdfPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "synthetic.pdf"
        self.path.write_bytes(b"%PDF-1.4\nsynthetic")

    def fake_run(self, args, **kwargs):
        if args[-1] == "-v":
            return f"{args[0]} version 24.02.0\n"
        if args[0] == "pdfinfo":
            return "Pages: 3\n"
        return "private words\n" if args[2] == "1" else " \n"

    def test_source_free_sorted_samples(self):
        with patch("scriptorium.local_pdf_preflight._run", side_effect=self.fake_run):
            report = preflight(self.path, [3, 1])
        self.assertEqual(report["physical_page_count"], 3)
        self.assertEqual(report["carrier"], file_identity(self.path))
        self.assertEqual(report["sampled_text_layer"], [
            {"physical_page": 1, "extracted_codepoints_including_whitespace": 14,
             "non_whitespace_codepoints": 12},
            {"physical_page": 3, "extracted_codepoints_including_whitespace": 2,
             "non_whitespace_codepoints": 0},
        ])
        self.assertNotIn("private words", str(report))
        self.assertNotIn(str(self.path), str(report))
        self.assertFalse(report["literary_body_frozen"])
        self.assertFalse(report["m2_parity_admissible"])

    def test_invalid_sample_fails_closed(self):
        for pages in ([], [0], [True], [1, 1], [4], list(range(1, 34))):
            with self.subTest(pages=pages):
                with patch("scriptorium.local_pdf_preflight._run", side_effect=self.fake_run):
                    with self.assertRaises(ValueError):
                        preflight(self.path, pages)

    def test_invalid_signature(self):
        self.path.write_bytes(b"not a pdf")
        with self.assertRaises(ValueError):
            file_identity(self.path)

    def test_mutated_carrier_rejected(self):
        def mutate(args, **kwargs):
            result = self.fake_run(args, **kwargs)
            if args[0] == "pdftotext" and args[-1] == "-":
                self.path.write_bytes(b"%PDF-1.4\nchanged")
            return result
        with patch("scriptorium.local_pdf_preflight._run", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "changed"):
                preflight(self.path, [1])

    def test_ambiguous_count_rejected(self):
        def ambiguous(args, **kwargs):
            if args[0] == "pdfinfo" and args[-1] != "-v":
                return "Pages: 3\nPages: 4\n"
            return self.fake_run(args, **kwargs)
        with patch("scriptorium.local_pdf_preflight._run", side_effect=ambiguous):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                preflight(self.path, [1])

    def test_expected_digest_preserves_receipt(self):
        expected = file_identity(self.path)["sha256"]
        with patch("scriptorium.local_pdf_preflight._run", side_effect=self.fake_run):
            unpinned = preflight(self.path, [1])
            pinned = preflight(self.path, [1], expected_sha256=expected.upper())
        self.assertEqual(pinned, unpinned)

    def test_bad_digest_rejected_before_pdf_tools(self):
        for expected in ("0" * 64, "", "g" * 64, "a" * 63, "a" * 64 + "\n", True):
            with self.subTest(expected=expected):
                with patch("scriptorium.local_pdf_preflight._run") as run:
                    with self.assertRaises(ValueError):
                        preflight(self.path, [1], expected_sha256=expected)
                    run.assert_not_called()

    def test_cli_wrong_carrier_emits_no_receipt(self):
        stdout, stderr = StringIO(), StringIO()
        with patch("scriptorium.local_pdf_preflight._run") as run:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as failure:
                    main([str(self.path), "--pages", "1", "--expect-sha256", "0" * 64])
            run.assert_not_called()
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn(str(self.path), stderr.getvalue())

    def test_complete_inventory_and_framed_digest(self):
        expected = file_identity(self.path)["sha256"]
        with patch("scriptorium.local_pdf_preflight._run", side_effect=self.fake_run):
            report = preflight(self.path, None, expected_sha256=expected, expected_page_count=3)
        chunks = [b"private words\n", b" \n", b" \n"]
        digest = hashlib.sha256(b"".join(len(c).to_bytes(8, "big") + c for c in chunks)).hexdigest()
        self.assertEqual(report["output_sha256"], digest)
        self.assertEqual(report["output_utf8_bytes"], 18)
        self.assertEqual(report["total_extracted_codepoints"], 18)
        self.assertEqual(report["total_non_whitespace_codepoints"], 12)
        self.assertEqual(report["pages_with_non_whitespace"], 1)
        self.assertEqual(report["pages_without_non_whitespace"], 2)
        self.assertEqual(report["coverage"], "ALL_PHYSICAL_PAGES")
        self.assertEqual(report["extraction_strategy"], "MIXED_LAYER_REQUIRES_COLLATION")
        self.assertEqual([row["physical_page"] for row in report["sampled_text_layer"]], [1, 2, 3])
        self.assertNotIn("private words", str(report))
        self.assertFalse(report["literary_body_frozen"])
        self.assertFalse(report["m2_parity_admissible"])

    def test_complete_requires_pins_and_refuses_count_drift(self):
        expected = file_identity(self.path)["sha256"]
        for sha, count in [(None, 3), (expected, None), (expected, 0),
                           (expected, True), (expected, 1025), ("0" * 64, 3)]:
            with self.subTest(sha=sha, count=count):
                with patch("scriptorium.local_pdf_preflight._run") as run:
                    with self.assertRaises(ValueError):
                        preflight(self.path, None, expected_sha256=sha, expected_page_count=count)
                    run.assert_not_called()
        with patch("scriptorium.local_pdf_preflight._run", side_effect=self.fake_run) as run:
            with self.assertRaisesRegex(ValueError, "page count"):
                preflight(self.path, None, expected_sha256=expected, expected_page_count=4)
            self.assertFalse(any(call.args[0][0] == "pdftotext" and "-f" in call.args[0]
                                 for call in run.call_args_list))

    def test_complete_refuses_partial_extraction(self):
        expected = file_identity(self.path)["sha256"]
        def fail_middle(args, **kwargs):
            if args[0] == "pdftotext" and "-f" in args and args[2] == "2":
                raise ValueError("tool failure")
            return self.fake_run(args, **kwargs)
        with patch("scriptorium.local_pdf_preflight._run", side_effect=fail_middle):
            with redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as failure:
                    main([str(self.path), "--all-pages", "--expect-page-count", "3",
                          "--expect-sha256", expected])
            self.assertEqual(failure.exception.code, 2)
            self.assertEqual(stdout.getvalue(), "")

    def run_cli_failure(self, side_effect, *, expected=None):
        stdout, stderr = StringIO(), StringIO()
        if expected is None:
            expected = file_identity(self.path)["sha256"]
        with patch("scriptorium.local_pdf_preflight.subprocess.run", side_effect=side_effect) as run:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as failure:
                    main([str(self.path), "--all-pages", "--expect-page-count", "3",
                          "--expect-sha256", expected])
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(stdout.getvalue(), "")
        message = stderr.getvalue()
        for secret in ("private words", "private provider warning", str(self.path)):
            self.assertNotIn(secret, message)
        prefix = "PDF preflight failed; no receipt generated. "
        self.assertTrue(message.startswith(prefix))
        diagnostic = json.loads(message[len(prefix):])
        self.assertEqual(set(diagnostic), {"stage", "reason", "tool", "tool_version",
                                          "physical_page", "exit_code", "stderr_present"})
        return diagnostic, run

    def provider_response(self, args, **kwargs):
        if args[-1] == "-v":
            return subprocess.CompletedProcess(args, 0, b"", f"{args[0]} version 24.02.0\n".encode())
        if args[0] == "pdfinfo":
            return subprocess.CompletedProcess(args, 0, b"Pages: 3\n", b"")
        return subprocess.CompletedProcess(args, 0, b"private words\n", b"")

    def test_cli_warning_fails_closed_with_exact_page_and_no_provider_text(self):
        def warning(args, **kwargs):
            if args[0] == "pdftotext" and "-f" in args and args[2] == "2":
                return subprocess.CompletedProcess(args, 0, b"private words", b"private provider warning")
            return self.provider_response(args, **kwargs)
        diagnostic, run = self.run_cli_failure(warning)
        self.assertEqual(diagnostic, {"stage": "extraction", "reason": "STDERR_WARNING",
                                     "tool": "pdftotext", "tool_version": "24.02.0",
                                     "physical_page": 2, "exit_code": 0, "stderr_present": True})
        self.assertFalse(any("-f" in c.args[0] and c.args[0][2] == "3" for c in run.call_args_list))

    def test_cli_metadata_nonzero_and_count_mismatch_are_distinct(self):
        for response, reason, code, warning in [
            ((1, b"private words", b"private provider warning"), "NONZERO_EXIT", 1, True),
            ((0, b"Pages: 4\n", b""), "PAGE_COUNT_MISMATCH", 0, False),
            ((0, b"private words", b""), "AMBIGUOUS_PAGE_COUNT", 0, False),
            ((0, b"\xff", b""), "INVALID_UTF8", 0, False),
        ]:
            with self.subTest(reason=reason):
                def metadata(args, **kwargs):
                    if args[0] == "pdfinfo" and args[-1] != "-v":
                        return subprocess.CompletedProcess(args, *response)
                    return self.provider_response(args, **kwargs)
                diagnostic, run = self.run_cli_failure(metadata)
                self.assertEqual(diagnostic, {"stage": "metadata", "reason": reason,
                                             "tool": "pdfinfo", "tool_version": "24.02.0",
                                             "physical_page": None, "exit_code": code,
                                             "stderr_present": warning})
                self.assertFalse(any("-f" in c.args[0] for c in run.call_args_list))

    def test_cli_version_failure_and_transient_execution_are_distinct(self):
        for error, reason, warning in [
            (OSError("private provider warning"), "EXECUTION_ERROR", None),
            (subprocess.TimeoutExpired(["private words"], 90, stderr=b"private provider warning"),
             "TIMEOUT", True),
        ]:
            with self.subTest(reason=reason):
                diagnostic, run = self.run_cli_failure(error)
                self.assertEqual(diagnostic, {"stage": "tool_version", "reason": reason,
                                             "tool": "pdfinfo", "tool_version": None,
                                             "physical_page": None, "exit_code": None,
                                             "stderr_present": warning})
                self.assertEqual(run.call_count, 1)

    def test_cli_signature_and_hash_fail_before_provider(self):
        diagnostic, run = self.run_cli_failure(self.provider_response, expected="0" * 64)
        self.assertEqual(diagnostic["reason"], "SHA256_MISMATCH")
        self.assertEqual(diagnostic["stage"], "carrier_identity")
        run.assert_not_called()
        self.path.write_bytes(b"private words")
        diagnostic, run = self.run_cli_failure(self.provider_response, expected="0" * 64)
        self.assertEqual(diagnostic["reason"], "INVALID_SIGNATURE")
        self.assertEqual(diagnostic["stage"], "carrier_identity")
        run.assert_not_called()
