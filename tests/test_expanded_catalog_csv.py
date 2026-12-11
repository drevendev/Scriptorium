"""Exact expanded catalogue without changing historical interactive or voice data."""
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import unittest

from scriptorium.expanded_catalog_csv import expand_catalog_csv
from scriptorium.reader_snapshot import EVIDENCE_URL, packaged_expanded_snapshot

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


class ExpandedCatalogueTests(unittest.TestCase):
    def test_exact_replay_and_all_observations(self):
        old = (ASSETS / "scriptorium-ru-measured-metrics.csv").read_bytes()
        receipt = (ASSETS / "beketova-complete-diagnostic.json").read_bytes()
        new = (ASSETS / "scriptorium-ru-expanded-metrics.csv").read_bytes()
        self.assertEqual(expand_catalog_csv(old, receipt), new)
        before, after = rows(old), rows(new)
        self.assertEqual([r for r in before if r["book_key"] != "beketova"],
                         [r for r in after if r["book_key"] != "beketova"])
        snapshot = json.loads(packaged_expanded_snapshot(), parse_float=Decimal)
        expected = {(b["key"], m["id"]): m for b in snapshot["books"] for m in b["metrics"]}
        self.assertEqual(len(expected), len(after))
        self.assertEqual(len(after), 316)
        self.assertEqual(len({(r["book_key"], r["metric_id"]) for r in after}), 316)
        self.assertEqual(sum(r["actual_status"] == "measured" for r in after), 262)
        for row in after:
            metric = expected[(row["book_key"], row["metric_id"])]
            self.assertEqual(row["actual_status"], metric["status"])
            self.assertEqual(Decimal(row["actual"]) if row["actual"] else None, metric["actual"])
            if row["book_key"] == "beketova":
                self.assertEqual(row["source_revision_id"], "5304880")
                self.assertEqual(row["source_evidence_url"], EVIDENCE_URL)
                self.assertEqual(row["fantlab_reference_display"], "")
            self.assertEqual(row["scientific_claim"], "DIAGNOSTIC_ONLY")
            self.assertEqual(row["m2_source_matched"], "0")
        for a,b in ((old+b" ", receipt), (old, receipt+b" ")):
            with self.assertRaises(ValueError):
                expand_catalog_csv(a,b)

    def test_visible_versioned_download(self):
        html = (ROOT / "index.html").read_text("utf-8")
        self.assertIn('href="./assets/scriptorium-ru-expanded-metrics.csv"', html)
        self.assertIn('download="scriptorium-ru-expanded-metrics.csv"', html)
        self.assertIn('id="library-static-csv"', html)
        self.assertIn("316 полей", html)
