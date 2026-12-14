"""Corrected neighbors preserve historical observations and exclude incompatible editions."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli, measured_neighbors as neighbors
from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot
from scriptorium.reader_profile_snapshot import correct_snapshot
from scriptorium.reader_snapshot import git_blob


EXPECTED = {
    "waves": ("oblomov", "road", "humiliated"),
    "silver": ("hyperboloid", "beketova", "resurrection"),
    "karamazov": ("resurrection", "waves", "oblomov"),
    "hyperboloid": ("beketova", "road", "silver"),
    "beketova": ("hyperboloid", "silver", "waves"),
    "resurrection": ("karamazov", "waves", "oblomov"),
    "road": ("oblomov", "humiliated", "waves"),
    "oblomov": ("road", "waves", "humiliated"),
    "humiliated": ("road", "oblomov", "waves"),
    "shishmareva": ("silver", "hyperboloid", "beketova"),
}
DISTANCES = {
    "waves": ("0.086600", "0.134011", "0.186321"),
    "silver": ("0.237650", "0.241938", "0.299606"),
    "karamazov": ("0.164115", "0.198894", "0.215082"),
    "hyperboloid": ("0.120547", "0.236702", "0.237650"),
    "beketova": ("0.120547", "0.241938", "0.286622"),
    "resurrection": ("0.164115", "0.197714", "0.284314"),
    "road": ("0.079472", "0.081814", "0.134011"),
    "oblomov": ("0.079472", "0.086600", "0.141559"),
    "humiliated": ("0.081814", "0.141559", "0.186321"),
    "shishmareva": ("0.339867", "0.542355", "0.546642"),
}


class MeasuredNeighborsTests(unittest.TestCase):
    def test_pinned_rankings(self):
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            anna = neighbors.build_report(raw, "anna")
            self.assertEqual(anna["status"], "NO_COMPATIBLE_PEERS")
            self.assertEqual(anna["pool_keys"], ["anna"])
            self.assertEqual(anna["neighbors"], [])
            self.assertEqual(set(anna["excluded_mixed_profile_keys"]), set(EXPECTED))
            self.assertIn("NO_COMPATIBLE_PEERS", neighbors.render_markdown(anna))
            for anchor, expected in EXPECTED.items():
                with self.subTest(anchor=anchor, snapshot=git_blob(raw)):
                    report = neighbors.build_report(raw, anchor)
                    self.assertEqual(report, neighbors.build_report(raw, anchor))
                    self.assertEqual(report["status"], "RANKED")
                    self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(raw))
                    self.assertEqual(report["snapshot_git_blob_sha1"], git_blob(correct_snapshot(raw)))
                    self.assertEqual(set(report["pool_keys"]), set(EXPECTED))
                    self.assertEqual(report["excluded_mixed_profile_keys"], ["anna"])
                    self.assertEqual(report["excluded_missing_keys"], [])
                    self.assertEqual(tuple(n["edition"]["key"] for n in report["neighbors"]), expected)
                    self.assertEqual(tuple(n["distance"] for n in report["neighbors"]), DISTANCES[anchor])
                    self.assertTrue(all(n["edition"]["profiles"] == report["anchor"]["profiles"]
                                        for n in report["neighbors"]))
                    self.assertFalse(report["source_text_included"])
                    self.assertIn("M2 0/5", neighbors.render_markdown(report))

    def test_refusals(self):
        raw = packaged_snapshot()
        for bad in (raw + b" ", correct_snapshot(raw)):
            with self.assertRaises(ValueError):
                neighbors.build_report(bad, "waves")
        for key in ("", "unknown", "../anna"):
            with self.assertRaises(ValueError):
                neighbors.build_report(raw, key)

    def test_cli_and_create_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report.json"
            args = ["metric-neighbors", "waves", "--format", "json", "--output", str(target)]
            self.assertEqual(cli.main(args), 0)
            raw = target.read_bytes()
            self.assertEqual(json.loads(raw), neighbors.build_report(packaged_snapshot(), "waves"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args)
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), raw)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(["metric-neighbors", "anna", "--expanded-beketova"]), 0)
            self.assertIn("NO_COMPATIBLE_PEERS", out.getvalue())
