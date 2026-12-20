"""Complete descriptive rankings preserve the existing top-three contract."""
import contextlib
import csv
from decimal import Decimal
from fractions import Fraction
import io
import json
import shlex
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli, measured_neighbors as neighbors
from scriptorium.measured_pair import packaged_snapshot, packaged_expanded_snapshot
from scriptorium.reader_current_snapshot import RECEIPT_PATH, refresh_anna_snapshot
from scriptorium.reader_profile_snapshot import correct_snapshot


RECEIPT = Path(__file__).resolve().parents[1] / RECEIPT_PATH


def expected_order(doc, key, omitted=None):
    books = [b for b in doc["books"] if b["text_status"] == "measured"]
    anchor = next(b for b in books if b["key"] == key)
    ids = [mid for mid, _ in neighbors.METRICS]
    vectors = {}
    for book in books:
        if book["profiles"] != anchor["profiles"]:
            continue
        actuals = {m["id"]: m["actual"] for m in book["metrics"]}
        if any(actuals.get(mid) is None for mid in ids):
            continue
        vectors[book["key"]] = [Fraction(actuals[mid]) for mid in ids]
    if key not in vectors or len(vectors) < 2:
        return []
    spans = [max(col) - min(col) for col in zip(*vectors.values())]
    indices = [i for i in range(len(ids)) if ids[i] != omitted]
    if not any(spans[i] for i in indices):
        return []
    def distance(peer):
        return sum(abs(vectors[key][i] - vectors[peer][i]) / spans[i]
                   for i in indices if spans[i]) / len(indices)
    return sorted((k for k in vectors if k != key), key=distance)


class AllPeersTests(unittest.TestCase):
    def test_complete_order_and_top_three_verdicts(self):
        receipt = RECEIPT.read_bytes()
        for raw in (packaged_snapshot(), packaged_expanded_snapshot()):
            for current in (None, receipt):
                doc = json.loads(correct_snapshot(raw) if current is None else
                                 refresh_anna_snapshot(raw, current), parse_float=Decimal)
                for book in doc["books"]:
                    if book["text_status"] != "measured":
                        continue
                    key = book["key"]
                    for sensitivity in (False, True):
                        with self.subTest(key=key, current=current is not None, sensitivity=sensitivity):
                            top = neighbors.build_report(raw, key, sensitivity=sensitivity, anna_receipt=current)
                            full = neighbors.build_report(raw, key, sensitivity=sensitivity, anna_receipt=current,
                                                          all_peers=True)
                            self.assertEqual(full["schema"], top["schema"] + "-all-peers-v1")
                            self.assertEqual(full["rank_scope"], "all-compatible-peers")
                            self.assertEqual(full["status"], top["status"])
                            self.assertEqual(full["pool_keys"], top["pool_keys"])
                            self.assertEqual(full["ranges"], top["ranges"])
                            self.assertEqual(full["neighbors"][:3], top["neighbors"])
                            self.assertEqual([x["edition"]["key"] for x in full["neighbors"]],
                                             expected_order(doc, key))
                            if sensitivity:
                                fa, ta = full["sensitivity"], top["sensitivity"]
                                for name in ("status", "baseline_top1_retained_in_all_folds",
                                             "baseline_top3_membership_retained_in_all_folds"):
                                    self.assertEqual(fa[name], ta[name])
                                self.assertEqual(len(fa["folds"]), len(ta["folds"]))
                                for ff, tf in zip(fa["folds"], ta["folds"]):
                                    self.assertEqual(ff["status"], tf["status"])
                                    self.assertEqual(ff["neighbors"][:3], tf["neighbors"])
                                    self.assertEqual([x["edition"]["key"] for x in ff["neighbors"]],
                                                     expected_order(doc, key, ff["omitted_metric_id"]))
                            else:
                                self.assertNotIn("sensitivity", full)

    def test_cli_csv_complete_and_historical_no_peer(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "neighbors.csv"
            args = ["metric-neighbors", "anna", "--all-peers", "--sensitivity", "--format", "csv",
                    "--current-anna-receipt", str(RECEIPT)]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(args), 0)
            self.assertEqual(cli.main([*args, "--output", str(target)]), 0)
            self.assertEqual(target.read_bytes(), out.getvalue().encode("utf-8"))
            rows = list(csv.DictReader(io.StringIO(out.getvalue().removeprefix("\ufeff"))))
            baseline = [r for r in rows if r["record"] == "neighbor"]
            self.assertEqual([r["rank"] for r in baseline], [str(i) for i in range(1, 11)])
            self.assertEqual(len([r for r in rows if r["record"] == "omission"]), 30)
            self.assertEqual(len(rows), 41)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(["metric-neighbors", "anna", "--all-peers", "--format", "json"]), 0)
            historical = json.loads(out.getvalue())
            self.assertEqual(historical["status"], "NO_COMPATIBLE_PEERS")
            self.assertEqual(historical["neighbors"], [])

    def test_html_and_markdown_complete(self):
        report = neighbors.build_report(packaged_snapshot(), "anna", sensitivity=True,
                                        anna_receipt=RECEIPT.read_bytes(), all_peers=True)
        from scriptorium.measured_neighbors_html import render_html
        html, markdown = render_html(report), neighbors.render_markdown(report)
        for peer in report["neighbors"]:
            self.assertIn(peer["edition"]["display_title"], html)
            self.assertIn(peer["edition"]["display_title"], markdown)
        self.assertIn("Return every compatible peer", html)
        self.assertIn("Return every compatible peer", markdown)


class ReplayTests(unittest.TestCase):
    def test_readme_current_csv_recipe_replays_exact_bytes(self):
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
        commands = {}
        for label in ("Rank all compatible editions", "Verify a saved metric-neighbor ranking"):
            line = next(line for line in readme.splitlines() if line.startswith(f"**{label}:**"))
            command, = (part for part in line.split("`") if part.startswith("scriptorium metric-neighbors "))
            commands[label] = shlex.split(command)[1:]
        export = commands["Rank all compatible editions"]
        verify = commands["Verify a saved metric-neighbor ranking"]
        self.assertIn("--current-anna-receipt", export)
        self.assertIn("--all-peers", export)
        self.assertEqual(export[:-2], verify[:-2])
        self.assertEqual(export[-2:], ["--output", "all-neighbors.csv"])
        self.assertEqual(verify[-2:], ["--check", "all-neighbors.csv"])
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "anna-replay.json"
            receipt.write_bytes(RECEIPT.read_bytes())
            target = Path(tmp) / "all-neighbors.csv"
            export = [str(receipt) if arg == receipt.name else str(target) if arg == target.name else arg
                      for arg in export]
            verify = [str(receipt) if arg == receipt.name else str(target) if arg == target.name else arg
                      for arg in verify]
            self.assertEqual(cli.main(export), 0)
            original = target.read_bytes()
            rows = list(csv.DictReader(io.StringIO(original.decode("utf-8-sig"))))
            self.assertEqual(len([r for r in rows if r["record"] == "neighbor"]), 10)
            self.assertEqual(len([r for r in rows if r["record"] == "omission"]), 30)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(cli.main(verify), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(target.read_bytes(), original)
            historical = verify.copy()
            receipt_index = historical.index("--current-anna-receipt")
            del historical[receipt_index:receipt_index + 2]
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(historical)
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)

    def test_exact_replay_all_formats_and_snapshot_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report"
            for variant in ([], ["--expanded-beketova"]):
                for current in ([], ["--current-anna-receipt", str(RECEIPT)]):
                    for key in ("anna", "waves"):
                        for scope in ([], ["--all-peers", "--sensitivity"]):
                            for fmt in ("json", "markdown", "html", "csv"):
                                with self.subTest(variant=variant, current=bool(current),
                                                  key=key, scope=scope, fmt=fmt):
                                    args = ["metric-neighbors", key, *variant, *current,
                                            *scope, "--format", fmt]
                                    self.assertEqual(cli.main([*args, "--output", str(target)]), 0)
                                    original = target.read_bytes()
                                    with contextlib.redirect_stdout(io.StringIO()) as out:
                                        self.assertEqual(cli.main([*args, "--check", str(target)]), 0)
                                    self.assertEqual(out.getvalue(), "")
                                    self.assertEqual(target.read_bytes(), original)
                                    target.unlink()

    def test_refuses_changed_truncated_extended_and_wrong_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report"
            args = ["metric-neighbors", "waves", "--all-peers", "--sensitivity",
                    "--format", "csv"]
            self.assertEqual(cli.main([*args, "--output", str(target)]), 0)
            original = target.read_bytes()
            for altered in (b"X" + original[1:], original[:-1], original + b"\n",
                            original.replace(b"\r\n", b"\n")):
                target.write_bytes(altered)
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main([*args, "--check", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), altered)
            target.write_bytes(original)
            for wrong in (["metric-neighbors", "waves", "--format", "csv"],
                          ["metric-neighbors", "waves", "--all-peers", "--sensitivity",
                           "--format", "json"],
                          ["metric-neighbors", "anna", "--all-peers", "--sensitivity",
                           "--format", "csv"],
                          ["metric-neighbors", "waves", "--all-peers", "--sensitivity",
                           "--format", "csv", "--expanded-beketova"]):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main([*wrong, "--check", str(target)])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(target.read_bytes(), original)
            other = Path(tmp) / "other"
            for extra in (["--output", str(other)],):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.main([*args, "--check", str(target), *extra])
            self.assertFalse(other.exists())
            for invalid in (Path(tmp), other):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.main([*args, "--check", str(invalid)])
            self.assertEqual(target.read_bytes(), original)

    def test_refuses_symlink_when_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report"
            link = Path(tmp) / "link"
            args = ["metric-neighbors", "anna", "--format", "json"]
            self.assertEqual(cli.main([*args, "--output", str(target)]), 0)
            original = target.read_bytes()
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main([*args, "--check", str(link)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), original)
            self.assertTrue(link.is_symlink())
