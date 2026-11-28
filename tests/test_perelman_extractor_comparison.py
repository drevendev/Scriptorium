import json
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
