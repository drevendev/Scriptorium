"""Opt-in expansion keeps all historical reports and proves new observations."""
from decimal import Decimal
from importlib.resources import files
from itertools import permutations
import contextlib
import io
import json
import unittest

from scriptorium import cli, measured_pair as pair, reader_snapshot as expansion


class ExpandedReaderTests(unittest.TestCase):
    def test_exact_pins_and_preserved_books(self):
        legacy = pair.packaged_snapshot()
        receipt = files("scriptorium").joinpath("data", "beketova-complete-diagnostic.json").read_bytes()
        new = expansion.packaged_expanded_snapshot()
        self.assertEqual(expansion.git_blob(new), pair.EXPANDED_SNAPSHOT_BLOB)
        self.assertEqual(expansion.git_blob(legacy), pair.SNAPSHOT_BLOB)
        self.assertEqual(new, expansion.expand_snapshot(legacy, receipt))
        old, fresh = (json.loads(x, parse_float=Decimal) for x in (legacy, new))
        self.assertEqual(fresh["counts"], {**old["counts"], "metrics_total": 316,
                         "numeric_total": 262, "unavailable_total": 54})
        self.assertEqual([b for b in old["books"] if b["key"] != "beketova"],
                         [b for b in fresh["books"] if b["key"] != "beketova"])
        for k in ("scientific_claim", "fantlab_input_identity", "comparability", "language_modules"):
            self.assertEqual(fresh[k], old[k])
        for a,b in ((legacy+b" ", receipt), (legacy, receipt+b" ")):
            with self.assertRaises(ValueError):
                expansion.expand_snapshot(a,b)
        with self.assertRaises(ValueError):
            pair.build_comparison(new+b" ", "anna", "beketova")

    def test_all_ordered_pairs_exact_and_legacy_unchanged(self):
        old, new = pair.packaged_snapshot(), expansion.packaged_expanded_snapshot()
        receipt = json.loads(files("scriptorium").joinpath("data", "beketova-complete-diagnostic.json").read_bytes(), parse_float=Decimal)
        expected = {r["metric_id"]: r for r in receipt["metrics"]}
        keys = [b["key"] for b in json.loads(old)["books"] if b["text_status"] == "measured"]
        for left,right in permutations(keys,2):
            before = pair.build_comparison(old,left,right)
            after = pair.build_comparison(new,left,right)
            self.assertEqual(after["snapshot_git_blob_sha1"], pair.EXPANDED_SNAPSHOT_BLOB)
            self.assertEqual(before["snapshot_git_blob_sha1"], pair.SNAPSHOT_BLOB)
            if "beketova" not in (left,right):
                self.assertEqual({**after,"snapshot_git_blob_sha1":pair.SNAPSHOT_BLOB}, before)
                continue
            side = "left" if left == "beketova" else "right"
            self.assertEqual(after[side]["evidence_url"], expansion.EVIDENCE_URL)
            for row, prior in zip(after["rows"], before["rows"], strict=True):
                v = expected[row["id"]]
                self.assertEqual(row[side+"_status"], v["measurement_status"].upper())
                self.assertEqual(row[side+"_value"], None if v["value"] is None else format(Decimal(v["value"]),"f"))
                other = "right" if side == "left" else "left"
                self.assertEqual(row[other+"_value"], prior[other+"_value"])
                self.assertEqual(row[other+"_status"], prior[other+"_status"])
                if row["delta_right_minus_left"] is not None:
                    self.assertEqual(Decimal(row["delta_right_minus_left"]), Decimal(row["right_value"])-Decimal(row["left_value"]))
            for render in (pair.render_markdown,pair.render_html,pair.render_csv):
                self.assertIn(pair.EXPANDED_SNAPSHOT_BLOB, render(after))
                self.assertIn(pair.SNAPSHOT_BLOB, render(before))

    def test_opt_in_cli(self):
        args = ["measured-pair","anna","beketova","--format","json"]
        for extra, digest in (([], pair.SNAPSHOT_BLOB), (["--expanded-beketova"],pair.EXPANDED_SNAPSHOT_BLOB)):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args+extra),0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["snapshot_git_blob_sha1"],digest)
            row = next(r for r in report["rows"] if r["id"] == "fantlab.punctuation.triple_exclamation.per_1000_words")
            self.assertEqual(row["right_status"], "MEASURED" if extra else "ABSENT")
            self.assertEqual(row["right_value"], "0.0" if extra else None)
