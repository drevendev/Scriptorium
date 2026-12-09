import contextlib
import csv
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.lexical_windows import build_report
from scriptorium.lexical_windows_csv import render_csv


class LexicalWindowsCSVTests(unittest.TestCase):
    def test_exact_aggregate_roundtrip_and_optional_columns(self):
        header = None
        for left, right, size in [("А А А Б Б Б", "А Б А Б А Б", 2),
                                  ("", "кот пёс", 2), ("кот", "кот", 1),
                                  ("кот кот", "", 3)]:
            for random, dispersion in itertools.product((False, True), repeat=2):
                report = build_report(left, right, size, include_random_baseline=random,
                                      include_dispersion=dispersion)
                data = render_csv(report)
                self.assertEqual(data, render_csv(report))
                reader = csv.DictReader(io.StringIO(data))
                rows = list(reader)
                if header is None:
                    header = reader.fieldnames
                self.assertEqual(reader.fieldnames, header)
                self.assertEqual(len(header), len(set(header)))
                self.assertEqual([row["side"] for row in rows], ["left", "right"])
                for row in rows:
                    side = row["side"]
                    witness = report[side]
                    summary = witness["summary"]
                    expected = {**{k: v for k, v in witness.items() if k != "summary"},
                                **{k: v for k, v in summary.items() if k != "dispersion"},
                                **{k: v for k, v in report.items() if k not in
                                   ("left", "right", "random_baseline")}}
                    for key, value in expected.items():
                        self.assertEqual(row[key], "" if value is None else str(value), key)
                    for key in ("sum_squared_distinct_forms", "population_sd_distinct_forms"):
                        value = summary.get("dispersion", {}).get(key)
                        self.assertEqual(row[key], "" if value is None else str(value))
                    baseline = report.get("random_baseline", {})
                    self.assertEqual(row["random_baseline_profile"], baseline.get("profile", ""))
                    self.assertEqual(row["random_baseline_status"],
                                     baseline.get(side, {}).get("status", "NOT_REQUESTED"))
                    for key in ("expected_distinct_forms", "mean_minus_expected_forms",
                                "mean_minus_expected_percent"):
                        value = baseline.get(side, {}).get(key)
                        self.assertEqual(row[key], "" if value is None else str(value))

    def test_cli_private_create_only_and_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right, target = root / "private-left.txt", root / "private-right.txt", root / "report.csv"
            left.write_text("редчайшиймаркер", encoding="utf-8")
            right.write_text("кот кот", encoding="utf-8")
            args = ["lexical-windows", str(left), str(right), "--window-size", "2",
                    "--random-baseline", "--dispersion"]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args + ["--format", "json"]), 0)
            expected = render_csv(json.loads(out.getvalue()))
            self.assertEqual(cli.main(args + ["--format", "csv", "--output", str(target)]), 0)
            self.assertEqual(target.read_bytes(), expected.encode("utf-8"))
            self.assertNotIn("редчайшиймаркер", expected)
            self.assertNotIn(str(root), expected)
            a, b = list(csv.DictReader(io.StringIO(expected)))
            self.assertEqual(a["status"], "INSUFFICIENT_TOKENS")
            self.assertEqual(a["mean_distinct_forms"], "")
            self.assertEqual(a["sum_squared_distinct_forms"], "0")
            self.assertEqual(b["population_sd_distinct_forms"], "0.0")
            self.assertEqual(b["mean_minus_expected_percent"], "0.0")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--format", "csv", "--output", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), expected.encode("utf-8"))
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(cli.main(args + ["--format", "csv"]), 0)
            self.assertEqual(stdout.getvalue(), expected)


if __name__ == "__main__":
    unittest.main()
