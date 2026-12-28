"""Executable source-free lexical-extension regressions (no book text fixtures)."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.lexical_contrast import (
    PROFILE, build_lexical_contrast, render_lexical_contrast,
)


def contrast(left: str, right: str, **kwargs):
    return build_lexical_contrast(
        left, right, left_edition_id="edition-left",
        right_edition_id="edition-right", **kwargs
    )


class LexicalContrastTests(unittest.TestCase):
    def test_opposing_dominant_forms_and_no_word_leakage(self):
        left = "кот " * 8 + "пёс " * 2
        right = "КОТ " + "пёс " * 9
        result = contrast(left, right)
        self.assertEqual(result["profile"], PROFILE)
        self.assertEqual(result["status"], "COMPARABLE")
        self.assertEqual(result["compatibility_status"], "extension")
        self.assertEqual(result["aggregate"]["eligible_form_count"], 2)
        self.assertEqual(result["aggregate"]["left_dominant_form_count"], 1)
        self.assertEqual(result["aggregate"]["right_dominant_form_count"], 1)
        self.assertEqual(result["aggregate"]["balanced_form_count"], 0)
        self.assertEqual(result["aggregate"]["left_dominant_token_share_percent"], 80.0)
        self.assertEqual(result["aggregate"]["right_dominant_token_share_percent"], 90.0)
        self.assertFalse(result["public_release_ready"])
        self.assertEqual(result["corpus_admission"], "NOT_VERIFIED")
        serialized = render_lexical_contrast(result)
        for forbidden in ("кот", "пёс", "КОТ"):
            self.assertNotIn(forbidden, serialized)
        self.assertNotIn(left.strip(), render_lexical_contrast(result, "markdown"))
        self.assertIsNone(result["method"]["dictionary_dependency"])

    def test_dominant_token_shares_must_be_attainable_in_all_formats(self):
        report = contrast("кот " * 8 + "пёс " * 2, "КОТ " + "пёс " * 9)
        fractional = contrast("кот " * 5 + "пёс", "пёс " * 6)
        self.assertEqual(fractional["aggregate"]["left_dominant_token_share_percent"],
                         83.333333)
        for kind in ("json", "csv", "html", "markdown"):
            with self.subTest(kind=kind):
                render_lexical_contrast(report, kind)
                render_lexical_contrast(fractional, kind)
                for side, impossible in (("left", 80.000001), ("right", 90.000001)):
                    forged = json.loads(json.dumps(report))
                    forged["aggregate"][f"{side}_dominant_token_share_percent"] = impossible
                    with self.assertRaisesRegex(ValueError, "unattainable lexical dominance"):
                        render_lexical_contrast(forged, kind)

    def test_identical_normalized_text_has_exact_zero_divergence(self):
        result = contrast("Ёж и ёж.", "Ёж и ёж.")
        self.assertEqual(result["status"], "IDENTICAL_NORMALIZED_TEXT")
        self.assertEqual(result["aggregate"]["jensen_shannon_divergence_bits"], 0)
        self.assertEqual(result["aggregate"]["left_dominant_form_count"], 0)
        self.assertEqual(result["aggregate"]["right_dominant_form_count"], 0)
        self.assertEqual(result["left"]["normalized_sha256"], result["right"]["normalized_sha256"])

    def test_equal_distribution_different_lengths_has_zero_empirical_js(self):
        result = contrast("кот " * 5 + "пёс " * 5, "кот " * 50 + "пёс " * 50)
        self.assertEqual(result["status"], "COMPARABLE")
        self.assertEqual(result["aggregate"]["jensen_shannon_divergence_bits"], 0)
        self.assertEqual(result["aggregate"]["balanced_form_count"], 2)
        self.assertTrue(result["length_imbalance_warning"])
        self.assertEqual(result["length_ratio_max_over_min"], 10)

    def test_word_token_imbalance_with_equal_character_lengths(self):
        # Both inputs have 40 characters, but 10 versus 20 word tokens.
        report = contrast("кот " * 10, "а б " * 10)
        self.assertEqual(report["left"]["characters_including_spaces"],
                         report["right"]["characters_including_spaces"])
        self.assertEqual(report["length_ratio_max_over_min"], 1)
        self.assertFalse(report["length_imbalance_warning"])
        self.assertEqual(report["word_token_ratio_max_over_min"], 2)
        self.assertTrue(report["word_token_imbalance_warning"])
        self.assertIn("Word-token counts differ by at least 2",
                      render_lexical_contrast(report, "html"))
        self.assertIn("Word-token count ratio (larger/smaller): **2.0**",
                      render_lexical_contrast(report, "markdown"))
        balanced = contrast("кот " * 10, "пёс " * 10)
        self.assertEqual(balanced["word_token_ratio_max_over_min"], 1)
        self.assertFalse(balanced["word_token_imbalance_warning"])
        empty = contrast("", "кот")
        self.assertIsNone(empty["word_token_ratio_max_over_min"])
        self.assertFalse(empty["word_token_imbalance_warning"])
        self.assertIn("**UNKNOWN**", render_lexical_contrast(empty, "markdown"))

    def test_type_overlap_counts_include_rare_forms_without_leaking_words(self):
        report = contrast("кот " * 8 + "пёс " * 2, "пёс " * 9 + "кот")
        self.assertEqual(report["method"]["type_overlap_profile"],
                         "scriptorium-lexical-type-overlap-v1")
        self.assertEqual(report["aggregate"]["shared_form_count"], 2)
        self.assertEqual(report["aggregate"]["left_only_form_count"], 0)
        self.assertEqual(report["aggregate"]["right_only_form_count"], 0)
        self.assertEqual(report["aggregate"]["type_jaccard_percent"], 100)
        partial = contrast("кот кот пёс", "пёс мышь мышь")
        self.assertEqual(partial["aggregate"]["shared_form_count"], 1)
        self.assertEqual(partial["aggregate"]["left_only_form_count"], 1)
        self.assertEqual(partial["aggregate"]["right_only_form_count"], 1)
        self.assertEqual(partial["aggregate"]["type_jaccard_percent"], 33.333333)
        self.assertEqual(partial["aggregate"]["eligible_form_count"], 0)
        self.assertEqual(contrast("кот кот", "пёс пёс")["aggregate"]["type_jaccard_percent"], 0)
        self.assertIsNone(contrast("", "кот")["aggregate"])
        for fmt in ("json", "markdown", "html", "csv"):
            rendered = render_lexical_contrast(partial, fmt)
            self.assertNotIn("мышь", rendered)
            self.assertNotIn("кот кот", rendered)
        self.assertIn("Type Jaccard similarity", render_lexical_contrast(partial, "html"))
        self.assertIn("Type Jaccard similarity", render_lexical_contrast(partial, "markdown"))

    def test_disjoint_vocabulary_has_one_bit_divergence(self):
        result = contrast("кот " * 5, "пёс " * 5)
        self.assertEqual(result["aggregate"]["jensen_shannon_divergence_bits"], 1)
        self.assertEqual(result["aggregate"]["left_dominant_form_count"], 1)
        self.assertEqual(result["aggregate"]["right_dominant_form_count"], 1)

    def test_rare_forms_removed_from_dominance_but_not_js(self):
        result = contrast("кот " * 4, "пёс " * 4)
        self.assertEqual(result["aggregate"]["eligible_form_count"], 0)
        self.assertEqual(result["aggregate"]["excluded_rare_form_count"], 2)
        self.assertEqual(result["aggregate"]["jensen_shannon_divergence_bits"], 1)
        self.assertEqual(result["aggregate"]["left_dominant_token_share_percent"], 0)

    def test_empty_and_zero_word_text_returns_not_run_not_zero(self):
        for a, b in (("", "кот"), ("...", "кот"), ("кот", " ")):
            with self.subTest(a=a, b=b):
                result = contrast(a, b)
                self.assertEqual(result["status"], "NOT_RUN_EMPTY")
                self.assertIsNone(result["aggregate"])

    def test_language_and_original_work_mismatches_fail_closed(self):
        lang = contrast("кот " * 10, "пёс " * 10, right_language="en")
        self.assertEqual(lang["status"], "INCOMPARABLE_LANGUAGE")
        self.assertIsNone(lang["aggregate"])
        lineage = contrast("кот " * 10, "пёс " * 10,
                           left_original_work_id="book-a", right_original_work_id="book-b",
                           translation_pair=True)
        self.assertEqual(lineage["status"], "INCOMPARABLE_TRANSLATION_LINEAGE")
        self.assertIsNone(lineage["aggregate"])
        absent = contrast("кот", "пёс", translation_pair=True)
        self.assertEqual(absent["status"], "INCOMPARABLE_TRANSLATION_LINEAGE")
        accepted = contrast("кот " * 6, "пёс " * 6,
                            left_original_work_id="same-work",
                            right_original_work_id="same-work",
                            left_translator="Translator A",
                            right_translator="Translator B",
                            translation_pair=True)
        self.assertEqual(accepted["status"], "COMPARABLE")
        self.assertEqual(accepted["left"]["translator"], "Translator A")

    def test_same_edition_cannot_have_conflicting_text(self):
        with self.assertRaisesRegex(ValueError, "one edition"):
            build_lexical_contrast("кот", "пёс", left_edition_id="same",
                                   right_edition_id="same")
        same = build_lexical_contrast("кот", "кот", left_edition_id="same",
                                      right_edition_id="same")
        self.assertEqual(same["status"], "IDENTICAL_NORMALIZED_TEXT")

    def test_same_edition_rejects_conflicting_declared_provenance(self):
        base = {"left_edition_id": "same", "right_edition_id": "same"}
        for conflict in (
            {"right_language": "en"},
            {"left_original_work_id": "work-a", "right_original_work_id": "work-b"},
            {"left_translator": "Translator A", "right_translator": "Translator B"},
            {"left_translator": "Translator A"},
        ):
            with self.subTest(conflict=conflict), self.assertRaisesRegex(
                ValueError, "one edition ID.*conflicting provenance"
            ):
                build_lexical_contrast("кот", "кот", **base, **conflict)

        # Identical edition identities may legitimately be compared to themselves.
        same = build_lexical_contrast(
            "кот", "кот", **base, left_original_work_id="work-a",
            right_original_work_id="work-a", left_translator="Translator A",
            right_translator="Translator A",
        )
        self.assertEqual(same["status"], "IDENTICAL_NORMALIZED_TEXT")
        with self.assertRaisesRegex(ValueError, "distinct edition IDs"):
            build_lexical_contrast(
                "кот", "кот", **base, left_original_work_id="work-a",
                right_original_work_id="work-a", translation_pair=True,
            )

    def test_translation_pair_distinct_editions_can_share_identical_bytes(self):
        same_bytes = contrast(
            "кот", "кот", left_original_work_id="work-a",
            right_original_work_id="work-a", left_translator="Translator A",
            right_translator="Translator B", translation_pair=True,
        )
        self.assertEqual(same_bytes["status"], "IDENTICAL_NORMALIZED_TEXT")

    def test_unicode_normalization_and_casefold_are_shared_with_vocabulary(self):
        value = contrast("Ёж " * 6, "е\u0308ж " * 6)
        self.assertEqual(value["status"], "COMPARABLE")
        # Different case is preserved by normalized source hashing, while the
        # vocabulary contrast itself uses casefolded NFC lexical identities.
        self.assertEqual(value["aggregate"]["jensen_shannon_divergence_bits"], 0)

    def test_token_distribution_overlap_distinguishes_frequency_from_types(self):
        opposite = contrast("кот " * 9 + "пёс ", "кот " + "пёс " * 9)
        self.assertEqual(opposite["aggregate"]["type_jaccard_percent"], 100.0)
        self.assertEqual(opposite["aggregate"]["token_distribution_overlap_percent"], 20.0)
        self.assertEqual(opposite["method"]["token_overlap_profile"],
                         "scriptorium-lexical-token-overlap-v1")
        self.assertGreater(opposite["aggregate"]["jensen_shannon_divergence_bits"], 0)
        for kind in ("markdown", "html"):
            rendered = render_lexical_contrast(opposite, kind)
            self.assertIn("Token-distribution overlap", rendered)
            self.assertNotIn("кот", rendered)
            self.assertNotIn("пёс", rendered)

        same_distribution = contrast("кот пёс", ("КОТ ПЁС " * 20))
        self.assertEqual(same_distribution["aggregate"]["token_distribution_overlap_percent"], 100)
        disjoint = contrast("кот " * 6, "пёс " * 6)
        self.assertEqual(disjoint["aggregate"]["token_distribution_overlap_percent"], 0)
        self.assertEqual(disjoint["aggregate"]["type_jaccard_percent"], 0)
        no_words = contrast("", "кот")
        self.assertEqual(no_words["status"], "NOT_RUN_EMPTY")
        self.assertIsNone(no_words["aggregate"])
        self.assertNotIn("0.0", render_lexical_contrast(no_words, "markdown"))

    def test_token_overlap_must_be_attainable_on_empirical_grid(self):
        cases = (
            (contrast("кот " * 9 + "пёс", "кот " + "пёс " * 9),
             20.0, 20.000001),
            (contrast("кот пёс пёс", "кот кот кот кот пёс"),
             53.333333, 53.333334),
        )
        for report, actual, impossible in cases:
            self.assertEqual(report["aggregate"]["token_distribution_overlap_percent"],
                             actual)
            for kind in ("json", "csv", "html", "markdown"):
                with self.subTest(actual=actual, kind=kind):
                    render_lexical_contrast(report, kind)
                    forged = json.loads(json.dumps(report))
                    forged["aggregate"]["token_distribution_overlap_percent"] = impossible
                    with self.assertRaisesRegex(ValueError, "unattainable lexical token overlap"):
                        render_lexical_contrast(forged, kind)

    def test_bounded_unverified_fixture_not_corpus_admission(self):
        short = contrast("кот", "пёс")
        self.assertFalse(short["left"]["meets_300000_character_floor"])
        self.assertEqual(short["corpus_admission"], "NOT_VERIFIED")
        threshold = contrast("кот " * 75001, "пёс " * 75001)
        self.assertTrue(threshold["left"]["meets_300000_character_floor"])
        self.assertTrue(threshold["right"]["meets_300000_character_floor"])
        self.assertFalse(threshold["public_release_ready"])

    def test_invalid_metadata_and_nontext_rejected(self):
        for options in ({"left_language": "zz-raw"}, {"left_original_work_id": "bad id"},
                        {"left_translator": "bad\nactor"}):
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    contrast("кот", "пёс", **options)
        with self.assertRaises(ValueError):
            contrast(None, "кот")
        with self.assertRaises(ValueError):
            contrast("кот", "пёс", translation_pair="yes")

    def test_private_html_report_escapes_metadata_and_never_embeds_source_words(self):
        result = contrast("кот " * 8 + "пёс " * 2, "пёс " * 9 + "кот",
                          left_translator="<script>alert(1)</script>")
        html = render_lexical_contrast(result, "html")
        self.assertIn("<!doctype html>", html)
        self.assertIn('lang="en"', html)
        self.assertIn("Content-Security-Policy", html)
        self.assertIn('scope="col"', html)
        self.assertIn("Jensen–Shannon divergence", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("кот", html)
        self.assertNotIn("пёс", html)
        self.assertIn("nonrepresentative private preview", html)
        self.assertIn("NOT_VERIFIED", html)
        self.assertIn("False", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

        unavailable = contrast("кот", "...")
        missing = render_lexical_contrast(unavailable, "html")
        self.assertIn("NOT_RUN_EMPTY", missing)
        self.assertIn("NOT_RUN / INCOMPARABLE", missing)
        self.assertNotIn("0</td><td>bits", missing)
        unbalanced = contrast("кот " * 5, "пёс " * 50)
        self.assertIn("lengths differ by at least 2", render_lexical_contrast(unbalanced, "html"))
        with self.assertRaises(ValueError):
            render_lexical_contrast({"schema_version": "wrong"}, "html")
        with self.assertRaises(ValueError):
            render_lexical_contrast({**result, "aggregate": {}}, "html")

    def test_cli_local_json_markdown_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "left.txt", root / "right.txt"
            first.write_text("кот " * 8 + "пёс " * 2, encoding="utf-8")
            second.write_text("пёс " * 9 + "кот", encoding="utf-8")
            output = root / "summary.json"
            args = ["distinctives", str(first), str(second),
                    "--left-edition", "frozen-left", "--right-edition", "frozen-right",
                    "--output", str(output)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(args), 0)
            artifact = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(artifact["status"], "COMPARABLE")
            self.assertNotIn("кот", output.read_text(encoding="utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(cli.main(args[:-2] + ["--format", "markdown"]), 0)
            self.assertIn("Jensen–Shannon", stdout.getvalue())
            self.assertIn("not FantLab parity", stdout.getvalue())
            html_path = root / "private-contrast.html"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(args[:-2] + ["--format", "html",
                                                      "--output", str(html_path)]), 0)
            html = html_path.read_text(encoding="utf-8")
            self.assertIn("<!doctype html>", html)
            self.assertIn("COMPARABLE", html)
            self.assertNotIn("кот", html)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args[:-2] + ["--format", "html", "--output", str(html_path)])



    def test_explicit_epub_and_mixed_sources_match_extracted_text_all_formats(self):
        from test_epub import book
        from scriptorium.epub import extract_epub

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "left.epub", root / "right.epub"
            first.write_bytes(book())
            second.write_bytes(book(chapter2=(
                '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
                '<p>Другой текст. Другой мир.</p></body></html>'
            ).encode("utf-8")))
            left_txt, right_txt = root / "left.txt", root / "right.txt"
            left_txt.write_bytes(extract_epub(first.read_bytes())[0])
            right_txt.write_bytes(extract_epub(second.read_bytes())[0])
            identity = ["--left-edition", "edition-a", "--right-edition", "edition-b"]

            def run(left, right, fmt, kinds=(), extra=()):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main([
                        "distinctives", str(left), str(right), *identity, "--format", fmt,
                        *kinds, *extra,
                    ]), 0)
                return out.getvalue()

            for fmt in ("json", "csv", "html", "markdown"):
                expected = run(left_txt, right_txt, fmt)
                for left, right, lk, rk in (
                    (first, second, "epub", "epub"),
                    (first, right_txt, "epub", "text"),
                    (left_txt, second, "text", "epub"),
                    (left_txt, right_txt, "text", "text"),
                ):
                    with self.subTest(fmt=fmt, left=lk, right=rk):
                        kinds = ["--left-kind", lk, "--right-kind", rk]
                        actual = run(left, right, fmt, kinds)
                        self.assertEqual(actual, expected)
                        self.assertNotIn("Первый", actual)
                        self.assertNotIn("EXCLUDE", actual)
                        saved = root / "saved"
                        saved.write_bytes(expected.encode("utf-8"))
                        self.assertEqual(run(left, right, fmt, kinds,
                                             ["--check", str(saved)]), "")
                        self.assertEqual(saved.read_bytes(), expected.encode("utf-8"))
            # The digest describes the extracted text, not the EPUB container.
            artifact = json.loads(run(first, second, "json",
                                      ["--left-kind", "epub", "--right-kind", "epub"]))
            self.assertEqual(artifact["status"], "COMPARABLE")
            self.assertFalse(artifact["public_release_ready"])
            self.assertEqual(artifact["corpus_admission"], "NOT_VERIFIED")

    def test_explicit_source_kinds_refuse_invalid_archives_and_replay_flags(self):
        from test_epub import book

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            left, right = root / "left.epub", root / "right.txt"
            left.write_bytes(book())
            right.write_text("Другой текст.", encoding="utf-8")
            output = root / "report.json"
            common = ["distinctives", str(left), str(right),
                      "--left-edition", "a", "--right-edition", "b"]
            kinds = ["--left-kind", "epub", "--right-kind", "text"]

            def refuse(args):
                with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as exc:
                    cli.main(args)
                self.assertEqual(exc.exception.code, 2)
                self.assertNotIn(str(root), err.getvalue())
                self.assertFalse(output.exists())

            for extra in (["--left-kind", "epub"], ["--right-kind", "text"],
                          ["--left-kind", "json", "--right-kind", "text"],
                          []):  # No suffix-based type inference.
                refuse(common + extra + ["--output", str(output)])
            for invalid in (b"not an EPUB", book(missing={"OPS/chapter-1.xhtml"})):
                left.write_bytes(invalid)
                refuse(common + kinds + ["--output", str(output)])
            left.write_bytes(book())
            saved = root / "saved.json"
            self.assertEqual(cli.main(common + kinds + ["--output", str(saved)]), 0)
            for extra in (kinds, kinds[:2], kinds[2:]):
                refuse(["distinctives", "--report", str(saved), *extra,
                        "--output", str(output)])
            self.assertFalse(output.exists())

    def test_replay_saved_source_free_json_in_all_formats_without_text_files(self):
        report = contrast("кот " * 8 + "пёс " * 2, "пёс " * 9 + "кот")
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "aggregate.json"
            report_path.write_text(render_lexical_contrast(report, "json"), encoding="utf-8")
            for kind in ("json", "csv", "markdown", "html"):
                with self.subTest(kind=kind), contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main([
                        "distinctives", "--report", str(report_path), "--format", kind,
                    ]), 0)
                self.assertEqual(out.getvalue(), render_lexical_contrast(report, kind))
                self.assertNotIn("кот", out.getvalue())
                self.assertNotIn("пёс", out.getvalue())
            destination = Path(tmp) / "private.html"
            self.assertEqual(cli.main([
                "distinctives", "--report", str(report_path),
                "--format", "html", "--output", str(destination),
            ]), 0)
            self.assertEqual(destination.read_text(encoding="utf-8"),
                             render_lexical_contrast(report, "html"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["distinctives", "--report", str(report_path),
                          "--output", str(destination)])
            self.assertEqual(destination.read_text(encoding="utf-8"),
                             render_lexical_contrast(report, "html"))

    def test_replay_rejects_malformed_or_text_bearing_reports_and_mixed_inputs(self):
        report = contrast("кот " * 8, "пёс " * 9)
        baseline = render_lexical_contrast(report, "json")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "report.json"
            output = Path(tmp) / "should-not-exist.html"
            modified = json.loads(baseline)
            modified["manuscript_excerpt"] = "кот пёс"
            forged = json.loads(baseline)
            forged["aggregate"]["eligible_form_count"] = -1
            witness_injection = json.loads(baseline)
            witness_injection["left"]["manuscript_excerpt"] = "кот пёс"
            for payload in (
                '{"schema_version":"a","schema_version":"b"}',
                '{"aggregate":NaN}',
                '[]',
                json.dumps(modified, ensure_ascii=False),
                json.dumps(witness_injection, ensure_ascii=False),
                json.dumps(forged, ensure_ascii=False),
                '{"schema_version": ',
            ):
                source.write_text(payload, encoding="utf-8")
                for kind in ("json", "csv", "markdown", "html"):
                    with self.subTest(payload=payload[:45], kind=kind), contextlib.redirect_stderr(
                        io.StringIO()
                    ), self.assertRaises(SystemExit):
                        cli.main(["distinctives", "--report", str(source),
                                  "--format", kind, "--output", str(output)])
                    self.assertFalse(output.exists())
            source.write_text(baseline, encoding="utf-8")
            for extra in (["left.txt"], ["--left-edition", "fake"],
                          ["--left-language", "ru"], ["--translation-pair"]):
                with self.subTest(extra=extra), contextlib.redirect_stderr(
                    io.StringIO()
                ), self.assertRaises(SystemExit):
                    cli.main(["distinctives", "--report", str(source), *extra])
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["distinctives", "--left-edition", "x"])

if __name__ == "__main__":
    unittest.main()
