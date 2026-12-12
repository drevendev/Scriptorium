"""Private UASZ report: exact series, display bins and CLI boundaries."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.uasz_report import build_report, chart_bins, render_html, MAX_CHART_BINS
from scriptorium.vocabulary import analyze_vocabulary


class UaszReportTests(unittest.TestCase):
    def test_exact_series_and_source_binding(self):
        raw = ("кот " + "собака " * 2999 + "собака кот").encode()
        report = build_report(raw, ["кот", "собака"], "test-dictionary")
        d = report["dynamics"]
        self.assertEqual(d["counts"], [2, 1, 2])
        self.assertEqual(d["mean"], 5 / 3)
        self.assertEqual(d["word_count"], 3002)
        scalar = analyze_vocabulary(raw.decode(), dictionary_words=["кот", "собака"],
                                    dictionary_profile="test-dictionary")
        self.assertEqual(d["mean"], scalar["uasz_3000"])
        self.assertEqual(d["dictionary_dependency"], scalar["dictionary_dependency"])
        self.assertEqual(report["source"]["raw_sha256"], sha256(raw).hexdigest())
        self.assertFalse(report["source"]["source_text_embedded"])
        self.assertEqual(d["compatibility"], "inferred")
        self.assertEqual(json.loads(json.dumps(report)), report)

    def test_empty_short_and_zero_are_distinct(self):
        for raw in [b"", b"word " * 2999]:
            report = build_report(raw, [], "empty")
            self.assertEqual(report["dynamics"]["counts"], [])
            self.assertIsNone(report["dynamics"]["mean"])
            self.assertIn("unavailable, not zero", render_html(report))
            self.assertNotIn("<svg", render_html(report))
        report = build_report(b"word " * 3000, [], "empty")
        self.assertEqual(report["dynamics"]["counts"], [0])
        self.assertEqual(report["dynamics"]["mean"], 0)
        self.assertIn("<svg", render_html(report))

    def test_bins_partition_and_preserve_extrema(self):
        for n in (0, 1, 2, 119, 120, 121, 555917):
            counts = [(i * 13) % 3001 for i in range(n)]
            bins = chart_bins(counts)
            self.assertEqual(len(bins), min(n, MAX_CHART_BINS))
            end = 0
            weighted_sum = 0
            for a, b, lo, hi, avg in bins:
                self.assertEqual(a, end)
                self.assertGreater(b, a)
                group = counts[a:b]
                self.assertEqual((lo, hi, avg), (min(group), max(group), sum(group) / len(group)))
                weighted_sum += avg * (b-a)
                end = b
            self.assertEqual(end, n)
            self.assertAlmostEqual(weighted_sum, sum(counts), places=5)

    def test_html_escapes_dictionary_profile_and_has_table(self):
        report = build_report(b"PRIVATEFORM " * 3001, ["PRIVATEFORM"], "<script>alert(1)</script>")
        html = render_html(report)
        self.assertNotIn("PRIVATEFORM", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn('role="img"', html)
        self.assertIn("<caption>", html)
        self.assertIn("JSON retains every exact window count", html)
        self.assertIn(report["source"]["raw_sha256"], html)
        self.assertIn("<tr><td>0</td><td>0</td><td>1</td><td>1</td><td>1</td><td>1.000000</td></tr>", html)

    def test_cli_dispatch_and_create_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, dictionary = root / "PRIVATE-SOURCE", root / "PRIVATE-DICTIONARY"
            source.write_bytes(b"PRIVATEFORM " * 3001)
            dictionary.write_text("PRIVATEFORM\n", encoding="utf-8")
            args = ["uasz-dynamics", str(source), "--dictionary", str(dictionary),
                    "--dictionary-profile", "test"]
            for kind in ("json", "html"):
                out = root / ("output." + kind)
                call = args + ["--format", kind, "--output", str(out)]
                self.assertEqual(cli.main(call), 0)
                data = out.read_bytes()
                self.assertNotIn(b"PRIVATEFORM", data)
                self.assertNotIn(str(source).encode(), data)
                if kind == "json":
                    self.assertEqual(json.loads(data)["dynamics"]["counts"], [1, 1])
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.main(call)
                self.assertEqual(out.read_bytes(), data)
            dictionary.write_bytes(b"\xff")
            out = root / "not-created"
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                cli.main(args + ["--output", str(out)])
            self.assertFalse(out.exists())
            self.assertNotIn(str(root), err.getvalue())
            self.assertIn("dictionary must be UTF-8", err.getvalue())
            dictionary.write_bytes(b"")
            source.write_bytes(b"\xff")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--output", str(out)])
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
