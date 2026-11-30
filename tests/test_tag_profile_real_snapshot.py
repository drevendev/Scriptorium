"""Exercise private tag exports on the bundled, real measurement snapshot.

The cohort names, evidence URLs and rights assertions below are synthetic test
fixtures only. They are created in a temporary directory, never a published
curation, rights decision or literary classification.
"""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import csv
from hashlib import sha256
from importlib.resources import files
from io import StringIO
import json
from pathlib import Path
from statistics import mean, pstdev
import tempfile
import unittest

from scriptorium import cli
from scriptorium.tag_profile import FEATURES


GROUPS = {
    "fixture-cohort": ("anna", "hyperboloid", "oblomov", "resurrection"),
    "fixture-single": ("hyperboloid",),
    "fixture-translated": ("beketova",),
    "fixture-unconfirmed": (),
}
BINDINGS = ("key", "candidate_id", "edition_id", "source_sha256", "language", "translator")


def inputs():
    raw = files("scriptorium").joinpath("data", "evidence-snapshot.json").read_bytes()
    books = {b["key"]: b for b in json.loads(raw)["books"]}
    claims = []
    for key in ("anna", "hyperboloid", "oblomov", "resurrection", "beketova", "silver"):
        book = books[key]
        claim = {field: deepcopy(book[field]) for field in BINDINGS}
        claim["rights"] = {"basis": "public_domain", "reviewed": True,
                           "evidence_url": "https://example.invalid/test-rights/" + key}
        memberships = [(tag, "confirmed") for tag, members in GROUPS.items() if key in members]
        if key == "silver":
            memberships = [("fixture-cohort", "uncertain"), ("fixture-unconfirmed", "inferred")]
        claim["annotations"] = [
            {"tag_id": tag, "authority": "human_curator", "certainty": certainty,
             "evidence_url": "https://example.invalid/test-tag/" + tag}
            for tag, certainty in memberships
        ]
        claims.append(claim)
    curation = {"schema": "scriptorium-tag-curation-v1", "taxonomy_version": "test-only-v1",
                "tags": [{"id": tag, "label": tag} for tag in GROUPS], "editions": claims}
    return raw, books, curation


def invoke(args):
    with redirect_stdout(StringIO()) as stdout:
        assert cli.main(["tags", *args]) == 0
    return stdout.getvalue()


class TagProfileRealSnapshotTests(unittest.TestCase):
    def test_bundled_measurements_build_and_replay_all_formats(self):
        raw, books, curation = inputs()
        self.assertIsNotNone(books["beketova"]["translator"])
        self.assertIsNone(books["anna"]["translator"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap, cur, saved = (root / name for name in ("snapshot.json", "curation.json", "report.json"))
            snap.write_bytes(raw)
            cur.write_text(json.dumps(curation), encoding="utf-8")
            args = ["--snapshot", str(snap), "--curation", str(cur)]
            outputs = {fmt: invoke(args + ["--format", fmt]) for fmt in ("json", "html", "csv")}
            report = json.loads(outputs["json"])
            self.assertEqual(report["source_snapshot_sha256"], sha256(raw).hexdigest())
            self.assertEqual(report["source_metric_profiles"], books["anna"]["profiles"])
            self.assertIs(report["scientific_boundary"]["public_release_ready"], False)
            self.assertIs(report["scientific_boundary"]["rights_independently_verified"], False)
            self.assertEqual(report["scientific_boundary"]["m2_source_matched"], 0)
            tags = {tag["tag_id"]: tag for tag in report["tags"]}
            self.assertEqual(set(tags), set(GROUPS))
            csv_rows = list(csv.DictReader(StringIO(outputs["csv"])))
            csv_index = {(row["section"], row["field"]): row for row in csv_rows}
            self.assertEqual(len(csv_index), len(csv_rows))
            for tag_id, keys in GROUPS.items():
                with self.subTest(tag=tag_id):
                    tag = tags[tag_id]
                    self.assertEqual(tag["confirmed_work_count"], len(keys))
                    self.assertEqual({w["key"] for w in tag["works"]}, set(keys))
                    for work in tag["works"]:
                        self.assertEqual(work["source_sha256"], books[work["key"]]["source_sha256"])
                    self.assertEqual({row["id"] for row in tag["metrics"]}, set(FEATURES))
                    for row in tag["metrics"]:
                        metric = row["id"]
                        values = [next(m["actual"] for m in books[key]["metrics"] if m["id"] == metric)
                                  for key in keys]
                        self.assertEqual(row["unit"], FEATURES[metric])
                        self.assertEqual(row["observed_count"], len(values))
                        self.assertEqual(row["missing_count"], 0)
                        self.assertEqual(row["mean_per_work"], round(mean(values), 6) if values else None)
                        self.assertEqual(row["population_stddev_between_works"],
                                         round(pstdev(values), 6) if len(values) > 1 else None)
                        self.assertEqual(row["minimum"], min(values) if values else None)
                        self.assertEqual(row["maximum"], max(values) if values else None)
                        section = f"metric/{tag_id}/{metric}"
                        self.assertEqual(csv_index[section, "mean_per_work"]["unit"], row["unit"])
                        self.assertEqual(csv_index[section, "mean_per_work"]["value"],
                                         "NOT_RUN" if not values else str(row["mean_per_work"]))
            self.assertIn("Distinct confirmed editions: <strong>5</strong>", outputs["html"])
            self.assertIn("Total tag memberships: <strong>6</strong>", outputs["html"])
            self.assertIn("Editions in multiple tags: <strong>1</strong>", outputs["html"])
            self.assertEqual(outputs["html"].count('class="metric-chart"'), len(FEATURES))
            self.assertNotIn("<script", outputs["html"].lower())
            saved.write_text(outputs["json"], encoding="utf-8")
            snap.unlink()
            cur.unlink()
            for fmt, output in outputs.items():
                with self.subTest(replay=fmt):
                    self.assertEqual(invoke(["--report", str(saved), "--format", fmt]), output)

    def test_real_snapshot_refuses_unreviewed_rights_and_translator_drift(self):
        raw, _, curation = inputs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap, cur, dest = (root / name for name in ("snapshot.json", "curation.json", "out.json"))
            snap.write_bytes(raw)
            for case in ("rights", "translator", "hash"):
                with self.subTest(case=case):
                    candidate = deepcopy(curation)
                    claim = next(c for c in candidate["editions"] if c["key"] == "beketova")
                    if case == "rights":
                        claim["rights"]["reviewed"] = False
                    elif case == "translator":
                        claim["translator"] = None
                    else:
                        claim["source_sha256"] = "0" * 64
                    cur.write_text(json.dumps(candidate), encoding="utf-8")
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                        invoke(["--snapshot", str(snap), "--curation", str(cur), "--output", str(dest)])
                    self.assertEqual(err.exception.code, 2)
                    self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
