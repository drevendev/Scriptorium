"""Pinned measured edition comparison, including real missingness and reversal."""
from decimal import Decimal
import contextlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.measured_pair import build_comparison, packaged_snapshot, render_markdown


class MeasuredPairTests(unittest.TestCase):
    def test_all_55_pairs_and_reversal(self):
        raw = packaged_snapshot()
        source = json.loads(raw, parse_float=Decimal)
        books = {b["key"]: b for b in source["books"] if b["text_status"] == "measured"}
        self.assertEqual(len(books), 11)
        for a, b in itertools.combinations(books, 2):
            with self.subTest(left=a, right=b):
                forward = build_comparison(raw, a, b)
                reverse = build_comparison(raw, b, a)
                self.assertEqual(len(forward["rows"]), 29)
                self.assertEqual(forward["left"]["translator"], books[a]["translator"])
                self.assertEqual(forward["right"]["edition_id"], books[b]["edition_id"])
                for row, rev in zip(forward["rows"], reverse["rows"]):
                    self.assertEqual(row["id"], rev["id"])
                    for side, key in (("left", a), ("right", b)):
                        original = next((m for m in books[key]["metrics"] if m["id"] == row["id"]), None)
                        expected = None if original is None else original["actual"]
                        self.assertEqual(row[side + "_value"] is None, expected is None)
                        if expected is not None:
                            self.assertEqual(Decimal(row[side + "_value"]), Decimal(expected))
                        self.assertEqual(row[side + "_status"], "ABSENT" if original is None
                                         else original["status"].upper())
                    delta = row["delta_right_minus_left"]
                    if delta is not None:
                        self.assertEqual(Decimal(delta), -Decimal(rev["delta_right_minus_left"]))
                        self.assertIsNotNone(row["delta_unit"])
                    elif row["delta_unit"] is not None:
                        self.assertTrue(row["left_value"] is None or row["right_value"] is None)
                self.assertFalse(forward["source_text_included"])

    def test_real_missingness_and_zero(self):
        raw = packaged_snapshot()
        report = build_comparison(raw, "anna", "beketova")
        rows = {r["id"]: r for r in report["rows"]}
        self.assertEqual(rows["fantlab.vocabulary.uasz_3000"]["left_status"], "UNAVAILABLE")
        self.assertEqual(rows["fantlab.vocabulary.active_dictionary"]["left_status"], "NOT_RUN")
        self.assertEqual(rows["fantlab.vocabulary.active_dictionary"]["right_status"], "ABSENT")
        self.assertIsNone(rows["fantlab.general.characters"]["delta_right_minus_left"])
        self.assertEqual(rows["fantlab.dialogue.share_percent"]["delta_unit"], "percentage points")
        zero = build_comparison(raw, "waves", "anna")
        self.assertTrue(any(r["left_value"] == "0" and r["left_status"] == "MEASURED"
                            for r in zero["rows"]))
        self.assertIn("M2: 0/5", render_markdown(report))

    def test_refusals(self):
        raw = packaged_snapshot()
        for a, b in (("anna", "anna"), ("petersburg", "anna"), ("anna", "unknown")):
            with self.assertRaises(ValueError):
                build_comparison(raw, a, b)
        with self.assertRaises(ValueError):
            build_comparison(raw + b" ", "anna", "waves")

    def test_cli_and_create_only(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["measured-pair", "--list"]), 0)
        self.assertIn("beketova", out.getvalue())
        self.assertNotIn("petersburg", out.getvalue())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "comparison.json"
            args = ["measured-pair", "anna", "waves", "--format", "json", "--output", str(output)]
            self.assertEqual(cli.main(args), 0)
            original = output.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            self.assertEqual(output.read_bytes(), original)
