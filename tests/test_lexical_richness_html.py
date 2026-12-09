"""Regression coverage for private equal-token HTML reports."""
import contextlib
from html.parser import HTMLParser
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium.lexical_richness import build_report, main
from scriptorium.lexical_richness_html import render_html


class Structure(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.meters = []
        self.row_headers = 0
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        attributes = dict(attrs)
        if tag == "meter":
            self.meters.append(attributes)
        if tag == "th" and attributes.get("scope") == "row":
            self.row_headers += 1


class LexicalRichnessHtmlTests(unittest.TestCase):
    def test_exact_aggregates_and_missingness(self):
        report = build_report("SECRETWORD SECRETWORD", "кот ёж ёж пёс", (4, 2, 1, 100000))
        html = render_html(report)
        structure = Structure(html)
        self.assertEqual(structure.row_headers, 18)
        self.assertEqual([m["max"] for m in structure.meters], ["1", "1", "2", "2", "4"])
        self.assertEqual([m["value"] for m in structure.meters],
                         ["1.000000", "1.000000", "1.000000", "1.833333", "3.000000"])
        self.assertTrue(all(m["min"] == "0" and m["aria-label"] and m["aria-valuetext"]
                            for m in structure.meters))
        self.assertEqual(html.count("Not measured (insufficient tokens)"), 3)
        self.assertIn("+0.833333", html)
        self.assertIn("<td>0.000000</td>", html)
        self.assertIn("Corpus admission NOT_VERIFIED", html)
        self.assertIn("Below 300,000 characters", html)
        self.assertIn("default-src 'none'", html)
        for side in ("left", "right"):
            self.assertIn(report[side]["normalized_sha256"], html)
        for key in ("profile", "normalization_profile", "vocabulary_profile"):
            self.assertIn(report[key], html)
        for secret in ("SECRETWORD", "кот", "ёж", "пёс"):
            self.assertNotIn(secret, html)
        self.assertFalse(set(structure.tags) & {"script", "iframe", "img", "link", "form"})
        self.assertEqual(render_html(report), html)
        self.assertEqual(render_html(build_report("SECRETWORD SECRETWORD", "кот ёж ёж пёс", (1, 2, 4, 100000))), html)

    def test_empty_and_escaped_metadata(self):
        report = build_report("", "", (1,))
        report["normalization_profile"] = "<script>alert(1)</script>"
        html = render_html(report)
        self.assertEqual(Structure(html).meters, [])
        self.assertEqual(html.count("Not measured (insufficient tokens)"), 2)
        self.assertIn("INSUFFICIENT_TOKENS", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_cli_create_only_stdout_and_privacy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right, output = (root / name for name in ("left.txt", "right.txt", "report.html"))
            left.write_text("SECRETWORD SECRETWORD", encoding="utf-8")
            right.write_text("PRIVATEWORD DIFFERENTWORD", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "html"]
            expected = render_html(build_report("SECRETWORD SECRETWORD", "PRIVATEWORD DIFFERENTWORD", (2,)))
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(main(args), 0)
            self.assertEqual(capture.getvalue(), expected)
            self.assertEqual(main(args + ["--output", str(output)]), 0)
            self.assertEqual(output.read_bytes(), expected.encode("utf-8"))
            for secret in ("SECRETWORD", "PRIVATEWORD", str(root), "left.txt", "right.txt"):
                self.assertNotIn(secret, expected)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(args + ["--output", str(output)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), expected.encode("utf-8"))
