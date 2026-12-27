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
from scriptorium.tag_profile import FEATURES, build_corrected_tag_profiles, build_current_tag_profiles
from scriptorium.reader_current_snapshot import DASH, RECEIPT_PATH, RECEIPT_BLOB, RECEIPT_URL, refresh_anna_snapshot
from scriptorium.reader_profile_snapshot import correct_snapshot
from scriptorium.reader_snapshot import git_blob, packaged_expanded_snapshot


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

    def test_corrected_profiles_refuse_mixed_claims_and_drift(self):
        raw, _, curation = inputs()
        for source in (raw, packaged_expanded_snapshot()):
            with self.subTest(source=git_blob(source)):
                with self.assertRaisesRegex(ValueError, "incompatible analysis profiles"):
                    build_corrected_tag_profiles(source, curation)
                with self.assertRaisesRegex(ValueError, "unrecognized historical Reader snapshot"):
                    build_corrected_tag_profiles(source + b" ", curation)

    def test_corrected_profiles_build_compatible_groups_and_replay(self):
        raw, books, curation = inputs()
        for source in (raw, packaged_expanded_snapshot()):
            for anna_only in (True, False):
                with self.subTest(source=git_blob(source), anna_only=anna_only):
                    selected = deepcopy(curation)
                    selected["editions"] = [c for c in selected["editions"]
                                            if (c["key"] == "anna") == anna_only]
                    corrected = correct_snapshot(source)
                    report = build_corrected_tag_profiles(source, selected)
                    self.assertEqual(report["schema_version"], "scriptorium-tag-profile-preview-v2")
                    self.assertEqual(report["source_snapshot_sha256"], sha256(corrected).hexdigest())
                    self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(source))
                    self.assertEqual(report["corrected_snapshot_git_blob_sha1"], git_blob(corrected))
                    self.assertEqual(report["source_metric_profiles"]["metrics"],
                                     "scriptorium-metrics-v3" if anna_only else "scriptorium-metrics-v4")
                    self.assertEqual(report["source_metric_profiles"]["punctuation"],
                                     "scriptorium-punctuation-v1" if anna_only else "scriptorium-punctuation-v2")
                    self.assertIs(report["scientific_boundary"]["public_release_ready"], False)
                    for tag in report["tags"]:
                        keys = [w["key"] for w in tag["works"]]
                        for row in tag["metrics"]:
                            values = [next(m["actual"] for m in books[k]["metrics"]
                                           if m["id"] == row["id"]) for k in keys]
                            self.assertEqual(row["mean_per_work"], round(mean(values), 6) if values else None)
                            self.assertEqual(row["population_stddev_between_works"],
                                             round(pstdev(values), 6) if len(values) > 1 else None)
                            self.assertEqual(row["observed_count"], len(values))
                    with tempfile.TemporaryDirectory() as tmp:
                        root = Path(tmp)
                        snap, cur, saved = (root / n for n in ("snap.json", "cur.json", "report.json"))
                        snap.write_bytes(source)
                        cur.write_text(json.dumps(selected), encoding="utf-8")
                        args = ["--snapshot", str(snap), "--curation", str(cur), "--corrected-profiles"]
                        outputs = {fmt: invoke(args + ["--format", fmt]) for fmt in ("json", "html", "csv")}
                        self.assertEqual(json.loads(outputs["json"]), report)
                        self.assertIn("Corrected profile preview v2", outputs["html"])
                        self.assertIn(report["corrected_snapshot_git_blob_sha1"], outputs["html"])
                        self.assertIn(report["profile_correction_evidence_url"], outputs["csv"])
                        saved.write_text(outputs["json"], encoding="utf-8")
                        for fmt, output in outputs.items():
                            self.assertEqual(invoke(["--report", str(saved), "--format", fmt]), output)
                        wrong_profile = dict(report["source_metric_profiles"],
                                             metrics="scriptorium-metrics-v4" if anna_only else "scriptorium-metrics-v3",
                                             punctuation="scriptorium-punctuation-v2" if anna_only else "scriptorium-punctuation-v1")
                        other_source = packaged_expanded_snapshot() if source == raw else raw
                        mutations = (
                            {"corrected_snapshot_git_blob_sha1": "0" * 40},
                            {"source_snapshot_sha256": "0" * 64},
                            {"source_snapshot_git_blob_sha1": git_blob(other_source)},
                            {"source_metric_profiles": wrong_profile},
                        )
                        invalid = [dict(report, **change) for change in mutations]
                        for field, value in (("source_sha256", "0" * 64),
                                             ("key", "unknown-edition"), ("edition_id", "fake-edition")):
                            tampered = deepcopy(report)
                            member = next(tag["works"][0] for tag in tampered["tags"] if tag["works"])
                            member[field] = value
                            invalid.append(tampered)
                        # Preserve every snapshot digest and edition/profile binding.
                        # Plausible but source-inconsistent values must still fail.
                        for mode in ("shift", "missing"):
                            tampered = deepcopy(report)
                            tag = next(t for t in tampered["tags"] if t["works"])
                            row = next(m for m in tag["metrics"]
                                       if m["id"] == "fantlab.general.mean_word_length_chars")
                            if mode == "shift":
                                for field in ("mean_per_work", "minimum", "maximum"):
                                    row[field] += 1
                            else:
                                row.update(observed_count=0, missing_count=tag["confirmed_work_count"],
                                           mean_per_work=None, minimum=None, maximum=None,
                                           population_stddev_between_works=None)
                            invalid.append(tampered)
                        for tampered in invalid:
                            saved.write_text(json.dumps(tampered), encoding="utf-8")
                            for fmt in outputs:
                                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                                    invoke(["--report", str(saved), "--format", fmt])
                        del report["profile_correction_evidence_url"]
                        saved.write_text(json.dumps(report), encoding="utf-8")
                        for fmt in outputs:
                            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                                invoke(["--report", str(saved), "--format", fmt])

    def test_current_profiles_real_inputs_and_receipt_bound_replay(self):
        raw, books, curation = inputs()
        receipt = (Path(__file__).resolve().parents[1] / RECEIPT_PATH).read_bytes()
        for source in (raw, packaged_expanded_snapshot()):
            with self.subTest(source=git_blob(source)):
                report = build_current_tag_profiles(source, curation, receipt)
                self.assertEqual(report["schema_version"], "scriptorium-tag-profile-preview-v3")
                self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(source))
                current = refresh_anna_snapshot(source, receipt)
                self.assertEqual(report["current_snapshot_git_blob_sha1"], git_blob(current))
                self.assertEqual(report["source_snapshot_sha256"], sha256(current).hexdigest())
                self.assertEqual(report["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
                self.assertEqual(report["anna_current_receipt_url"], RECEIPT_URL)
                self.assertIs(report["scientific_boundary"]["public_release_ready"], False)
                self.assertIs(report["scientific_boundary"]["rights_independently_verified"], False)
                source_books = {b["key"]: b for b in json.loads(source)["books"]}
                for tag in report["tags"]:
                    keys = [w["key"] for w in tag["works"]]
                    self.assertEqual(set(keys), set(GROUPS[tag["tag_id"]]))
                    for row in tag["metrics"]:
                        values = [40.59281699448318 if key == "anna" and row["id"] == DASH else
                                  next(m["actual"] for m in source_books[key]["metrics"] if m["id"] == row["id"])
                                  for key in keys]
                        self.assertEqual(row["mean_per_work"], round(mean(values), 6) if values else None)
                        self.assertEqual(row["population_stddev_between_works"],
                                         round(pstdev(values), 6) if len(values) > 1 else None)
                        self.assertEqual(row["observed_count"], len(values))
                        self.assertEqual(row["minimum"], min(values) if values else None)
                        self.assertEqual(row["maximum"], max(values) if values else None)
                for bad_source, bad_receipt in ((source+b" ", receipt), (source, receipt+b" ")):
                    with self.assertRaises(ValueError):
                        build_current_tag_profiles(bad_source, curation, bad_receipt)
                with tempfile.TemporaryDirectory() as tmp:
                    snap, cur, replay, saved = (Path(tmp) / n for n in ("snap.json", "cur.json", "anna.json", "report.json"))
                    snap.write_bytes(source)
                    cur.write_text(json.dumps(curation), encoding="utf-8")
                    replay.write_bytes(receipt)
                    flag = ["--current-anna-receipt", str(replay)]
                    args = ["--snapshot", str(snap), "--curation", str(cur), *flag]
                    outputs = {fmt: invoke(args + ["--format", fmt]) for fmt in ("json", "html", "csv")}
                    self.assertEqual(json.loads(outputs["json"]), report)
                    self.assertIn("Current profile preview v3", outputs["html"])
                    for fmt in ("html", "csv"):
                        self.assertIn(RECEIPT_BLOB, outputs[fmt])
                        self.assertIn(report["current_snapshot_git_blob_sha1"], outputs[fmt])
                    saved.write_text(outputs["json"], encoding="utf-8")
                    snap.unlink()
                    cur.unlink()
                    for fmt, output in outputs.items():
                        self.assertEqual(invoke(["--report", str(saved), *flag, "--format", fmt]), output)
                        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                            invoke(["--report", str(saved), "--format", fmt])
                    invalid = deepcopy(report)
                    invalid["anna_current_receipt_git_blob_sha1"] = "0"*40
                    shifted = deepcopy(report)
                    tag = next(t for t in shifted["tags"] if t["tag_id"] == "fixture-single")
                    metric = next(m for m in tag["metrics"] if m["id"] == DASH)
                    for key in ("mean_per_work", "minimum", "maximum"):
                        metric[key] += 1
                    for candidate in (invalid, shifted, dict(report, current_snapshot_git_blob_sha1="0"*40)):
                        saved.write_text(json.dumps(candidate), encoding="utf-8")
                        for fmt in outputs:
                            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                                invoke(["--report", str(saved), *flag, "--format", fmt])
                    saved.write_text(outputs["json"], encoding="utf-8")
                    replay.write_bytes(receipt+b" ")
                    for fmt in outputs:
                        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                            invoke(["--report", str(saved), *flag, "--format", fmt])

    def test_explicit_bundled_snapshot_matches_file_input(self):
        raw, _, curation = inputs()
        receipt = (Path(__file__).resolve().parents[1] / RECEIPT_PATH).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap, cur, replay, dest = (root / n for n in
                                       ("snap.json", "cur.json", "anna.json", "out.json"))
            replay.write_bytes(receipt)
            for variant, data in (("historical", raw), ("expanded", packaged_expanded_snapshot())):
                snap.write_bytes(data)
                for mode in ("historical", "corrected", "current"):
                    selected = deepcopy(curation)
                    if mode == "corrected":
                        selected["editions"] = [c for c in selected["editions"] if c["key"] != "anna"]
                    cur.write_text(json.dumps(selected), encoding="utf-8")
                    flag = (["--corrected-profiles"] if mode == "corrected" else
                            ["--current-anna-receipt", str(replay)] if mode == "current" else [])
                    for fmt in ("json", "html", "csv"):
                        with self.subTest(variant=variant, mode=mode, fmt=fmt):
                            common = ["--curation", str(cur), "--format", fmt, *flag]
                            self.assertEqual(invoke(["--snapshot", str(snap), *common]),
                                             invoke(["--bundled-snapshot", variant, *common]))
            for invalid in (
                ["--bundled-snapshot", "historical", "--snapshot", str(snap), "--curation", str(cur)],
                ["--bundled-snapshot", "expanded", "--report", str(snap)],
                ["--bundled-snapshot", "historical"],
                ["--bundled-snapshot", "unknown", "--curation", str(cur)],
            ):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                    invoke([*invalid, "--output", str(dest)])
                self.assertEqual(err.exception.code, 2)
                self.assertFalse(dest.exists())

    def test_bundled_current_matches_explicit_receipt_and_replays(self):
        raw, _, curation = inputs()
        receipt = (Path(__file__).resolve().parents[1] / RECEIPT_PATH).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cur, replay, saved, dest = (root / n for n in
                                       ("cur.json", "anna.json", "saved.json", "out.json"))
            cur.write_text(json.dumps(curation), encoding="utf-8")
            replay.write_bytes(receipt)
            for variant in ("historical", "expanded"):
                args = ["--bundled-snapshot", variant, "--curation", str(cur)]
                explicit = ["--current-anna-receipt", str(replay)]
                outputs = {fmt: invoke([*args, *explicit, "--format", fmt])
                           for fmt in ("json", "html", "csv")}
                saved.write_text(outputs["json"], encoding="utf-8")
                for fmt, expected in outputs.items():
                    with self.subTest(variant=variant, fmt=fmt):
                        self.assertEqual(invoke([*args, "--bundled-current", "--format", fmt]),
                                         expected)
                        self.assertEqual(invoke(["--report", str(saved), "--bundled-current",
                                                 "--format", fmt]), expected)
                for conflicting in (explicit, ["--corrected-profiles"]):
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                        invoke([*args, "--bundled-current", *conflicting, "--output", str(dest)])
                    self.assertEqual(err.exception.code, 2)
                    self.assertFalse(dest.exists())
                tampered = json.loads(outputs["json"])
                tampered["current_snapshot_git_blob_sha1"] = "0" * 40
                saved.write_text(json.dumps(tampered), encoding="utf-8")
                for fmt in outputs:
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                        invoke(["--report", str(saved), "--bundled-current", "--format", fmt,
                                "--output", str(dest)])
                    self.assertEqual(err.exception.code, 2)
                    self.assertFalse(dest.exists())
            saved.write_text(invoke(["--bundled-snapshot", "historical", "--curation", str(cur)]),
                             encoding="utf-8")
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                invoke(["--report", str(saved), "--bundled-current", "--output", str(dest)])
            self.assertEqual(err.exception.code, 2)
            self.assertFalse(dest.exists())

    def test_bundled_current_refuses_corrupt_receipt(self):
        from unittest.mock import patch
        _, _, curation = inputs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cur, dest = root / "cur.json", root / "out.json"
            cur.write_text(json.dumps(curation), encoding="utf-8")
            with patch("scriptorium.reader_current_snapshot.packaged_anna_receipt",
                       side_effect=ValueError("bundled current Anna receipt identity mismatch")):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                    invoke(["--bundled-snapshot", "historical", "--curation", str(cur),
                            "--bundled-current", "--output", str(dest)])
                self.assertEqual(err.exception.code, 2)
                self.assertFalse(dest.exists())

    def test_bundled_snapshot_refuses_corrupt_resource(self):
        from unittest.mock import patch
        raw, _, curation = inputs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cur, dest = root / "cur.json", root / "out.json"
            cur.write_text(json.dumps(curation), encoding="utf-8")
            for variant, helper in (("historical", "packaged_snapshot"),
                                    ("expanded", "packaged_expanded_snapshot")):
                with patch("scriptorium.measured_pair." + helper, return_value=raw+b" "):
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                        invoke(["--bundled-snapshot", variant, "--curation", str(cur),
                                "--output", str(dest)])
                    self.assertEqual(err.exception.code, 2)
                    self.assertFalse(dest.exists())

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
