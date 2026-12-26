"""UASZ reports reuse the accepted in-memory EPUB body projection."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.epub import extract_epub
from test_epub import book


class UaszEpubTests(unittest.TestCase):
    def test_book_length_series_matches_extracted_text_and_replays(self):
        # Distinct synthetic words keep the compressed fixture within EPUB limits.
        tokens = ["кот" if i % 2 == 0 else
                  "слово" + "".join(chr(1072 + (i // 32**j) % 32)
                                    for j in range(3))
                  for i in range(3002)]
        chapter = ('<html xmlns="http://www.w3.org/1999/xhtml"><body><p>'
                   + " ".join(tokens) + '</p></body></html>').encode("utf-8")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, staged, dictionary = (root / name for name in
                                          ("PRIVATE.epub", "PRIVATE.txt", "PRIVATE.dict"))
            source.write_bytes(book(chapter1=chapter))
            body, _ = extract_epub(source.read_bytes())
            staged.write_bytes(body)
            dictionary.write_text("кот\n", encoding="utf-8")
            common = ["--dictionary", str(dictionary), "--dictionary-profile", "test"]
            def args(path, kind, fmt):
                return ["uasz-dynamics", str(path), "--input-kind", kind,
                        *common, "--format", fmt]
            for fmt in ("json", "csv", "html"):
                with self.subTest(format=fmt):
                    target, expected = root / ("actual." + fmt), root / ("expected." + fmt)
                    self.assertEqual(cli.main(args(source, "epub", fmt) +
                                              ["--output", str(target)]), 0)
                    self.assertEqual(cli.main(args(staged, "text", fmt) +
                                              ["--output", str(expected)]), 0)
                    actual = target.read_bytes()
                    self.assertEqual(actual, expected.read_bytes())
                    for private in (str(root).encode(), "Последняя строка".encode(), b"PRIVATE"):
                        self.assertNotIn(private, actual)
                    if fmt == "json":
                        report = json.loads(actual)
                        self.assertGreater(report["dynamics"]["window_count"], 0)
                        self.assertEqual(report["source"]["raw_sha256"], sha256(body).hexdigest())
                        self.assertFalse(report["source"]["source_text_embedded"])
                    if fmt != "html":
                        for path, kind in ((source, "epub"), (staged, "text")):
                            with contextlib.redirect_stdout(io.StringIO()):
                                self.assertEqual(cli.main(args(path, kind, fmt) +
                                                          ["--check", str(target)]), 0)
                        target.write_bytes(actual + b"x")
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                            cli.main(args(source, "epub", fmt) + ["--check", str(target)])
                        self.assertEqual(exc.exception.code, 2)
                        self.assertEqual(target.read_bytes(), actual + b"x")
                        target.write_bytes(actual)
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                        cli.main(args(source, "epub", fmt) + ["--output", str(target)])
                    self.assertEqual(exc.exception.code, 2)
                    self.assertEqual(target.read_bytes(), actual)

    def test_invalid_epub_and_stdin_refused_without_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, dictionary, target = root / "PRIVATE.epub", root / "dict", root / "out"
            dictionary.write_text("кот\n", encoding="utf-8")
            common = ["--dictionary", str(dictionary), "--dictionary-profile", "test",
                      "--output", str(target)]

            def refuse(path, kind):
                with contextlib.redirect_stdout(io.StringIO()) as out, \
                     contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as exc:
                    cli.main(["uasz-dynamics", str(path), "--input-kind", kind, *common])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn(str(root), err.getvalue())
                self.assertFalse(target.exists())

            for data in (b"not an EPUB", book(missing={"OPS/chapter-1.xhtml"})):
                source.write_bytes(data)
                refuse(source, "epub")
            source.write_bytes(book())
            refuse(source, "text")
            refuse("-", "epub")
