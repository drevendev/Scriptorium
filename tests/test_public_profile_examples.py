"""Public v2 examples must be exact outputs of the reviewed offline renderer."""
from pathlib import Path
import unittest

from scriptorium.measured_pair import (
    build_profile_comparison, packaged_expanded_snapshot, render_html,
)

ROOT = Path(__file__).resolve().parents[1]
NAV = "<nav aria-label=\"Навигация\"><a href=\"./index.html#pairs\">← К сравнению в Reader</a></nav>"
EXAMPLES = (
    ("anna", "beketova", "MIXED_PROFILE"),
    ("resurrection", "oblomov", "SAME_PROFILE"),
)


class PublicProfileExamplesTests(unittest.TestCase):
    def test_exact_replay_and_entry_links(self):
        raw = packaged_expanded_snapshot()
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        for left, right, relation in EXAMPLES:
            with self.subTest(left=left, right=right):
                name = f"profile-pair-{left}-{right}.html"
                report = build_profile_comparison(raw, left, right)
                self.assertEqual(report["profile_relation"], relation)
                expected = render_html(report)
                self.assertEqual(expected.count("<main>\n"), 1)
                expected = expected.replace("<main>\n", "<main>\n" + NAV + "\n", 1)
                self.assertEqual((ROOT / name).read_bytes(), expected.encode("utf-8"))
                self.assertEqual(index.count(f'href="./{name}"'), 1)
                self.assertEqual(len(report["rows"]), 29)
                self.assertFalse(report["source_text_included"])
                if relation == "MIXED_PROFILE":
                    self.assertTrue(all(r["delta_right_minus_left"] is None for r in report["rows"]))
                else:
                    self.assertTrue(any(r["delta_right_minus_left"] is not None for r in report["rows"]))
