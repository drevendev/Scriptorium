"""Exact private UASZ CSV export and CLI safety."""
from collections.abc import Iterator
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium import cli
from scriptorium.uasz_report import (
    _build_report, _spool_window_counts, _write_csv, build_report, render_csv,
)


def parse(data):
    rows = list(csv.DictReader(io.StringIO(data, newline="")))
    metadata = {row["field"]: row["value"] for row in rows
                if row["record"] == "metadata"}
    windows = [row for row in rows if row["record"] == "window"]
    return metadata, windows


class UaszCsvTests(unittest.TestCase):
    def test_exact_counts_intervals_and_evidence(self):
        raw = ("кот " + "собака " * 3000 + "кот").encode()
        report = build_report(raw, ["кот", "собака"], "dictionary-v1")
        data = render_csv(report)
        metadata, windows = parse(data)
        d = report["dynamics"]
        self.assertEqual(metadata["csv_schema"], "scriptorium-uasz-series-csv-v1")
        self.assertEqual(metadata["status"], "OBSERVED")
        self.assertEqual(metadata["raw_source_sha256"], report["source"]["raw_sha256"])
        self.assertEqual(metadata["normalized_source_sha256"],
                         report["source"]["normalized_sha256"])
        self.assertEqual(metadata["dictionary_normalized_sha256"],
                         d["dictionary_dependency"]["normalized_lexemes_sha256"])
        self.assertEqual(int(metadata["window_count"]), len(windows))
        self.assertEqual(float(metadata["mean"]), d["mean"])
        self.assertEqual([int(row["value"]) for row in windows], [2, 1, 2])
        self.assertEqual([(int(row["start_word_index"]),
                           int(row["end_word_index_exclusive"])) for row in windows],
                         [(0, 3000), (1, 3001), (2, 3002)])
        self.assertTrue(all(row["unit"] == "forms" for row in windows))
        self.assertNotIn("кот", data)
        self.assertNotIn("собака", data)
        self.assertEqual(data, render_csv(report))

    def test_spooled_file_series_preserves_exact_csv_and_public_list(self):
        for raw, words in (
            (b"", []),
            (b"word " * 2999, ["word"]),
            (b"word " * 3000, []),
            (b"word other " * 5596, ["word"]),
            (("Ёж\r\n" + "кот " * 2999 + "е\u0308ж").encode(), ["ёж", "кот"]),
            ((" ".join(f"w{i}" for i in range(3000)) + " w3000").encode(),
             [f"w{i}" for i in range(3001)]),
        ):
            with self.subTest(length=len(raw), dictionary_size=len(words)):
                plain = build_report(raw, iter(words), "test")
                with tempfile.TemporaryFile(mode="w+b") as spool:
                    spooled = _build_report(
                        raw, iter(words), "test",
                        collect_counts=lambda series: _spool_window_counts(series, spool),
                    )
                    self.assertIsInstance(plain["dynamics"]["counts"], list)
                    self.assertIsInstance(spooled["dynamics"]["counts"], Iterator)
                    self.assertEqual(render_csv(spooled), render_csv(plain))
                    self.assertEqual(list(spooled["dynamics"]["counts"]), [])
                    spooled["dynamics"]["counts"] = plain["dynamics"]["counts"]
                    self.assertEqual(spooled, plain)

    def test_spool_batch_edges_and_short_io(self):
        for size in (0, 1, 4095, 4096, 4097, 8193):
            values = [i % 3001 for i in range(size)]
            with self.subTest(size=size), tempfile.TemporaryFile(mode="w+b") as spool:
                series, count, total = _spool_window_counts(iter(values), spool)
                self.assertEqual((count, total), (size, sum(values)))
                self.assertEqual(list(series), values)

        for damage in ("truncate", "append"):
            with self.subTest(damage=damage):
                spool = io.BytesIO()
                series, _, _ = _spool_window_counts(iter([0, 3000]), spool)
                if damage == "truncate":
                    spool.truncate(1)
                else:
                    spool.seek(0, 2)
                    spool.write(b"x")
                    spool.seek(0)
                with self.assertRaises(OSError):
                    list(series)

        class ShortWrite(io.BytesIO):
            def write(self, data):
                return super().write(data[:-1])

        with self.assertRaises(OSError):
            _spool_window_counts(iter([1]), ShortWrite())

    def test_short_input_and_observed_zero(self):
        for size in (0, 2999, 3000):
            metadata, windows = parse(render_csv(build_report(b"word " * size, [], "empty")))
            if size < 3000:
                self.assertEqual(metadata["status"], "INSUFFICIENT_TOKENS")
                self.assertEqual(metadata["mean"], "")
                self.assertEqual(windows, [])
            else:
                self.assertEqual(metadata["status"], "OBSERVED")
                self.assertEqual(float(metadata["mean"]), 0)
                self.assertEqual([row["value"] for row in windows], ["0"])

    def test_profile_formula_and_embedded_carriage_return_remain_one_cell(self):
        profile = "\u200b=1+1\rPRIVATE-LABEL"
        data = render_csv(build_report(b"PRIVATEFORM " * 3000, ["PRIVATEFORM"], profile))
        metadata, windows = parse(data)
        self.assertEqual(metadata["dictionary_profile"], "'" + profile)
        self.assertEqual(len(windows), 1)
        self.assertNotIn("PRIVATEFORM", data)
        self.assertEqual(metadata["compatibility"], "inferred")

    def test_cli_csv_stdout_file_and_check_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manuscript, dictionary = root / "PRIVATE-MANUSCRIPT", root / "PRIVATE-DICTIONARY"
            manuscript.write_bytes(b"PRIVATEFORM " * 3001)
            dictionary.write_text("PRIVATEFORM\n", encoding="utf-8")
            args = ["uasz-dynamics", str(manuscript), "--dictionary", str(dictionary),
                    "--dictionary-profile", "словарь-v1"]
            output = root / "windows.csv"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(cli.main(args + ["--format", "csv"]), 0)
            call = args + ["--format", "csv", "--output", str(output)]
            with (
                patch("scriptorium.uasz_report.render_csv", side_effect=AssertionError("buffered")),
                patch("scriptorium.uasz_report._write_csv", wraps=_write_csv) as write,
            ):
                self.assertEqual(cli.main(call), 0)
                self.assertIsInstance(write.call_args.args[0]["dynamics"]["counts"], Iterator)
            data = output.read_bytes()
            self.assertEqual(data, stdout.getvalue().encode("utf-8"))
            self.assertIn(b"\r\n", data)
            self.assertNotIn(b"PRIVATEFORM", data)
            self.assertNotIn(str(manuscript).encode(), data)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(call)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--format", "html", "--check", str(output)])
            self.assertEqual(output.read_bytes(), data)
            json_stdout = io.StringIO()
            with contextlib.redirect_stdout(json_stdout):
                self.assertEqual(cli.main(args), 0)
            self.assertEqual(json.loads(json_stdout.getvalue())["dynamics"]["counts"], [1, 1])


    def test_csv_check_exact_bytes_and_read_only_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manuscript, dictionary = root / "input.txt", root / "dictionary.txt"
            dictionary.write_text("кот\n", encoding="utf-8")
            args = ["uasz-dynamics", str(manuscript), "--dictionary", str(dictionary),
                    "--dictionary-profile", "словарь-v1", "--format", "csv"]
            output = root / "windows.csv"
            for size in (2999, 3000, 7100):
                with self.subTest(size=size):
                    manuscript.write_bytes(("кот " * size).encode())
                    expected = render_csv(build_report(manuscript.read_bytes(), ["кот"], "словарь-v1")).encode()
                    output.write_bytes(expected)
                    with (
                        patch("scriptorium.uasz_report.render_csv", side_effect=AssertionError("buffered")),
                        patch("scriptorium.uasz_report._write_new_with", side_effect=AssertionError("write")),
                        contextlib.redirect_stdout(io.StringIO()) as stdout,
                    ):
                        self.assertEqual(cli.main(args + ["--check", str(output)]), 0)
                    self.assertIn("PASS: exact UASZ CSV replay", stdout.getvalue())
                    for bad in (expected[:-1], expected + b"x",
                                b"X" + expected[1:], expected.replace(b"\r\n", b"\n")):
                        output.write_bytes(bad)
                        stderr = io.StringIO()
                        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
                            cli.main(args + ["--check", str(output)])
                        self.assertIn("differs", stderr.getvalue())
                        self.assertEqual(output.read_bytes(), bad)
                    output.write_bytes(expected)
                    dictionary.write_text("other\n", encoding="utf-8")
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        cli.main(args + ["--check", str(output)])
                    self.assertEqual(output.read_bytes(), expected)
                    dictionary.write_text("кот\n", encoding="utf-8")
            self.assertEqual(set(root.iterdir()), {manuscript, dictionary, output})
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--check", str(root)])
            link = root / "link.csv"
            try:
                link.symlink_to(output)
            except (OSError, NotImplementedError):
                return
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--check", str(link)])
            self.assertEqual(output.read_bytes(), expected)

    def test_csv_stream_failure_does_not_publish_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manuscript, dictionary = root / "input.txt", root / "dictionary.txt"
            manuscript.write_bytes(b"word " * 3000)
            dictionary.write_text("word\n", encoding="utf-8")
            output = root / "windows.csv"
            args = ["uasz-dynamics", str(manuscript), "--dictionary", str(dictionary),
                    "--dictionary-profile", "v1", "--format", "csv", "--output", str(output)]

            def fail(report, handle):
                handle.write("partial")
                raise OSError("PRIVATE-ERROR")

            stderr = io.StringIO()
            spool = io.BytesIO()
            with (
                patch("scriptorium.uasz_report._write_csv", side_effect=fail),
                patch("scriptorium.uasz_report.tempfile.TemporaryFile", return_value=spool),
            ):
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
                    cli.main(args)
            self.assertTrue(spool.closed)
            self.assertEqual(set(root.iterdir()), {manuscript, dictionary})
            self.assertNotIn("PRIVATE-ERROR", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
