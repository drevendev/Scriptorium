"""Synthetic controls only; no novel text in fixtures."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from scriptorium import gvelesiani_dog_preflight as preflight


def digest(value):
    return sha256(value).hexdigest()


class DogPreflightTests(unittest.TestCase):
    def fixture(self, middle="Synthetic <b>text</b>.", ending="Another sentence."):
        return (f"<html><head>Hidden</head><body><div>Front matter<br>{preflight.START}<br>"
                f"{middle}<br>{preflight.EPILOGUE}<br>{ending}<br>{preflight.END}<br>"
                f"{preflight.LICENSE}<br>Свидетельство о публикации №{preflight.CERTIFICATE}"
                "</div><script>Private script</script></body></html>").encode("cp1251")

    def check(self, raw, expected=None, raw_pin=None):
        if expected is None:
            expected = f"{preflight.START} Synthetic text. {preflight.EPILOGUE} Another sentence."
        with patch.multiple(preflight, RAW_SHA256=raw_pin or digest(raw),
                            COLLAPSED_SHA256=digest(expected.encode()), CHARACTERS=len(expected),
                            NONSPACE=sum(not c.isspace() for c in expected)):
            return preflight.build_preflight(raw)

    def test_exact_pins_redaction_and_layout(self):
        report = self.check(self.fixture())
        self.assertEqual(report["line_preserving_candidate_line_breaks"], 3)
        self.assertFalse(report["corpus_admission"])
        self.assertFalse(report["m2_parity_admissible"])
        self.assertEqual(report["author_only_scope"], "NOT_VERIFIED")
        self.assertEqual(report["third_party_material_rights"], "UNRESOLVED")
        for private in ("Synthetic", "Private script", "Front matter", "Hidden"):
            self.assertNotIn(private, json.dumps(report))
        other = self.check(self.fixture("Synthetic<br>text."))
        self.assertEqual(other["collapsed_candidate_sha256"], report["collapsed_candidate_sha256"])
        self.assertNotEqual(other["line_preserving_candidate_sha256"], report["line_preserving_candidate_sha256"])

    def test_duplicate_missing_and_reordered_markers(self):
        raw = self.fixture()
        for marker in (preflight.START, preflight.EPILOGUE, preflight.END, preflight.LICENSE,
                       "Свидетельство о публикации №" + preflight.CERTIFICATE):
            encoded = marker.encode("cp1251")
            for replacement in (b"missing", encoded + b"<br>" + encoded):
                with self.subTest(marker=marker), self.assertRaisesRegex(ValueError, "BOUNDARY_OR_FOOTER_NOT_UNIQUE"):
                    self.check(raw.replace(encoded, replacement))
        a, b = preflight.START.encode("cp1251"), preflight.EPILOGUE.encode("cp1251")
        with self.assertRaisesRegex(ValueError, "BOUNDARY_OR_FOOTER_NOT_ORDERED"):
            self.check(raw.replace(a, b"PLACEHOLDER").replace(b, a).replace(b"PLACEHOLDER", b))

    def test_wrong_bytes_body_and_hidden_section(self):
        raw = self.fixture()
        for candidate, code, pin in (
            (raw + b" ", "RAW_IDENTITY_MISMATCH", digest(raw)),
            (raw.replace(b"Synthetic", b"Different"), "COLLAPSED_BODY_IDENTITY_MISMATCH", None),
            (raw.replace(b"</script>", b""), "UNCLOSED_HIDDEN_SECTION", None),
            (raw + b"\x98", "HTML_DECODE_OR_PARSE_FAILED", None),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                self.check(candidate, raw_pin=pin)
        with patch.object(preflight, "MAX_BYTES", 1), self.assertRaisesRegex(ValueError, "RAW_IDENTITY_MISMATCH"):
            self.check(raw)
