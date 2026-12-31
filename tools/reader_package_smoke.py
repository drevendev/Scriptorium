"""Run with the installed wheel, outside the checkout; no manuscript is retained."""
import csv
import hashlib
import io
import json
from importlib.metadata import version
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib


def main():
    repo = Path(sys.argv[1]).resolve()
    import scriptorium
    package = Path(scriptorium.__file__).resolve()
    assert not package.is_relative_to(repo), "smoke test imported checkout instead of installed wheel"
    for name in ("analyze_deterministic_metrics", "analyze_pos_metrics", "normalize_text", "word_tokens"):
        assert callable(getattr(scriptorium, name)), f"public API missing: {name}"
    def run(*args):
        return subprocess.run([sys.executable, "-I", "-m", "scriptorium", *map(str, args)],
                              check=True, capture_output=True, text=True, timeout=60)
    declared_version = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert version("scriptorium-reader") == declared_version, "installed wheel disagrees with project version"
    assert run("--version").stdout == f"Scriptorium Reader {declared_version}; inferred/extension preview, not FantLab parity\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "private.txt"
        raw = "Кот идёт. Пёс спит!\n— Да? — спросил он.".encode("utf-8")
        source.write_bytes(raw)
        for kind in ("json", "html", "csv"):
            run("analyze", source, "--format", kind, "--output", root / f"report.{kind}")
            assert "Кот идёт" not in (root / f"report.{kind}").read_text(encoding="utf-8")
        data = json.loads((root / "report.json").read_text(encoding="utf-8"))
        assert len(data["metrics"]) == 29
        assert data["source"]["raw_sha256"] == hashlib.sha256(raw).hexdigest()
        assert len(list(csv.DictReader(io.StringIO((root / "report.csv").read_text(encoding="utf-8"))))) == 29

        # The default punctuation command must not inspect cwd, even when it
        # contains a misleading partial checkout. Compare exact output bytes.
        gap_root = root / "punctuation-isolated"
        gap_root.mkdir()
        (gap_root / "assets").mkdir()
        (gap_root / "assets/anna-current-profile-diagnostic.json").write_bytes(b"not evidence")
        gap_command = [sys.executable, "-I", "-m", "scriptorium", "punctuation-gap"]
        for scope, work_count in (((), 3), (("--extended",), 6), (("--hyperboloid",), 1)):
            for fmt in ("json", "markdown", "html"):
                bundled = subprocess.run(gap_command + [*scope, "--format", fmt],
                                         cwd=gap_root, check=True, capture_output=True, timeout=60)
                checkout = subprocess.run(gap_command + [*scope, "--root", str(repo), "--format", fmt],
                                          cwd=gap_root, check=True, capture_output=True, timeout=60)
                assert bundled.stdout == checkout.stdout and bundled.stdout
                assert not bundled.stderr and not checkout.stderr
                if fmt == "json":
                    result = json.loads(bundled.stdout)
                    assert len(result["works"]) == work_count
                    assert result["fantlab_input_identity"] == "UNKNOWN"
                    assert not result["corpus_admission"] and result["m2_source_matched_pass_count"] == 0
                    if scope == ("--extended",):
                        assert bundled.stdout == (repo / "assets/punctuation-gap.json").read_bytes()
                    if scope == ("--hyperboloid",):
                        assert result["summary"] == {"NARROWER": 9, "WIDER": 3, "UNCHANGED": 2}
                if fmt == "html":
                    assert bundled.stdout.count(b'<th scope="row">') == 14 * work_count
                target = gap_root / f"report-{work_count}.{fmt}"
                subprocess.run(gap_command + [*scope, "--format", fmt, "--output", str(target)],
                               cwd=gap_root, check=True, capture_output=True, timeout=60)
                assert target.read_bytes() == bundled.stdout
        refused = subprocess.run(gap_command + ["--root", str(gap_root), "--format", "json"],
                                 cwd=gap_root, capture_output=True, timeout=60)
        assert refused.returncode == 2 and not refused.stdout
        print("Installed punctuation gap PASS: nine byte-exact modes, nine file exports and explicit-root refusal")

        assert "cohort-weighting" in run("--help").stdout
        for kind in ("json", "html"):
            named, legacy = root / f"cohort.{kind}", root / f"cohort-legacy.{kind}"
            run("cohort-weighting", "--format", kind, "--output", named)
            subprocess.run([sys.executable, "-I", "-m", "scriptorium.cohort_sensitivity",
                            "--snapshot", str(repo / "scriptorium/data/evidence-snapshot.json"),
                            "--format", kind, "--output", str(legacy)],
                           check=True, capture_output=True, timeout=60)
            assert named.read_bytes() == legacy.read_bytes()
        cohort = json.loads((root / "cohort.json").read_text(encoding="utf-8"))
        assert len(cohort["works"]) == 8 and len(cohort["metrics"]) == 5
        assert not cohort["scientific_boundary"]["public_release_ready"]
        assert (root / "cohort.html").read_bytes().count(b'<th scope="row">') == 105

        # Reuse the canonical synthetic curation fixture, not a second taxonomy.
        # The subprocesses below receive only ordinary files in the temp directory.
        from copy import deepcopy
        import runpy
        from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot
        from scriptorium.reader_current_snapshot import RECEIPT_PATH

        fixture = runpy.run_path(str(repo / "tests/test_tag_profile_real_snapshot.py"))
        _, _, curation = fixture["inputs"]()
        receipt = root / "anna-replay.json"
        receipt.write_bytes((repo / RECEIPT_PATH).read_bytes())
        # Current author profiles must use the installed bundle from outside the checkout.
        voice_report = root / "voice-v4.json"
        voice_command = [sys.executable, "-I", "-m", "scriptorium", "voice",
                         "--current-anna-receipt", str(receipt)]
        subprocess.run(voice_command + ["--output", str(voice_report)], cwd=root,
                       check=True, capture_output=True, timeout=60)
        current_voice = json.loads(voice_report.read_bytes())
        assert current_voice["schema_version"] == "scriptorium-author-rhythm-preview-v4"
        assert [a["author_id"] for a in current_voice["authors"]] == ["grin", "tolstoy", "dostoevsky"]
        assert not current_voice["scientific_boundary"]["m3_accepted"]
        subprocess.run(voice_command + ["--check", str(voice_report)], cwd=root,
                       check=True, capture_output=True, timeout=60)
        voice_markdown = subprocess.run(voice_command + ["--format", "markdown"], cwd=root,
                                        check=True, capture_output=True, timeout=60)
        assert "40.055538" in voice_markdown.stdout.decode("utf-8")
        voice_html = root / "voice-v4.html"
        subprocess.run(voice_command + ["--format", "html", "--output", str(voice_html)],
                       cwd=root, check=True, capture_output=True, timeout=60)
        html = voice_html.read_text(encoding="utf-8")
        assert html.count('<th scope="row">') == 32
        assert html.count('tabindex="0" role="region"') == 4
        assert "40.055538" in html and "0.755769" in html
        assert "<script" not in html
        print("Installed current author preview PASS: six works, JSON replay, Markdown and HTML")
        for fmt in ("json", "markdown"):
            explicit_holdout = subprocess.run(voice_command + ["--holdout", "--format", fmt],
                                               cwd=root, check=True, capture_output=True, timeout=60)
            bundled_holdout = subprocess.run([sys.executable, "-I", "-m", "scriptorium", "voice",
                                              "--bundled-current", "--holdout", "--format", fmt],
                                             cwd=root, check=True, capture_output=True, timeout=60)
            assert explicit_holdout.stdout == bundled_holdout.stdout
            if fmt == "json":
                result = json.loads(bundled_holdout.stdout)
                assert result["schema_version"] == "scriptorium-author-rhythm-holdout-v3"
                assert result["summary"]["nearer_to_labelled_author"] == 2
                assert result["folds"][4]["nearest_author_id"] == "tolstoy"
        print("Installed current author holdout PASS: six folds, JSON/Markdown bundled equivalence")
        snapshot, curator = root / "tag-snapshot.json", root / "tag-curation.json"
        # Verify the exact current snapshot from the installed module, with no checkout as cwd.
        for variant, flags in (("historical", []), ("expanded", ["--expanded-beketova"])):
            snapshot_file = root / f"current-snapshot-{variant}.json"
            command = [sys.executable, "-I", "-m", "scriptorium.reader_current_snapshot",
                       "--receipt", str(receipt), *flags]
            subprocess.run(command + ["--output", str(snapshot_file)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            original = snapshot_file.read_bytes()
            subprocess.run(command + ["--check", str(snapshot_file)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            assert snapshot_file.read_bytes() == original
            changed = original + b" "
            snapshot_file.write_bytes(changed)
            refused = subprocess.run(command + ["--check", str(snapshot_file)], cwd=root,
                                     capture_output=True, timeout=60)
            assert refused.returncode == 2 and snapshot_file.read_bytes() == changed
            bundled_file = root / f"bundled-current-snapshot-{variant}.json"
            bundled = [sys.executable, "-I", "-m", "scriptorium.reader_current_snapshot",
                       "--bundled-current", *flags]
            subprocess.run(bundled + ["--output", str(bundled_file)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            assert bundled_file.read_bytes() == original
            subprocess.run(bundled + ["--check", str(bundled_file)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            conflict = subprocess.run(bundled + ["--receipt", str(receipt), "--check", str(bundled_file)],
                                      cwd=root, capture_output=True, timeout=60)
            assert conflict.returncode == 2 and bundled_file.read_bytes() == original
        print("Installed current snapshot verification PASS: both variants, bundled equivalence and exact-byte refusals")

        from scriptorium.reader_profile_correction import LEGACY, EXPANDED
        for variant, path in (("historical", LEGACY), ("expanded", EXPANDED)):
            local_csv = root / f"historical-{variant}.csv"
            local_csv.write_bytes((repo / path).read_bytes())
            expected_csv = root / f"explicit-current-{variant}.csv"
            bundled_csv = root / f"bundled-current-{variant}.csv"
            prefix = [sys.executable, "-I", "-m", "scriptorium.reader_current_catalog",
                      "--catalog", str(local_csv)]
            subprocess.run(prefix + ["--receipt", str(receipt), "--output", str(expected_csv)],
                           cwd=root, check=True, capture_output=True, timeout=60)
            bundled = prefix + ["--bundled-current"]
            subprocess.run(bundled + ["--output", str(bundled_csv)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            assert bundled_csv.read_bytes() == expected_csv.read_bytes()
            subprocess.run(bundled + ["--check", str(bundled_csv)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            conflict = subprocess.run(bundled + ["--receipt", str(receipt), "--check", str(bundled_csv)],
                                      cwd=root, capture_output=True, timeout=60)
            assert conflict.returncode == 2 and bundled_csv.read_bytes() == expected_csv.read_bytes()
            local_csv.unlink()
            full = root / f"fully-bundled-current-{variant}.csv"
            command = [sys.executable, "-I", "-m", "scriptorium.reader_current_catalog",
                       "--bundled-catalog", variant, "--bundled-current"]
            subprocess.run(command + ["--output", str(full)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            assert full.read_bytes() == expected_csv.read_bytes()
            subprocess.run(command + ["--check", str(full)], cwd=root,
                           check=True, capture_output=True, timeout=60)
            changed = full.read_bytes() + b" "
            full.write_bytes(changed)
            refused = subprocess.run(command + ["--check", str(full)], cwd=root,
                                     capture_output=True, timeout=60)
            assert refused.returncode == 2 and full.read_bytes() == changed
        print("Installed current catalogue PASS: both CSV variants, fully bundled equivalence and exact-byte refusals")

        for variant, flags in (("historical", []), ("expanded", ["--expanded-beketova"])):
            for kind in ("json", "html", "markdown", "csv"):
                target = root / f"current-pair-{variant}.{kind}"
                command = [sys.executable, "-I", "-m", "scriptorium", "measured-pair",
                           "anna", "beketova", *flags, "--current-anna-receipt", str(receipt),
                           "--format", kind]
                subprocess.run(command + ["--output", str(target)], cwd=root,
                               check=True, capture_output=True, timeout=60)
                original = target.read_bytes()
                checked = subprocess.run(command + ["--check", str(target)], cwd=root,
                                         check=True, capture_output=True, timeout=60)
                assert not checked.stdout and target.read_bytes() == original
                changed = original + b" "
                target.write_bytes(changed)
                refused = subprocess.run(command + ["--check", str(target)], cwd=root,
                                         capture_output=True, timeout=60)
                assert refused.returncode == 2 and target.read_bytes() == changed
        print("Installed measured-pair verification PASS: eight current-profile reports, exact-byte refusals")
        from scriptorium.reader_current_snapshot import packaged_anna_receipt
        assert packaged_anna_receipt() == receipt.read_bytes()
        for command, options, formats in (
            ("measured-pair", ("anna", "beketova"), ("json", "csv", "html", "markdown")),
            ("metric-neighbors", ("anna", "--pool-sensitivity"), ("json", "csv", "html", "markdown")),
            ("cohort-weighting", (), ("json", "html")),
        ):
            for kind in formats:
                prefix = [sys.executable, "-I", "-m", "scriptorium", command, *options, "--format", kind]
                bundled = subprocess.run([*prefix, "--bundled-current"], cwd=root,
                                         capture_output=True, check=True, timeout=60)
                explicit = subprocess.run([*prefix, "--current-anna-receipt", str(receipt)], cwd=root,
                                          capture_output=True, check=True, timeout=60)
                assert bundled.stdout and bundled.stdout == explicit.stdout
                assert not bundled.stderr
                refused = subprocess.run([*prefix, "--bundled-current", "--current-anna-receipt",
                                          str(receipt)], cwd=root, capture_output=True, timeout=60)
                assert refused.returncode == 2 and not refused.stdout
        print("Installed bundled current receipt PASS: ten exact report matches and ten conflicts refused")

        assert "--bundled-snapshot" in run("tags", "--help").stdout
        for variant, data in (("historical", packaged_snapshot()),
                              ("expanded", packaged_expanded_snapshot())):
            snapshot.write_bytes(data)
            for mode in ("historical", "corrected", "current"):
                selected = deepcopy(curation)
                if mode == "corrected":
                    selected["editions"] = [c for c in selected["editions"] if c["key"] != "anna"]
                curator.write_text(json.dumps(selected), encoding="utf-8")
                flags = (["--corrected-profiles"] if mode == "corrected" else
                         ["--current-anna-receipt", receipt] if mode == "current" else [])
                report = root / f"tags-{variant}-{mode}.json"
                for kind in ("json", "html", "csv"):
                    explicit = root / f"explicit-{variant}-{mode}.{kind}"
                    bundled = root / f"tags-{variant}-{mode}.{kind}"
                    common = ("--curation", curator, "--format", kind, *flags)
                    run("tags", "--snapshot", snapshot, *common, "--output", explicit)
                    run("tags", "--bundled-snapshot", variant, *common, "--output", bundled)
                    assert explicit.read_bytes() == bundled.read_bytes(), (variant, mode, kind)
                    replay_flags = flags if mode == "current" else []
                    replay = root / f"replay-{variant}-{mode}.{kind}"
                    run("tags", "--report", report, *replay_flags, "--format", kind, "--output", replay)
                    assert replay.read_bytes() == bundled.read_bytes(), (variant, mode, kind, "replay")
                    if mode == "current":
                        installed = root / f"installed-current-{variant}.{kind}"
                        installed_replay = root / f"installed-current-replay-{variant}.{kind}"
                        run("tags", "--bundled-snapshot", variant, "--curation", curator,
                            "--bundled-current", "--format", kind, "--output", installed)
                        run("tags", "--report", report, "--bundled-current",
                            "--format", kind, "--output", installed_replay)
                        assert installed.read_bytes() == installed_replay.read_bytes() == bundled.read_bytes()
                parsed = json.loads(report.read_bytes())
                assert parsed["scientific_boundary"]["public_release_ready"] is False
                assert parsed["scientific_boundary"]["rights_independently_verified"] is False
                assert parsed["scientific_boundary"]["m2_source_matched"] == 0
        print("Installed private tags PASS: 18 byte-identical explicit/bundled exports, 18 saved-report replays, and 12 bundled-current matches; test-only curation")

        assert "lexical-windows" in run("--help").stdout
        left, right = root / "window-left.txt", root / "window-right.txt"
        left.write_text("А А А Б Б Б", encoding="utf-8")
        right.write_text("А Б А Б А Б", encoding="utf-8")
        window_args = ("lexical-windows", left, right, "--window-size", "2")
        windows = json.loads(run(*window_args, "--format", "json").stdout)
        assert windows["left"]["summary"]["mean_distinct_forms"] == 1.2
        assert windows["right"]["summary"]["mean_distinct_forms"] == 2.0
        assert windows["right_minus_left_mean_forms"] == 0.8
        assert not windows["public_release_ready"]
        run(*window_args, "--output", root / "windows.md")
        assert "| Mean forms per window | 1.2 | 2.0 |" in (root / "windows.md").read_text(encoding="utf-8")
        run(*window_args, "--format", "html", "--output", root / "windows.html")
        windows_html = (root / "windows.html").read_text(encoding="utf-8")
        assert windows_html.count("<meter ") == 2 and windows_html.count('scope="row"') == 9
        assert "<td>1.2</td><td>2.0</td>" in windows_html and "+0.8 forms per window" in windows_html
        assert "А А А Б Б Б" not in windows_html and "window-left.txt" not in windows_html
        assert "Corpus admission NOT_VERIFIED" in windows_html
        baseline = json.loads(run(*window_args, "--random-baseline", "--format", "json").stdout)
        sidecar = baseline.pop("random_baseline")
        assert baseline == windows
        assert sidecar["left"]["mean_minus_expected_percent"] == -25.0
        assert sidecar["right"]["mean_minus_expected_percent"] == 25.0
        assert "| Window mean minus expectation (%) | -25.0 | 25.0 |" in run(*window_args, "--random-baseline").stdout
        run(*window_args, "--random-baseline", "--format", "html", "--output", root / "windows-baseline.html")
        assert "<td>-25.0</td><td>25.0</td>" in (root / "windows-baseline.html").read_text(encoding="utf-8")
        dispersed = json.loads(run(*window_args, "--dispersion", "--random-baseline", "--format", "json").stdout)
        assert dispersed.pop("dispersion_profile") == "scriptorium-window-population-dispersion-v1"
        assert dispersed.pop("random_baseline") == sidecar
        assert dispersed["left"]["summary"].pop("dispersion") == {
            "sum_squared_distinct_forms": 8, "population_sd_distinct_forms": 0.4,
        }
        assert dispersed["right"]["summary"].pop("dispersion") == {
            "sum_squared_distinct_forms": 20, "population_sd_distinct_forms": 0.0,
        }
        assert dispersed == windows
        assert "| Population SD (forms per window) | 0.4 | 0.0 |" in run(*window_args, "--dispersion").stdout
        run(*window_args, "--dispersion", "--format", "html", "--output", root / "windows-dispersion.html")
        assert "Population SD (forms per window)</th><td>0.4</td><td>0.0</td>" in (root / "windows-dispersion.html").read_text(encoding="utf-8")
        # Exercise the new installed command, and preserve the original module entry.
        assert "lexical-richness" in run("--help").stdout
        assert "--sample-size" in run("lexical-richness", "--help").stdout
        rich_left, rich_right = root / "rich-left.txt", root / "rich-right.txt"
        rich_left.write_text("PRIVATEWORD PRIVATEWORD", encoding="utf-8")
        rich_right.write_text("OTHERWORD THIRDWORD FOURTHWORD", encoding="utf-8")
        # Compare actual installed frequency-band output without the checkout.
        assert "lexical-frequency" in run("--help").stdout
        frequency = root / "frequency.json"
        run("lexical-frequency", rich_left, rich_right, "--format", "json", "--output", frequency)
        frequency_bytes = frequency.read_bytes()
        frequency_report = json.loads(frequency_bytes)
        assert frequency_report["left"]["bands"][1]["token_share_percent"] == 100
        assert frequency_report["right"]["bands"][0]["type_share_percent"] == 100
        assert not frequency_report["public_release_ready"] and b"PRIVATEWORD" not in frequency_bytes
        run("lexical-frequency", rich_left, rich_right, "--format", "json", "--check", frequency)
        assert frequency.read_bytes() == frequency_bytes
        rich_args = (rich_left, rich_right, "--sample-size", "2", "--sample-size", "3", "--sample-size", "4")
        for kind in ("markdown", "json", "csv", "html"):
            named, legacy = root / f"richness.{kind}", root / f"legacy.{kind}"
            run("lexical-richness", *rich_args, "--format", kind, "--output", named)
            subprocess.run([sys.executable, "-I", "-m", "scriptorium.lexical_richness",
                            *map(str, rich_args), "--format", kind, "--output", str(legacy)],
                           check=True, capture_output=True, timeout=60)
            assert named.read_bytes() == legacy.read_bytes()
            for private in (b"PRIVATEWORD", b"OTHERWORD", b"THIRDWORD", b"FOURTHWORD", b"rich-left.txt", b"rich-right.txt"):
                assert private not in named.read_bytes()
        richness = json.loads((root / "richness.json").read_text(encoding="utf-8"))
        assert richness["rows"][0]["right_minus_left_expected_forms"] == 1
        assert richness["rows"][1]["left_expected_distinct_forms"] is None
        assert richness["rows"][1]["right_expected_distinct_forms"] == 3
        assert richness["rows"][2]["right_minus_left_expected_forms"] is None
        assert not richness["public_release_ready"]
        target = root / "richness.html"
        original = target.read_bytes()
        refused = subprocess.run([sys.executable, "-I", "-m", "scriptorium", "lexical-richness",
                                  *map(str, rich_args), "--format", "html", "--output", str(target)],
                                 capture_output=True, timeout=60)
        assert refused.returncode == 2 and target.read_bytes() == original
        assert original.count(b"<meter ") == 3 and b"Not measured" in original

        # Exercise the installed EPUB-to-lexical path using the same synthetic
        # fixture as source tests. Only temporary local inputs are written.
        from scriptorium.epub import extract_epub
        epub_fixture = runpy.run_path(str(repo / "tests/test_epub.py"))["book"]
        ebook, ebook2 = root / "lexical-left.epub", root / "lexical-right.epub"
        ebook.write_bytes(epub_fixture())
        ebook2.write_bytes(epub_fixture(chapter2=(
            '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
            '<p>Редчайшееслово. Другой мир.</p></body></html>'
        ).encode("utf-8")))
        staged_left, staged_right = root / "lexical-left.txt", root / "lexical-right.txt"
        staged_left.write_bytes(extract_epub(ebook.read_bytes())[0])
        staged_right.write_bytes(extract_epub(ebook2.read_bytes())[0])
        cases = (
            ("distinctives", ("--left-edition", "edition-A", "--right-edition", "edition-B")),
            ("lexical-richness", ("--sample-size", "2", "--sample-size", "100")),
            ("lexical-windows", ("--window-size", "2", "--random-baseline", "--dispersion")),
        )
        def lexical_run(*args):
            return subprocess.run([sys.executable, "-I", "-m", "scriptorium", *map(str, args)],
                                  cwd=root, capture_output=True, timeout=60)

        for command, options in cases:
            for fmt in ("json", "csv", "html", "markdown"):
                expected = lexical_run(command, staged_left, staged_right, *options, "--format", fmt)
                expected.check_returncode()
                assert expected.stdout
                for a, b, lk, rk in (
                    (ebook, ebook2, "epub", "epub"),
                    (ebook, staged_right, "epub", "text"),
                    (staged_left, ebook2, "text", "epub"),
                ):
                    actual = lexical_run(command, a, b, *options, "--format", fmt,
                                         "--left-kind", lk, "--right-kind", rk)
                    actual.check_returncode()
                    assert actual.stdout == expected.stdout, (command, fmt, lk, rk)
                    assert not actual.stderr
                    for private in ("Редчайшееслово", "Первый", "EXCLUDE",
                                    ebook.name, staged_right.name, str(root)):
                        assert private.encode("utf-8") not in actual.stdout
            invalid = root / "invalid.epub"
            invalid.write_bytes(b"not an EPUB")
            for bad_args in (
                (invalid, staged_right, "--left-kind", "epub", "--right-kind", "text"),
                (ebook, staged_right, "--left-kind", "epub"),
            ):
                target = root / (command + "-refused.json")
                refused = lexical_run(command, *bad_args, *options,
                                      "--format", "json", "--output", target)
                assert refused.returncode == 2 and not refused.stdout
                assert not target.exists() and str(root).encode("utf-8") not in refused.stderr
        print("Installed EPUB lexical comparisons PASS: 36 mixed-format equivalence checks and six refusals")
        assert "lexical-pairs" in run("--help").stdout
        run("lexical-pairs", "--root", repo, "--check", repo / "assets/lexical-pairs.csv")
        run("lexical-pairs", "--root", repo, "--format", "markdown", "--output", root / "pairs.md")
        pairs = (root / "pairs.md").read_text(encoding="utf-8")
        assert "M2: 0/5" in pairs and "-7.771349" in pairs and "+0.1330" in pairs
        run("lexical-pairs", "--root", repo, "--format", "html", "--output", root / "pairs.html")
        run("lexical-pairs", "--root", repo, "--format", "html", "--check", root / "pairs.html")
        html = (root / "pairs.html").read_text(encoding="utf-8")
        assert html.count("<meter ") == 6 and "NOT_RETAINED" in html and "M2: 0/5" in html
        run("diagnostic", repo / "benchmarks/fantlab/work270306-wikisource-diagnostic.json",
            "--output", root / "historical.html")
        assert (root / "historical.html").read_text(encoding="utf-8").count('scope="row"') == 28
    # The canonical renderer intentionally confines output to repo/build.
    # Preserve that boundary without changing cwd or the installed import source.
    build_root = repo / "build"
    build_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="reader-smoke-", dir=build_root) as site_tmp:
        site = Path(site_tmp) / "site"
        run("site", "--repo-root", repo, "--output", site)
        assert (site / "works/anna-karenina-full-work-diagnostic/index.html").is_file()
        assert "anna-karenina-full-work-diagnostic" in (site / "index.html").read_text(encoding="utf-8")
    print("Installed Reader smoke PASS: public API, 29 metrics, JSON/HTML/CSV, historical report and canonical site")


if __name__ == "__main__":
    main()
