from itertools import permutations
import unittest

from scriptorium.voice_pairing_diagnostic import (
    _pairings, _score_pairing, build_pairing_diagnostic,
)
from scriptorium.measured_pair import packaged_snapshot
from scriptorium.reader_current_snapshot import packaged_anna_receipt


class VoicePairingDiagnosticTests(unittest.TestCase):
    def test_all_unique_unlabelled_partitions(self):
        actual = list(_pairings(tuple(range(6))))
        expected = {
            tuple(sorted(tuple(sorted(p[k:k + 2])) for k in (0, 2, 4)))
            for p in permutations(range(6))
        }
        self.assertEqual(len(actual), 15)
        self.assertEqual(set(actual), expected)

    def test_ties_not_counted_as_hits(self):
        self.assertEqual(_score_pairing([(0,) * 8] * 6, [1] * 6,
                                      ((0, 1), (2, 3), (4, 5))), (0, 6))

    def test_exact_current_evidence(self):
        raw, receipt = packaged_snapshot(), packaged_anna_receipt()
        report = build_pairing_diagnostic(raw, receipt)
        self.assertEqual(report["actual_matching_folds"], 2)
        self.assertEqual(report["pairing_count"], 15)
        self.assertEqual(report["matching_fold_histogram"],
                         dict(zip(map(str, range(7)), [4, 2, 3, 3, 3, 0, 0])))
        self.assertEqual(report["strictly_better_pairings"], 6)
        self.assertEqual(report["equal_pairings_including_actual"], 3)
        self.assertEqual(sum(r["ties"] for r in report["rows"]), 0)
        self.assertEqual(sum(r["actual_author_pairing"] for r in report["rows"]), 1)
        self.assertIsNone(report["scientific_boundary"]["p_value"])
        self.assertEqual(report, build_pairing_diagnostic(raw, receipt))
        for a, b in ((raw + b" ", receipt), (raw, receipt + b" ")):
            with self.assertRaises(ValueError):
                build_pairing_diagnostic(a, b)
