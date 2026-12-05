import json
from pathlib import Path
import unittest

from scriptorium.pallada_djvu_scopes import PINS, RANGES, partition, summarize


class PalladaDjvuScopesTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(physical_page=1, utf8_bytes=0, codepoints=0, nonwhitespace_codepoints=0),
                     dict(physical_page=2, utf8_bytes=5, codepoints=3, nonwhitespace_codepoints=2),
                     dict(physical_page=3, utf8_bytes=1, codepoints=1, nonwhitespace_codepoints=0)]
        self.ranges = (("leading", 1, 1), ("candidate", 2, 3))

    def test_partition_keeps_empty_pages_and_counts(self):
        rows = partition(self.rows, self.ranges, 3)
        self.assertEqual([x["physical_pages"] for x in rows], [1, 2])
        self.assertEqual([x["codepoints"] for x in rows], [0, 4])
        self.assertEqual([x["nonwhitespace_codepoints"] for x in rows], [0, 2])
        self.assertEqual([x["pages_with_nonwhitespace_output"] for x in rows], [0, 1])

    def test_missing_repeated_or_reordered_pages_refused(self):
        for rows in (self.rows[:-1], [self.rows[0], self.rows[0], self.rows[2]], self.rows[::-1]):
            with self.assertRaisesRegex(ValueError, "PAGE_SEQUENCE_MISMATCH"):
                partition(rows, self.ranges, 3)

    def test_range_overlap_and_gap_refused(self):
        for ranges in ((("a", 1, 2), ("b", 2, 3)), (("a", 1, 1), ("b", 3, 3))):
            with self.assertRaisesRegex(ValueError, "RANGE_PARTITION_MISMATCH"):
                partition(self.rows, ranges, 3)

    def test_invalid_counts_refused(self):
        for key, value in (("codepoints", True), ("nonwhitespace_codepoints", 4), ("utf8_bytes", 2), ("utf8_bytes", 13)):
            rows = [dict(r) for r in self.rows]
            rows[1][key] = value
            with self.assertRaisesRegex(ValueError, "INVALID_PAGE_COUNTS"):
                partition(rows, self.ranges, 3)

    def test_unpinned_input_refused_before_parse(self):
        for volume in PINS:
            with self.assertRaisesRegex(ValueError, "INVENTORY_DIGEST_MISMATCH"):
                summarize(b"not a JSON receipt", volume)

    def test_navigation_ranges_partition_exactly(self):
        for volume, ranges in RANGES.items():
            self.assertEqual([p for _, lo, hi in ranges for p in range(lo, hi + 1)],
                             list(range(1, PINS[volume][4] + 1)))

    def test_frozen_receipt_retains_scientific_holds_and_totals(self):
        path = (Path(__file__).resolve().parents[1] / "corpus/candidates/source-edition-traces/"
                "goncharov-frigate-pallada-1912-ru.provisional-page-scopes.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        for volume in data["volumes"]:
            self.assertEqual(volume["inventory_json_sha256"], PINS[volume["volume"]][2])
            self.assertEqual(sum(r["physical_pages"] for r in volume["scopes"]), PINS[volume["volume"]][4])
        self.assertEqual(data["journey_candidate_raw_codepoints"], 1578274)
        self.assertEqual(data["retrospective_candidate_raw_codepoints"], 62162)
        self.assertEqual(data["body_selection"], "NOT_RUN")
        self.assertFalse(data["admitted_for_calibration"])
        self.assertFalse(data["m2_parity_admissible"])
        self.assertFalse(data["source_text_included"])
