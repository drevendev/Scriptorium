"""Offline exact two-pair export and visible table contract."""
from contextlib import redirect_stderr, redirect_stdout
import csv
from decimal import Decimal
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium.cli import main as reader_main
from scriptorium.lexical_pairs_csv import (
    AGGREGATES, main, render_reviewed_pairs_csv, render_reviewed_pairs_markdown,
    render_reviewed_pairs_html,
)

ROOT = Path(__file__).resolve().parents[1]
GRIN = ROOT / "assets/grin-lexical-diagnostic.json"
CROSS = ROOT / "assets/bely-tolstoy-lexical-diagnostic.json"
CSV = ROOT / "assets/lexical-pairs.csv"


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "td" and "data-export-field" in d:
            key = (d["data-export-pair"], d["data-export-field"])
            if key in self.cells:
                raise ValueError("duplicate cell")
            self.cells[key] = d["data-exact"]


class LexicalPairsCSVTests(unittest.TestCase):
    def test_exact_replay_and_every_table_cell(self):
        rendered = render_reviewed_pairs_csv(GRIN.read_bytes(), CROSS.read_bytes())
        self.assertEqual(rendered.encode(), CSV.read_bytes())
        rows = list(csv.DictReader(io.StringIO(rendered)))
        self.assertEqual(len(rows), 124)
        table = Table()
        table.feed((ROOT / "lexical-pairs.html").read_text(encoding="utf-8"))
        expected = {(r["pair"], r["field"]): r["value"] for r in rows
                    if r["section"] in ("aggregate", "difference")}
        self.assertEqual(table.cells, expected)
        for pair, source in (("grin", GRIN), ("cross", CROSS)):
            data = json.loads(source.read_bytes(), parse_float=Decimal)["aggregate"]
            for field in AGGREGATES:
                self.assertEqual(expected[(pair, field)], str(data[field]) if field in data else "NOT_RETAINED")
        self.assertEqual(expected[("cross_minus_grin", "type_jaccard_percent")], "-7.771349")
        self.assertEqual(expected[("cross_minus_grin", "token_distribution_overlap_percent")], "-14.366258")
        self.assertEqual(expected[("cross_minus_grin", "jensen_shannon_divergence_bits")], "0.1330")
        self.assertEqual(sum(r["status"] == "not_retained" for r in rows), 2)
        self.assertIn('href="./assets/lexical-pairs.csv" download', (ROOT / "lexical-pairs.html").read_text(encoding="utf-8"))

    def test_mutations_and_swapped_receipts_fail_closed(self):
        g, c = GRIN.read_bytes(), CROSS.read_bytes()
        for a, b in ((g+b" ", c), (g, c+b" "), (c, g), (g, b"{}")):
            with self.subTest(), self.assertRaises(ValueError):
                render_reviewed_pairs_csv(a, b)

    def test_cli_create_only_and_check(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "pairs.csv"
            args = [str(GRIN), str(CROSS)]
            self.assertEqual(main(args + ["--output", str(out)]), 0)
            self.assertEqual(out.read_bytes(), CSV.read_bytes())
            self.assertEqual(main(args + ["--check", str(out)]), 0)
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(args), 0)
            self.assertEqual(stdout.getvalue().encode(), CSV.read_bytes())
            out.write_bytes(b"stale")
            for flag in ("--output", "--check"):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main(args + [flag, str(out)])
                self.assertEqual(out.read_bytes(), b"stale")

    def test_bad_input_does_not_create_report(self):
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.json"
            bad.write_bytes(b"{}")
            out = Path(directory) / "pairs.csv"
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(GRIN), str(bad), "--output", str(out)])
            self.assertFalse(out.exists())

    def test_markdown_preserves_all_aggregate_values_and_limits(self):
        rendered = render_reviewed_pairs_markdown(GRIN.read_bytes(), CROSS.read_bytes())
        rows = [line.split("|")[1:-1] for line in rendered.splitlines()
                if line.startswith("| ")][2:]
        self.assertEqual(len(rows), len(AGGREGATES))
        for index, field in enumerate(AGGREGATES):
            for column, source in ((2, GRIN), (3, CROSS)):
                data = json.loads(source.read_bytes(), parse_float=Decimal)["aggregate"]
                self.assertEqual(rows[index][column].strip(),
                                 str(data.get(field, "NOT_RETAINED")))
        self.assertEqual(rendered.count("NOT_RETAINED"), 3)
        self.assertIn("-7.771349 п. п.", rendered)
        self.assertIn("-14.366258 п. п.", rendered)
        self.assertIn("+0.1330 бит", rendered)
        self.assertIn("M2: 0/5", rendered)
        self.assertIn("корпус NOT_VERIFIED", rendered)
        for source in (GRIN, CROSS):
            for work in json.loads(source.read_bytes())["works"]:
                self.assertIn(work["edition_id"], rendered)
                self.assertIn(work["normalized_sha256"], rendered)
        with self.assertRaises(ValueError):
            render_reviewed_pairs_markdown(GRIN.read_bytes() + b" ", CROSS.read_bytes())

    def test_installed_dispatch_root_and_explicit_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "report.md"
            args = ["lexical-pairs", "--root", str(ROOT), "--format", "markdown"]
            self.assertEqual(reader_main(args + ["--output", str(out)]), 0)
            expected = render_reviewed_pairs_markdown(GRIN.read_bytes(), CROSS.read_bytes())
            self.assertEqual(out.read_bytes(), expected.encode())
            self.assertEqual(reader_main(args + ["--check", str(out)]), 0)
            self.assertEqual(reader_main(["lexical-pairs", "--root", str(ROOT),
                                          "--check", str(CSV)]), 0)
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(reader_main(["lexical-pairs", str(GRIN), str(CROSS),
                                              "--format", "markdown"]), 0)
            self.assertEqual(stdout.getvalue(), expected)
            for invalid in (args + ["--output", str(out)],
                            ["lexical-pairs", "--root", str(ROOT), str(GRIN)],
                            ["lexical-pairs", str(GRIN)],
                            ["lexical-pairs", str(CROSS), str(GRIN),
                             "--format", "markdown"]):
                with self.subTest(invalid=invalid), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    reader_main(invalid)
            self.assertEqual(out.read_bytes(), expected.encode())


    def test_standalone_html_exact_values_meters_and_cli(self):
        g, c = GRIN.read_bytes(), CROSS.read_bytes()
        html = render_reviewed_pairs_html(g, c)
        table = Table()
        table.feed(html)
        rows = list(csv.DictReader(io.StringIO(render_reviewed_pairs_csv(g, c))))
        expected = {(r["pair"], r["field"]): r["value"] for r in rows
                    if r["section"] in ("aggregate", "difference")}
        self.assertEqual(table.cells, expected)

        class Structure(HTMLParser):
            def __init__(self):
                super().__init__()
                self.meters = {}
                self.labels = set()
                self.ids = set()
                self.links = []
                self.active = []
            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                if "id" in d:
                    if d["id"] in self.ids:
                        raise ValueError("duplicate ID")
                    self.ids.add(d["id"])
                if tag == "meter":
                    self.meters[d["id"]] = (d["min"], d["max"], d["value"])
                if tag == "label":
                    self.labels.add(d["for"])
                if tag == "a":
                    self.links.append(d["href"])
                if tag in ("script", "iframe", "img", "link", "object", "form") or "src" in d:
                    self.active.append(tag)

        structure = Structure()
        structure.feed(html)
        self.assertEqual(structure.active, [])
        self.assertEqual(len(structure.links), 2)
        self.assertTrue(all(x.startswith("https://github.com/drevendev/Scriptorium/actions/runs/")
                            for x in structure.links))
        self.assertEqual(structure.labels, set(structure.meters))
        for index, field in enumerate(("type_jaccard_percent",
                                       "token_distribution_overlap_percent",
                                       "jensen_shannon_divergence_bits")):
            for pair in ("grin", "cross"):
                self.assertEqual(structure.meters[f"meter-{index}-{pair}"],
                                 ("0", "1" if field.endswith("_bits") else "100",
                                  expected[(pair, field)]))
        for text in ("M2: 0/5", "корпус NOT_VERIFIED", "NOT_RETAINED",
                     "-7.771349 п. п.", "-14.366258 п. п.", "+0.1330 бит",
                     "default-src 'none'", 'lang="ru"', 'tabindex="0"', "@media print"):
            self.assertIn(text, html)
        for source in (g, c):
            for work in json.loads(source)["works"]:
                self.assertIn(work["edition_id"], html)
                self.assertIn(work["normalized_sha256"], html)
        self.assertEqual(render_reviewed_pairs_html(g, c), html)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "pairs.html"
            args = ["lexical-pairs", str(GRIN), str(CROSS), "--format", "html"]
            self.assertEqual(reader_main(args + ["--output", str(out)]), 0)
            self.assertEqual(out.read_bytes(), html.encode())
            self.assertEqual(reader_main(args + ["--check", str(out)]), 0)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                reader_main(args + ["--output", str(out)])
            self.assertEqual(out.read_bytes(), html.encode())
            bad = Path(directory) / "bad.json"
            bad.write_bytes(g + b" ")
            rejected = Path(directory) / "rejected.html"
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                reader_main(["lexical-pairs", str(bad), str(CROSS), "--format", "html",
                             "--output", str(rejected)])
            self.assertFalse(rejected.exists())
        for a, b in ((g + b" ", c), (g, c + b" "), (c, g)):
            with self.assertRaises(ValueError):
                render_reviewed_pairs_html(a, b)


if __name__ == "__main__":
    unittest.main()
