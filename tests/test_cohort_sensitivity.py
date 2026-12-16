"""Real bundled measurement replay and negative weighting-diagnostic controls."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest

from scriptorium.cohort_sensitivity import build_receipt, build_corrected_receipt, MEMBERS, CORRECTED_VERSION


class CohortSensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (Path(__file__).resolve().parents[1] /
               "scriptorium/data/evidence-snapshot.json").read_bytes()
        cls.snapshot = json.loads(raw)
        cls.digest = sha256(raw).hexdigest()

    def build(self, snapshot=None):
        return build_receipt(self.snapshot if snapshot is None else snapshot,
                             snapshot_sha256=self.digest)

    def test_real_measurements_and_group_folds(self):
        report = self.build()
        self.assertEqual(len(report["works"]), 8)
        self.assertEqual({row["key"] for row in report["works"]}, set(MEMBERS))
        self.assertEqual(report["snapshot_sha256"], self.digest)
        self.assertFalse(report["scientific_boundary"]["tag_admission"])
        self.assertFalse(report["scientific_boundary"]["rights_independently_verified"])
        self.assertFalse(report["scientific_boundary"]["public_release_ready"])
        self.assertFalse(report["scientific_boundary"]["folds_are_confidence_intervals"])
        self.assertEqual(len(report["metrics"]), 5)
        expected = [
            (5.092346, 5.117025, [5.008457, 5.200240]),
            (73.255421, 71.270835, [67.788320, 73.264822]),
            (40.826546, 40.177868, [37.041718, 42.122403]),
            (142.264446, 140.647790, [138.777165, 144.518459]),
            (43.667689, 45.161211, [41.875090, 48.429890]),
        ]
        for row, (per_work, per_author, fold_range) in zip(report["metrics"], expected, strict=True):
            self.assertEqual((row["observed_works"], row["observed_author_groups"]), (8, 5))
            self.assertEqual(len(row["leave_one_work_out_means"]), 8)
            self.assertEqual(len(row["leave_one_author_group_out_means"]), 5)
            self.assertEqual(row["mean_per_work"], per_work)
            self.assertEqual(row["mean_per_author_group"], per_author)
            self.assertEqual(row["leave_one_author_group_out_range"], fold_range)

    def test_corrected_cohort_exact_membership_and_independent_means(self):
        from scriptorium.reader_snapshot import packaged_expanded_snapshot, git_blob
        from scriptorium.reader_profile_snapshot import correct_snapshot
        raw = (Path(__file__).resolve().parents[1] /
               "scriptorium/data/evidence-snapshot.json").read_bytes()
        expected = [
            (5.108031, 5.139210, [5.036188, 5.227971]),
            (72.435359, 72.511843, [67.788320, 74.816082]),
            (41.662535, 39.662888, [36.397993, 42.122403]),
            (141.685857, 141.010933, [138.777165, 144.972389]),
            (43.252543, 44.403083, [40.927430, 47.482230]),
        ]
        for source in (raw, packaged_expanded_snapshot()):
            with self.subTest(source=git_blob(source)):
                report = build_corrected_receipt(source)
                self.assertEqual(report["schema_version"], CORRECTED_VERSION)
                self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(source))
                self.assertEqual(report["source_snapshot_sha256"], sha256(source).hexdigest())
                corrected = correct_snapshot(source)
                self.assertEqual(report["snapshot_sha256"], sha256(corrected).hexdigest())
                self.assertEqual(report["corrected_snapshot_git_blob_sha1"], git_blob(corrected))
                self.assertEqual({row["key"] for row in report["works"]}, set(MEMBERS) - {"anna"})
                self.assertEqual([row["key"] for row in report["excluded_works"]], ["anna"])
                self.assertEqual(report["excluded_works"][0]["profiles"]["metrics"], "scriptorium-metrics-v3")
                self.assertEqual(report["source_metric_profiles"]["metrics"], "scriptorium-metrics-v4")
                self.assertEqual(report["source_metric_profiles"]["punctuation"], "scriptorium-punctuation-v2")
                self.assertFalse(report["scientific_boundary"]["public_release_ready"])
                for row, (work, author, fold_range) in zip(report["metrics"], expected, strict=True):
                    self.assertEqual((row["observed_works"], row["observed_author_groups"]), (7, 5))
                    self.assertEqual(len(row["leave_one_work_out_means"]), 7)
                    self.assertEqual(len(row["leave_one_author_group_out_means"]), 5)
                    self.assertEqual(row["mean_per_work"], work)
                    self.assertEqual(row["mean_per_author_group"], author)
                    self.assertEqual(row["leave_one_author_group_out_range"], fold_range)
                historical = self.build()
                self.assertEqual(report["works"], [row for row in historical["works"] if row["key"] != "anna"])
        with self.assertRaises(ValueError):
            build_corrected_receipt(raw + b" ")
        with self.assertRaises(ValueError):
            build_corrected_receipt(correct_snapshot(raw))

    def test_current_cohort_pinned_replay_and_independent_means(self):
        from scriptorium.cohort_sensitivity import build_current_receipt, CURRENT_VERSION
        from scriptorium.reader_current_snapshot import refresh_anna_snapshot, RECEIPT_BLOB, DASH
        from scriptorium.reader_snapshot import packaged_expanded_snapshot, git_blob
        root = Path(__file__).resolve().parents[1]
        raw = (root / "scriptorium/data/evidence-snapshot.json").read_bytes()
        evidence = (root / "benchmarks/fantlab/work270306-current-profile-diagnostic.json").read_bytes()
        historical = self.build()
        for source in (raw, packaged_expanded_snapshot()):
            with self.subTest(source=git_blob(source)):
                report = build_current_receipt(source, evidence)
                self.assertEqual(report["schema_version"], CURRENT_VERSION)
                self.assertEqual(report["source_snapshot_git_blob_sha1"], git_blob(source))
                self.assertEqual(report["source_snapshot_sha256"], sha256(source).hexdigest())
                current = refresh_anna_snapshot(source, evidence)
                self.assertEqual(report["snapshot_sha256"], sha256(current).hexdigest())
                self.assertEqual(report["current_snapshot_git_blob_sha1"], git_blob(current))
                self.assertEqual(report["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
                self.assertEqual(report["excluded_works"], [])
                expected = deepcopy(historical["works"])
                next(row for row in expected if row["key"] == "anna")["observations"][DASH] = 40.59281699448318
                self.assertEqual(report["works"], expected)
                self.assertEqual(report["scientific_boundary"], historical["scientific_boundary"])
                self.assertEqual(report["source_metric_profiles"]["metrics"], "scriptorium-metrics-v4")
                self.assertEqual(report["source_metric_profiles"]["punctuation"], "scriptorium-punctuation-v2")
                self.assertEqual(report["metrics"][:-1], historical["metrics"][:-1])
                dash = report["metrics"][-1]
                self.assertEqual(dash["id"], DASH)
                self.assertEqual((dash["mean_per_work"], dash["mean_per_author_group"]),
                                 (42.920078, 44.563122))
                self.assertEqual(dash["leave_one_work_out_range"], [40.722132, 44.536352])
                self.assertEqual(dash["leave_one_author_group_out_range"], [41.127479, 47.682279])
                self.assertEqual(dash["leave_one_work_out_means"]["anna"], 43.252543)
                self.assertEqual(len(dash["leave_one_work_out_means"]), 8)
                self.assertEqual(len(dash["leave_one_author_group_out_means"]), 5)
        for source, candidate in ((raw + b" ", evidence), (raw, evidence + b" "),
                                  (raw, b"{}"), (refresh_anna_snapshot(raw, evidence), evidence)):
            with self.assertRaises(ValueError):
                build_current_receipt(source, candidate)

    def test_order_invariance_and_source_free_projection(self):
        snapshot = deepcopy(self.snapshot)
        snapshot["books"].reverse()
        snapshot["books"][0]["unrelated_text"] = "PRIVATE SENTINEL"
        self.assertEqual(self.build(), self.build(snapshot))
        self.assertNotIn("PRIVATE SENTINEL", json.dumps(self.build(snapshot)))

    def test_refuse_changed_identity_or_missing_observation(self):
        for field, value in (("display_author", "Different author"), ("translator", {}),
                             ("original_language", "en"), ("family_id", None)):
            with self.subTest(field=field):
                snapshot = deepcopy(self.snapshot)
                next(b for b in snapshot["books"] if b["key"] == "anna")[field] = value
                with self.assertRaises(ValueError):
                    self.build(snapshot)
        snapshot = deepcopy(self.snapshot)
        anna = next(b for b in snapshot["books"] if b["key"] == "anna")
        anna["metrics"] = [m for m in anna["metrics"] if m["id"] != "fantlab.dialogue.share_percent"]
        with self.assertRaisesRegex(ValueError, "observation"):
            self.build(snapshot)

    def test_refuse_duplicate_work_and_incompatible_profile(self):
        for field in ("family_id", "source_sha256", "candidate_id"):
            with self.subTest(field=field):
                snapshot = deepcopy(self.snapshot)
                anna = next(b for b in snapshot["books"] if b["key"] == "anna")
                road = next(b for b in snapshot["books"] if b["key"] == "road")
                road[field] = anna[field]
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    self.build(snapshot)
        snapshot = deepcopy(self.snapshot)
        next(b for b in snapshot["books"] if b["key"] == "road")["profiles"]["metrics"] = "other"
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.build(snapshot)

    def test_missing_translator_and_short_body_are_not_accepted(self):
        snapshot = deepcopy(self.snapshot)
        del next(b for b in snapshot["books"] if b["key"] == "anna")["translator"]
        with self.assertRaises(ValueError):
            self.build(snapshot)
        snapshot = deepcopy(self.snapshot)
        anna = next(b for b in snapshot["books"] if b["key"] == "anna")
        next(m for m in anna["metrics"] if m["id"] == "fantlab.general.characters")["actual"] = 299999
        with self.assertRaisesRegex(ValueError, "threshold"):
            self.build(snapshot)


if __name__ == "__main__":
    unittest.main()
