"""Pinned measured edition comparison, including real missingness and reversal."""
from decimal import Decimal, ROUND_CEILING
from html.parser import HTMLParser
import contextlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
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
