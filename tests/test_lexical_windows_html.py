"""Verify the standalone private lexical-window report and CLI contract."""
import contextlib
from html.parser import HTMLParser
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.lexical_windows import build_report
from scriptorium.lexical_windows_html import render_html


class ReportStructure(HTMLParser):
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


class LexicalWindowsHtmlTests(unittest.TestCase):
    def test_exact_aggregates_and_private_boundary(self):
        secret = "редчайшееслово"
        report = build_report((secret + " ") * 3 + "кот кот кот", (secret + " кот ") * 3, 2)
        html = render_html(report)
        structure = ReportStructure(html)
        self.assertEqual(structure.row_headers, 9)
        self.assertEqual([m["value"] for m in structure.meters], ["1.2", "2.0"])
        self.assertTrue(all(m["min"] == "0" and m["max"] == "2" and m["aria-label"]
                            for m in structure.meters))
        self.assertIn("<td>1.2</td><td>2.0</td>", html)
        self.assertIn("+0.8 forms per window", html)
        self.assertIn("Corpus admission NOT_VERIFIED", html)
        self.assertIn("Below 300,000 characters", html)
        self.assertIn("Overlapping windows are dependent", html)
        self.assertIn("default-src 'none'", html)
        for side in ("left", "right"):
            self.assertIn(report[side]["normalized_sha256"], html)
        for profile in ("profile", "normalization_profile", "vocabulary_profile"):
            self.assertIn(report[profile], html)
        self.assertNotIn(secret, html)
        self.assertNotIn("кот", html)
        self.assertFalse(set(structure.tags) & {"script", "iframe", "img", "link", "form"})
        self.assertEqual(render_html(report), html)

    def test_opt_in_baseline_rows_and_private_limits(self):
        report = build_report("редчайшееслово " * 3 + "кот кот кот",
                              "редчайшееслово кот " * 3, 2,
                              include_random_baseline=True)
        html = render_html(report)
        self.assertEqual(ReportStructure(html).row_headers, 12)
        self.assertEqual(len(ReportStructure(html).meters), 2)
        self.assertIn("<td>1.6</td><td>1.6</td>", html)
        self.assertIn("<td>-0.4</td><td>0.4</td>", html)
        self.assertIn("<td>-25.0</td><td>25.0</td>", html)
        self.assertIn("scriptorium-window-random-baseline-v1", html)
        self.assertIn("not a significance test", html)
        self.assertNotIn("редчайшееслово", html)
        missing = render_html(build_report("", "кот пёс", 2, include_random_baseline=True))
        self.assertIn("<td>Not measured</td><td>0.0</td>", missing)

    def test_missing_and_escaped_metadata(self):
        report = build_report("", "кот пёс", 2)
        report["normalization_profile"] = "<script>alert(1)</script>"
        html = render_html(report)
        structure = ReportStructure(html)
        self.assertEqual(len(structure.meters), 1)
        self.assertEqual(structure.meters[0]["value"], "2.0")
        self.assertIn("<td>Not measured</td><td>2.0</td>", html)
        self.assertIn("INSUFFICIENT_TOKENS", html)
        self.assertIn("Right minus left:</strong> Not measured", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        both_missing = render_html(build_report("", "", 2))
        self.assertEqual(ReportStructure(both_missing).meters, [])
        self.assertEqual(ReportStructure(both_missing).row_headers, 9)

    def test_private_cli_html_create_only_and_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "private-left.txt", root / "private-right.txt"
            left_text, right_text = "А А А Б Б Б", "А Б А Б А Б"
            left.write_text(left_text, encoding="utf-8")
            right.write_text(right_text, encoding="utf-8")
            expected = render_html(build_report(left_text, right_text, 2))
            args = ["lexical-windows", str(left), str(right), "--window-size", "2", "--format", "html"]
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(cli.main(args), 0)
            self.assertEqual(capture.getvalue(), expected)
            self.assertNotIn("private-left.txt", expected)
            self.assertNotIn(str(root), expected)
            output = root / "windows.html"
            command = args + ["--output", str(output)]
            self.assertEqual(cli.main(command), 0)
            self.assertEqual(output.read_bytes(), expected.encode("utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(command)
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), expected.encode("utf-8"))
