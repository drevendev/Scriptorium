"""Regression coverage for aggregate-only frequency-band comparisons."""
import contextlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.epub import extract_epub
from scriptorium.lexical_frequency_bands import build_report, render_markdown, summarize_frequencies
from test_epub import book


class FrequencyBandsTests(unittest.TestCase):
    def test_partition_and_denominators(self):
        for size in range(4):
            for vector in itertools.product(range(1, 13), repeat=size):
                result = summarize_frequencies(iter(vector))
                self.assertEqual(result["distinct_forms"], len(vector))
                self.assertEqual(result["word_tokens"], sum(vector))
                for row, limits in zip(result["bands"], ((1, 1), (2, 2), (3, 5), (6, 10), (11, 12))):
                    matched = [n for n in vector if limits[0] <= n <= limits[1]]
                    self.assertEqual(row["distinct_forms"], len(matched))
                    self.assertEqual(row["word_tokens"], sum(matched))
                    self.assertEqual(row["type_share_percent"],
                                     round(100 * len(matched) / len(vector), 6) if vector else None)
                    self.assertEqual(row["token_share_percent"],
                                     round(100 * sum(matched) / sum(vector), 6) if vector else None)

    def test_invalid_frequencies(self):
        for invalid in (0, -1, True, 1.0, "1", None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                summarize_frequencies([invalid])

    def test_normalization_privacy_and_missingness(self):
        report = build_report("ЁЖ ёж КОТ кот кот Редчайшееслово", "!!!")
        left, right = report["left"], report["right"]
        self.assertEqual((left["word_tokens"], left["distinct_forms"]), (6, 3))
        self.assertEqual([row["word_tokens"] for row in left["bands"]], [1, 2, 3, 0, 0])
        self.assertEqual(right["status"], "NOT_RUN_EMPTY")
        self.assertTrue(all(row["type_share_percent"] is None and row["token_share_percent"] is None
                            for row in right["bands"]))
        self.assertFalse(left["meets_300000_character_floor"])
        self.assertFalse(report["public_release_ready"])
        self.assertEqual(report["corpus_admission"], "NOT_VERIFIED")
        for rendered in (json.dumps(report, ensure_ascii=False), render_markdown(report)):
            for form in ("редчайшееслово", "кот", "ёж"):
                self.assertNotIn(form, rendered.casefold())
        self.assertIn("NOT_RUN", render_markdown(report))

    def test_same_distribution_different_order_and_length(self):
        report = build_report("кот пёс кот", "пёс кот кот")
        self.assertEqual(report["left"]["bands"], report["right"]["bands"])
        self.assertNotEqual(report["left"]["normalized_sha256"], report["right"]["normalized_sha256"])
        longer = build_report("кот пёс кот", "кот пёс кот " * 11)
        self.assertNotEqual(longer["left"]["bands"], longer["right"]["bands"])

    def test_cli_mixed_epub_exact_replay_and_create_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            epub, plain, right, target = (root / n for n in ("a.epub", "a.txt", "b.txt", "result.json"))
            epub.write_bytes(book())
            plain.write_bytes(extract_epub(epub.read_bytes())[0])
            right.write_text("Редчайшееслово кот кот", encoding="utf-8")
            args = ["lexical-frequency", str(epub), str(right), "--left-kind", "epub",
                    "--right-kind", "text", "--format", "json"]
            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
            original = target.read_bytes()
            self.assertEqual(cli.main(args + ["--check", str(target)]), 0)
            self.assertEqual(cli.main(["lexical-frequency", str(plain), str(right), "--format", "json",
                                      "--check", str(target)]), 0)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--output", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
            right.write_text("другой текст", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--check", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
            self.assertNotIn("Редчайшееслово", original.decode("utf-8"))
