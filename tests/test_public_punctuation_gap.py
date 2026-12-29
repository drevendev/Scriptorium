"""Branch-root Pages projection must exactly replay the accepted offline evidence."""
import json
from pathlib import Path
import unittest

from scriptorium.punctuation_gap import build_report
from scriptorium.punctuation_gap_html import render_html, render_public_html

ROOT = Path(__file__).resolve().parents[1]


class PublicPunctuationGapTests(unittest.TestCase):
    def test_exact_extended_public_projection(self):
        report = build_report(ROOT, extended=True)
        self.assertEqual(report["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(report["m2_source_matched_pass_count"], 0)
        self.assertEqual(len(report["works"]), 6)
        self.assertEqual(sum(len(work["rows"]) for work in report["works"]), 84)
        self.assertEqual(
            (ROOT / "assets/punctuation-gap.json").read_bytes(),
            (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode(),
        )
        self.assertEqual(
            (ROOT / "punctuation-gap.html").read_bytes(),
            render_public_html(report).encode(),
        )
        self.assertIn('href="./punctuation-gap.html"', (ROOT / "index.html").read_text(encoding="utf-8"))

    def test_standalone_is_not_coupled_to_public_navigation(self):
        report = build_report(ROOT, extended=True)
        offline = render_html(report)
        public = render_public_html(report)
        self.assertNotIn("./assets/punctuation-gap.json", offline)
        self.assertNotIn("<script", public)
        self.assertEqual(public.count('href="./index.html"'), 1)
        self.assertEqual(public.count('href="./assets/punctuation-gap.json"'), 1)
        self.assertEqual(public.count('tabindex="0"'), 6)


if __name__ == "__main__":
    unittest.main()
