import itertools
import unittest

from scriptorium.lexical_windows import build_report, summarize
from scriptorium.lexical_richness import expected_distinct


class LexicalWindowTests(unittest.TestCase):
    def test_exhaustive_small_window_oracle(self):
        for length in range(7):
            for tokens in itertools.product("abc", repeat=length):
                for size in range(1, length + 2):
                    expected = [len(set(tokens[i:i+size])) for i in range(length-size+1)]
                    actual = summarize(tokens, size)
                    self.assertEqual(actual["window_count"], len(expected))
                    self.assertEqual(actual["sum_distinct_forms"], sum(expected))
                    self.assertEqual(actual["min_distinct_forms"], min(expected, default=None))
                    self.assertEqual(actual["max_distinct_forms"], max(expected, default=None))
                    self.assertEqual(actual["mean_distinct_forms"],
                                     round(sum(expected)/len(expected), 6) if expected else None)
                    self.assertEqual(actual["status"], "OBSERVED" if expected else "INSUFFICIENT_TOKENS")

    def test_order_and_normalization(self):
        report = build_report("А а А Б б Б", "а б А Б а б", 2)
        self.assertEqual(expected_distinct([3, 3], 2), 1.6)
        self.assertEqual(report["left"]["summary"]["mean_distinct_forms"], 1.2)
        self.assertEqual(report["right"]["summary"]["mean_distinct_forms"], 2.0)
        self.assertEqual(report["right_minus_left_mean_forms"], 0.8)
        self.assertEqual(build_report("Ёж Е\u0308Ж", "еж ёж", 2)["left"]["distinct_forms"], 1)
        self.assertFalse(report["public_release_ready"])
        self.assertFalse(report["left"]["meets_300000_character_floor"])

    def test_missing_and_invalid_size(self):
        report = build_report("", "один два", 2)
        self.assertIsNone(report["left"]["summary"]["mean_distinct_forms"])
        self.assertEqual(report["right"]["summary"]["mean_distinct_forms"], 2)
        self.assertIsNone(report["right_minus_left_mean_forms"])
        for size in (0, -1, True, 1.5, 100001):
            with self.assertRaises(ValueError):
                summarize(("a",), size)


    def test_private_cli_json_markdown_and_create_only(self):
        import contextlib
        import io
        import json
        from pathlib import Path
        import tempfile
        from scriptorium import cli

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left.txt", root / "right.txt"
            secret = "редчайшееслово"
            left.write_text((secret + " ") * 3 + "кот кот кот", encoding="utf-8")
            right.write_text((secret + " кот ") * 3, encoding="utf-8")
            args = ["lexical-windows", str(left), str(right), "--window-size", "2"]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args + ["--format", "json"]), 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["left"]["summary"]["mean_distinct_forms"], 1.2)
            self.assertEqual(report["right"]["summary"]["mean_distinct_forms"], 2.0)
            self.assertEqual(report["right_minus_left_mean_forms"], 0.8)
            self.assertEqual(report["window_step_tokens"], 1)
            self.assertFalse(report["public_release_ready"])
            self.assertFalse(report["left"]["meets_300000_character_floor"])
            self.assertNotIn(secret, out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()) as out_md:
                self.assertEqual(cli.main(args), 0)
            self.assertIn("| Mean forms per window | 1.2 | 2.0 |", out_md.getvalue())
            self.assertIn("Overlapping windows are dependent", out_md.getvalue())
            self.assertNotIn(secret, out_md.getvalue())
            output = root / "new.json"
            command = args + ["--format", "json", "--output", str(output)]
            self.assertEqual(cli.main(command), 0)
            original = output.read_bytes()
            self.assertEqual(original, out.getvalue().encode("utf-8"))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(command)
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), original)

    def test_private_cli_missing_and_refusals(self):
        import contextlib
        import io
        import json
        from pathlib import Path
        import tempfile
        from scriptorium import cli

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left.txt", root / "right.txt"
            left.write_text("", encoding="utf-8")
            right.write_text("кот пёс", encoding="utf-8")
            args = ["lexical-windows", str(left), str(right), "--window-size", "2"]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args + ["--format", "json"]), 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["left"]["summary"]["status"], "INSUFFICIENT_TOKENS")
            self.assertIsNone(report["left"]["summary"]["mean_distinct_forms"])
            self.assertIsNone(report["right_minus_left_mean_forms"])
            with contextlib.redirect_stdout(io.StringIO()) as md:
                self.assertEqual(cli.main(args), 0)
            self.assertIn("| Mean forms per window | — | 2.0 |", md.getvalue())
            bad = root / "bad.txt"
            bad.write_bytes(b"\xff")
            link = root / "link.txt"
            link.symlink_to(right)
            for input_args in (
                [str(bad), str(right)], [str(link), str(right)],
                [str(root), str(right)], [str(left), str(right), "--window-size", "0"],
                [str(left), str(right), "--window-size", "100001"],
            ):
                target = root / "refused.json"
                with contextlib.redirect_stdout(io.StringIO()) as stdout, \
                     contextlib.redirect_stderr(io.StringIO()) as stderr, self.assertRaises(SystemExit) as exc:
                    cli.main(["lexical-windows", *input_args, "--format", "json", "--output", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertFalse(target.exists())
                self.assertEqual(stdout.getvalue(), "")
                self.assertNotIn("кот пёс", stderr.getvalue())
