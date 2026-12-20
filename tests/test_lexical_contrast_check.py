"""Exact local lexical contrast replay, not independent source authentication."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli


class LexicalContrastCheckTests(unittest.TestCase):
    def test_exact_checks_for_local_sources_and_saved_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            left, right = root / "left.txt", root / "right.txt"
            left.write_text("Ёж кот кот " * 7, encoding="utf-8")
            right.write_text("ёж пёс " * 13, encoding="utf-8")
            source = ["distinctives", str(left), str(right),
                      "--left-edition", "edition-A", "--right-edition", "edition-B"]
            report = root / "original.json"
            self.assertEqual(cli.main(source + ["--output", str(report)]), 0)
            replay = ["distinctives", "--report", str(report)]
            for kind in ("json", "markdown", "html", "csv"):
                target = root / (kind + ".saved")
                opts = ["--format", kind]
                self.assertEqual(cli.main(source + opts + ["--output", str(target)]), 0)
                original = target.read_bytes()
                for command in (source, replay):
                    with self.subTest(kind=kind, mode=command[1]), contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(cli.main(command + opts + ["--check", str(target)]), 0)
                        self.assertEqual(out.getvalue(), "")
                    for bad in (original[:-1], original + b"x", b"x" + original[1:]):
                        target.write_bytes(bad)
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                            cli.main(command + opts + ["--check", str(target)])
                        self.assertEqual(exc.exception.code, 2)
                        self.assertEqual(target.read_bytes(), bad)
                    target.write_bytes(original)
                self.assertEqual(target.read_bytes(), original)
                self.assertNotIn("кот".encode(), original)
            # A saved report can be structurally replayed, not authenticated,
            # once original text is unavailable.
            left.unlink()
            right.unlink()
            self.assertEqual(cli.main(replay + ["--check", str(report)]), 0)

    def test_check_refuses_wrong_source_identity_and_unsafe_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            left, right = root / "left.txt", root / "right.txt"
            left.write_text("кот", encoding="utf-8")
            right.write_text("пёс", encoding="utf-8")
            source = ["distinctives", str(left), str(right),
                      "--left-edition", "edition-A", "--right-edition", "edition-B"]
            report = root / "original.json"
            self.assertEqual(cli.main(source + ["--output", str(report)]), 0)
            original = report.read_bytes()
            wrong = source[:-1] + ["edition-C"]
            attempts = [wrong + ["--check", str(report)],
                        source + ["--check", str(report), "--output", str(root / "new")],
                        source + ["--check", str(root)],
                        source + ["--check", str(root / "absent")]]
            link = root / "link"
            try:
                link.symlink_to(report)
            except (OSError, NotImplementedError):
                pass
            else:
                attempts.append(source + ["--check", str(link)])
            if hasattr(os, "mkfifo"):
                fifo = root / "fifo"
                os.mkfifo(fifo)
                attempts.append(source + ["--check", str(fifo)])
            for args in attempts:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                    cli.main(args)
                self.assertEqual(exc.exception.code, 2)
            left.write_text("тигр", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                cli.main(source + ["--check", str(report)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(report.read_bytes(), original)
            self.assertFalse((root / "new").exists())
            self.assertFalse((root / "absent").exists())
