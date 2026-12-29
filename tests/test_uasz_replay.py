"""Exact local UASZ JSON/HTML replay, without parsing untrusted saved content."""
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

    def test_check_is_read_only_and_wrong_format_refused(self):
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

    def test_html_exact_replay_and_refusals(self):
        args = self.args + ["--format", "html"]
        for raw, words in ((b"cat dog", b"cat\ndog\n"),
                           (b"cat " * 3000, b""),
                           (self.raw, b"cat\ndog\n"),
                           (b"cat dog " * 1600, b"cat\n")):
            with self.subTest(length=len(raw), dictionary=bool(words)):
                self.source.write_bytes(raw)
                self.dictionary.write_bytes(words)
                self.saved.unlink(missing_ok=True)
                self.assertEqual(cli.main(args + ["--output", str(self.saved)]), 0)
                original = self.saved.read_bytes()
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(cli.main(args + ["--check", str(self.saved)]), 0)
                self.assertIn("PASS: exact UASZ HTML replay", out.getvalue())
                self.assertNotIn("<html", out.getvalue())
                for bad in (b"X" + original[1:], original[:-1], original + b"x",
                            b"PRIVATE-CONTENT\xff"):
                    self.saved.write_bytes(bad)
                    self.check_fail(["--format", "html"])
                self.saved.write_bytes(original)
                self.source.write_bytes(raw + b"\n")
                self.check_fail(["--format", "html"])
                self.source.write_bytes(raw)
                self.dictionary.write_bytes(b"other\n")
                self.check_fail(["--format", "html"])
                self.dictionary.write_bytes(words)
                self.check_fail(["--format", "html", "--dictionary-profile", "other"])
                self.check_fail(["--format", "html", "--output", str(self.root / "new")])
                self.assertFalse((self.root / "new").exists())
                self.assertEqual(self.saved.read_bytes(), original)
        for target in (self.root, self.root / "missing"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--check", str(target)])
        link = self.root / "link"
        try:
            link.symlink_to(self.saved)
        except (OSError, NotImplementedError):
            return
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(args + ["--check", str(link)])
        self.assertEqual(self.saved.read_bytes(), original)

    def test_redirected_reports_match_files_and_replay_under_text_stream_policies(self):
        for kind in ("json", "html", "csv"):
            with self.subTest(format=kind):
                args = self.args + ["--format", kind, "--dictionary-profile", "словарь"]
                target = self.root / ("canonical." + kind)
                self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
                canonical = target.read_bytes()
                self.assertIn("словарь".encode("utf-8"), canonical)
                for encoding in ("utf-8", "cp1251", "ascii"):
                    for newline in ("\n", "\r\n"):
                        with self.subTest(encoding=encoding, newline=newline):
                            with io.BytesIO() as raw:
                                with io.TextIOWrapper(raw, encoding=encoding, newline=newline) as stream:
                                    with contextlib.redirect_stdout(stream):
                                        self.assertEqual(cli.main(args), 0)
                                    stream.flush()
                                    self.assertEqual(raw.getvalue(), canonical)
                text = io.StringIO()
                with contextlib.redirect_stdout(text):
                    self.assertEqual(cli.main(args), 0)
                self.assertEqual(text.getvalue().encode("utf-8"), canonical)
                self.saved.write_bytes(canonical)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(cli.main(args + ["--check", str(self.saved)]), 0)
                self.assertEqual(self.saved.read_bytes(), canonical)

    def test_book_scale_report_above_scalar_report_limit(self):
        self.source.write_bytes(b"cat " * 1_100_000)
        original = self.generate()
        self.assertGreater(len(original), 2 * 1024 * 1024)
        self.check_pass()
        self.saved.write_bytes(original + b"x")
        self.check_fail()


if __name__ == "__main__":
    unittest.main()
