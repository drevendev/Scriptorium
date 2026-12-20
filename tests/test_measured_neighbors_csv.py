"""CSV projection of pinned descriptive rankings, not a new metric."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli, measured_neighbors as neighbors
from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot
from scriptorium.reader_current_snapshot import RECEIPT_PATH


RECEIPT = Path(__file__).resolve().parents[1] / RECEIPT_PATH


def rows(output):
    return list(csv.DictReader(io.StringIO(output.removeprefix("\ufeff"), newline="")))


class NeighborCsvTests(unittest.TestCase):
    def test_exact_pinned_rows_and_folds(self):
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            for receipt in (None, RECEIPT.read_bytes()):
                for key in ("waves", "anna", "beketova"):
                    for sensitivity in (False, True):
                        with self.subTest(key=key, current=receipt is not None, sensitivity=sensitivity):
                            report = neighbors.build_report(raw, key, sensitivity=sensitivity, anna_receipt=receipt)
                            output = neighbors.render_csv(report)
                            self.assertTrue(output.startswith("\ufeff"))
                            self.assertTrue(output.endswith("\r\n"))
                            self.assertEqual(output, neighbors.render_csv(report))
                            data = rows(output)
                            anchor = data[0]
                            self.assertEqual(anchor["record"], "anchor")
                            self.assertEqual(anchor["status"], report["status"])
                            self.assertEqual(json.loads(anchor["edition_identity_json"]), report["anchor"])
                            for field in ("pool_keys", "excluded_mixed_profile_keys", "excluded_missing_keys", "ranges"):
                                self.assertEqual(json.loads(anchor[field + "_json"]), report[field])
                            columns = ("dialogue_percent", "sentence_characters", "commas_per_1000_words")
                            self.assertEqual([anchor[c] for c in columns],
                                             [m["anchor_value"] or "" for m in report["metrics"]])
                            self.assertTrue(all(row["source_snapshot_git_blob_sha1"] == report["source_snapshot_git_blob_sha1"]
                                                and row["snapshot_git_blob_sha1"] == report["snapshot_git_blob_sha1"]
                                                and row["report_schema"] == report["schema"]
                                                and row["anna_current_receipt_git_blob_sha1"] == report.get("anna_current_receipt_git_blob_sha1", "")
                                                for row in data))
                            baseline = [row for row in data if row["record"] == "neighbor"]
                            self.assertEqual(len(baseline), len(report["neighbors"]))
                            for rank, (row, peer) in enumerate(zip(baseline, report["neighbors"]), 1):
                                self.assertEqual(row["rank"], str(rank))
                                self.assertEqual(row["distance"], peer["distance"])
                                self.assertEqual(json.loads(row["edition_identity_json"]), peer["edition"])
                                self.assertEqual([row[c] for c in columns], peer["values"])
                            folds = [row for row in data if row["record"] == "omission"]
                            expected = []
                            for fold in report.get("sensitivity", {}).get("folds", []):
                                expected.extend([(fold["omitted_metric_id"], fold["status"], str(rank),
                                                  peer["edition"]["key"], peer["distance"])
                                                 for rank, peer in enumerate(fold["neighbors"], 1)]
                                                or [(fold["omitted_metric_id"], fold["status"], "", "", "")])
                            self.assertEqual([(r["omitted_metric_id"], r["status"], r["rank"],
                                               r["edition_key"], r["distance"]) for r in folds], expected)
                            self.assertTrue(all(not r[c] for r in folds for c in columns))
                            if key == "anna" and receipt is None:
                                self.assertEqual(len(data), 1)
                                self.assertEqual(anchor["status"], "NO_COMPATIBLE_PEERS")
                                self.assertEqual(anchor["distance"], "")

    def test_csv_safety_and_empty_fold(self):
        report = neighbors.build_report(packaged_snapshot(), "waves", sensitivity=True)
        report["anchor"]["display_title"] = "\u200b=1+1"
        report["metrics"][0]["anchor_value"] = "0.000"
        report["sensitivity"]["folds"][0].update(status="NO_VARIATION", neighbors=[])
        data = rows(neighbors.render_csv(report))
        self.assertEqual(data[0]["title"], "'\u200b=1+1")
        self.assertEqual(data[0]["dialogue_percent"], "0.000")
        empty = next(row for row in data if row["record"] == "omission")
        self.assertEqual(empty["status"], "NO_VARIATION")
        self.assertEqual(empty["distance"], "")
        self.assertEqual(empty["rank"], "")

    def test_cli_stdout_create_only_and_invalid_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for flags in ([], ["--expanded-beketova", "--current-anna-receipt", str(RECEIPT)]):
                args = ["metric-neighbors", "anna", "--sensitivity", "--format", "csv", *flags]
                target = root / ("current.csv" if flags else "historical.csv")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main(args), 0)
                self.assertEqual(cli.main([*args, "--output", str(target)]), 0)
                original = target.read_bytes()
                self.assertEqual(original, out.getvalue().encode("utf-8"))
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main([*args, "--output", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), original)
            bad = root / "bad.json"
            bad.write_bytes(RECEIPT.read_bytes() + b" ")
            target = root / "refused.csv"
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["metric-neighbors", "anna", "--format", "csv",
                          "--current-anna-receipt", str(bad), "--output", str(target)])
            self.assertFalse(target.exists())
