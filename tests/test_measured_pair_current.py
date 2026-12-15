"""Current-profile pair reports: exact receipts, provenance, all ordered pairs."""
import contextlib
import csv
from decimal import Decimal
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium.measured_pair import (
    build_comparison, build_current_comparison, build_profile_comparison,
    main, packaged_snapshot, render_html, render_markdown,
)
from scriptorium.measured_pair_csv import render_csv
from scriptorium.reader_current_snapshot import DASH, RECEIPT_BLOB, RECEIPT_PATH, RECEIPT_URL, refresh_anna_snapshot
from scriptorium.reader_snapshot import git_blob, packaged_expanded_snapshot

ROOT = Path(__file__).resolve().parents[1]


class CurrentPairTests(unittest.TestCase):
    def setUp(self):
        self.receipt = (ROOT / RECEIPT_PATH).read_bytes()

    def test_all_ordered_pairs_both_snapshots(self):
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            refreshed = refresh_anna_snapshot(raw, self.receipt)
            books = {b["key"]: b for b in json.loads(refreshed, parse_float=Decimal)["books"]
                     if b["text_status"] == "measured"}
            self.assertEqual(len(books), 11)
            for left, right in itertools.permutations(books, 2):
                with self.subTest(left=left, right=right):
                    historical = build_comparison(raw, left, right)
                    report = build_current_comparison(raw, left, right, self.receipt)
                    self.assertEqual(report["schema"], "scriptorium-measured-pair-v3")
                    self.assertEqual(report["profile_relation"], "SAME_PROFILE")
                    self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(raw))
                    self.assertEqual(report["snapshot_git_blob_sha1"], git_blob(refreshed))
                    self.assertEqual(report["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
                    self.assertEqual(report["anna_current_receipt_url"], RECEIPT_URL)
                    self.assertNotIn("profiles", report)
                    self.assertFalse(report["source_text_included"])
                    for side, key in (("left", left), ("right", right)):
                        self.assertEqual(report[side]["profiles"], books[key]["profiles"])
                        self.assertEqual(report[side]["blob_sha1"], books[key]["blob_sha1"])
                        self.assertEqual(report[side]["evidence_url"], books[key]["evidence_url"])
                    self.assertEqual(len(report["rows"]), 29)
                    for old, new in zip(historical["rows"], report["rows"], strict=True):
                        if new["id"] != DASH or "anna" not in (left, right):
                            self.assertEqual(new, old)
                        else:
                            for side, key in (("left", left), ("right", right)):
                                self.assertEqual(new[side + "_status"], old[side + "_status"])
                                self.assertEqual(new[side + "_value"], "40.59281699448318"
                                                 if key == "anna" else old[side + "_value"])
                            self.assertEqual(Decimal(new["delta_right_minus_left"]),
                                             Decimal(new["right_value"]) - Decimal(new["left_value"]))
                    reverse = build_current_comparison(raw, right, left, self.receipt)
                    for a, b in zip(report["rows"], reverse["rows"], strict=True):
                        if a["delta_right_minus_left"] is not None:
                            self.assertEqual(Decimal(a["delta_right_minus_left"]),
                                             -Decimal(b["delta_right_minus_left"]))

    def test_current_all_formats_and_legacy_distinction(self):
        raw = packaged_snapshot()
        old = build_profile_comparison(raw, "anna", "waves")
        self.assertEqual(old["profile_relation"], "MIXED_PROFILE")
        self.assertNotIn("<meter ", render_html(old))
        report = build_current_comparison(raw, "anna", "waves", self.receipt)
        html, markdown = render_html(report), render_markdown(report)
        self.assertEqual(html.count("<meter "), 6)
        for output in (html, markdown):
            self.assertIn(RECEIPT_BLOB, output)
            self.assertIn(RECEIPT_URL, output)
            self.assertIn("40.59281699448318", output)
            self.assertIn("M2: 0/5", output)
        csv_text = render_csv(report)
        self.assertTrue(csv_text.startswith("\ufeff"))
        rows = list(csv.DictReader(io.StringIO(csv_text[1:], newline="")))
        self.assertEqual(len(rows), 29)
        for row, expected in zip(rows, report["rows"], strict=True):
            self.assertEqual(row["schema"], "scriptorium-measured-pair-csv-v3")
            self.assertEqual(row["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
            self.assertEqual(row["anna_current_receipt_url"], RECEIPT_URL)
            self.assertEqual(row["snapshot_git_blob_sha1"], report["snapshot_git_blob_sha1"])
            self.assertEqual(row["source_snapshot_git_blob_sha1"], git_blob(raw))
            for key in ("left_value", "right_value", "delta_right_minus_left"):
                self.assertEqual(row[key], expected[key] if expected[key] is not None else "")

    def test_refusals_and_create_only_cli(self):
        raw = packaged_snapshot()
        for source, receipt in ((raw + b" ", self.receipt), (raw, self.receipt + b" ")):
            with self.assertRaises(ValueError):
                build_current_comparison(source, "anna", "waves", receipt)
        with self.assertRaises(ValueError):
            build_current_comparison(raw, "anna", "anna", self.receipt)
        report = build_current_comparison(raw, "anna", "waves", self.receipt)
        report["left"]["profiles"]["punctuation"] = "invalid"
        with self.assertRaises(ValueError):
            render_csv(report)
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            receipt.write_bytes(self.receipt)
            flag = ["--current-anna-receipt", str(receipt)]
            for mode in ("json", "html", "markdown", "csv"):
                output = Path(directory) / ("pair." + mode)
                args = ["anna", "waves", *flag, "--format", mode, "--output", str(output)]
                self.assertEqual(main(args), 0)
                data = output.read_bytes()
                self.assertIn(RECEIPT_BLOB.encode(), data)
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main(args)
                self.assertEqual(output.read_bytes(), data)
            for args in (["--list", *flag], ["anna", "waves", "--corrected-profiles", *flag]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main(args)
