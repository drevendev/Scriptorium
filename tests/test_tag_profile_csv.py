"""Offline curated tag CSV: real numeric replay, privacy and CLI safety."""
from __future__ import annotations

from copy import deepcopy
import contextlib
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from scriptorium.tag_profile import build_tag_profiles, FEATURES
from scriptorium.tag_profile_csv import render_tag_profiles_csv


def sample():
    books, claims = [], []
    for key, word, comma in (("a", 4.2, 10.0), ("b", 5.2, None)):
        rows = [
            {"id": "fantlab.general.characters", "actual": 350000,
             "status": "measured", "kind": "candidate"},
            {"id": "fantlab.general.mean_word_length_chars", "actual": word,
             "status": "measured", "kind": "candidate"},
            {"id": "fantlab.general.mean_sentence_length_chars", "actual": 50.0,
             "status": "measured", "kind": "candidate"},
            {"id": "fantlab.dialogue.share_percent", "actual": 0.0,
             "status": "measured", "kind": "candidate"},
            {"id": "fantlab.punctuation.comma.per_1000_words", "actual": comma,
             "status": "measured" if comma is not None else "unavailable",
             "kind": "candidate"},
        ]
        books.append({"key": key, "candidate_id": "work-" + key,
                      "edition_id": "edition-" + key, "source_sha256": key * 64,
                      "language": "ru", "translator": None, "text_status": "measured",
                      "profiles": {"metrics": "scriptorium-metrics-v4"}, "metrics": rows})
        claims.append({"key": key, "candidate_id": "work-" + key,
                       "edition_id": "edition-" + key, "source_sha256": key * 64,
                       "language": "ru", "translator": None,
                       "rights": {"basis": "public_domain", "reviewed": True,
                                  "evidence_url": "https://example.org/rights/" + key},
                       "annotations": [{"tag_id": "historical", "authority": "human_curator",
                                        "certainty": "confirmed",
                                        "evidence_url": "https://example.org/tags/" + key}]})
    snapshot = {"schema": "scriptorium-ru-reader-v2", "scientific_claim": "DIAGNOSTIC_ONLY",
                "fantlab_input_identity": "UNKNOWN", "counts": {"m2_source_matched": 0},
                "comparability": {"m2_parity_admissible": False}, "books": books}
    curation = {"schema": "scriptorium-tag-curation-v1", "taxonomy_version": "taxonomy-v1",
                "tags": [{"id": "historical", "label": "Historical fiction"},
                         {"id": "science", "label": "Science"}], "editions": claims}
    return snapshot, curation


def records(value):
    reader = csv.DictReader(StringIO(value))
    assert reader.fieldnames == ["section", "field", "value", "unit"]
    data = {(row["section"], row["field"]): row for row in reader}
    assert len(data) == len(list(csv.DictReader(StringIO(value))))
    return data


class TagProfileCsvTests(unittest.TestCase):
    def report(self):
        s, c = sample()
        return build_tag_profiles(s, c, snapshot_sha256="f" * 64)

    def test_tidy_numeric_units_missing_zero_and_edition_identity(self):
        report = self.report()
        data = records(render_tag_profiles_csv(report))
        self.assertEqual(data["report", "csv_schema"]["value"], "scriptorium-private-tag-csv-v1")
        self.assertEqual(data["report", "source_snapshot_sha256"]["value"], "f" * 64)
        self.assertEqual(data["scientific_boundary", "public_release_ready"]["value"], "false")
        self.assertEqual(data["scientific_boundary", "m2_source_matched"]["value"], "0")
        self.assertEqual(data["source_profile", "metrics"]["value"], "scriptorium-metrics-v4")
        self.assertEqual(data["tag/historical", "confirmed_work_count"]["value"], "2")
        self.assertEqual(data["tag/science", "confirmed_work_count"]["value"], "0")
        word = "metric/historical/fantlab.general.mean_word_length_chars"
        self.assertEqual(data[word, "mean_per_work"]["value"], "4.7")
        self.assertEqual(data[word, "population_stddev_between_works"]["value"], "0.5")
        self.assertEqual(data[word, "mean_per_work"]["unit"], "characters/word")
        self.assertEqual(data[word, "observed_count"]["unit"], "editions")
        zero = "metric/historical/fantlab.dialogue.share_percent"
        self.assertEqual(data[zero, "mean_per_work"]["value"], "0.0")
        self.assertEqual(data[zero, "mean_per_work"]["unit"], "%")
        missing = "metric/historical/fantlab.punctuation.dash.per_1000_words"
        self.assertEqual(data[missing, "mean_per_work"]["value"], "NOT_RUN")
        self.assertEqual(data[missing, "observed_count"]["value"], "0")
        self.assertEqual(data["edition/historical/1", "source_sha256"]["value"], "a" * 64)
        self.assertEqual(data["edition/historical/2", "tag_evidence_url"]["value"],
                         "https://example.org/tags/b")
        # The explicit no_source_text=true publication boundary must remain.
        # Assert absence of actual prose, not the required boundary field name.
        self.assertEqual(data["scientific_boundary", "no_source_text"]["value"], "true")
        self.assertNotIn("PRIVATE MANUSCRIPT", render_tag_profiles_csv(report))

    def test_order_independent_and_spreadsheet_formula_safe(self):
        report = self.report()
        baseline = render_tag_profiles_csv(report)
        reordered = deepcopy(report)
        reordered["tags"].reverse()
        for tag in reordered["tags"]:
            tag["metrics"].reverse()
            tag["works"].reverse()
        self.assertEqual(baseline, render_tag_profiles_csv(reordered))
        report["tags"][0]["label"] = '=SUM(1,2),"sheet"'
        report["tags"][0]["works"][0]["edition_id"] = "@DANGEROUS"
        csv_text = render_tag_profiles_csv(report)
        data = records(csv_text)
        self.assertEqual(data["tag/historical", "label"]["value"], "'=SUM(1,2),\"sheet\"")
        self.assertEqual(data["edition/historical/1", "edition_id"]["value"], "'@DANGEROUS")

    def test_bad_evidence_and_profile_spoofing_are_rejected(self):
        for mutation in (
            lambda r: r["scientific_boundary"].update(public_release_ready=True),
            lambda r: r["tags"][0]["metrics"][0].update(mean_per_work=float("nan")),
            lambda r: r["tags"][0]["works"][0].update(source_text="PRIVATE MANUSCRIPT"),
            lambda r: r.update(source_metric_profiles={"metrics": "=HYPERLINK(1)"}),
            lambda r: r["tags"][0]["metrics"][0].update(missing_count=99),
        ):
            with self.subTest(mutation=mutation):
                report = self.report()
                mutation(report)
                with self.assertRaises(ValueError):
                    render_tag_profiles_csv(report)

    def test_profile_identifiers_are_consistent_across_build_and_replay(self):
        from scriptorium.tag_profile_html import render_tag_profiles_html

        invalid = (
            {"": "v1"}, {"metrics": ""}, {"metrics": "two words"},
            {"metrics": "private\nline"}, {"metrics": "x" * 121},
            {"x" * 121: "v1"}, {"metrics": True}, {1: "v1"},
            {"+1-2": "v1"}, {"-1+2": "v1"}, {"metrics": "=1+2"},
            {"metrics": "/v1"}, {"метрики": "v1"},
        )
        for profiles in invalid:
            with self.subTest(profiles=profiles):
                snapshot, curation = sample()
                for book in snapshot["books"]:
                    book["profiles"] = deepcopy(profiles)
                with self.assertRaisesRegex(ValueError, "profiles"):
                    build_tag_profiles(snapshot, curation, snapshot_sha256="f" * 64)
                report = self.report()
                report["source_metric_profiles"] = profiles
                for render in (render_tag_profiles_html, render_tag_profiles_csv):
                    with self.assertRaisesRegex(ValueError, "profiles"):
                        render(report)

        profiles = {"metrics": "v1.2+build-3", "text/profile": "v1:ru"}
        snapshot, curation = sample()
        for book in snapshot["books"]:
            book["profiles"] = deepcopy(profiles)
        report = build_tag_profiles(snapshot, curation, snapshot_sha256="f" * 64)
        self.assertEqual(report["source_metric_profiles"], profiles)
        render_tag_profiles_html(report)
        rows = records(render_tag_profiles_csv(report))
        for key, value in profiles.items():
            self.assertEqual(rows["source_profile", key]["value"], value)

    def test_cli_invalid_profile_ids_refuse_every_format_before_output(self):
        snapshot, curation = sample()
        for book in snapshot["books"]:
            book["profiles"] = {"+1-2": "v1"}
        report = self.report()
        report["source_metric_profiles"] = {"+1-2": "v1"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap, cur, saved, dest = (root / name for name in
                                      ("snapshot.json", "curation.json", "saved.json", "out"))
            snap.write_text(json.dumps(snapshot), encoding="utf-8")
            cur.write_text(json.dumps(curation), encoding="utf-8")
            saved.write_text(json.dumps(report), encoding="utf-8")
            for args in (["--snapshot", str(snap), "--curation", str(cur)],
                         ["--report", str(saved)]):
                for fmt in ("json", "html", "csv"):
                    with self.subTest(args=args[0], format=fmt), contextlib.redirect_stderr(StringIO()):
                        with self.assertRaises(SystemExit) as err:
                            cli.main(["tags", *args, "--format", fmt, "--output", str(dest)])
                        self.assertEqual(err.exception.code, 2)
                        self.assertFalse(dest.exists())

    def test_cli_csv_is_create_only_and_json_default_stays_unchanged(self):
        snapshot, curation = sample()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap_path, curated_path, dest = (root / name for name in
                                            ("snapshot.json", "curation.json", "private-tags.csv"))
            snap_path.write_text(json.dumps(snapshot), encoding="utf-8")
            curated_path.write_text(json.dumps(curation), encoding="utf-8")
            args = ["tags", "--snapshot", str(snap_path),
                    "--curation", str(curated_path)]
            with contextlib.redirect_stdout(StringIO()) as stdout:
                self.assertEqual(cli.main(args), 0)
            default = json.loads(stdout.getvalue())
            self.assertEqual(default["source_snapshot_sha256"],
                             sha256(snap_path.read_bytes()).hexdigest())
            with contextlib.redirect_stdout(StringIO()):
                self.assertEqual(cli.main(args + ["--format", "csv", "--output", str(dest)]), 0)
            written = dest.read_text(encoding="utf-8")
            self.assertEqual(written, render_tag_profiles_csv(default))
            self.assertEqual(records(written)["tag/historical", "label"]["value"],
                             "Historical fiction")
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.main(args + ["--format", "csv", "--output", str(dest)])
            self.assertEqual(written, dest.read_text(encoding="utf-8"))


    def test_saved_report_replays_all_formats_without_original_inputs(self):
        snapshot, curation = sample()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap, cur, saved = (root / name for name in
                                ("snapshot.json", "curation.json", "saved.json"))
            snap.write_text(json.dumps(snapshot), encoding="utf-8")
            cur.write_text(json.dumps(curation), encoding="utf-8")
            build = ["tags", "--snapshot", str(snap), "--curation", str(cur)]
            expected = {}
            for fmt in ("json", "html", "csv"):
                with contextlib.redirect_stdout(StringIO()) as stdout:
                    self.assertEqual(cli.main(build + ["--format", fmt]), 0)
                expected[fmt] = stdout.getvalue()
            saved.write_text(expected["json"], encoding="utf-8")
            snap.unlink()
            cur.unlink()
            for fmt, value in expected.items():
                with self.subTest(fmt=fmt), contextlib.redirect_stdout(StringIO()) as stdout:
                    self.assertEqual(cli.main(["tags", "--report", str(saved), "--format", fmt]), 0)
                    self.assertEqual(stdout.getvalue(), value)
            dest = root / "replayed.html"
            args = ["tags", "--report", str(saved), "--format", "html", "--output", str(dest)]
            self.assertEqual(cli.main(args), 0)
            self.assertEqual(dest.read_text(encoding="utf-8"), expected["html"])
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit) as err:
                cli.main(args)
            self.assertEqual(err.exception.code, 2)
            self.assertEqual(dest.read_text(encoding="utf-8"), expected["html"])
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.main(["tags", "--report", str(saved), "--output", str(saved)])
            self.assertEqual(saved.read_text(encoding="utf-8"), expected["json"])

    def test_saved_report_rejects_mixed_and_incomplete_modes(self):
        for args in (
            [],
            ["--snapshot", "snapshot.json"],
            ["--curation", "curation.json"],
            ["--report", "saved.json", "--snapshot", "snapshot.json"],
            ["--report", "saved.json", "--curation", "curation.json"],
            ["--report", "saved.json", "--snapshot", "snapshot.json", "--curation", "curation.json"],
        ):
            with self.subTest(args=args), contextlib.redirect_stderr(StringIO()) as stderr:
                with self.assertRaises(SystemExit) as err:
                    cli.main(["tags"] + args)
                self.assertEqual(err.exception.code, 2)
                self.assertIn("--report", stderr.getvalue())

    def test_saved_report_rejects_tampering_even_for_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saved, dest = root / "saved.json", root / "out.json"
            docs = ["[]", "null", '{"x": 1, "x": 2}', '{"x": NaN}', '{"x": Infinity}']
            for mutate in (
                lambda r: r["scientific_boundary"].update(public_release_ready=True),
                lambda r: r["tags"][0]["works"][0].update(source_text="PRIVATE MANUSCRIPT"),
                lambda r: r["tags"][0]["metrics"][0].update(observed_count=99),
                lambda r: r["tags"][0]["metrics"][0].update(mean_per_work=float("nan")),
                lambda r: r.update(source_snapshot_sha256="bad"),
                lambda r: r.update(aggregation="weighted"),
            ):
                report = self.report()
                mutate(report)
                docs.append(json.dumps(report))
            for i, value in enumerate(docs):
                saved.write_text(value, encoding="utf-8")
                with self.subTest(case=i), contextlib.redirect_stderr(StringIO()) as stderr:
                    with self.assertRaises(SystemExit) as err:
                        cli.main(["tags", "--report", str(saved), "--output", str(dest)])
                    self.assertEqual(err.exception.code, 2)
                    self.assertFalse(dest.exists())
                    self.assertNotIn("PRIVATE MANUSCRIPT", stderr.getvalue())

    def test_saved_report_missing_or_invalid_utf8_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / "saved.json"
            for payload in (None, b"\xff"):
                if payload is not None:
                    saved.write_bytes(payload)
                with self.subTest(payload=payload), contextlib.redirect_stderr(StringIO()):
                    with self.assertRaises(SystemExit) as err:
                        cli.main(["tags", "--report", str(saved)])
                    self.assertEqual(err.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
