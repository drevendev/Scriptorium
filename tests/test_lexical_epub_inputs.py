"""Private lexical richness commands reuse the reviewed local EPUB projection."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.epub import extract_epub
from test_epub import book


COMMANDS = (
    ("lexical-windows", ["--window-size", "2", "--random-baseline", "--dispersion"]),
    ("lexical-richness", ["--sample-size", "2", "--sample-size", "100"]),
)


class LexicalEpubInputTests(unittest.TestCase):
    def test_explicit_kinds_match_staged_text_in_every_format(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            a, b = root / "a.epub", root / "b.epub"
            a.write_bytes(book())
            b.write_bytes(book(chapter2=(
                '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
                '<p>Редчайшееслово. Другой мир.</p></body></html>'
            ).encode("utf-8")))
            at, bt = root / "a.txt", root / "b.txt"
            at.write_bytes(extract_epub(a.read_bytes())[0])
            bt.write_bytes(extract_epub(b.read_bytes())[0])
            for command, options in COMMANDS:
                def run(left, right, fmt, flags=()):
                    with contextlib.redirect_stdout(io.StringIO()) as stdout:
                        self.assertEqual(cli.main([
                            command, str(left), str(right), *options, "--format", fmt, *flags
                        ]), 0)
                    return stdout.getvalue()

                for fmt in ("json", "csv", "html", "markdown"):
                    expected = run(at, bt, fmt)
                    for left, right, lk, rk in (
                        (a, b, "epub", "epub"), (a, bt, "epub", "text"),
                        (at, b, "text", "epub"), (at, bt, "text", "text"),
                    ):
                        with self.subTest(command=command, fmt=fmt, left=lk, right=rk):
                            flags = ["--left-kind", lk, "--right-kind", rk]
                            actual = run(left, right, fmt, flags)
                            self.assertEqual(actual, expected)
                            for private in ("Редчайшееслово", "Первый", "EXCLUDE", str(root)):
                                self.assertNotIn(private, actual)
                            if fmt == "json":
                                self.assertFalse(json.loads(actual)["public_release_ready"])
                target = root / (command + ".json")
                args = [command, str(a), str(b), *options, "--left-kind", "epub",
                        "--right-kind", "epub", "--format", "json", "--output", str(target)]
                self.assertEqual(cli.main(args), 0)
                original = target.read_bytes()
                self.assertEqual(original, run(at, bt, "json").encode("utf-8"))
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main(args)
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), original)

    def test_bad_or_partial_source_kinds_do_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, other = root / "a.epub", root / "b.txt"
            other.write_text("Редчайшееслово", encoding="utf-8")
            output = root / "report.json"
            for command, options in COMMANDS:
                def refuse(flags):
                    with contextlib.redirect_stdout(io.StringIO()) as out, \
                         contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as exc:
                        cli.main([command, str(source), str(other), *options, *flags,
                                  "--format", "json", "--output", str(output)])
                    self.assertEqual(exc.exception.code, 2)
                    self.assertEqual(out.getvalue(), "")
                    self.assertNotIn(str(root), err.getvalue())
                    self.assertNotIn("Редчайшееслово", err.getvalue())
                    self.assertFalse(output.exists())

                source.write_bytes(book())
                for flags in ([], ["--left-kind", "epub"], ["--right-kind", "text"]):
                    refuse(flags)
                kinds = ["--left-kind", "epub", "--right-kind", "text"]
                for invalid in (b"not an EPUB", book(missing={"OPS/chapter-1.xhtml"})):
                    source.write_bytes(invalid)
                    refuse(kinds)
                source.write_bytes(book())
                other.write_text("", encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main([command, str(source), str(other), *options, *kinds,
                                               "--format", "json"]), 0)
                report = json.loads(out.getvalue())
                self.assertEqual(report["right"]["word_tokens"], 0)
                if command == "lexical-windows":
                    self.assertIsNone(report["right_minus_left_mean_forms"])
                else:
                    self.assertTrue(all(row["right_expected_distinct_forms"] is None
                                        for row in report["rows"]))
                other.write_text("Редчайшееслово", encoding="utf-8")
