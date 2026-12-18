"""Pinned measured edition comparison, including real missingness and reversal."""
from decimal import Decimal, ROUND_CEILING
from html.parser import HTMLParser
import contextlib
import csv
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.measured_pair_csv import render_csv, SCHEMA as CSV_SCHEMA
from scriptorium.measured_pair import build_comparison, packaged_snapshot, render_markdown, render_html, CHART_FIELDS


class MeasuredPairTests(unittest.TestCase):
    def test_all_55_pairs_and_reversal(self):
        raw = packaged_snapshot()
        source = json.loads(raw, parse_float=Decimal)
        books = {b["key"]: b for b in source["books"] if b["text_status"] == "measured"}
        self.assertEqual(len(books), 11)
        for a, b in itertools.combinations(books, 2):
            with self.subTest(left=a, right=b):
                forward = build_comparison(raw, a, b)
                reverse = build_comparison(raw, b, a)
                self.assertEqual(len(forward["rows"]), 29)
                self.assertEqual(forward["left"]["translator"], books[a]["translator"])
                self.assertEqual(forward["right"]["edition_id"], books[b]["edition_id"])
                for row, rev in zip(forward["rows"], reverse["rows"]):
                    self.assertEqual(row["id"], rev["id"])
                    for side, key in (("left", a), ("right", b)):
                        original = next((m for m in books[key]["metrics"] if m["id"] == row["id"]), None)
                        expected = None if original is None else original["actual"]
                        self.assertEqual(row[side + "_value"] is None, expected is None)
                        if expected is not None:
                            self.assertEqual(Decimal(row[side + "_value"]), Decimal(expected))
                        self.assertEqual(row[side + "_status"], "ABSENT" if original is None
                                         else original["status"].upper())
                    delta = row["delta_right_minus_left"]
                    if delta is not None:
                        self.assertEqual(Decimal(delta), -Decimal(rev["delta_right_minus_left"]))
                        self.assertIsNotNone(row["delta_unit"])
                    elif row["delta_unit"] is not None:
                        self.assertTrue(row["left_value"] is None or row["right_value"] is None)
                self.assertFalse(forward["source_text_included"])

    def test_real_missingness_and_zero(self):
        raw = packaged_snapshot()
        report = build_comparison(raw, "anna", "beketova")
        rows = {r["id"]: r for r in report["rows"]}
        self.assertEqual(rows["fantlab.vocabulary.uasz_3000"]["left_status"], "UNAVAILABLE")
        self.assertEqual(rows["fantlab.vocabulary.active_dictionary"]["left_status"], "NOT_RUN")
        self.assertEqual(rows["fantlab.vocabulary.active_dictionary"]["right_status"], "ABSENT")
        self.assertIsNone(rows["fantlab.general.characters"]["delta_right_minus_left"])
        self.assertEqual(rows["fantlab.dialogue.share_percent"]["delta_unit"], "percentage points")
        zero = build_comparison(raw, "waves", "anna")
        self.assertTrue(any(r["left_value"] == "0" and r["left_status"] == "MEASURED"
                            for r in zero["rows"]))
        self.assertIn("M2: 0/5", render_markdown(report))

    def test_refusals(self):
        raw = packaged_snapshot()
        for a, b in (("anna", "anna"), ("petersburg", "anna"), ("anna", "unknown")):
            with self.assertRaises(ValueError):
                build_comparison(raw, a, b)
        with self.assertRaises(ValueError):
            build_comparison(raw + b" ", "anna", "waves")

    def test_cli_and_create_only(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["measured-pair", "--list"]), 0)
        self.assertIn("beketova", out.getvalue())
        self.assertNotIn("petersburg", out.getvalue())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "comparison.json"
            args = ["measured-pair", "anna", "waves", "--format", "json", "--output", str(output)]
            self.assertEqual(cli.main(args), 0)
            original = output.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            self.assertEqual(output.read_bytes(), original)


    def test_html_exact_fields_all_pairs(self):
        class ReportParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.field = None
                self.cells = {}
                self.meters = {}
                self.tags = set()

            def handle_starttag(self, tag, attrs):
                self.tags.add(tag)
                a = dict(attrs)
                if tag == "tr":
                    self.field = a.get("data-field")
                if tag == "td" and "data-side" in a:
                    key = (self.field, a["data-side"])
                    if key in self.cells:
                        raise AssertionError("duplicate exact cell")
                    self.cells[key] = (a["data-exact"], a.get("data-status"))
                if tag == "meter":
                    key = (a["data-field"], a["data-side"])
                    if key in self.meters:
                        raise AssertionError("duplicate meter")
                    self.meters[key] = a

        raw = packaged_snapshot()
        books = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
        for left, right in itertools.combinations(books, 2):
            for a, b in ((left, right), (right, left)):
                with self.subTest(left=a, right=b):
                    report = build_comparison(raw, a, b)
                    html = render_html(report)
                    self.assertEqual(html, render_html(report))
                    parser = ReportParser()
                    parser.feed(html)
                    self.assertEqual(len(parser.cells), 87)
                    self.assertEqual(len(parser.meters), 6)
                    self.assertFalse(parser.tags.intersection(
                        {"script", "link", "img", "iframe", "object", "embed", "form"}))
                    self.assertIn("M2: 0/5", html)
                    for row in report["rows"]:
                        for side in ("left", "right"):
                            expected = row[side + "_value"]
                            status = row[side + "_status"]
                            self.assertEqual(parser.cells[(row["id"], side)],
                                             (status if expected is None else expected, status))
                        delta = row["delta_right_minus_left"]
                        self.assertEqual(parser.cells[(row["id"], "delta")],
                                         ("—" if delta is None else delta, None))
                        if row["id"] in CHART_FIELDS:
                            values = [Decimal(row[s + "_value"]) for s in ("left", "right")]
                            upper = Decimal(100) if row["unit"] == "percent" else max(
                                Decimal(1), *(v.to_integral_value(rounding=ROUND_CEILING) for v in values))
                            for side in ("left", "right"):
                                m = parser.meters[(row["id"], side)]
                                self.assertEqual(m["value"], row[side + "_value"])
                                self.assertEqual(m["min"], "0")
                                self.assertEqual(Decimal(m["max"]), upper)
                                book = report[side]
                                side_name = "Левое" if side == "left" else "Правое"
                                translator = book["translator"]
                                edition = ("оригинал" if translator is None else
                                           "перевод: " + translator["name"])
                                caption = f'{side_name}: {book["display_title"]} ({edition})'
                                self.assertEqual(m["aria-label"], f'{row["label"]} — {caption}')
                                unit = {"characters/word": "симв./слово",
                                        "characters/sentence": "симв./предл.",
                                        "percent": "%"}[row["unit"]]
                                self.assertEqual(m["aria-valuetext"], f'{row[side + "_value"]} {unit}')

    def test_html_cli_and_list_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "comparison.html"
            args = ["measured-pair", "anna", "beketova", "--format", "html", "--output", str(output)]
            self.assertEqual(cli.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(original, render_html(build_comparison(
                packaged_snapshot(), "anna", "beketova")).encode("utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            self.assertEqual(original, output.read_bytes())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["measured-pair", "--list", "--format", "html"])

    def test_html_missing_chart_is_not_zero_and_escapes_text(self):
        report = build_comparison(packaged_snapshot(), "anna", "beketova")
        row = next(r for r in report["rows"] if r["id"] == CHART_FIELDS[0])
        row["left_value"] = None
        row["left_status"] = "NOT_RUN"
        row["delta_right_minus_left"] = None
        report["left"]["display_title"] = "<script>not markup</script>"
        html = render_html(report)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;not markup&lt;/script&gt;", html)
        self.assertNotIn('id="meter-0-left"', html)
        self.assertIn("Левое: NOT_RUN", html)

    def test_csv_all_ordered_pairs_exact_values_and_provenance(self):
        raw = packaged_snapshot()
        keys = [b["key"] for b in json.loads(raw)["books"] if b["text_status"] == "measured"]
        for left, right in itertools.permutations(keys, 2):
            with self.subTest(left=left, right=right):
                report = build_comparison(raw, left, right)
                payload = render_csv(report)
                self.assertTrue(payload.startswith("\ufeff"))
                self.assertTrue(payload.endswith("\r\n"))
                self.assertEqual(payload, render_csv(report))
                rows = list(csv.DictReader(io.StringIO(payload[1:], newline="")))
                self.assertEqual(len(rows), 29)
                for observed, expected in zip(rows, report["rows"], strict=True):
                    self.assertEqual(observed["schema"], CSV_SCHEMA)
                    self.assertEqual(observed["report_schema"], report["schema"])
                    for name in ("snapshot_git_blob_sha1", "metric_contract_id", "scientific_boundary"):
                        self.assertEqual(observed[name], report[name])
                    self.assertEqual(observed["source_text_included"], "false")
                    self.assertEqual(json.loads(observed["profiles"]), report["profiles"])
                    for side in ("left", "right"):
                        book = report[side]
                        for name in ("key", "edition_id", "source_sha256", "blob_sha1", "evidence_url",
                                     "original_language", "language"):
                            self.assertEqual(observed[side + "_" + name], book[name])
                        self.assertEqual(json.loads(observed[side + "_translator_json"]), book["translator"])
                        self.assertEqual(observed[side + "_translator_id"],
                                         "" if book["translator"] is None else book["translator"]["id"])
                    for name in ("id", "label", "unit", "definition_evidence", "compatibility_status",
                                 "left_status", "right_status", "delta_unit",
                                 "left_value", "right_value", "delta_right_minus_left"):
                        self.assertEqual(observed[name], "" if expected[name] is None else expected[name])
                    self.assertEqual(observed["dictionary_required"],
                                     str(expected["dictionary_required"]).lower())

    def test_csv_refusals_formula_text_and_cli(self):
        report = build_comparison(packaged_snapshot(), "anna", "beketova")
        report["left"]["display_title"] = "\ufeff=1+1"
        report["right"]["translator"]["name"] = "@test"
        first = list(csv.DictReader(io.StringIO(render_csv(report)[1:], newline="")))[0]
        self.assertEqual(first["left_display_title"], "'\ufeff=1+1")
        self.assertEqual(first["right_translator_name"], "'@test")
        for value in ("=1+1", "+1", "1e2", "NaN", "-01", "1\n", 1, True):
            report["rows"][0]["left_value"] = value
            with self.assertRaises(ValueError):
                render_csv(report)
        report["source_text_included"] = True
        with self.assertRaises(ValueError):
            render_csv(report)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "comparison.csv"
            args = ["measured-pair", "anna", "beketova", "--format", "csv", "--output", str(output)]
            self.assertEqual(cli.main(args), 0)
            original = output.read_bytes()
            self.assertEqual(original, render_csv(build_comparison(
                packaged_snapshot(), "anna", "beketova")).encode("utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args)
            self.assertEqual(original, output.read_bytes())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.main(["measured-pair", "--list", "--format", "csv"])

    def test_csv_stdout_preserves_utf8_and_crlf_under_text_translation(self):
        expected = render_csv(build_comparison(
            packaged_snapshot(), "anna", "beketova")).encode("utf-8")
        args = ["measured-pair", "anna", "beketova", "--format", "csv"]
        for encoding in ("utf-8", "cp1251"):
            with self.subTest(encoding=encoding):
                with io.TextIOWrapper(io.BytesIO(), encoding=encoding, newline="\r\n") as stream:
                    with contextlib.redirect_stdout(stream):
                        self.assertEqual(cli.main(args), 0)
                    stream.flush()
                    self.assertEqual(stream.buffer.getvalue(), expected)
        with contextlib.redirect_stdout(io.StringIO()) as capture:
            self.assertEqual(cli.main(args), 0)
        self.assertEqual(capture.getvalue().encode("utf-8"), expected)


    def test_check_all_profiles_variants_formats_without_writes(self):
        from scriptorium.reader_current_snapshot import RECEIPT_PATH
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipt = root / "receipt.json"
            receipt.write_bytes((Path(__file__).resolve().parents[1] / RECEIPT_PATH).read_bytes())
            for variant in ([], ["--expanded-beketova"]):
                for profile in ([], ["--corrected-profiles"], ["--current-anna-receipt", str(receipt)]):
                    for kind in ("json", "html", "markdown", "csv"):
                        with self.subTest(variant=variant, profile=profile, kind=kind):
                            target = root / ("report." + kind)
                            args = ["measured-pair", "anna", "beketova", *variant, *profile, "--format", kind]
                            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
                            original = target.read_bytes()
                            with contextlib.redirect_stdout(io.StringIO()) as out:
                                self.assertEqual(cli.main(args + ["--check", str(target)]), 0)
                            self.assertEqual(out.getvalue(), "")
                            self.assertEqual(target.read_bytes(), original)
                            reversed_args = ["measured-pair", "beketova", "anna", *args[3:]]
                            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                                cli.main(reversed_args + ["--check", str(target)])
                            self.assertEqual(exc.exception.code, 2)
                            self.assertEqual(target.read_bytes(), original)
                            altered = original + b" "
                            target.write_bytes(altered)
                            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                                cli.main(args + ["--check", str(target)])
                            self.assertEqual(exc.exception.code, 2)
                            self.assertEqual(target.read_bytes(), altered)
                            target.unlink()
            target = root / "missing.json"
            args = ["measured-pair", "anna", "beketova", "--format", "json"]
            for invalid in (args + ["--check", str(target)],
                            ["measured-pair", "--list", "--check", str(target)],
                            args + ["--check", str(target), "--output", str(target)]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main(invalid)
                self.assertEqual(exc.exception.code, 2)
                self.assertFalse(target.exists())
            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
            original = target.read_bytes()
            for wrong in (["--expanded-beketova"], ["--corrected-profiles"],
                          ["--current-anna-receipt", str(receipt)]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main(args + wrong + ["--check", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), original)
            receipt.write_bytes(receipt.read_bytes() + b" ")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--current-anna-receipt", str(receipt), "--check", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
