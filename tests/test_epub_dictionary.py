"""Private EPUB dictionary analysis uses the same bounded TXT engine and replay."""
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

from scriptorium import cli, epub
from scriptorium.analyze import build_local_analysis


def _book(extra=b""):
    # Distinct synthetic unknown forms keep the test well below the ZIP ratio cap.
    words = ["Кот", "пёс", *(f"слово{i}" for i in range(3000)), "кот", "пёс"]
    body = ("<html xmlns='http://www.w3.org/1999/xhtml'><body><p>" +
            " ".join(words) + ".</p></body></html>").encode("utf-8")
    data = BytesIO()
    with ZipFile(data, "w", compression=ZIP_STORED) as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", """<container xmlns='urn:oasis:names:tc:opendocument:xmlns:container' version='1.0'><rootfiles><rootfile full-path='book.opf' media-type='application/oebps-package+xml'/></rootfiles></container>""")
        archive.writestr("book.opf", """<package xmlns='http://www.idpf.org/2007/opf' version='3.0' unique-identifier='uid'><manifest><item id='c' href='body.xhtml' media-type='application/xhtml+xml'/></manifest><spine><itemref idref='c'/></spine></package>""")
        archive.writestr("body.xhtml", body)
        if extra:
            archive.writestr("cover.bin", extra)
    return data.getvalue(), words


class EpubDictionaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "PRIVATE-book.epub"
        self.source_bytes, self.words = _book()
        self.source.write_bytes(self.source_bytes)
        self.body, _ = epub.extract_epub(self.source_bytes)
        self.txt = self.root / "PRIVATE-extracted.txt"
        self.txt.write_bytes(self.body)
        self.dictionary = self.root / "PRIVATE-dictionary.txt"
        self.dictionary.write_text("КОТ\nПЁС\nНЕПУБЛИКУЕМЫЙСЛОВАРЬ\n", encoding="utf-8")
        self.options = ["--dictionary", str(self.dictionary), "--dictionary-profile", "local-v1"]
        self.report = self.root / "report.json"
        self.receipt = self.root / "receipt.json"

    def _refused(self, args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as failure:
            cli.main(args)
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("PRIVATE-", err.getvalue())
        self.assertNotIn("НЕПУБЛИКУЕМЫЙСЛОВАРЬ", err.getvalue())

    def test_dictionary_epub_matches_txt_all_formats_and_exact_windows(self):
        for fmt in ("json", "html", "csv", "markdown"):
            with self.subTest(format=fmt):
                left = self.root / ("epub." + fmt)
                right = self.root / ("txt." + fmt)
                self.assertEqual(cli.main(["epub", str(self.source), *self.options,
                                           "--format", fmt, "--output", str(left)]), 0)
                self.assertEqual(cli.main(["analyze", str(self.txt), *self.options,
                                           "--format", fmt, "--output", str(right)]), 0)
                self.assertEqual(left.read_bytes(), right.read_bytes())
                self.assertNotIn("НЕПУБЛИКУЕМЫЙСЛОВАРЬ".encode(), left.read_bytes())
                self.assertNotIn("Кот пёс слово0".encode(), left.read_bytes())
        report = json.loads((self.root / "epub.json").read_bytes())
        metrics = report["metrics"]
        prefix = "fantlab.vocabulary."
        self.assertEqual(metrics[prefix + "active_dictionary"]["value"], 2)
        self.assertEqual(metrics[prefix + "active_nondictionary"]["value"], 3000)
        normalized = [word.casefold() for word in self.words]
        windows = [len(set(normalized[i:i + 3000]) & {"кот", "пёс"})
                   for i in range(len(normalized) - 2999)]
        self.assertEqual(metrics[prefix + "uasz_3000"]["value"], sum(windows) / len(windows))
        for width in (10000, 100000):
            self.assertIsNone(metrics[prefix + f"uasz_{width}"]["value"])
        self.assertEqual(report["analyzer"]["dependencies"]["vocabulary_dictionary"]["lexeme_count"], 3)
        # Default analysis still omits dictionary-dependent values.
        default = self.root / "default.json"
        self.assertEqual(cli.main(["epub", str(self.source), "--output", str(default)]), 0)
        self.assertEqual(json.loads(default.read_bytes()), build_local_analysis(self.body))
        self.assertIsNone(json.loads(default.read_bytes())["metrics"][prefix + "uasz_3000"]["value"])

    def test_dictionary_and_archive_replay_keep_identities_separate(self):
        self.assertEqual(cli.main(["epub", str(self.source), *self.options,
                                   "--output", str(self.report), "--provenance-output", str(self.receipt)]), 0)
        saved = self.report.read_bytes(), self.receipt.read_bytes()
        self.assertNotIn("НЕПУБЛИКУЕМЫЙСЛОВАРЬ".encode(), saved[0] + saved[1])
        base = ["verify", "--epub", str(self.source), str(self.report), "--json"]
        for opts, archive_status in (([], "NOT_CHECKED"),
                                     (["--provenance", str(self.receipt)], "VERIFIED")):
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(cli.main([*base, *self.options, *opts]), 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["archive_identity"], archive_status)
            self.assertEqual(result["verified_metric_count"], 29)
            self.assertEqual(result["fantlab_parity"], "NOT_ESTABLISHED")
        self._refused(base)
        self._refused([*base, *self.options[:-1], "wrong-profile"])
        # Dictionary identity is the normalized set, not line order or raw bytes.
        self.dictionary.write_text("пёс\nкот\nкот\nнепубликуемыйсловарь\n", encoding="utf-8")
        with redirect_stdout(StringIO()):
            self.assertEqual(cli.main([*base, *self.options, "--provenance", str(self.receipt)]), 0)
        self.dictionary.write_text("кот\n", encoding="utf-8")
        self._refused([*base, *self.options])
        self.dictionary.write_text("пёс\nкот\nнепубликуемыйсловарь\n", encoding="utf-8")
        changed = self.root / "PRIVATE-other.epub"
        changed.write_bytes(_book(extra=b"alternate cover")[0])
        with redirect_stdout(StringIO()):
            self.assertEqual(cli.main(["verify", "--epub", str(changed), str(self.report), *self.options]), 0)
        self._refused(["verify", "--epub", str(changed), str(self.report), *self.options,
                       "--provenance", str(self.receipt), "--json"])
        self.assertEqual((self.report.read_bytes(), self.receipt.read_bytes()), saved)

    def test_bad_dictionary_refused_before_any_output(self):
        base = ["epub", str(self.source), "--output", str(self.report),
                "--provenance-output", str(self.receipt)]
        for opts in (self.options[:2], self.options[2:],
                     ["--dictionary", str(self.root / "PRIVATE-missing"), "--dictionary-profile", "x"],
                     ["--dictionary", str(self.root), "--dictionary-profile", "x"]):
            self._refused([*base, *opts])
            self.assertFalse(self.report.exists() or self.receipt.exists())
        self.dictionary.write_bytes(b"\xff")
        self._refused([*base, *self.options])
        self.assertFalse(self.report.exists() or self.receipt.exists())
        self.dictionary.write_bytes(b"a" * 9)
        with patch("scriptorium.analyze.MAX_DICTIONARY_BYTES", 8):
            self._refused([*base, *self.options])
        self.assertFalse(self.report.exists() or self.receipt.exists())
        self.dictionary.unlink()
        try:
            self.dictionary.symlink_to(self.txt)
        except (OSError, NotImplementedError):
            pass
        else:
            self._refused([*base, *self.options])
            self.assertFalse(self.report.exists() or self.receipt.exists())
