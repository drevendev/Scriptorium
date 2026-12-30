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

    def test_exact_separate_hyperboloid_projection(self):
        report = build_report(ROOT, hyperboloid=True)
        self.assertEqual(report["summary"], {"NARROWER": 9, "WIDER": 3, "UNCHANGED": 2})
        self.assertEqual(report["fantlab_input_identity"], "UNKNOWN")
        self.assertEqual(report["m2_source_matched_pass_count"], 0)
        self.assertFalse(report["corpus_admission"])
        self.assertEqual(
            (ROOT / "assets/punctuation-gap-hyperboloid.json").read_bytes(),
            (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode(),
        )
        html = render_public_html(report)
        self.assertEqual((ROOT / "punctuation-gap-hyperboloid.html").read_bytes(), html.encode())
        self.assertEqual(html.count('<th scope="row">'), 14)
        self.assertEqual(html.count('tabindex="0"'), 1)
        self.assertIn('href="./punctuation-gap.html"', html)
        self.assertIn('href="./punctuation-gap-hyperboloid.html"',
                      (ROOT / "punctuation-gap.html").read_text(encoding="utf-8"))
        self.assertNotIn("./assets/punctuation-gap-hyperboloid.json", render_html(report))
        self.assertNotIn("<script", html)
        self.assertNotIn("84 observations", html)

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
