"""Regression coverage for aggregate-only frequency-band comparisons."""
import contextlib
import csv
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.epub import extract_epub
from scriptorium.lexical_frequency_bands import _render_csv, build_report, render_markdown, summarize_frequencies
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

    def test_csv_rows_counts_metadata_and_empty_shares(self):
        report = build_report("КОТ кот пёс", "!!!")
        rendered = _render_csv(report)
        self.assertNotIn("\r", rendered)
        self.assertTrue(rendered.endswith("\n"))
        reader = csv.DictReader(io.StringIO(rendered))
        self.assertEqual(reader.fieldnames, [
            "side", "status", "occurrences_per_form", "distinct_forms", "word_tokens",
            "type_share_percent", "token_share_percent", "total_distinct_forms",
            "total_word_tokens", "characters_including_spaces", "meets_300000_character_floor",
            "normalized_sha256", "profile", "normalization_profile", "vocabulary_profile",
            "compatibility_status", "corpus_admission", "public_release_ready",
            "scientific_boundary",
        ])
        rows = list(reader)
        self.assertEqual(len(rows), 10)
        for side, subset in (("left", rows[:5]), ("right", rows[5:])):
            witness = report[side]
            self.assertEqual([r["occurrences_per_form"] for r in subset], ["1", "2", "3-5", "6-10", "11+"])
            for row, band in zip(subset, witness["bands"], strict=True):
                self.assertEqual(row["side"], side)
                for key in ("distinct_forms", "word_tokens"):
                    self.assertEqual(row[key], str(band[key]))
                    self.assertEqual(row["total_" + key], str(witness[key]))
                for key in ("type_share_percent", "token_share_percent"):
                    expected = "" if band[key] is None else f"{band[key]:.6f}"
                    self.assertEqual(row[key], expected)
                for key in ("status", "normalized_sha256", "characters_including_spaces"):
                    self.assertEqual(row[key], str(witness[key]))
                for key in ("profile", "normalization_profile", "vocabulary_profile",
                            "compatibility_status", "corpus_admission", "scientific_boundary"):
                    self.assertEqual(row[key], report[key])
                self.assertEqual(row["meets_300000_character_floor"], "false")
                self.assertEqual(row["public_release_ready"], "false")
        self.assertEqual(rows[2]["token_share_percent"], "0.000000")
        self.assertEqual(rows[5]["token_share_percent"], "")
        self.assertNotIn("кот", rendered.casefold())
        self.assertNotIn("пёс", rendered.casefold())

    def test_csv_cli_exact_replay_and_create_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right, target = (root / n for n in ("a.txt", "b.txt", "result.csv"))
            left.write_text("кот кот пёс", encoding="utf-8")
            right.write_text("!!!", encoding="utf-8")
            args = ["lexical-frequency", str(left), str(right), "--format", "csv"]
            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
            original = target.read_bytes()
            self.assertEqual(original, _render_csv(build_report("кот кот пёс", "!!!")).encode("utf-8"))
            self.assertEqual(cli.main(args + ["--check", str(target)]), 0)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--output", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
            target.write_bytes(original.replace(b"\n", b"\r\n"))
            altered = target.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--check", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), altered)

    def test_html_exact_replay_missing_and_privacy(self):
        from scriptorium.lexical_frequency_html import render_html

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right, target = (root / n for n in ("private-left.txt", "private-right.txt", "result.html"))
            left.write_text("Редчайшееслово кот кот", encoding="utf-8")
            right.write_text("!!!", encoding="utf-8")
            args = ["lexical-frequency", str(left), str(right), "--format", "html"]
            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
            original = target.read_bytes()
            html = original.decode("utf-8")
            self.assertEqual(html, render_html(build_report("Редчайшееслово кот кот", "!!!")))
            self.assertEqual(html.count('<meter min="0" max="100"'), 10)
            self.assertEqual(html.count("Not measured</td>"), 10)
            self.assertIn('value="0.000000"', html)
            self.assertIn('value="50.000000"', html)
            self.assertIn("Corpus admission NOT_VERIFIED", html)
            for forbidden in ("Редчайшееслово", "кот", "private-left.txt", "<script", "<img", "<link"):
                self.assertNotIn(forbidden, html)
            self.assertEqual(cli.main(args + ["--check", str(target)]), 0)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--output", str(target)])
            self.assertEqual(target.read_bytes(), original)
            target.write_bytes(original + b" ")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--check", str(target)])
            self.assertEqual(target.read_bytes(), original + b" ")
