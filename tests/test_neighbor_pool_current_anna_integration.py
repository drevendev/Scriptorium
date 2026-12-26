"""Cross-candidate acceptance: pool diagnostics retain the bounded receipt/check path."""
import os
import io
from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace
from scriptorium.cli import main
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from scriptorium.reader_current_snapshot import RECEIPT_PATH

ROOT = Path(__file__).resolve().parents[1]


class PoolCurrentAnnaIntegrationTest(unittest.TestCase):
    def run_cli(self, *args, expected=0):
        if not any(Path(arg).name == 'fifo' for arg in map(str, args)):
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                if expected:
                    with self.assertRaises(SystemExit) as exc:
                        main(['metric-neighbors', 'silver', '--pool-sensitivity', *map(str, args)])
                    self.assertEqual(exc.exception.code, expected)
                else:
                    self.assertEqual(main(['metric-neighbors', 'silver', '--pool-sensitivity', *map(str, args)]), 0)
            return SimpleNamespace(stdout=stdout.getvalue().encode(), stderr=stderr.getvalue().encode())
        result = subprocess.run([sys.executable, '-m', 'scriptorium', 'metric-neighbors',
                                 'silver', '--pool-sensitivity', *map(str, args)],
                                cwd=ROOT, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, expected, result.stderr.decode(errors='replace'))
        return result

    def test_all_formats_replay_and_refuse_changed_receipt(self):
        receipt = ROOT / RECEIPT_PATH
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            altered = root / 'altered.json'
            raw = receipt.read_bytes()
            altered.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            for expanded in (False, True):
                flags = ['--expanded-beketova'] if expanded else []
                for fmt in ('json', 'csv', 'markdown', 'html'):
                    with self.subTest(expanded=expanded, fmt=fmt):
                        args = ['--format', fmt, *flags]
                        dest = root / f'{expanded}.{fmt}'
                        r = self.run_cli(*args, '--current-anna-receipt', receipt, '--output', dest)
                        self.assertEqual(r.stdout, b'')
                        before = dest.read_bytes()
                        self.assertTrue(before)
                        r = self.run_cli(*args, '--current-anna-receipt', receipt, '--check', dest)
                        self.assertEqual(r.stdout, b'')
                        r = self.run_cli(*args, '--current-anna-receipt', altered, '--check', dest, expected=2)
                        self.assertEqual(r.stdout, b'')
                        self.assertNotIn(str(altered).encode(), r.stderr)
                        self.assertEqual(dest.read_bytes(), before)

    @unittest.skipUnless(hasattr(os, 'mkfifo') and hasattr(os, 'O_NONBLOCK'), 'POSIX FIFO test')
    def test_pool_receipt_and_saved_report_fifo_refusal(self):
        receipt = ROOT / RECEIPT_PATH
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            for fmt in ('json', 'csv'):
                with self.subTest(fmt=fmt):
                    dest = root / fmt
                    r = self.run_cli('--format', fmt, '--current-anna-receipt', fifo, '--output', dest, expected=2)
                    self.assertFalse(dest.exists())
                    self.assertEqual(r.stdout, b'')
                    self.assertNotIn(str(fifo).encode(), r.stderr)
                    r = self.run_cli('--format', fmt, '--current-anna-receipt', receipt, '--check', fifo, expected=2)
                    self.assertEqual(r.stdout, b'')
                    self.assertNotIn(str(fifo).encode(), r.stderr)
