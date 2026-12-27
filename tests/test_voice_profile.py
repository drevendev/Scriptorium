"""Source-bound two-work author rhythm preview: reproducibility and fail-closed gates."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest

from scriptorium import voice_profile as voice

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "assets/evidence-snapshot.json"
DERIVED = ROOT / "assets/voice-preview.json"
SITE = ROOT / "voice/index.html"
WORKFLOW = ROOT / ".github/workflows/pages.yml"
LANDING = ROOT / "index.html"


class AuthorRhythmPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = SNAPSHOT.read_bytes()
        cls.input = json.loads(raw)
        cls.git_sha = voice._git_blob_sha(raw)
        cls.retained = json.loads(DERIVED.read_text(encoding="utf-8"))

    def build(self, snapshot=None):
        return voice.build_preview(self.input if snapshot is None else snapshot,
                                   source_blob_sha1=self.git_sha)

    def test_derived_artifact_matches_exact_source_snapshot(self):
        self.assertEqual(self.build(), self.retained)
        self.assertEqual(self.retained["source_snapshot_git_blob_sha1"], self.git_sha)
        self.assertEqual(len(self.retained["authors"]), 2)
        self.assertEqual([a["word_weight_total"] for a in self.retained["authors"]],
                         [120850, 405487])
        self.assertEqual([a["work_count"] for a in self.retained["authors"]], [2, 2])
        self.assertEqual([len(a["metrics"]) for a in self.retained["authors"]], [8, 8])
        self.assertEqual([w["key"] for a in self.retained["authors"] for w in a["works"]],
                         ["waves", "road", "anna", "resurrection"])
        self.assertEqual(voice.render_json(self.build()), voice.render_json(self.build()))

    def test_scientific_boundary_is_open_and_all_sources_are_russian(self):
        boundary = self.retained["scientific_boundary"]
        self.assertIs(boundary["m2_parity_admissible"], False)
        self.assertEqual(boundary["m2_source_matched"], 0)
        self.assertIs(boundary["m3_accepted"], False)
        self.assertEqual(boundary["cross_validation"], "NOT_RUN")
        self.assertEqual(boundary["uncertainty"], "ONLY_TWO_WORKS_PER_AUTHOR")
        self.assertIs(boundary["source_text_committed"], False)
        self.assertIs(boundary["translation_mixed"], False)
        self.assertEqual(self.retained["aggregation"]["weight"],
                         "scriptorium_measured_word_count_per_work")
        self.assertIs(self.retained["aggregation"]["not_a_pooled_raw_text_analysis"], True)
        self.assertEqual(self.retained["source_metric_profiles"]["metrics"],
                         "scriptorium-metrics-v4")
        self.assertNotIn("wikitext", DERIVED.read_text(encoding="utf-8").lower())
        self.assertNotIn("literary_text", DERIVED.read_text(encoding="utf-8").lower())
        for author in self.retained["authors"]:
            self.assertEqual(len({w["source_sha256"] for w in author["works"]}), 2)
            for work in author["works"]:
                self.assertGreaterEqual(work["characters_including_spaces"], 300_000)
                self.assertEqual(len(work["source_sha256"]), 64)
                self.assertIn("/blob/master/", work["evidence_url"])

    def test_means_are_word_weighted_not_simple_work_averages(self):
        grin, tolstoy = self.retained["authors"]
        g_dialogue = next(m for m in grin["metrics"] if m["id"] == "fantlab.dialogue.share_percent")
        t_dialogue = next(m for m in tolstoy["metrics"] if m["id"] == "fantlab.dialogue.share_percent")
        self.assertAlmostEqual(g_dialogue["weighted_mean"], 40.963139, places=5)
        self.assertAlmostEqual(g_dialogue["weighted_population_stddev"], 4.697026, places=5)
        self.assertAlmostEqual(t_dialogue["weighted_mean"], 33.245748, places=5)
        self.assertGreater(g_dialogue["weighted_mean"], t_dialogue["weighted_mean"])
        self.assertNotEqual(g_dialogue["weighted_mean"],
                            (35.88986183443132 + 45.31181857828172) / 2)

    def test_negative_rights_source_profiles_and_missing_data(self):
        by_key = {b["key"]: i for i, b in enumerate(self.input["books"])}
        mutations = (
            ("road", lambda b: b.__setitem__("translator", {"name": "unverified"})),
            ("anna", lambda b: b.__setitem__("original_language", "en")),
            ("waves", lambda b: b.__setitem__("source_sha256", "0" * 64)),
            ("resurrection", lambda b: b.__setitem__("edition_id", "different")),
            ("road", lambda b: b["profiles"].__setitem__("metrics", "scriptorium-metrics-v5")),
            ("waves", lambda b: next(m for m in b["metrics"] if m["id"] == "fantlab.general.characters").__setitem__("actual", 299999)),
            ("road", lambda b: next(m for m in b["metrics"] if m["id"] == "fantlab.dialogue.share_percent").__setitem__("actual", None)),
            ("anna", lambda b: next(m for m in b["metrics"] if m["id"] == "fantlab.dialogue.share_percent").__setitem__("actual", 101)),
            ("resurrection", lambda b: b["metrics"].append(deepcopy(b["metrics"][0]))),
        )
        for key, change in mutations:
            with self.subTest(key=key, change=repr(change)):
                corrupt = deepcopy(self.input)
                change(corrupt["books"][by_key[key]])
                with self.assertRaises(ValueError):
                    self.build(corrupt)
        bad = deepcopy(self.input)
        bad["comparability"]["m2_parity_admissible"] = True
        with self.assertRaisesRegex(ValueError, "scientific boundary"):
            self.build(bad)
        with self.assertRaisesRegex(ValueError, "blob identity"):
            voice.build_preview(self.input, source_blob_sha1="not-a-sha")

    def test_per_work_traces_replay_all_32_individual_measurements(self):
        """Each visible per-book value must come from its exact frozen source row."""
        indexed = {book["key"]: book for book in self.input["books"]}
        count = 0
        for author in self.retained["authors"]:
            expected_keys = [work["key"] for work in author["works"]]
            for metric in author["metrics"]:
                rows = metric["per_work"]
                self.assertEqual([row["work_key"] for row in rows], expected_keys)
                for row in rows:
                    source_rows = [entry for entry in indexed[row["work_key"]]["metrics"]
                                   if entry["id"] == metric["id"]]
                    self.assertEqual(len(source_rows), 1)
                    self.assertEqual(source_rows[0]["status"], "measured")
                    self.assertEqual(source_rows[0]["kind"], "candidate")
                    self.assertEqual(row["value"], float(source_rows[0]["actual"]))
                    count += 1
        self.assertEqual(count, 32)
        corrupted = deepcopy(self.retained)
        corrupted["authors"][0]["metrics"][0]["per_work"][0]["value"] += 0.25
        self.assertNotEqual(corrupted, self.build())

    def test_static_reader_visible_accessible_and_matches_derived(self):
        html = SITE.read_text(encoding="utf-8")
        landing = LANDING.read_text(encoding="utf-8")
        self.assertIn('<html lang="ru">', html)
        self.assertIn('href="../assets/voice-preview.json"', html)
        self.assertIn('href="../assets/evidence-snapshot.json"', html)
        self.assertIn('href="../assets/pages-reader.css"', html)
        self.assertIn('tabindex="0" role="region"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn("prefers-reduced-motion", html)
        self.assertIn("M2: 0/5", html)
        self.assertIn("M3: открыт", html)
        self.assertIn('id="holdout" aria-labelledby="holdout-title"', html)
        self.assertIn("Внутренняя стресс-проверка на четырёх книгах дала только 1/4 совпадений", html)
        self.assertIn("независимой внешней проверки и доверительных интервалов нет", html)
        self.assertNotIn('<script', html)
        self.assertEqual(html.count('class="metric-card"'), 4)
        # Two legacy eight-metric tables must stay complete; later evidence tables
        # elsewhere on the page must not invalidate the original preview contract.
        for section_id in ("data", "works"):
            with self.subTest(section=section_id):
                marker = f'<section class="voice-section" id="{section_id}"'
                self.assertEqual(html.count(marker), 1)
                section = html.split(marker, 1)[1].split("</section>", 1)[0]
                self.assertEqual(section.count('<tr><th scope="row">'), 8)
        self.assertIn('id="works" aria-labelledby="works-title"', html)
        self.assertIn('scope="colgroup"', html)
        for idx, metric in enumerate(self.retained["authors"][0]["metrics"]):
            other = self.retained["authors"][1]["metrics"][idx]
            expected_row = ('<tr><th scope="row">' + metric["label"] + '</th><td>'
                            + metric["unit"] + '</td>'
                            + ''.join(f'<td>{row["value"]:.6f}</td>'
                                      for row in metric["per_work"] + other["per_work"])
                            + '</tr>')
            self.assertIn(expected_row, html)
        self.assertIn('href="./voice/"', landing)
        for author in self.retained["authors"]:
            self.assertIn(author["display_name"], html)
            for work in author["works"]:
                self.assertIn(work["source_sha256"], html)
            for row in author["metrics"]:
                self.assertIn(f"<td>{row['weighted_mean']:.6f}</td>", html)
                self.assertIn(f"<td>{row['weighted_population_stddev']:.6f}</td>", html)

    def test_preview_artifact_stages_both_local_dependencies(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for path in ("voice/index.html", "assets/voice-preview.json"):
            self.assertIn("cp " + path + " build/branch-root-preview/" + path, workflow)
            self.assertIn("test -s build/branch-root-preview/" + path, workflow)
        self.assertIn('"voice/**"', workflow)
        self.assertIn("python -m scriptorium.voice_profile --check assets/voice-preview.json", workflow)

    def test_cli_rechecks_committed_snapshot(self):
        self.assertEqual(voice.main([
            "--snapshot", str(SNAPSHOT), "--check", str(DERIVED)]), 0)

    def test_optional_dostoevsky_pair_is_independent_and_source_bound(self):
        expanded = voice.build_preview(self.input, source_blob_sha1=self.git_sha,
                                       include_dostoevsky=True)
        self.assertEqual(expanded["schema_version"], voice.EXTENDED_VERSION)
        self.assertEqual(self.build(), self.retained)
        self.assertEqual([a["author_id"] for a in expanded["authors"]],
                         ["grin", "tolstoy", "dostoevsky"])
        author = expanded["authors"][-1]
        self.assertEqual([w["key"] for w in author["works"]],
                         ["karamazov", "humiliated"])
        self.assertEqual([w["characters_including_spaces"] for w in author["works"]],
                         [1810351, 713925])
        self.assertEqual(author["word_weight_total"], 292095 + 118157)
        self.assertEqual(len(author["metrics"]), 8)
        indexed = {book["key"]: book for book in self.input["books"]}
        for metric in author["metrics"]:
            source_values = [next(row["actual"] for row in indexed[obs["work_key"]]["metrics"]
                                  if row["id"] == metric["id"]) for obs in metric["per_work"]]
            self.assertEqual([row["value"] for row in metric["per_work"]], source_values)
            expected = (292095 * source_values[0] + 118157 * source_values[1]) / 410252
            self.assertAlmostEqual(metric["weighted_mean"], expected, places=6)
        self.assertEqual(expanded["scientific_boundary"], self.retained["scientific_boundary"])
        self.assertIn("ритм трёх авторов", voice.render_markdown(expanded))
        self.assertIn("Униженные и оскорбленные", voice.render_markdown(expanded))

    def test_corrected_preview_excludes_mixed_group_and_replays_32_values(self):
        raw = SNAPSHOT.read_bytes()
        corrected = voice.build_corrected_preview(raw)
        self.assertEqual(corrected["schema_version"], voice.CORRECTED_VERSION)
        self.assertEqual(corrected["source_snapshot_git_blob_sha1"], self.git_sha)
        from scriptorium.reader_profile_snapshot import correct_snapshot
        self.assertEqual(corrected["corrected_snapshot_git_blob_sha1"],
                         voice._git_blob_sha(correct_snapshot(raw)))
        self.assertEqual([a["author_id"] for a in corrected["authors"]], ["grin", "dostoevsky"])
        historical = voice.build_preview(self.input, source_blob_sha1=self.git_sha,
                                         include_dostoevsky=True)
        self.assertEqual(corrected["authors"], [historical["authors"][0], historical["authors"][2]])
        self.assertEqual(corrected["scientific_boundary"], historical["scientific_boundary"])
        self.assertEqual(corrected["source_metric_profiles"], historical["source_metric_profiles"])
        excluded, = corrected["excluded_author_groups"]
        self.assertEqual(excluded["reason"], "MIXED_MEASUREMENT_PROFILES")
        self.assertEqual([w["key"] for w in excluded["works"]], ["anna", "resurrection"])
        self.assertEqual([w["profiles"]["punctuation"] for w in excluded["works"]],
                         ["scriptorium-punctuation-v1", "scriptorium-punctuation-v2"])
        self.assertIn("Лев Толстой исключён", voice.render_markdown(corrected))
        self.assertEqual(self.build(), self.retained)
        self.assertEqual(voice.render_json(corrected),
                         voice.render_json(voice.build_corrected_preview(raw)))
        for corrupt in (raw + b" ", raw.replace(b"scriptorium-metrics-v4",
                                                b"scriptorium-metrics-v3", 1)):
            with self.assertRaisesRegex(ValueError, "unrecognized historical voice snapshot"):
                voice.build_corrected_preview(corrupt)

    def test_corrected_preview_public_table_and_cli(self):
        from tempfile import TemporaryDirectory
        corrected = voice.build_corrected_preview(SNAPSHOT.read_bytes())
        html = SITE.read_text(encoding="utf-8")
        section = html.split('id="corrected-voice"', 1)[1].split("</section>", 1)[0]
        self.assertIn("metrics-v3 / punctuation-v1", section)
        self.assertIn("metrics-v4 / punctuation-v2", section)
        self.assertIn("группа Толстого исключена", section)
        self.assertEqual(section.count('<tr><th scope="row">'), 8)
        for left, right in zip(*(a["metrics"] for a in corrected["authors"])):
            cells = "".join(f"<td>{a[field]:.6f}</td>" for a in (left, right)
                            for field in ("weighted_mean", "weighted_population_stddev"))
            self.assertIn('<tr><th scope="row">' + left["label"] + "</th><td>"
                          + left["unit"] + "</td>" + cells + "</tr>", section)
        with TemporaryDirectory() as directory:
            output = Path(directory) / "voice-v3.json"
            self.assertEqual(voice.main(["--snapshot", str(SNAPSHOT), "--corrected-profiles",
                                         "--output", str(output)]), 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), corrected)
            self.assertEqual(voice.main(["--snapshot", str(SNAPSHOT), "--corrected-profiles",
                                         "--check", str(output)]), 0)
        for option in ("--holdout", "--ablate", "--include-dostoevsky"):
            with self.assertRaises(SystemExit) as exc:
                voice.main(["--corrected-profiles", option])
            self.assertEqual(exc.exception.code, 2)

    def test_current_preview_restores_tolstoy_with_reviewed_receipt(self):
        from scriptorium.reader_current_snapshot import RECEIPT_PATH, RECEIPT_BLOB, refresh_anna_snapshot
        raw = SNAPSHOT.read_bytes()
        receipt = (ROOT / RECEIPT_PATH).read_bytes()
        current = voice.build_current_preview(raw, receipt)
        historical = voice.build_preview(self.input, source_blob_sha1=self.git_sha,
                                         include_dostoevsky=True)
        self.assertEqual(current["schema_version"], voice.CURRENT_VERSION)
        self.assertEqual(current["source_snapshot_git_blob_sha1"], self.git_sha)
        self.assertEqual(current["current_snapshot_git_blob_sha1"],
                         voice._git_blob_sha(refresh_anna_snapshot(raw, receipt)))
        self.assertEqual(current["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
        self.assertEqual(current["excluded_author_groups"], [])
        self.assertEqual(current["scientific_boundary"], historical["scientific_boundary"])
        self.assertEqual(current["source_metric_profiles"], historical["source_metric_profiles"])
        self.assertEqual([a["author_id"] for a in current["authors"]],
                         ["grin", "tolstoy", "dostoevsky"])
        self.assertEqual(current["authors"][0], historical["authors"][0])
        self.assertEqual(current["authors"][2], historical["authors"][2])
        tolstoy = current["authors"][1]
        self.assertEqual(tolstoy["word_weight_total"], 405487)
        dash, = (m for m in tolstoy["metrics"] if m["id"] == "fantlab.punctuation.dash.per_1000_words")
        self.assertEqual(dash["per_work"][0]["value"], 40.59281699448318)
        self.assertEqual(dash["weighted_mean"], 40.055538)
        self.assertEqual(dash["weighted_population_stddev"], 0.755769)
        for actual, previous in zip(tolstoy["metrics"], historical["authors"][1]["metrics"]):
            if actual["id"] != dash["id"]:
                self.assertEqual(actual, previous)
        self.assertEqual(tolstoy["works"][0]["evidence_url"], current["anna_current_receipt_url"])
        self.assertIn("Лев Толстой возвращён", voice.render_markdown(current))
        self.assertNotIn("Лев Толстой исключён", voice.render_markdown(current))
        self.assertEqual(self.build(), self.retained)
        for bad_raw, bad_receipt in ((raw + b" ", receipt), (raw, receipt + b" ")):
            with self.assertRaises(ValueError):
                voice.build_current_preview(bad_raw, bad_receipt)

    def test_current_preview_cli_replay_and_refusals(self):
        from tempfile import TemporaryDirectory
        from scriptorium.reader_current_snapshot import RECEIPT_PATH
        args = ["--current-anna-receipt", str(ROOT / RECEIPT_PATH)]
        with TemporaryDirectory() as directory:
            output = Path(directory) / "voice-v4.json"
            self.assertEqual(voice.main(args + ["--output", str(output)]), 0)
            original = output.read_bytes()
            self.assertEqual(json.loads(original)["schema_version"], voice.CURRENT_VERSION)
            self.assertEqual(voice.main(args + ["--check", str(output)]), 0)
            with self.assertRaises(SystemExit):
                voice.main(args + ["--output", str(output)])
            self.assertEqual(output.read_bytes(), original)
            for option in ("--corrected-profiles", "--include-dostoevsky", "--ablate"):
                with self.assertRaises(SystemExit) as exc:
                    voice.main(args + [option])
                self.assertEqual(exc.exception.code, 2)
            bad = Path(directory) / "invalid.json"
            bad.write_bytes(b"{}")
            with self.assertRaises(SystemExit) as exc:
                voice.main(["--current-anna-receipt", str(bad), "--check", str(output)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), original)

    def test_current_html_contains_all_observations_and_preserves_create_only(self):
        from tempfile import TemporaryDirectory
        from html import escape
        from scriptorium.reader_current_snapshot import RECEIPT_PATH
        from scriptorium.voice_profile_html import render_current_html
        receipt = ROOT / RECEIPT_PATH
        current = voice.build_current_preview(SNAPSHOT.read_bytes(), receipt.read_bytes())
        html = render_current_html(current)
        self.assertEqual(html, render_current_html(current))
        # The public branch-root projection must be exactly the reviewed renderer output.
        self.assertEqual((ROOT / "voice/current.html").read_bytes(), html.encode("utf-8"))
        self.assertEqual(html.count('<th scope="row">'), 32)
        self.assertEqual(html.count('tabindex="0" role="region"'), 4)
        self.assertIn('lang="ru"', html)
        self.assertIn('M2: 0/5, M3: открыт', html)
        self.assertIn('NOT_RUN', html)
        self.assertNotIn('<script', html)
        self.assertNotIn('<link', html)
        self.assertNotIn('<img', html)
        for field in ("source_snapshot_git_blob_sha1", "current_snapshot_git_blob_sha1",
                      "anna_current_receipt_git_blob_sha1"):
            self.assertIn(current[field], html)
        for author in current["authors"]:
            section = html.split(f'<section aria-labelledby="{author["author_id"]}">', 1)[1].split("</section>", 1)[0]
            self.assertIn(escape(author["display_name"]), section)
            for work in author["works"]:
                self.assertIn(escape(work["title"]), section)
                self.assertIn(work["source_sha256"], section)
            for metric in author["metrics"]:
                cells = [f'<td>{obs["value"]:.6f}</td>' for obs in metric["per_work"]]
                cells += [f'<td>{metric[field]:.6f}</td>' for field in
                          ("weighted_mean", "weighted_population_stddev")]
                self.assertIn("".join(cells), section)
        corrupt = deepcopy(current)
        corrupt["scientific_boundary"]["m3_accepted"] = True
        with self.assertRaises(ValueError):
            render_current_html(corrupt)
        escaped = deepcopy(current)
        escaped["authors"][0]["works"][0]["title"] = '<script>alert(1)</script>'
        self.assertNotIn('<script', render_current_html(escaped))
        with TemporaryDirectory() as directory:
            output = Path(directory) / "voice-v4.html"
            args = ["--current-anna-receipt", str(receipt), "--format", "html"]
            self.assertEqual(voice.main(args + ["--output", str(output)]), 0)
            original = output.read_bytes()
            self.assertEqual(original.decode("utf-8"), html)
            for wrong in (args + ["--output", str(output)],
                          args + ["--check", str(output)],
                          ["--format", "html"],
                          ["--corrected-profiles", "--format", "html"]):
                with self.assertRaises(SystemExit) as exc:
                    voice.main(wrong)
                self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), original)

    def test_bundled_current_voice_matches_explicit_receipt(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from scriptorium.reader_current_snapshot import RECEIPT_PATH

        explicit = ["--current-anna-receipt", str(ROOT / RECEIPT_PATH)]
        bundled = ["--bundled-current"]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for fmt in ("json", "markdown", "html"):
                with self.subTest(format=fmt):
                    left, right = root / (fmt + "-bundled"), root / (fmt + "-explicit")
                    with redirect_stdout(StringIO()):
                        self.assertEqual(voice.main(bundled + ["--format", fmt, "--output", str(left)]), 0)
                        self.assertEqual(voice.main(explicit + ["--format", fmt, "--output", str(right)]), 0)
                    self.assertEqual(left.read_bytes(), right.read_bytes())
            with redirect_stdout(StringIO()) as checked:
                self.assertEqual(voice.main(bundled + ["--check", str(root / "json-bundled")]), 0)
            self.assertIn("authors=3; editions=6; fields=24", checked.getvalue())
            target = root / "refused"
            for flags in (explicit, ["--corrected-profiles"], ["--include-dostoevsky"],
                          ["--holdout", "--format", "html"], ["--ablate"], ["--format", "csv"]):
                with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                    voice.main(bundled + flags + ["--output", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertFalse(target.exists())
            with patch("scriptorium.reader_current_snapshot.packaged_anna_receipt",
                       side_effect=ValueError("bundled current Anna receipt identity mismatch")):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                    voice.main(bundled + ["--output", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertFalse(target.exists())

    def test_current_profile_holdout_replays_six_folds(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from tempfile import TemporaryDirectory
        from scriptorium import voice_holdout
        from scriptorium.reader_current_snapshot import RECEIPT_PATH, RECEIPT_BLOB

        raw, receipt = SNAPSHOT.read_bytes(), (ROOT / RECEIPT_PATH).read_bytes()
        historical = voice_holdout.build_holdout(voice.build_preview(
            self.input, source_blob_sha1=self.git_sha, include_dostoevsky=True))
        current = voice_holdout.build_current_holdout(raw, receipt)
        self.assertEqual(current["schema_version"], voice_holdout.CURRENT_VERSION)
        self.assertEqual(current["source_preview_version"], voice.CURRENT_VERSION)
        self.assertEqual(current["anna_current_receipt_git_blob_sha1"], RECEIPT_BLOB)
        self.assertEqual(current["current_snapshot_git_blob_sha1"],
                         voice.build_current_preview(raw, receipt)["current_snapshot_git_blob_sha1"])
        self.assertEqual(current["summary"], historical["summary"])
        self.assertEqual(current["summary"]["nearer_to_labelled_author"], 2)
        self.assertEqual(current["summary"]["nearer_to_other_author"], 4)
        self.assertEqual(current["summary"]["ties"], 0)
        expected = [(0.224762, 0.103539, 0.193246), (0.224762, 0.215923, 0.202832),
                    (0.124570, 0.164560, 0.144523), (0.212003, 0.164560, 0.294648),
                    (0.209207, 0.209186, 0.262534), (0.302948, 0.343446, 0.262534)]
        for fold, values in zip(current["folds"], expected, strict=True):
            self.assertEqual(tuple(fold["relative_distances"][a] for a in
                                   ("grin", "tolstoy", "dostoevsky")), values)
            self.assertNotIn(fold["held_out_work_key"],
                             sum(fold["training_work_keys"].values(), []))
        self.assertEqual(historical["folds"][4]["nearest_author_id"], "grin")
        self.assertEqual(current["folds"][4]["nearest_author_id"], "tolstoy")
        self.assertFalse(current["scientific_boundary"]["m3_accepted"])
        for bad_raw, bad_receipt in ((raw + b" ", receipt), (raw, receipt + b" ")):
            with self.assertRaises(ValueError):
                voice_holdout.build_current_holdout(bad_raw, bad_receipt)
        with self.assertRaises(ValueError):
            voice_holdout.build_holdout(voice.build_current_preview(raw, receipt))
        modified = deepcopy(current)
        modified["anna_current_receipt_git_blob_sha1"] = "0" * 40
        with self.assertRaises(ValueError):
            voice_holdout.render_markdown(modified)

        with TemporaryDirectory() as directory:
            target = Path(directory) / "holdout.json"
            bundled = ["--bundled-current", "--holdout"]
            explicit = ["--current-anna-receipt", str(ROOT / RECEIPT_PATH), "--holdout"]
            for fmt in ("json", "markdown"):
                results = []
                for flags in (bundled, explicit):
                    with redirect_stdout(output := StringIO()):
                        self.assertEqual(voice.main(flags + ["--format", fmt]), 0)
                    results.append(output.getvalue())
                self.assertEqual(*results)
                if fmt == "json":
                    self.assertEqual(json.loads(results[0]), current)
                else:
                    self.assertIn(RECEIPT_BLOB, results[0])
            with redirect_stdout(StringIO()):
                self.assertEqual(voice.main(bundled + ["--output", str(target)]), 0)
            original = target.read_bytes()
            for flags in (["--output", str(target)], ["--check", str(target)],
                          ["--format", "csv"], ["--format", "html"]):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                    voice.main(bundled + flags)
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), original)

    def test_optional_dostoevsky_pair_fails_closed(self):
        keys = {book["key"]: i for i, book in enumerate(self.input["books"])}
        cases = (
            ("karamazov", lambda b: b.__setitem__("source_sha256", "0" * 64)),
            ("humiliated", lambda b: b.__setitem__("edition_id", "unidentified")),
            ("humiliated", lambda b: b.__setitem__("translator", {"name": "fake"})),
            ("karamazov", lambda b: next(m for m in b["metrics"]
              if m["id"] == "fantlab.dialogue.share_percent").__setitem__("status", "not_run")),
        )
        for key, change in cases:
            with self.subTest(key=key, mutation=repr(change)):
                modified = deepcopy(self.input)
                change(modified["books"][keys[key]])
                with self.assertRaises(ValueError):
                    voice.build_preview(modified, source_blob_sha1=self.git_sha,
                                        include_dostoevsky=True)
        missing = deepcopy(self.input)
        missing["books"] = [b for b in missing["books"] if b["key"] != "humiliated"]
        with self.assertRaisesRegex(ValueError, "incomplete frozen"):
            voice.build_preview(missing, source_blob_sha1=self.git_sha,
                                include_dostoevsky=True)
        self.assertEqual(voice.build_preview(missing, source_blob_sha1=self.git_sha),
                         self.retained)
        with self.assertRaises(ValueError):
            voice.build_preview(self.input, source_blob_sha1=self.git_sha,
                                include_dostoevsky="yes")


if __name__ == "__main__":
    unittest.main()
