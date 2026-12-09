"""Reject impossible support and rarity in source-free lexical replays."""
from copy import deepcopy
from itertools import product
import unittest

from scriptorium.lexical_contrast import build_lexical_contrast, render_lexical_contrast
from scriptorium.lexical_contrast_html import render_lexical_contrast_html


def same(text):
    return build_lexical_contrast(text, text, left_edition_id="left", right_edition_id="right")


def legacy(report):
    report = deepcopy(report)
    for key in ("type_overlap_profile", "type_overlap", "token_overlap_profile", "token_overlap"):
        report["method"].pop(key)
    for key in ("shared_form_count", "left_only_form_count", "right_only_form_count",
                "type_jaccard_percent", "token_distribution_overlap_percent"):
        report["aggregate"].pop(key)
    return report


class LexicalIdenticalSupportTests(unittest.TestCase):
    def assert_rejected(self, report):
        for kind in ("json", "csv", "markdown", "html"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                render_lexical_contrast(report, kind)
        with self.assertRaises(ValueError):
            render_lexical_contrast_html(report)

    def test_legacy_identical_digest_requires_identical_support(self):
        report = legacy(same("кот " * 5 + "пёс " * 5))
        report["aggregate"]["excluded_rare_form_count"] = 1
        self.assert_rejected(report)

    def test_identical_digest_requires_feasible_doubled_frequencies(self):
        for report in (same("кот кот кот пёс пёс"), legacy(same("кот кот кот пёс пёс"))):
            report["aggregate"].update(eligible_form_count=2, excluded_rare_form_count=0,
                                       balanced_form_count=2)
            self.assert_rejected(report)

    def test_nonempty_token_count_requires_nonempty_support(self):
        report = same("кот")
        for side in ("left", "right"):
            report[side]["distinct_forms"] = 0
        report = legacy(report)
        report["aggregate"].update(eligible_form_count=0, excluded_rare_form_count=0,
                                   balanced_form_count=0)
        # Unavailable comparisons still have valid witness counts.
        report["right"]["language"] = "en"
        report["status"] = "INCOMPARABLE_LANGUAGE"
        report["aggregate"] = None
        self.assert_rejected(report)

    def test_valid_same_digest_current_and_legacy(self):
        for counts in product(range(1, 5), repeat=3):
            text = " ".join(word for word, count in zip(("кот", "пёс", "ёж"), counts)
                            for _ in range(count))
            report = same(text)
            for version in (report, legacy(report)):
                for kind in ("json", "csv", "markdown", "html"):
                    self.assertTrue(render_lexical_contrast(version, kind))
        for text in ("", "...", "кот"):
            self.assertTrue(render_lexical_contrast(same(text), "json"))


if __name__ == "__main__":
    unittest.main()
