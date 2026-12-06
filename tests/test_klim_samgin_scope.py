"""Synthetic scope controls; no real source prose in fixtures."""
import hashlib
import json
import unittest
from unittest.mock import patch

from scriptorium import klim_samgin_scope as scope


class KlimScopeTests(unittest.TestCase):
    def setUp(self):
        anchor = "Synthetic end."
        self.anchor = anchor
        self.patch_length = patch.object(scope, "ANCHOR_LENGTH", len(anchor))
        self.patch_hash = patch.object(scope, "ANCHOR_SHA256", hashlib.sha256(anchor.encode()).hexdigest())
        self.patch_length.start()
        self.patch_hash.start()
        self.addCleanup(self.patch_length.stop)
        self.addCleanup(self.patch_hash.stop)

    def test_candidate_and_terminal(self):
        self.assertEqual(scope._inventory(self.anchor + "\n\n[Отдельные заметки]\n\nSample tail.")["status"], "NOTES_BOUNDARY_CANDIDATE")
        self.assertEqual(scope._inventory(self.anchor)["status"], "TERMINAL_NARRATIVE_ANCHOR_NO_LABELS")

    def test_refuse_ambiguous_or_inline_boundaries(self):
        for part in (
            self.anchor + "\n\nОтдельные заметки",
            self.anchor + "\n\nОтдельные заметки\n\nTail.\n\nКомментарии\n\nText.",
            self.anchor + " Отдельные заметки\n\nTail.",
            self.anchor + "\n\nОтдельные заметки\n\nTail.\n\nОтдельные заметки\n\nText.",
            self.anchor + "\n\nOther.\n\nОтдельные заметки\n\nTail.",
            self.anchor + "\n\n" + self.anchor + "\n\nОтдельные заметки\n\nTail.",
        ):
            with self.subTest(part=part):
                self.assertEqual(scope._inventory(part)["status"], "UNRESOLVED")

    def test_exact_slice_and_redaction(self):
        parts = ["One.", "Two.", "Three.", self.anchor + "\n\nОтдельные заметки\n\nPrivate fixture."]
        body = "\n\n".join(parts)
        manifest = {"parts": [{"part": n, "source_revision": {"revision_id": n},
                    "literary_body_identity": {"character_count_including_spaces": len(part),
                    "raw_sha256": hashlib.sha256(part.encode()).hexdigest()}}
                    for n, part in enumerate(parts, 1)]}
        result = scope.build_scope_inventory(body, manifest)
        self.assertEqual(result["part4_revision_id"], 4)
        self.assertEqual(result["scope_metric_comparison"], "NOT_RUN")
        self.assertNotIn("Private fixture", json.dumps(result))
        self.assertFalse(result["m2_parity_admissible"])
        for wrong in (body + "x", body.replace("Three.", "three."), body.replace("\n\nTwo.", "  Two.")):
            with self.assertRaises(ValueError):
                scope.build_scope_inventory(wrong, manifest)


    def _fixture(self, part4):
        parts = ["One.", "Two.", "Three.", part4]
        body = "\n\n".join(parts)
        manifest = {"parts": [{"part": n, "source_revision": {"revision_id": n},
                    "literary_body_identity": {"character_count_including_spaces": len(part),
                    "raw_sha256": hashlib.sha256(part.encode()).hexdigest()}}
                    for n, part in enumerate(parts, 1)]}
        return body, manifest

    def test_exact_counterfactual_and_metric_deltas(self):
        from scriptorium import klim_samgin_diagnostic as diagnostic
        from scriptorium.metrics import analyze_deterministic_metrics

        tail = "Private fixture.\n\n— Dialogue!"
        label = "[Отдельные заметки]"
        body, manifest = self._fixture(self.anchor + "\n\n" + label + "\n\n" + tail)
        prefix, actual_label, actual_tail = scope.split_notes_candidate(body, manifest)
        self.assertEqual(prefix, "One.\n\nTwo.\n\nThree.\n\n" + self.anchor)
        self.assertEqual((actual_label, actual_tail), (label, tail))
        report = diagnostic.build_scope_comparison(body, manifest, analyze_deterministic_metrics(body))
        self.assertEqual(report["status"], "MEASURED_COUNTERFACTUAL_NOT_PARITY")
        self.assertEqual(report["heading_and_separator_characters_removed"], len(label) + 2)
        self.assertEqual(report["tail_and_separator_characters_removed"], len(tail) + 2)
        for name, source in (
            ("canonical", body),
            ("notes_included_label_excluded", prefix + "\n\n" + tail),
            ("notes_excluded", prefix),
        ):
            actual = report["scopes"][name]
            self.assertEqual(actual["identity"]["sha256"], hashlib.sha256(source.encode()).hexdigest())
            self.assertEqual(actual["identity"]["characters_including_spaces"], len(source))
            expected = analyze_deterministic_metrics(source)["metrics"]
            for row in actual["metric_rows"]:
                self.assertEqual(row["actual"], expected[row["metric_id"]]["value"])
        self.assertEqual(report["notes_excluded_minus_notes_included"][0]["delta_decimal"], str(-len(tail) - 2))
        self.assertNotIn("Private fixture", json.dumps(report))
        self.assertFalse(report["m2_parity_admissible"])

    def test_refuse_unresolved_and_drift_before_analysis(self):
        from scriptorium import klim_samgin_diagnostic as diagnostic

        for part4 in (self.anchor, self.anchor + "\n\nОтдельные заметки\n\n   ",
                      self.anchor + "\n\nОтдельные заметки\n\nTail.\n\nКомментарии\n\nText."):
            body, manifest = self._fixture(part4)
            with patch.object(diagnostic, "analyze_deterministic_metrics") as analyze:
                report = diagnostic.build_scope_comparison(body, manifest, {})
                self.assertEqual(report["status"], "NOT_RUN_BOUNDARY_UNRESOLVED")
                self.assertNotIn("scopes", report)
                with self.assertRaises(ValueError):
                    diagnostic.build_scope_comparison(body + "x", manifest, {})
                analyze.assert_not_called()
