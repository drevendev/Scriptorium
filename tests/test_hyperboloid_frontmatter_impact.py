import json
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import re
import unittest

from scriptorium import hyperboloid_freeze as freeze
from scriptorium import hyperboloid_frontmatter_impact as front
from scriptorium import hyperboloid_marker_impact as impact
from scriptorium.metrics import analyze_deterministic_metrics
from test_hyperboloid_freeze import _source_shape


def fixture():
    def heading(match):
        n = int(match.group(1))
        return "=== " + (front._TITLE if n == 1 else "* * *" if n == 132 else str(n-1)) + " ==="
    raw = re.sub(r"=== (\d+) ===", heading, _source_shape(""))
    return raw.replace("Абзац 1.", "PRIVATE_NOTE. Авторская помета.", 1).replace(
        "Абзац 2.", "PRIVATE_NARRATIVE. " + front._TITLE + ". [1]", 1)


class FrontmatterImpactTests(unittest.TestCase):
    def test_exact_suffix_and_structure(self):
        raw = fixture()
        before, after, structure = front.project_without_frontmatter(raw)
        self.assertEqual(before, freeze.extract_literary_body(raw))
        self.assertTrue(after.startswith("1\n\n"))
        self.assertNotIn("PRIVATE_NOTE", after)
        self.assertIn("PRIVATE_NARRATIVE", after)
        self.assertIn(front._TITLE, after)
        self.assertIn("* * *", after)
        self.assertIn("[1]", after)
        self.assertEqual(structure["numbered_chapters"], 130)
        self.assertEqual(len(before)-len(after),
                         structure["removed_rendered_prefix_character_count"]+2)
        self.assertTrue(structure["complete_suffix_byte_identity_verified"])
        rows = impact.compare_metrics(analyze_deterministic_metrics(before),
                                      analyze_deterministic_metrics(after))
        self.assertEqual(len(rows), 29)
        self.assertNotIn("PRIVATE_", json.dumps([structure, rows]))

    def test_final_ornament_uses_rendered_spacing_without_rewriting_suffix(self):
        raw = fixture().replace("=== * * * ===", "=== *&nbsp;*&#160;* ===", 1)
        before, after, structure = front.project_without_frontmatter(raw)
        self.assertEqual(before, freeze.extract_literary_body(raw))
        self.assertIn("*\u00a0*\u00a0*", after)
        self.assertTrue(before.endswith(after))
        self.assertTrue(structure["complete_suffix_byte_identity_verified"])
        for wrong in ("*&nbsp;*", "*&nbsp;*&nbsp;*&nbsp;*", "*&nbsp;note&nbsp;*"):
            with self.subTest(wrong=wrong):
                altered = raw.replace("*&nbsp;*&#160;*", wrong, 1)
                with self.assertRaises(front.FrontmatterRefusal) as cm:
                    front.project_without_frontmatter(altered)
                self.assertIs(cm.exception.code, front.RefusalCode.FINAL_ORNAMENT)

    def test_refuses_wrong_heading_shape(self):
        raw = fixture()
        for altered in (
            raw.replace(front._TITLE, "Unexpected title", 1),
            raw.replace("=== 2 ===", "=== 1 ===", 1),
            raw.replace("=== * * * ===", "=== 131 ===", 1),
            raw.replace("PRIVATE_NOTE. Авторская помета.", "", 1),
        ):
            with self.subTest():
                with self.assertRaises(ValueError):
                    front.project_without_frontmatter(altered)

    def test_refuses_unexpected_text_before_title(self):
        raw = fixture().replace("=== " + front._TITLE, "Unexpected prefix.\n\n=== " + front._TITLE, 1)
        with self.assertRaises(ValueError):
            front.project_without_frontmatter(raw)


    def test_refusal_codes_distinguish_heading_and_prefix_failures(self):
        raw = fixture()
        for altered, code in (
            (raw.replace(front._TITLE, "PRIVATE_TITLE", 1), front.RefusalCode.TITLE_MISMATCH),
            (raw.replace("=== 2 ===", "=== 1 ===", 1), front.RefusalCode.NUMBERED_SEQUENCE),
            (raw.replace("=== * * * ===", "=== 131 ===", 1), front.RefusalCode.FINAL_ORNAMENT),
            (raw.replace("PRIVATE_NOTE. Авторская помета.", "", 1), front.RefusalCode.NOTE_MISSING),
            (raw.replace("=== " + front._TITLE, "PRIVATE_PREFIX.\n\n=== " + front._TITLE, 1),
             front.RefusalCode.TITLE_PREFIX),
        ):
            with self.subTest(code=code):
                with self.assertRaises(front.FrontmatterRefusal) as cm:
                    front.project_without_frontmatter(altered)
                self.assertIs(cm.exception.code, code)
                self.assertNotIn("PRIVATE_", str(cm.exception))

    def test_prefix_marker_is_not_silently_removed(self):
        raw = fixture()
        marker = freeze._SUP_U_PAIR_RE.search(raw).group()
        moved = raw.replace(marker, "", 1).replace("PRIVATE_NOTE.", "PRIVATE_NOTE." + marker, 1)
        with self.assertRaises(front.FrontmatterRefusal) as cm:
            front.project_without_frontmatter(moved)
        self.assertIs(cm.exception.code, front.RefusalCode.PREFIX_MARKER)

    def test_cli_refuses_with_fixed_code_and_no_source_or_receipt(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            output = root / "receipt.json"
            argv = ["frontmatter", "--revision-manifest", str(manifest),
                    "--body-manifest", str(manifest), "--output", str(output)]
            for error, expected in (
                (front.FrontmatterRefusal(front.RefusalCode.TITLE_MISMATCH), "TITLE_MISMATCH"),
                (RuntimeError("PRIVATE_PROVIDER_PAYLOAD"), "UNCLASSIFIED"),
            ):
                with self.subTest(expected=expected):
                    stderr = StringIO()
                    with patch("sys.argv", argv), patch.object(front, "build_receipt", side_effect=error):
                        with redirect_stderr(stderr), self.assertRaises(SystemExit) as cm:
                            front.main()
                    self.assertEqual(cm.exception.code, 2)
                    self.assertEqual(stderr.getvalue(),
                                     "HYPERBOLOID_FRONTMATTER_IMPACT_REFUSED " + expected + "\n")
                    self.assertFalse(output.exists())

    def test_upstream_exception_is_reduced_to_stage_code(self):
        with patch.object(front.diagnostic, "_validate_pins",
                          side_effect=ValueError("PRIVATE_MANIFEST")):
            with self.assertRaises(front.FrontmatterRefusal) as cm:
                front.build_receipt({}, {})
        self.assertIs(cm.exception.code, front.RefusalCode.PIN_VALIDATION)
        self.assertNotIn("PRIVATE_", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
