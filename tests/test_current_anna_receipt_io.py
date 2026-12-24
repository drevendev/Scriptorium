"""The pinned current Anna receipt must never be read from unbounded streams."""
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scriptorium import measured_neighbors, measured_pair, cohort_sensitivity
from scriptorium import reader_current_snapshot, reader_current_catalog
from scriptorium.reader_current_snapshot import read_anna_receipt, RECEIPT_BYTES, RECEIPT_PATH
from scriptorium.reader_snapshot import git_blob

ROOT = Path(__file__).resolve().parents[1]


class CurrentAnnaReceiptIOTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.receipt = ROOT / RECEIPT_PATH
        self.catalog = self.root / "catalog.csv"
        self.catalog.write_bytes(b"stub")
        self.output = self.root / "out"
        self.calls = [
            (measured_neighbors.main, ["silver", "--format", "json", "--current-anna-receipt"]),
            (measured_pair.main, ["anna", "silver", "--format", "json", "--current-anna-receipt"]),
            (cohort_sensitivity.main, ["--current-anna-receipt"]),
            (reader_current_snapshot.main, ["--output", str(self.output), "--receipt"]),
            (reader_current_catalog.main, ["--catalog", str(self.catalog), "--output", str(self.output), "--receipt"]),
        ]

    def test_exact_receipt(self):
        raw = read_anna_receipt(self.receipt)
        self.assertEqual(len(raw), RECEIPT_BYTES)
        self.assertEqual(git_blob(raw), reader_current_snapshot.RECEIPT_BLOB)
        self.assertEqual(raw, self.receipt.read_bytes())

    def test_rejects_bad_regular_files_and_directory(self):
        raw = self.receipt.read_bytes()
        bad = {
            "short": raw[:-1],
            "oversized": raw + b" ",
            "same-size-altered": bytes([raw[0] ^ 1]) + raw[1:],
        }
        paths = [self.root / "missing", self.root]
        for name, value in bad.items():
            path = self.root / name
            path.write_bytes(value)
            paths.append(path)
        for path in paths:
            with self.subTest(path=path.name):
                with self.assertRaises(ValueError):
                    read_anna_receipt(path)
                self.assert_rejected_by_all(path)

    def assert_rejected_by_all(self, path):
        for main, args in self.calls:
            with self.subTest(command=main.__module__):
                stdout = io.StringIO()
                stderr = io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as exc:
                        main([*args, str(path)])
                self.assertEqual(exc.exception.code, 2)
                self.assertEqual(stdout.getvalue(), "")
                self.assertNotIn(str(path), stderr.getvalue())
                self.assertFalse(self.output.exists())

    def test_symlink_is_not_a_receipt(self):
        link = self.root / "link"
        try:
            link.symlink_to(self.receipt)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.assert_rejected_by_all(link)
        self.assertEqual(read_anna_receipt(self.receipt), self.receipt.read_bytes())

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "O_NONBLOCK"), "POSIX FIFO test")
    def test_fifo_returns_without_writer(self):
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        for main, args in self.calls:
            with self.subTest(command=main.__module__):
                command = {
                    measured_neighbors.main: ["scriptorium", "metric-neighbors"],
                    measured_pair.main: ["scriptorium", "measured-pair"],
                    cohort_sensitivity.main: ["scriptorium", "cohort-weighting"],
                }.get(main, [main.__module__])
                result = subprocess.run(
                    [sys.executable, "-m", *command, *args, str(fifo)],
                    cwd=ROOT, capture_output=True, timeout=15,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(str(fifo).encode(), result.stderr)
                self.assertFalse(self.output.exists())

    def test_actual_snapshot_and_reader_reports(self):
        for main, args in self.calls[:-1]:
            with self.subTest(command=main.__module__):
                with redirect_stdout(io.StringIO()) as stdout:
                    self.assertEqual(main([*args, str(self.receipt)]), 0)
                if main is reader_current_snapshot.main:
                    self.assertTrue(self.output.is_file())
                    self.output.unlink()
                else:
                    self.assertTrue(stdout.getvalue())

    def test_catalogue_dispatch_forwards_exact_receipt(self):
        # The catalogue builder has its own exact CSV identity and metric tests.
        # Here independently exercise the receipt boundary and real CLI dispatch.
        main, args = self.calls[-1]
        with patch.object(reader_current_catalog, "current_catalog", return_value=b"result") as builder:
            self.assertEqual(main([*args, str(self.receipt)]), 0)
        builder.assert_called_once_with(b"stub", self.receipt.read_bytes())
        self.assertEqual(self.output.read_bytes(), b"result")


if __name__ == "__main__":
    unittest.main()
