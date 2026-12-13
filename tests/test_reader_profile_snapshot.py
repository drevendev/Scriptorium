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
        for bad in (args, args + ["--format", "csv"], ["measured-pair", "--list", "--format", "json"]):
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
