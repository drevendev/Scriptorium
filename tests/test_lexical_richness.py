import contextlib
import csv
import io
import itertools
import json
import math
from pathlib import Path
import tempfile
import unittest

from scriptorium.lexical_richness import build_report, expected_distinct, main, render_csv, render_markdown


class LexicalRichnessTests(unittest.TestCase):
    def test_exact_combinatorial_oracle(self):
        for k in range(1, 5):
            for frequencies in itertools.product(range(1, 5), repeat=k):
                total = sum(frequencies)
                for m in range(1, total + 1):
                    denominator = math.comb(total, m)
                    expected = sum(1 - (math.comb(total-f, m) if total-f >= m else 0)
                                   / denominator for f in frequencies)
                    self.assertLessEqual(abs(expected_distinct(frequencies, m)-expected), 5.00001e-7)

    def test_boundaries_and_large_skew(self):
        self.assertEqual(expected_distinct([1000000, 1], 100000), 1.1)
        self.assertEqual(expected_distinct([1, 1, 1], 2), 2)
        self.assertEqual(expected_distinct([5], 5), 1)
        self.assertIsNone(expected_distinct([], 1))
        self.assertIsNone(expected_distinct([1, 1], 3))
        for bad in (0, -1, True, 1.5, 100001):
            with self.assertRaises(ValueError):
                expected_distinct([2], bad)
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                expected_distinct([bad], 1)

    def test_multi_size_report_groups_each_witness_once(self):
        from unittest.mock import patch
        from scriptorium import lexical_richness

        sizes = (10, 9, 8, 7, 6, 5, 4, 3, 2, 1)
        left = "кот кот кот ёж ёж"
        right = "лес лес лес лес луг луг река"
        expected = [(m, expected_distinct((3, 2), m),
                     expected_distinct((4, 2, 1), m))
                    for m in sorted(sizes)]
        with patch.object(lexical_richness, "_frequency_spectrum",
                          wraps=lexical_richness._frequency_spectrum) as group:
            report = build_report(left, right, sizes)
            self.assertEqual(group.call_count, 2)
        self.assertEqual(
            [(row["sample_word_tokens"], row["left_expected_distinct_forms"],
              row["right_expected_distinct_forms"]) for row in report["rows"]],
            expected,
        )
        self.assertEqual(report["left"]["word_tokens"], 5)
        self.assertEqual(report["right"]["word_tokens"], 7)
        self.assertEqual(report, build_report(left, right, reversed(sizes)))
        self.assertEqual(build_report("", right, sizes)["left"]["word_tokens"], 0)

    def test_equal_token_comparison_and_missingness(self):
        left = "Кот кот кот кот"
        right = "КОТ ёж Е\u0308Ж пёс"
        report = build_report(left, right, (4, 2, 5))
        self.assertEqual(report["right"]["distinct_forms"], 3)
        self.assertEqual(report["left"]["word_tokens"], 4)
        self.assertEqual([r["sample_word_tokens"] for r in report["rows"]], [2, 4, 5])
        self.assertEqual(report["rows"][0]["right_expected_distinct_forms"], 1.833333)
        self.assertEqual(report["rows"][1]["right_minus_left_expected_forms"], 2)
        self.assertIsNone(report["rows"][2]["right_minus_left_expected_forms"])
        self.assertFalse(report["public_release_ready"])
        self.assertFalse(report["left"]["meets_300000_character_floor"])
        self.assertNotIn("Кот", json.dumps(report, ensure_ascii=False))
        self.assertNotIn("пёс", render_markdown(report))
        self.assertIn("NOT_RUN", render_markdown(report))
        self.assertEqual(report, build_report(left, right, (5, 4, 2)))
        reversed_report = build_report(right, left, (4, 2, 5))
        self.assertEqual(reversed_report["rows"][1]["right_minus_left_expected_forms"], -2)

    def test_asymmetric_coverage_and_invalid_sizes(self):
        row = build_report("", "один два", (2,))["rows"][0]
        self.assertIsNone(row["left_expected_distinct_forms"])
        self.assertEqual(row["right_expected_distinct_forms"], 2)
        self.assertIsNone(row["right_minus_left_expected_forms"])
        self.assertEqual(row["status"], "INSUFFICIENT_TOKENS")
        for sizes in ((), (1, 1), (False,), tuple(range(1, 12))):
            with self.assertRaises(ValueError):
                build_report("a", "b", sizes)

    def test_module_cli_create_only_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, output = (root / name for name in ("left.txt", "right.txt", "report.json"))
            left.write_text("SECRETWORD SECRETWORD", encoding="utf-8")
            right.write_text("PRIVATEWORD DIFFERENTWORD", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "json", "--output", str(output)]
            self.assertEqual(main(args), 0)
            original = output.read_bytes()
            self.assertNotIn(b"SECRETWORD", original)
            self.assertNotIn(b"PRIVATEWORD", original)
            self.assertEqual(json.loads(original)["rows"][0]["right_minus_left_expected_forms"], 1)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(output.read_bytes(), original)
            right.write_bytes(b"\xff")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main([str(left), str(right)])

    def test_csv_projection_preserves_missingness_and_identity(self):
        report = build_report("SECRETWORD SECRETWORD", "PRIVATEWORD DIFFERENTWORD", (3, 1, 2))
        output = render_csv(report)
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([row["sample_word_tokens"] for row in rows], ["1", "2", "3"])
        self.assertEqual(rows[0]["right_minus_left_expected_forms"], "0.000000")
        self.assertEqual(rows[1]["right_minus_left_expected_forms"], "1.000000")
        for key in ("left_expected_distinct_forms", "right_expected_distinct_forms",
                    "right_minus_left_expected_forms"):
            self.assertEqual(rows[2][key], "")
        self.assertEqual(rows[2]["status"], "INSUFFICIENT_TOKENS")
        for row in rows:
            self.assertEqual(row["profile"], report["profile"])
            self.assertEqual(row["sampling"], report["sampling"])
            self.assertEqual(row["left_normalized_sha256"], report["left"]["normalized_sha256"])
            self.assertEqual(row["right_normalized_sha256"], report["right"]["normalized_sha256"])
            self.assertEqual(row["corpus_admission"], "NOT_VERIFIED")
            self.assertEqual(row["public_release_ready"], "False")
            self.assertEqual(row["left_meets_300000_character_floor"], "False")
        self.assertNotIn("SECRETWORD", output)
        self.assertNotIn("PRIVATEWORD", output)
        self.assertEqual(output, render_csv(report))
        self.assertNotIn("\r", output)
        row, = csv.DictReader(io.StringIO(render_csv(build_report("", "один два", (2,)))))
        self.assertEqual(row["left_expected_distinct_forms"], "")
        self.assertEqual(row["right_expected_distinct_forms"], "2.000000")
        self.assertEqual(row["right_minus_left_expected_forms"], "")

    def test_csv_cli_create_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, output = (root / name for name in ("left.txt", "right.txt", "report.csv"))
            left.write_text("SECRETWORD SECRETWORD", encoding="utf-8")
            right.write_text("PRIVATEWORD DIFFERENTWORD", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "csv"]
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(args), 0)
            self.assertEqual(main(args + ["--output", str(output)]), 0)
            original = output.read_bytes()
            self.assertEqual(original, stdout.getvalue().encode("utf-8"))
            row, = csv.DictReader(io.StringIO(stdout.getvalue()))
            self.assertEqual(row["right_minus_left_expected_forms"], "1.000000")
            self.assertNotIn(b"SECRETWORD", original)
            self.assertNotIn(b"PRIVATEWORD", original)
            self.assertNotIn(str(root).encode(), original)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args + ["--output", str(output)])
            self.assertEqual(output.read_bytes(), original)

    def test_csv_stdout_is_byte_exact_under_text_translation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, output = (root / name for name in ("left.txt", "right.txt", "report.csv"))
            left.write_text("Кот кот", encoding="utf-8")
            right.write_text("Кот пёс", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "csv"]
            self.assertEqual(main(args + ["--output", str(output)]), 0)
            expected = output.read_bytes()
            for encoding in ("utf-8", "cp1251", "ascii"):
                for newline in ("\r\n", "\n"):
                    with self.subTest(encoding=encoding, newline=newline):
                        with io.TextIOWrapper(io.BytesIO(), encoding=encoding, newline=newline) as stream:
                            with contextlib.redirect_stdout(stream):
                                self.assertEqual(main(args), 0)
                            stream.flush()
                            self.assertEqual(stream.buffer.getvalue(), expected)
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                self.assertEqual(main(args), 0)
            self.assertEqual(capture.getvalue().encode("utf-8"), expected)

    def test_exact_saved_report_replay(self):
        from scriptorium.cli import main as reader_main

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, saved = (root / name for name in ("left.txt", "right.txt", "saved"))
            for left_text in ("SECRETWORD SECRETWORD", ""):
                left.write_text(left_text, encoding="utf-8")
                right.write_text("PRIVATEWORD DIFFERENTWORD", encoding="utf-8")
                for fmt in ("json", "csv", "html", "markdown"):
                    with self.subTest(format=fmt, left_available=bool(left_text)):
                        args = ["lexical-richness", str(left), str(right), "--sample-size", "2",
                                "--sample-size", "3", "--format", fmt]
                        self.assertEqual(reader_main(args + ["--output", str(saved)]), 0)
                        original = saved.read_bytes()
                        with contextlib.redirect_stdout(io.StringIO()) as stdout:
                            self.assertEqual(reader_main(args + ["--check", str(saved)]), 0)
                        self.assertEqual(stdout.getvalue(), "")
                        self.assertEqual(saved.read_bytes(), original)
                        for changed in (original + b"\n", original[:-1], b"!" + original[1:]):
                            saved.write_bytes(changed)
                            with contextlib.redirect_stdout(io.StringIO()) as stdout, \
                                 contextlib.redirect_stderr(io.StringIO()) as stderr, self.assertRaises(SystemExit) as exc:
                                reader_main(args + ["--check", str(saved)])
                            self.assertEqual(exc.exception.code, 2)
                            self.assertEqual(stdout.getvalue(), "")
                            self.assertNotIn("SECRETWORD", stderr.getvalue())
                            self.assertNotIn("PRIVATEWORD", stderr.getvalue())
                            self.assertNotIn(str(root), stderr.getvalue())
                            self.assertEqual(saved.read_bytes(), changed)
                        saved.write_bytes(original)
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                            reader_main(args + ["--sample-size", "4", "--check", str(saved)])
                        self.assertEqual(exc.exception.code, 2)
                        self.assertEqual(saved.read_bytes(), original)
                        saved.unlink()

    def test_replay_distinguishes_identity_from_markdown_projection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, saved = (root / name for name in ("left.txt", "right.txt", "saved"))
            right.write_text("Лес луг", encoding="utf-8")
            for fmt in ("json", "csv", "html", "markdown"):
                with self.subTest(format=fmt):
                    left.write_text("Кот кот", encoding="utf-8")
                    args = [str(left), str(right), "--sample-size", "2", "--format", fmt]
                    self.assertEqual(main(args + ["--output", str(saved)]), 0)
                    original = saved.read_bytes()
                    left.write_text("Сон сон", encoding="utf-8")
                    if fmt == "markdown":
                        # Historical Markdown contains the aggregate table, not input hashes.
                        with contextlib.redirect_stdout(io.StringIO()) as stdout:
                            self.assertEqual(main(args + ["--check", str(saved)]), 0)
                        self.assertEqual(stdout.getvalue(), "")
                    else:
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                            main(args + ["--check", str(saved)])
                        self.assertEqual(exc.exception.code, 2)
                    self.assertEqual(saved.read_bytes(), original)
                    saved.unlink()

    def test_replay_refuses_nonregular_missing_and_conflicting_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, saved = (root / name for name in ("left.txt", "right.txt", "saved.json"))
            left.write_text("Кот кот", encoding="utf-8")
            right.write_text("Лес луг", encoding="utf-8")
            args = [str(left), str(right), "--sample-size", "2", "--format", "json"]
            self.assertEqual(main(args + ["--output", str(saved)]), 0)
            original = saved.read_bytes()
            missing = root / "missing.json"
            bad = [root, missing]
            link = root / "link.json"
            try:
                link.symlink_to(saved)
            except (OSError, NotImplementedError):
                pass
            else:
                bad.append(link)
            for path in bad:
                with self.subTest(kind=path.name):
                    with contextlib.redirect_stdout(io.StringIO()) as stdout, \
                         contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                        main(args + ["--check", str(path)])
                    self.assertEqual(exc.exception.code, 2)
                    self.assertEqual(stdout.getvalue(), "")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(args + ["--check", str(saved), "--output", str(missing)])
            self.assertEqual(exc.exception.code, 2)
            self.assertFalse(missing.exists())
            self.assertEqual(saved.read_bytes(), original)
