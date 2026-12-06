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
