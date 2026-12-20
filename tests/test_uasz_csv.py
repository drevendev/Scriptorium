"""Exact private UASZ CSV export and CLI safety."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium import cli
from scriptorium.uasz_report import _build_report, _write_csv, build_report, render_csv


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

    def test_packed_file_series_preserves_exact_csv_and_public_list(self):
        from array import array

        for raw, words in (
            (b"", []),
            (b"word " * 2999, ["word"]),
            (b"word " * 3000, []),
            (("Ёж\r\n" + "кот " * 2999 + "е\u0308ж").encode(), ["ёж", "кот"]),
            ((" ".join(f"w{i}" for i in range(3000)) + " w3000").encode(),
             [f"w{i}" for i in range(3001)]),
        ):
            with self.subTest(length=len(raw), dictionary_size=len(words)):
                plain = build_report(raw, iter(words), "test")
                packed = _build_report(raw, iter(words), "test", compact_counts=True)
                self.assertIsInstance(plain["dynamics"]["counts"], list)
                self.assertIsInstance(packed["dynamics"]["counts"], array)
                self.assertEqual(packed["dynamics"]["counts"].typecode, "H")
                self.assertEqual(render_csv(packed), render_csv(plain))
                packed["dynamics"]["counts"] = list(packed["dynamics"]["counts"])
                self.assertEqual(packed, plain)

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
                from array import array
                self.assertIsInstance(write.call_args.args[0]["dynamics"]["counts"], array)
            data = output.read_bytes()
            self.assertEqual(data, stdout.getvalue().encode("utf-8"))
            self.assertIn(b"\r\n", data)
            self.assertNotIn(b"PRIVATEFORM", data)
            self.assertNotIn(str(manuscript).encode(), data)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(call)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--format", "csv", "--check", str(output)])
            self.assertEqual(output.read_bytes(), data)
            json_stdout = io.StringIO()
            with contextlib.redirect_stdout(json_stdout):
                self.assertEqual(cli.main(args), 0)
            self.assertEqual(json.loads(json_stdout.getvalue())["dynamics"]["counts"], [1, 1])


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
            with patch("scriptorium.uasz_report._write_csv", side_effect=fail):
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
                    cli.main(args)
            self.assertEqual(set(root.iterdir()), {manuscript, dictionary})
            self.assertNotIn("PRIVATE-ERROR", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
