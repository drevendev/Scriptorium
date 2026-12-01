"""Real bundled measurement replay and negative weighting-diagnostic controls."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest

from scriptorium.cohort_sensitivity import build_receipt, MEMBERS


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
            (43.667689, 45.161211, [41.875090, 48.429889]),
        ]
        for row, (per_work, per_author, fold_range) in zip(report["metrics"], expected, strict=True):
            self.assertEqual((row["observed_works"], row["observed_author_groups"]), (8, 5))
            self.assertEqual(len(row["leave_one_work_out_means"]), 8)
            self.assertEqual(len(row["leave_one_author_group_out_means"]), 5)
            self.assertEqual(row["mean_per_work"], per_work)
            self.assertEqual(row["mean_per_author_group"], per_author)
            self.assertEqual(row["leave_one_author_group_out_range"], fold_range)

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
