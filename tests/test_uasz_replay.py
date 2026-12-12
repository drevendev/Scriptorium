"""Exact local UASZ JSON replay, without parsing untrusted saved content."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli


class UaszReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "PRIVATE-SOURCE"
        self.dictionary = self.root / "PRIVATE-DICTIONARY"
        self.saved = self.root / "PRIVATE-REPORT"
        self.raw = b"cat dog " * 1501
        self.source.write_bytes(self.raw)
        self.dictionary.write_text("cat\ndog\n", encoding="utf-8")
        self.args = ["uasz-dynamics", str(self.source), "--dictionary", str(self.dictionary),
                     "--dictionary-profile", "test-dictionary"]

    def generate(self):
        self.assertEqual(cli.main(self.args + ["--output", str(self.saved)]), 0)
        return self.saved.read_bytes()

    def check_pass(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(self.args + ["--check", str(self.saved)]), 0)
        self.assertIn("PASS: exact UASZ JSON replay", out.getvalue())
        self.assertIn("not FantLab parity", out.getvalue())
        self.assertNotIn(str(self.root), out.getvalue())

    def check_fail(self, extra=()):
        before = self.saved.read_bytes()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as exc:
            cli.main(self.args + ["--check", str(self.saved), *extra])
        self.assertEqual(exc.exception.code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn(str(self.root), err.getvalue())
        self.assertNotIn("PRIVATE-CONTENT", err.getvalue())
        self.assertEqual(self.saved.read_bytes(), before)

    def test_exact_replay_normalized_dictionary_identity(self):
        original = self.generate()
        self.check_pass()
        self.dictionary.write_text("DOG\nCAT\ncat\n", encoding="utf-8")
        self.check_pass()
        self.assertEqual(self.saved.read_bytes(), original)

    def test_source_dictionary_and_profile_mismatches(self):
        self.generate()
        self.source.write_bytes(self.raw + b"\n")
        self.check_fail()
        self.source.write_bytes(self.raw)
        self.dictionary.write_text("cat\n", encoding="utf-8")
        self.check_fail()
        self.dictionary.write_text("cat\ndog\n", encoding="utf-8")
        self.check_fail(["--dictionary-profile", "other-dictionary"])
        self.check_pass()

    def test_changed_counts_malformed_and_noncanonical_bytes(self):
        original = self.generate()
        altered = original.replace(b'"counts":[2,2,2]', b'"counts":[2,1,2]')
        self.assertNotEqual(altered, original)
        self.assertEqual(len(altered), len(original))
        for value in (altered, b"PRIVATE-CONTENT\xff", original + b"\n", original[:-1],
                      original.replace(b'"mean":2.0', b'"mean":2,"mean":2.0')):
            with self.subTest(length=len(value)):
                self.saved.write_bytes(value)
                self.check_fail()
        self.saved.write_bytes(original)
        self.check_pass()

    def test_check_is_read_only_and_json_only(self):
        self.generate()
        destination = self.root / "not-created"
        self.check_fail(["--output", str(destination)])
        self.check_fail(["--format", "html"])
        self.assertFalse(destination.exists())

    def test_short_and_explicit_empty_dictionary_replay(self):
        self.source.write_bytes(b"cat dog")
        self.generate()
        self.check_pass()
        self.saved.unlink()
        self.source.write_bytes(self.raw)
        self.dictionary.write_bytes(b"")
        self.generate()
        self.check_pass()

    def test_book_scale_report_above_scalar_report_limit(self):
        self.source.write_bytes(b"cat " * 1_100_000)
        original = self.generate()
        self.assertGreater(len(original), 2 * 1024 * 1024)
        self.check_pass()
        self.saved.write_bytes(original + b"x")
        self.check_fail()


if __name__ == "__main__":
    unittest.main()
