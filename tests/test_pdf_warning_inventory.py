import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scriptorium.local_pdf_preflight import file_identity
from scriptorium.pdf_warning_inventory import inventory, warning_classes


class WarningInventoryTests(unittest.TestCase):
    def test_classification_does_not_expose_parameters(self):
        actual = warning_classes(b"Syntax Error (123): Unknown font tag 'PRIVATE'\n"
                                 b"Syntax Warning: Bad annotation destination\n"
                                 b"Syntax Error: secret prose\nprivate continuation\n")
        self.assertEqual(actual, {"SYNTAX_ERROR/FONT_TAG": 1, "SYNTAX_WARNING/ANNOTATION_DESTINATION": 1,
                                  "SYNTAX_ERROR/UNKNOWN_DETAIL": 1, "UNKNOWN_PROVIDER_LINE": 1})
        self.assertEqual(warning_classes(b""), {})
        self.assertEqual(warning_classes(b"\n"), {"UNKNOWN_PROVIDER_LINE": 1})

    def run_inventory(self, responses, *, bad_pin=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "carrier.pdf"
            path.write_bytes(b"%PDF-1.4\nsynthetic")
            digest = file_identity(path)["sha256"]
            with patch("scriptorium.pdf_warning_inventory._version", return_value="24.02.0"), \
                 patch("scriptorium.pdf_warning_inventory._run", return_value="Pages: 3\n"), \
                 patch("scriptorium.pdf_warning_inventory.subprocess.run", side_effect=responses) as run:
                if bad_pin:
                    with self.assertRaises(ValueError):
                        inventory(path, "0" * 64, 3)
                    run.assert_not_called()
                    return
                result = inventory(path, digest, 3)
                for call in run.call_args_list:
                    self.assertEqual(call.kwargs["stdout"], subprocess.DEVNULL)
                    self.assertEqual(call.kwargs["stderr"], subprocess.PIPE)
                self.assertNotIn("PRIVATE", json.dumps(result))
                return result, run.call_count

    @staticmethod
    def response(stderr=b"", code=0):
        return subprocess.CompletedProcess([], code, None, stderr)

    def test_warning_aggregation_and_no_qualification(self):
        warning = b"Syntax Error: Unknown font tag 'PRIVATE'\n"
        result, calls = self.run_inventory([self.response(warning * 2), self.response(), self.response(warning)])
        self.assertEqual(calls, 3)
        self.assertEqual(result["coverage"], "ALL_PHYSICAL_PAGES")
        self.assertEqual(result["class_counts"], {"SYNTAX_ERROR/FONT_TAG": 3})
        self.assertEqual(result["class_physical_pages"], {"SYNTAX_ERROR/FONT_TAG": [1, 3]})
        self.assertEqual(result["pages_with_observed_stderr"], 2)
        self.assertEqual(result["strict_text_layer_qualification"], "NOT_QUALIFIED_BY_DIAGNOSTIC")
        self.assertEqual(result["extraction_strategy"], "NOT_RUN")
        self.assertFalse(result["admitted_for_calibration"])

    def test_nonzero_or_permission_stops(self):
        for response in [self.response(b"PRIVATE", 3), self.response(b"Permission Error: PRIVATE")]:
            with self.subTest(code=response.returncode):
                result, calls = self.run_inventory([response])
                self.assertEqual(calls, 1)
                self.assertEqual(result["coverage"], "PARTIAL")

    def test_timeout_and_wrong_pin(self):
        result, calls = self.run_inventory([subprocess.TimeoutExpired(["PRIVATE"], 30)])
        self.assertEqual(calls, 1)
        self.assertEqual(result["coverage"], "PARTIAL")
        self.assertIsNone(result["pages"][0]["classes"])
        self.run_inventory([], bad_pin=True)
