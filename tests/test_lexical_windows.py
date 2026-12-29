import itertools
import unittest

from scriptorium.lexical_windows import _random_baseline, build_report, summarize, render_markdown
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

    def test_shared_rolling_counter_matches_independent_filtered_oracle(self):
        from scriptorium.vocabulary import _iter_rolling_unique_counts

        # Use single-use iterators and both filtered and unfiltered modes.
        # Repeated outgoing/incoming forms must still advance the queue.
        for length in range(6):
            for tokens in itertools.product("abc", repeat=length):
                for size in range(1, length + 2):
                    for dictionary in (None, frozenset(), {"a"}, {"a", "c"}, set("abc")):
                        expected = []
                        for start in range(length - size + 1):
                            forms = set(tokens[start:start + size])
                            expected.append(len(forms if dictionary is None else forms & dictionary))
                        self.assertEqual(list(_iter_rolling_unique_counts(
                            iter(tokens), size, dictionary_lexemes=dictionary)), expected)
        tokens = ("a", "b", "c") * 1001 + ("d", "b", "c")
        for dictionary in (None, {"a", "d"}, set()):
            expected = []
            for start in range(len(tokens) - 3000 + 1):
                forms = set(tokens[start:start + 3000])
                expected.append(len(forms if dictionary is None else forms & dictionary))
            self.assertEqual(list(_iter_rolling_unique_counts(
                iter(tokens), 3000, dictionary_lexemes=dictionary)), expected)
        with self.assertRaises(ValueError):
            list(_iter_rolling_unique_counts(iter(("a",)), 0))

    def test_random_baseline_exhaustive_independent_oracle(self):
        from fractions import Fraction
        for length in range(7):
            for tokens in itertools.product("abc", repeat=length):
                for size in range(1, length + 2):
                    observed = summarize(tokens, size)["mean_distinct_forms"]
                    actual = _random_baseline(tokens, size, observed)
                    draws = [len(set(tokens[i] for i in indices))
                             for indices in itertools.combinations(range(length), size)]
                    if not draws:
                        self.assertEqual(actual, {"status": "INSUFFICIENT_TOKENS",
                            "expected_distinct_forms": None, "mean_minus_expected_forms": None,
                            "mean_minus_expected_percent": None})
                    else:
                        expected = round(float(Fraction(sum(draws), len(draws))), 6)
                        gap = Fraction(str(observed)) - Fraction(str(expected))
                        self.assertEqual(actual, {"status": "OBSERVED",
                            "expected_distinct_forms": expected,
                            "mean_minus_expected_forms": float(gap),
                            "mean_minus_expected_percent": float(round(100 * gap / Fraction(str(expected)), 6))})

    def test_random_baseline_opt_in_and_missingness(self):
        from unittest.mock import patch
        left, right = "А а А Б б Б", "а б А Б а б"
        with patch("scriptorium.lexical_windows._random_baseline", side_effect=AssertionError):
            original = build_report(left, right, 2)
        enriched = build_report(left, right, 2, include_random_baseline=True)
        baseline = enriched.pop("random_baseline")
        self.assertEqual(enriched, original)
        self.assertEqual(baseline["profile"], "scriptorium-window-random-baseline-v1")
        self.assertEqual(baseline["expectation_profile"], "scriptorium-lexical-rarefaction-v1")
        self.assertEqual(baseline["sample_word_tokens"], 2)
        self.assertEqual(baseline["left"]["expected_distinct_forms"], 1.6)
        self.assertEqual(baseline["right"]["expected_distinct_forms"], 1.6)
        self.assertEqual(baseline["left"]["mean_minus_expected_percent"], -25.0)
        self.assertEqual(baseline["right"]["mean_minus_expected_percent"], 25.0)
        enriched["random_baseline"] = baseline
        markdown = render_markdown(enriched)
        self.assertIn("| Window mean minus expectation (forms) | -0.4 | 0.4 |", markdown)
        self.assertIn("| Window mean minus expectation (%) | -25.0 | 25.0 |", markdown)
        self.assertNotIn("А а А", markdown)
        missing = build_report("", "кот пёс", 2, include_random_baseline=True)["random_baseline"]
        self.assertIsNone(missing["left"]["expected_distinct_forms"])
        self.assertIsNone(missing["left"]["mean_minus_expected_forms"])
        self.assertIsNone(missing["left"]["mean_minus_expected_percent"])
        self.assertEqual(missing["right"]["mean_minus_expected_percent"], 0.0)
        for flag in (1, "yes", None):
            with self.assertRaises(ValueError):
                build_report(left, right, 2, include_random_baseline=flag)
        for tokens, size, mean in ((("a",), 2, 1.0), (("a",), 1, None)):
            with self.assertRaises(ValueError):
                _random_baseline(tokens, size, mean)

    def test_opt_in_population_dispersion(self):
        from statistics import pstdev
        from scriptorium.lexical_windows_html import render_html
        for length in range(7):
            for tokens in itertools.product("abc", repeat=length):
                for size in range(1, length + 2):
                    values = [len(set(tokens[i:i+size])) for i in range(length-size+1)]
                    enriched = summarize(tokens, size, include_dispersion=True)
                    self.assertEqual(enriched.pop("dispersion"), {
                        "sum_squared_distinct_forms": sum(x*x for x in values),
                        "population_sd_distinct_forms": round(pstdev(values), 6) if values else None,
                    })
                    self.assertEqual(enriched, summarize(tokens, size))
        report = build_report("А А А Б Б Б", "А Б А Б А Б", 2,
                              include_dispersion=True, include_random_baseline=True)
        self.assertEqual(report["dispersion_profile"], "scriptorium-window-population-dispersion-v1")
        self.assertEqual(report["left"]["summary"]["dispersion"]["population_sd_distinct_forms"], 0.4)
        self.assertEqual(report["right"]["summary"]["dispersion"]["population_sd_distinct_forms"], 0.0)
        self.assertIn("| Population SD (forms per window) | 0.4 | 0.0 |", render_markdown(report))
        html = render_html(report)
        self.assertIn('<th scope="row">Population SD (forms per window)</th><td>0.4</td><td>0.0</td>', html)
        self.assertIn("not a standard error", html)
        self.assertNotIn("А А А", html)
        self.assertEqual(html.count("</table>"), 1)
        missing = build_report("", "кот пёс", 2, include_dispersion=True)
        self.assertIsNone(missing["left"]["summary"]["dispersion"]["population_sd_distinct_forms"])
        self.assertEqual(missing["right"]["summary"]["dispersion"]["population_sd_distinct_forms"], 0.0)
        self.assertIn("| Population SD (forms per window) | — | 0.0 |", render_markdown(missing))
        self.assertIn("Not measured</td><td>0.0", render_html(missing))
        for flag in (1, None, "yes"):
            with self.assertRaises(ValueError):
                build_report("a", "b", 1, include_dispersion=flag)

    def test_dispersion_single_pass_and_exact_large_integer_moments(self):
        from unittest.mock import patch
        from scriptorium.lexical_windows import _dispersion
        with patch("scriptorium.lexical_windows._iter_rolling_unique_counts",
                   return_value=iter((3, 2, 2, 3))) as stream:
            actual = summarize(("a", "b", "c", "c", "a", "b"), 3, include_dispersion=True)
        stream.assert_called_once_with(("a", "b", "c", "c", "a", "b"), 3)
        self.assertEqual(actual["dispersion"], {
            "sum_squared_distinct_forms": 26, "population_sd_distinct_forms": 0.5,
        })
        n, k = 10**9, 99999
        self.assertEqual(_dispersion(n, n*k+1, n*k*k+2*k+1)["population_sd_distinct_forms"], 0.000032)

    def test_summary_consumes_single_pass_without_materializing_series(self):
        from unittest.mock import patch

        def observations():
            yield from (3, 2, 2, 3)

        with patch("scriptorium.lexical_windows._iter_rolling_unique_counts",
                   return_value=observations()) as stream:
            actual = summarize(("a", "b", "c", "c", "a", "b"), 3)
        stream.assert_called_once_with(("a", "b", "c", "c", "a", "b"), 3)
        self.assertEqual(actual, {
            "window_count": 4,
            "sum_distinct_forms": 10,
            "min_distinct_forms": 2,
            "max_distinct_forms": 3,
            "mean_distinct_forms": 2.5,
            "status": "OBSERVED",
        })

    def test_long_repeated_work_has_bounded_window_aggregate_memory(self):
        import tracemalloc

        # Allocate the input before tracing: measure window aggregation only.
        tokens = ("а", "б") * 100000
        # The old tuple alone requires > 1 MiB for this many windows.
        # Leave generous room for the small counter and interpreter overhead.
        if tracemalloc.is_tracing():
            self.skipTest("requires isolated allocation tracing")
        tracemalloc.start()
        try:
            actual = summarize(tokens, 2)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(actual, {
            "window_count": 199999,
            "sum_distinct_forms": 399998,
            "min_distinct_forms": 2,
            "max_distinct_forms": 2,
            "mean_distinct_forms": 2.0,
            "status": "OBSERVED",
        })
        self.assertLess(peak, 512 * 1024)

    def test_distinct_work_does_not_materialize_whole_vocabulary_for_windows(self):
        import tracemalloc

        # Allocate the distinct input before tracing; a whole-work set alone
        # would exceed 4 MiB, even though each window contains only two forms.
        tokens = tuple(map(str, range(100000)))
        if tracemalloc.is_tracing():
            self.skipTest("requires isolated allocation tracing")
        tracemalloc.start()
        try:
            actual = summarize(tokens, 2)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(actual, {
            "window_count": 99999,
            "sum_distinct_forms": 199998,
            "min_distinct_forms": 2,
            "max_distinct_forms": 2,
            "mean_distinct_forms": 2.0,
            "status": "OBSERVED",
        })
        self.assertLess(peak, 512 * 1024)

    def test_unfiltered_mode_is_not_an_empty_or_missing_dictionary(self):
        from scriptorium.vocabulary import rolling_unique_dictionary_counts, mean_unique_dictionary_words

        tokens = ("a", "b", "a", "c")
        self.assertEqual(summarize(tokens, 2)["sum_distinct_forms"], 6)
        self.assertEqual(rolling_unique_dictionary_counts(tokens, 2, {"a"}), (1, 1, 1))
        self.assertEqual(rolling_unique_dictionary_counts(tokens, 2, set()), (0, 0, 0))
        self.assertEqual(mean_unique_dictionary_words(tokens, 2, set()), 0.0)
        for function in (rolling_unique_dictionary_counts, mean_unique_dictionary_words):
            with self.assertRaises(TypeError):
                function(tokens, 2, None)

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
            with contextlib.redirect_stdout(io.StringIO()) as sd_out:
                self.assertEqual(cli.main(args + ["--dispersion", "--format", "json"]), 0)
            self.assertEqual(json.loads(sd_out.getvalue())["left"]["summary"]["dispersion"]["population_sd_distinct_forms"], 0.4)
            self.assertNotIn(secret, sd_out.getvalue())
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

    def test_private_cli_exact_replay_all_formats(self):
        import contextlib
        import io
        from pathlib import Path
        import tempfile
        from scriptorium import cli

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left.txt", root / "right.txt"
            secret = "редчайшееслово"
            left.write_text((secret + " ") * 3 + "кот кот кот", encoding="utf-8")
            right.write_text((secret + " кот ") * 3, encoding="utf-8")
            for size in (2, 100):
                for flags in ([], ["--random-baseline"], ["--dispersion"],
                              ["--random-baseline", "--dispersion"]):
                    for fmt in ("json", "markdown", "html", "csv"):
                        with self.subTest(size=size, flags=flags, format=fmt):
                            args = ["lexical-windows", str(left), str(right),
                                    "--window-size", str(size), *flags, "--format", fmt]
                            target = root / "saved"
                            self.assertEqual(cli.main(args + ["--output", str(target)]), 0)
                            canonical = target.read_bytes()
                            self.assertNotIn(secret.encode("utf-8"), canonical)
                            with contextlib.redirect_stdout(io.StringIO()) as out, \
                                 contextlib.redirect_stderr(io.StringIO()) as err:
                                self.assertEqual(cli.main(args + ["--check", str(target)]), 0)
                            self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
                            self.assertEqual(target.read_bytes(), canonical)
                            for payload in (canonical[:-1], canonical + b"x",
                                            b"!" + canonical[1:]):
                                target.write_bytes(payload)
                                with contextlib.redirect_stdout(io.StringIO()) as out, \
                                     contextlib.redirect_stderr(io.StringIO()) as err, \
                                     self.assertRaises(SystemExit) as exc:
                                    cli.main(args + ["--check", str(target)])
                                self.assertEqual(exc.exception.code, 2)
                                self.assertEqual(out.getvalue(), "")
                                self.assertNotIn(secret, err.getvalue())
                                self.assertEqual(target.read_bytes(), payload)
                            target.unlink()

    def test_private_cli_replay_refuses_wrong_scope_and_nonregular_files(self):
        import contextlib
        import io
        from pathlib import Path
        import tempfile
        from scriptorium import cli

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left.txt", root / "right.txt"
            left.write_text("кот кот кот", encoding="utf-8")
            right.write_text("кот пёс кот", encoding="utf-8")
            args = ["lexical-windows", str(left), str(right), "--format", "json"]
            target = root / "saved.json"
            self.assertEqual(cli.main(args + ["--window-size", "2", "--output", str(target)]), 0)
            original = target.read_bytes()
            link = root / "link"
            link.symlink_to(target)
            for extra in (
                ["--window-size", "3", "--check", str(target)],
                ["--window-size", "2", "--dispersion", "--check", str(target)],
                ["--window-size", "2", "--check", str(root)],
                ["--window-size", "2", "--check", str(link)],
                ["--window-size", "2", "--check", str(root / "missing")],
                ["--window-size", "2", "--check", str(target), "--output", str(root / "new")],
            ):
                with contextlib.redirect_stdout(io.StringIO()) as out, \
                     contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main(args + extra)
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertEqual(target.read_bytes(), original)
            left.write_text("пёс пёс пёс", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(args + ["--window-size", "2", "--check", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
            self.assertFalse((root / "new").exists())
            self.assertFalse((root / "missing").exists())
