"""Synthetic controls; no real source text in fixtures."""
import hashlib
import json
import unittest
from unittest.mock import patch

from scriptorium import gvelesiani_rainbow_preflight as preflight


def digest(value):
    return hashlib.sha256(value).hexdigest()


class RainbowPreflightTests(unittest.TestCase):
    def fixture(self, middle="Synthetic <b>sentence</b>.<br>Second line."):
        return ("<html><head><title>Ignored</title></head><body>"
                "<div>Front matter<br>START<br>" + middle +
                "<br>END<br>LICENSE<br>1234</div><script>Private script</script>"
                "</body></html>").encode("cp1251")

    def check(self, raw, expected="START Synthetic sentence. Second line.", raw_pin=None):
        with patch.multiple(preflight, START="START", END="END", LICENSE="LICENSE",
                            CERTIFICATE="1234", RAW_SHA256=raw_pin or digest(raw),
                            COLLAPSED_SHA256=digest(expected.encode()), CHARACTERS=len(expected),
                            NONSPACE=sum(not c.isspace() for c in expected)):
            return preflight.build_preflight(raw)

    def test_exact_candidate_redaction_and_layout(self):
        report = self.check(self.fixture())
        self.assertEqual(report["collapsed_characters_including_spaces"], 38)
        self.assertEqual(report["line_preserving_candidate_line_breaks"], 2)
        self.assertFalse(report["corpus_admission"])
        self.assertEqual(report["layout_equivalence"], "NOT_VERIFIED")
        self.assertEqual(report["third_party_material_rights"], "UNRESOLVED")
        self.assertNotIn("Synthetic", json.dumps(report))
        self.assertNotIn("Private script", json.dumps(report))
        second = self.check(self.fixture("Synthetic sentence. Second line."))
        self.assertEqual(report["collapsed_candidate_sha256"], second["collapsed_candidate_sha256"])
        self.assertNotEqual(report["line_preserving_candidate_sha256"], second["line_preserving_candidate_sha256"])

    def test_refusals(self):
        raw = self.fixture()
        for candidate, code in (
            (raw.replace(b"START", b"OTHER"), "BOUNDARY_NOT_UNIQUE_OR_ORDERED"),
            (raw.replace(b"START", b"START<br>START"), "BOUNDARY_NOT_UNIQUE_OR_ORDERED"),
            (raw.replace(b"END", b"END<br>END"), "BOUNDARY_NOT_UNIQUE_OR_ORDERED"),
            (raw.replace(b"LICENSE", b"NO"), "LICENSE_OR_CERTIFICATE_MISSING"),
            (raw.replace(b"1234", b"5678"), "LICENSE_OR_CERTIFICATE_MISSING"),
            (raw.replace(b"sentence", b"other"), "COLLAPSED_BODY_IDENTITY_MISMATCH"),
            (raw.replace(b"</script>", b""), "UNCLOSED_HIDDEN_SECTION"),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                self.check(candidate)
        with self.assertRaisesRegex(ValueError, "RAW_IDENTITY_MISMATCH"):
            self.check(raw + b" ", raw_pin=digest(raw))
