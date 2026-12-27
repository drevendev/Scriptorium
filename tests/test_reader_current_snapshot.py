"""Current Anna replay is an explicit new snapshot, not a historical relabel."""
import contextlib
from decimal import Decimal
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli, measured_neighbors as neighbors
from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot
from scriptorium.measured_neighbors_html import render_html
from scriptorium.reader_current_snapshot import (
    DASH, RECEIPT_BLOB, RECEIPT_PATH, RECEIPT_URL, SCHEMA, main,
    refresh_anna_snapshot,
)
from scriptorium.reader_snapshot import git_blob

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / RECEIPT_PATH


class CurrentAnnaReaderTests(unittest.TestCase):
    def test_exact_projection_and_historical_immutability(self):
        receipt = RECEIPT.read_bytes()
        self.assertEqual(git_blob(receipt), RECEIPT_BLOB)
        evidence = json.loads(receipt, parse_float=Decimal)
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            with self.subTest(snapshot=git_blob(raw)):
                result = refresh_anna_snapshot(raw, receipt)
                self.assertEqual(result, refresh_anna_snapshot(raw, receipt))
                before, after = (json.loads(x, parse_float=Decimal) for x in (raw, result))
                self.assertEqual(after.pop("source_snapshot_git_blob_sha1"), git_blob(raw))
                self.assertEqual(after.pop("anna_current_receipt_git_blob_sha1"), RECEIPT_BLOB)
                self.assertEqual(after.pop("anna_current_receipt_url"), RECEIPT_URL)
                after.pop("profile_correction_evidence_url")
                self.assertEqual(after["schema"], SCHEMA)
                after["schema"] = before["schema"]
                self.assertEqual(after["produced_from"], before["produced_from"]
                                 + "; anna-current-profile-merged-pr-817")
                after["produced_from"] = before["produced_from"]
                old = next(b for b in before["books"] if b["key"] == "anna")
                new = next(b for b in after["books"] if b["key"] == "anna")
                self.assertEqual(new["profiles"], old["profiles"])
                self.assertEqual(new["blob_sha1"], RECEIPT_BLOB)
                self.assertEqual(new["evidence_url"], RECEIPT_URL)
                self.assertEqual(len(new["metrics"]), 28)
                self.assertEqual(sum(r["actual"] is None for r in new["metrics"]), 5)
                for row in new["metrics"]:
                    self.assertEqual(row["actual"], evidence["metrics"][row["id"]]["actual"])
                    self.assertEqual(row["reference"], evidence["metrics"][row["id"]]["expected"])
                dash = next(r for r in new["metrics"] if r["id"] == DASH)
                self.assertEqual(dash["actual"], Decimal("40.59281699448318"))
                dash["actual"] = Decimal("46.57370488346364")
                new.update(blob_sha1=old["blob_sha1"], evidence_url=old["evidence_url"])
                self.assertEqual(after, before)
                # Beyond Anna's block, original books and decimal lexemes are byte-identical.
                mark = b'"key": "waves"'
                self.assertEqual(result[result.index(mark):], raw[raw.index(mark):])
                for bad_raw, bad_receipt in ((raw + b" ", receipt), (raw, receipt + b" "),
                                             (result, receipt), (raw, b"{}")):
                    with self.assertRaises(ValueError):
                        refresh_anna_snapshot(bad_raw, bad_receipt)

    def test_all_anchors_and_current_evidence(self):
        receipt = RECEIPT.read_bytes()
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
            old = neighbors.build_report(raw, "anna", sensitivity=True)
            self.assertEqual(old["status"], "NO_COMPATIBLE_PEERS")
            for key in keys:
                with self.subTest(anchor=key, snapshot=git_blob(raw)):
                    report = neighbors.build_report(raw, key, sensitivity=True, anna_receipt=receipt)
                    self.assertEqual(report["schema"], neighbors.CURRENT_SENSITIVITY_SCHEMA)
                    self.assertEqual(report["status"], "RANKED")
                    self.assertEqual(report["pool_keys"], keys)
                    self.assertEqual(report["excluded_mixed_profile_keys"], [])
                    self.assertEqual(report["excluded_missing_keys"], [])
                    self.assertEqual(len(report["neighbors"]), 3)
                    self.assertEqual(report["sensitivity"]["status"], "COMPLETE")
                    self.assertEqual(report["snapshot_git_blob_sha1"],
                                     git_blob(refresh_anna_snapshot(raw, receipt)))
                    self.assertEqual(report["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
                    self.assertFalse(report["source_text_included"])
                    for render in (neighbors.render_markdown, render_html):
                        rendered = render(report)
                        self.assertIn(RECEIPT_BLOB, rendered)
                        self.assertIn(RECEIPT_URL, rendered)
                        self.assertIn("M2 0/5", rendered)
            anna = neighbors.build_report(raw, "anna", anna_receipt=receipt)
            self.assertEqual(anna["schema"], neighbors.CURRENT_SCHEMA)
            self.assertEqual(tuple(n["edition"]["key"] for n in anna["neighbors"]),
                             ("waves", "resurrection", "karamazov"))
            self.assertEqual(tuple(n["distance"] for n in anna["neighbors"]),
                             ("0.066010", "0.131704", "0.143697"))
            self.assertEqual(neighbors.build_report(raw, "anna", sensitivity=True), old)
            with self.assertRaises(ValueError):
                neighbors.build_report(raw, "anna", anna_receipt=receipt + b" ")

    def test_cli_export_and_create_only(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "snapshot.json"
            args = ["--receipt", str(RECEIPT), "--output", str(dest)]
            self.assertEqual(main(args), 0)
            expected = refresh_anna_snapshot(packaged_snapshot(), RECEIPT.read_bytes())
            self.assertEqual(dest.read_bytes(), expected)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(dest.read_bytes(), expected)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(["metric-neighbors", "anna",
                    "--current-anna-receipt", str(RECEIPT), "--format", "json"]), 0)
            self.assertEqual(json.loads(out.getvalue())["status"], "RANKED")
            wrong = Path(directory) / "wrong.json"
            wrong.write_text("{}")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["metric-neighbors", "anna", "--current-anna-receipt", str(wrong)])

    def test_bundled_current_export_and_replay(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "snapshot.json"
            for raw, flags in ((packaged_snapshot(), []),
                               (packaged_expanded_snapshot(), ["--expanded-beketova"])):
                with self.subTest(snapshot=git_blob(raw)):
                    expected = refresh_anna_snapshot(raw, RECEIPT.read_bytes())
                    valid = ["--bundled-current", *flags]
                    self.assertEqual(main(valid + ["--output", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(main(valid + ["--check", str(dest)]), 0)
                    for invalid in (
                        valid + ["--receipt", str(RECEIPT), "--check", str(dest)],
                        valid + ["--output", str(dest)],
                        flags + ["--check", str(dest)],
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(invalid)
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(dest.read_bytes(), expected)
                    with patch("scriptorium.reader_current_snapshot.packaged_anna_receipt",
                               return_value=b"{}"):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                            main(valid + ["--check", str(dest)])
                    self.assertEqual(dest.read_bytes(), expected)
                    dest.write_bytes(expected + b" ")
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        main(valid + ["--check", str(dest)])
                    self.assertEqual(dest.read_bytes(), expected + b" ")
                    dest.unlink()

    def test_check_is_byte_exact_read_only_and_bound_to_inputs(self):
        receipt = RECEIPT.read_bytes()
        historical = packaged_snapshot()
        expanded = packaged_expanded_snapshot()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            dest = folder / "snapshot.json"
            bad = folder / "bad.json"
            missing = folder / "missing.json"
            bad.write_bytes(receipt + b" ")
            for raw, opposite, flags in ((historical, expanded, []),
                                         (expanded, historical, ["--expanded-beketova"])):
                with self.subTest(snapshot=git_blob(raw)):
                    valid = ["--receipt", str(RECEIPT), *flags]
                    expected = refresh_anna_snapshot(raw, receipt)
                    self.assertEqual(main(valid + ["--output", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(main(valid + ["--check", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    # Even semantically equivalent formatting changes are not the exact replay.
                    for changed in (expected + b" ", expected[:-1],
                                    expected.replace(b"40.59281699448318", b"40.59281699448319", 1),
                                    refresh_anna_snapshot(opposite, receipt), raw):
                        self.assertNotEqual(changed, expected)
                        dest.write_bytes(changed)
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(valid + ["--check", str(dest)])
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(dest.read_bytes(), changed)
                    dest.write_bytes(expected)
                    for invalid in (
                        ["--receipt", str(bad), *flags, "--check", str(dest)],
                        valid + ["--check", str(dest), "--output", str(dest)],
                        valid + ["--check", str(missing)],
                        valid,
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(invalid)
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(dest.read_bytes(), expected)
                        self.assertFalse(missing.exists())
                    dest.unlink()
            self.assertEqual(RECEIPT.read_bytes(), receipt)
