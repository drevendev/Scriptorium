"""Opt-in corrected snapshots and pair JSON must preserve historical observations."""
from decimal import Decimal
from itertools import permutations
import contextlib
import io
import json
import unittest

from scriptorium import cli, measured_pair as pair
from scriptorium.reader_profile_snapshot import correct_snapshot, SCHEMA, EXPANDED_BLOB
from scriptorium.reader_profile_correction import ANNA_EVIDENCE
from scriptorium.reader_snapshot import git_blob


class CorrectedReaderProfilesTests(unittest.TestCase):
    def snapshots(self):
        return (pair.packaged_snapshot(), pair.packaged_expanded_snapshot())

    def test_exact_snapshot_projection(self):
        self.assertEqual(EXPANDED_BLOB, pair.EXPANDED_SNAPSHOT_BLOB)
        for raw in self.snapshots():
            corrected = correct_snapshot(raw)
            self.assertEqual(corrected, correct_snapshot(raw))
            self.assertNotEqual(git_blob(raw), git_blob(corrected))
            before, after = (json.loads(value, parse_float=Decimal) for value in (raw, corrected))
            self.assertEqual(after.pop("source_snapshot_git_blob_sha1"), git_blob(raw))
            self.assertEqual(after.pop("profile_correction_evidence_url"), ANNA_EVIDENCE)
            self.assertEqual(after["schema"], SCHEMA)
            after["schema"] = before["schema"]
            anna = next(b for b in after["books"] if b["key"] == "anna")
            self.assertEqual(anna["profiles"]["metrics"], "scriptorium-metrics-v3")
            self.assertEqual(anna["profiles"]["punctuation"], "scriptorium-punctuation-v1")
            anna["profiles"].update(metrics="scriptorium-metrics-v4",
                                    punctuation="scriptorium-punctuation-v2")
            self.assertEqual(after, before)
            # Reverse only the declared provenance edits; all other bytes must match.
            restored = corrected.replace(b'"schema": "scriptorium-ru-reader-v3",', b'"schema": "scriptorium-ru-reader-v2",')
            for k, v in (("source_snapshot_git_blob_sha1", git_blob(raw)),
                         ("profile_correction_evidence_url", ANNA_EVIDENCE)):
                restored = restored.replace(("\n  " + json.dumps(k) + ": " + json.dumps(v) + ",").encode(), b"", 1)
            restored = restored.replace(b'"metrics": "scriptorium-metrics-v3"', b'"metrics": "scriptorium-metrics-v4"', 1)
            restored = restored.replace(b'"punctuation": "scriptorium-punctuation-v1"', b'"punctuation": "scriptorium-punctuation-v2"', 1)
            self.assertEqual(restored, raw)
            for bad in (raw + b" ", corrected, raw.replace(b"46.57370488346364", b"40.59")):
                with self.assertRaises(ValueError):
                    correct_snapshot(bad)

    def test_all_ordered_pairs_both_snapshots(self):
        for raw in self.snapshots():
            keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
            for left, right in permutations(keys, 2):
                historical = pair.build_comparison(raw, left, right)
                report = pair.build_profile_comparison(raw, left, right)
                self.assertEqual(report["schema"], "scriptorium-measured-pair-v2")
                self.assertNotIn("profiles", report)
                self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(raw))
                self.assertEqual(report["snapshot_git_blob_sha1"], git_blob(correct_snapshot(raw)))
                mixed = "anna" in (left, right)
                self.assertEqual(report["profile_relation"], "MIXED_PROFILE" if mixed else "SAME_PROFILE")
                self.assertEqual(report["scientific_boundary"], historical["scientific_boundary"])
                self.assertIs(report["source_text_included"], False)
                for side in ("left", "right"):
                    expected = dict(historical["profiles"])
                    if report[side]["key"] == "anna":
                        expected.update(metrics="scriptorium-metrics-v3", punctuation="scriptorium-punctuation-v1")
                    self.assertEqual(report[side]["profiles"], expected)
                    self.assertEqual({k:v for k,v in report[side].items() if k != "profiles"}, historical[side])
                self.assertEqual(report["rows"], [
                    {**row, "delta_right_minus_left": None} if mixed else row
                    for row in historical["rows"]])
                self.assertEqual(pair.build_comparison(raw, left, right), historical)

    def test_cli_corrected_json(self):
        args = ["measured-pair", "anna", "beketova"]
        for extra in ([], ["--expanded-beketova"]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args + extra + ["--format", "json", "--corrected-profiles"]), 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["profile_relation"], "MIXED_PROFILE")
            row = next(r for r in report["rows"] if r["id"] == "fantlab.punctuation.dash.per_1000_words")
            self.assertEqual(row["left_value"], "46.57370488346364")
            self.assertIsNone(row["delta_right_minus_left"])
        for bad in (["measured-pair", "--list", "--format", "csv"], ["measured-pair", "--list", "--format", "json"],
                    ["measured-pair", "--list"], ["measured-pair", "anna", "anna"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(bad + ["--corrected-profiles"])
            self.assertEqual(exc.exception.code, 2)

    def test_corrected_html_exact_rows_and_profile_relation(self):
        from html.parser import HTMLParser

        class Cells(HTMLParser):
            def __init__(self):
                super().__init__()
                self.field = None
                self.values = {}
                self.meters = 0

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "tr":
                    self.field = a.get("data-field")
                if tag == "td" and "data-side" in a:
                    key = (self.field, a["data-side"])
                    if key in self.values:
                        raise AssertionError("duplicate exact cell")
                    self.values[key] = (a["data-exact"], a.get("data-status"))
                if tag == "meter":
                    self.meters += 1

        for raw in self.snapshots():
            keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
            for left, right in permutations(keys, 2):
                with self.subTest(left=left, right=right):
                    report = pair.build_profile_comparison(raw, left, right)
                    html = pair.render_html(report)
                    self.assertEqual(html, pair.render_html(report))
                    mixed = "anna" in (left, right)
                    self.assertIn(report["profile_relation"], html)
                    self.assertIn(report["schema"], html)
                    self.assertIn(report["source_snapshot_git_blob_sha1"], html)
                    self.assertIn(report["snapshot_git_blob_sha1"], html)
                    self.assertIn(ANNA_EVIDENCE, html)
                    for side in ("left", "right"):
                        for version in report[side]["profiles"].values():
                            self.assertIn(version, html)
                    parsed = Cells()
                    parsed.feed(html)
                    self.assertEqual(parsed.meters, 0 if mixed else 6)
                    self.assertEqual(len(parsed.values), 87)
                    for row in report["rows"]:
                        for side in ("left", "right"):
                            value, status = row[side + "_value"], row[side + "_status"]
                            self.assertEqual(parsed.values[(row["id"], side)],
                                             (status if value is None else value, status))
                        delta = row["delta_right_minus_left"]
                        self.assertEqual(parsed.values[(row["id"], "delta")],
                                         ("—" if delta is None else delta, None))

    def test_corrected_html_cli(self):
        for extra in ([], ["--expanded-beketova"]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(["measured-pair", "anna", "beketova",
                    "--corrected-profiles", "--format", "html"] + extra), 0)
            html = out.getvalue()
            self.assertIn("MIXED_PROFILE", html)
            self.assertIn("46.57370488346364", html)
            self.assertNotIn("<meter ", html)
            self.assertIn("scriptorium-metrics-v3", html)
            self.assertIn("scriptorium-metrics-v4", html)
            self.assertIn("M2: 0/5", html)

    def test_corrected_markdown_all_ordered_pairs(self):
        for raw in self.snapshots():
            keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
            for left, right in permutations(keys, 2):
                with self.subTest(left=left, right=right):
                    report = pair.build_profile_comparison(raw, left, right)
                    markdown = pair.render_markdown(report)
                    self.assertEqual(markdown, pair.render_markdown(report))
                    header, table = markdown.split("| Показатель |", 1)
                    for key in ("schema", "metric_contract_id", "profile_relation",
                                "source_snapshot_git_blob_sha1", "snapshot_git_blob_sha1",
                                "profile_correction_evidence_url"):
                        self.assertIn(report[key], header)
                    for side in ("left", "right"):
                        b = report[side]
                        for k, v in b["profiles"].items():
                            self.assertIn(f"{k}: `{v}`", header)
                        self.assertIn(b["source_sha256"], header)
                        self.assertIn(b["edition_id"], header)
                    rows = [line for line in table.splitlines()[2:] if line.startswith("| ")]
                    self.assertEqual(len(rows), 29)
                    for line, row in zip(rows, report["rows"], strict=True):
                        lv = row["left_value"] if row["left_value"] is not None else row["left_status"]
                        rv = row["right_value"] if row["right_value"] is not None else row["right_status"]
                        delta = row["delta_right_minus_left"]
                        d = "—" if delta is None else (
                            ("+" if Decimal(delta) > 0 else "") + delta + f" ({row['delta_unit']})")
                        self.assertEqual(line, f"| {row['label']} | {row['unit']} | {lv} | {rv} | {d} |")
                    self.assertIn("M2: 0/5", header)
                    if "anna" in (left, right):
                        self.assertIn("разности отключены", header)
                        self.assertTrue(all(r["delta_right_minus_left"] is None for r in report["rows"]))
                    else:
                        self.assertIn("разности описательные", header)
                        self.assertTrue(any(r["delta_right_minus_left"] is not None for r in report["rows"]))
                    historical = pair.render_markdown(pair.build_comparison(raw, left, right))
                    self.assertNotIn("MIXED_PROFILE", historical)
                    self.assertNotIn("SAME_PROFILE", historical)

    def test_corrected_markdown_cli_and_create_only(self):
        from pathlib import Path
        import tempfile

        for extra in ([], ["--expanded-beketova"]):
            raw = self.snapshots()[bool(extra)]
            args = ["measured-pair", "anna", "beketova", "--corrected-profiles"] + extra
            expected = pair.render_markdown(pair.build_profile_comparison(raw, "anna", "beketova"))
            for format_args in ([], ["--format", "markdown"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main(args + format_args), 0)
                self.assertEqual(out.getvalue(), expected)
            with tempfile.TemporaryDirectory() as directory:
                dest = Path(directory) / "comparison.md"
                self.assertEqual(cli.main(args + ["--output", str(dest)]), 0)
                self.assertEqual(dest.read_bytes(), expected.encode("utf-8"))
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.main(args + ["--output", str(dest)])
                self.assertEqual(dest.read_bytes(), expected.encode("utf-8"))

    def test_corrected_csv_all_ordered_pairs(self):
        import csv
        from scriptorium.measured_pair_csv import CORRECTED_SCHEMA, SCHEMA as LEGACY_SCHEMA

        for raw in self.snapshots():
            keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
            for left, right in permutations(keys, 2):
                with self.subTest(left=left, right=right):
                    report = pair.build_profile_comparison(raw, left, right)
                    payload = pair.render_csv(report)
                    self.assertTrue(payload.startswith("\ufeff"))
                    self.assertTrue(payload.endswith("\r\n"))
                    self.assertEqual(payload, pair.render_csv(report))
                    rows = list(csv.DictReader(io.StringIO(payload[1:], newline="")))
                    self.assertEqual(len(rows), 29)
                    for actual, expected in zip(rows, report["rows"], strict=True):
                        self.assertEqual(actual["schema"], CORRECTED_SCHEMA)
                        self.assertEqual(actual["report_schema"], report["schema"])
                        self.assertNotIn("profiles", actual)
                        self.assertEqual(actual["source_text_included"], "false")
                        for name in ("source_snapshot_git_blob_sha1", "snapshot_git_blob_sha1",
                                     "profile_correction_evidence_url", "profile_relation",
                                     "delta_policy", "metric_contract_id", "scientific_boundary",
                                     "value_encoding"):
                            self.assertEqual(actual[name], report[name])
                        for side in ("left", "right"):
                            book = report[side]
                            self.assertEqual(json.loads(actual[side + "_profiles"]), book["profiles"])
                            self.assertEqual(json.loads(actual[side + "_translator_json"]), book["translator"])
                            for name in ("key", "candidate_id", "edition_id", "source_sha256",
                                         "blob_sha1", "evidence_url", "original_language", "language"):
                                self.assertEqual(actual[side + "_" + name], book[name])
                        for name in ("id", "label", "unit", "definition_evidence", "compatibility_status",
                                     "left_status", "right_status", "delta_unit", "left_value",
                                     "right_value", "delta_right_minus_left"):
                            self.assertEqual(actual[name], "" if expected[name] is None else expected[name])
                        self.assertEqual(actual["dictionary_required"],
                                         str(expected["dictionary_required"]).lower())
                    if "anna" in (left, right):
                        self.assertTrue(all(not row["delta_right_minus_left"] for row in rows))
                    else:
                        self.assertTrue(any(row["delta_right_minus_left"] for row in rows))
                    historical = pair.render_csv(pair.build_comparison(raw, left, right))
                    legacy = next(csv.DictReader(io.StringIO(historical[1:], newline="")))
                    self.assertEqual(legacy["schema"], LEGACY_SCHEMA)
                    self.assertIn("profiles", legacy)
                    self.assertNotIn("left_profiles", legacy)

    def test_corrected_csv_refusals_and_cli(self):
        import csv
        import tempfile
        from pathlib import Path

        raw = pair.packaged_snapshot()
        report = pair.build_profile_comparison(raw, "anna", "beketova")
        report["profile_relation"] = "SAME_PROFILE"
        with self.assertRaises(ValueError):
            pair.render_csv(report)
        report["profile_relation"] = "MIXED_PROFILE"
        report["rows"][0]["delta_right_minus_left"] = "1"
        with self.assertRaises(ValueError):
            pair.render_csv(report)
        report["rows"][0]["delta_right_minus_left"] = None
        report["rows"][0]["left_value"] = "=1+1"
        with self.assertRaises(ValueError):
            pair.render_csv(report)
        report = pair.build_profile_comparison(raw, "anna", "beketova")
        report["left"]["display_title"] = "@test"
        first = next(csv.DictReader(io.StringIO(pair.render_csv(report)[1:], newline="")))
        self.assertEqual(first["left_display_title"], "'@test")
        report["source_text_included"] = True
        with self.assertRaises(ValueError):
            pair.render_csv(report)
        for extra in ([], ["--expanded-beketova"]):
            raw = self.snapshots()[bool(extra)]
            args = ["measured-pair", "anna", "beketova", "--corrected-profiles", "--format", "csv"] + extra
            expected = pair.render_csv(pair.build_profile_comparison(raw, "anna", "beketova")).encode("utf-8")
            for encoding in ("utf-8", "cp1251"):
                with io.TextIOWrapper(io.BytesIO(), encoding=encoding, newline="\r\n") as stream:
                    with contextlib.redirect_stdout(stream):
                        self.assertEqual(cli.main(args), 0)
                    stream.flush()
                    self.assertEqual(stream.buffer.getvalue(), expected)
            with tempfile.TemporaryDirectory() as directory:
                dest = Path(directory) / "comparison.csv"
                self.assertEqual(cli.main(args + ["--output", str(dest)]), 0)
                self.assertEqual(dest.read_bytes(), expected)
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.main(args + ["--output", str(dest)])
                self.assertEqual(dest.read_bytes(), expected)
