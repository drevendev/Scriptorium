"""Regression controls for the compact pooled lexical contrast."""
from collections import Counter
import math
import random
import unittest

from scriptorium.lexical_contrast import build_lexical_contrast, render_lexical_contrast


def compare(left, right):
    return build_lexical_contrast(left, right, left_edition_id="left",
                                  right_edition_id="right")


def legacy_aggregate(left, right):
    """Independent v1 reference with materialized sets and contributions."""
    a, b = Counter(left), Counter(right)
    na, nb = sum(a.values()), sum(b.values())
    pool = set(a) | set(b)
    shared = len(set(a) & set(b))
    eligible = [w for w in pool if a[w] + b[w] >= 5]
    lf, rf = [], []
    for w in eligible:
        ratio = ((a[w] + .5) / (na + .5 * len(pool))) / (
            (b[w] + .5) / (nb + .5 * len(pool)))
        if ratio >= 2:
            lf.append(w)
        elif ratio <= .5:
            rf.append(w)
    terms = []
    for w in sorted(pool):
        p, q = a[w] / na, b[w] / nb
        m = (p + q) / 2
        for x in (p, q):
            if x:
                terms.append(x * math.log2(x / m) / 2)
    return {
        "eligible_form_count": len(eligible),
        "excluded_rare_form_count": len(pool) - len(eligible),
        "shared_form_count": shared,
        "left_only_form_count": len(a) - shared,
        "right_only_form_count": len(b) - shared,
        "type_jaccard_percent": round(100 * shared / len(pool), 6),
        "token_distribution_overlap_percent": round(100 * min(1.0, math.fsum(
            min(a[w] / na, b[w] / nb) for w in sorted(pool))), 6),
        "left_dominant_form_count": len(lf),
        "right_dominant_form_count": len(rf),
        "balanced_form_count": len(eligible) - len(lf) - len(rf),
        "left_dominant_token_share_percent": round(100 * sum(a[w] for w in lf) / na, 6),
        "right_dominant_token_share_percent": round(100 * sum(b[w] for w in rf) / nb, 6),
        "jensen_shannon_divergence_bits": round(max(0.0, math.fsum(terms)), 6),
    }


class CompactContrastPoolTests(unittest.TestCase):
    def test_seeded_pools_match_materialized_reference(self):
        rng = random.Random(562)
        forms = ["аб", "ба", "вг", "гв", "ёж", "де", "ед", "юя"]
        for _ in range(256):
            left = rng.choices(forms, k=rng.randint(1, 150))
            right = rng.choices(forms, k=rng.randint(1, 150))
            expected = legacy_aggregate(left, right)
            self.assertEqual(compare(" ".join(left), " ".join(right))["aggregate"], expected)
            rng.shuffle(left)
            rng.shuffle(right)
            self.assertEqual(compare(" ".join(left), " ".join(right))["aggregate"], expected)

    def test_large_disjoint_partial_and_identical_pools(self):
        forms = ["лекс" + chr(1072 + i // 32) + chr(1072 + i % 32)
                 for i in range(1024)]
        for left, right in ((forms[:512], forms[512:]),
                            (forms[:768], forms[256:]), (forms, forms)):
            left, right = left * 3, right * 2
            report = compare(" ".join(left), " ".join(right))
            self.assertEqual(report["aggregate"], legacy_aggregate(left, right))
            for kind in ("json", "csv", "markdown", "html"):
                rendered = render_lexical_contrast(report, kind)
                self.assertNotIn(forms[0], rendered)
                self.assertNotIn(forms[-1], rendered)

    def test_missing_and_incompatible_are_not_zero(self):
        for left, right in (("...", "слово"), ("слово", "")):
            report = compare(left, right)
            self.assertEqual(report["status"], "NOT_RUN_EMPTY")
            self.assertIsNone(report["aggregate"])
        report = build_lexical_contrast("слово", "word", left_edition_id="left",
                                        right_edition_id="right", right_language="en")
        self.assertEqual(report["status"], "INCOMPARABLE_LANGUAGE")
        self.assertIsNone(report["aggregate"])
