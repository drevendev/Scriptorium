"""Offline metric-neighbor HTML is a presentation of the exact pinned report."""
import contextlib
from html.parser import HTMLParser
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli, measured_neighbors
from scriptorium.measured_neighbors_html import render_html
from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.cells = []
        self.cell = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag in ("td", "th"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.cells.append("".join(self.cell))
            self.cell = None


class NeighborHtmlTests(unittest.TestCase):
    def test_exact_pinned_rankings_and_folds(self):
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            for key in ("waves", "anna", "beketova"):
                report = measured_neighbors.build_report(raw, key, sensitivity=True)
                html = render_html(report)
                self.assertEqual(html, render_html(report))
                doc = Document(html)
                self.assertIn(report["status"], html)
                self.assertIn(report["snapshot_git_blob_sha1"], html)
                self.assertIn(report["source_snapshot_git_blob_sha1"], html)
                self.assertIn("M2 0/5", html)
                self.assertIn("Metric sensitivity", html)
                self.assertFalse(any(t in ("script", "iframe", "img", "link")
                                     or "src" in attrs or "href" in attrs
                                     for t, attrs in doc.tags))
                for neighbor in report["neighbors"]:
                    self.assertIn(neighbor["distance"], doc.cells)
                    for value in neighbor["values"]:
                        self.assertIn(value, doc.cells)
                for fold in report["sensitivity"]["folds"]:
                    for neighbor in fold["neighbors"]:
                        self.assertIn(neighbor["distance"], doc.cells)
                if key == "anna":
                    self.assertIn("No ranked compatible peers", html)
                    self.assertIn("NOT_RUN", html)
                    self.assertEqual(sum(t == "table" for t, _ in doc.tags), 1)
                else:
                    self.assertEqual(sum(t == "table" for t, _ in doc.tags), 5)

    def test_escaped_title_and_opt_in_sensitivity(self):
        report = measured_neighbors.build_report(packaged_snapshot(), "waves")
        report["anchor"]["display_title"] = '<script>alert("x")</script>'
        html = render_html(report)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("Metric sensitivity", html)

    def test_cli_create_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "neighbors.html"
            args = ["metric-neighbors", "waves", "--sensitivity", "--format", "html",
                    "--output", str(target)]
            self.assertEqual(cli.main(args), 0)
            original = target.read_bytes()
            expected = render_html(measured_neighbors.build_report(
                packaged_snapshot(), "waves", sensitivity=True))
            self.assertEqual(original, expected.encode("utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            self.assertEqual(target.read_bytes(), original)
