"""Actual pinned historical catalogues and current projections, not generated substitutes."""
import csv
from contextlib import redirect_stdout, redirect_stderr
import importlib
from hashlib import sha256
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scriptorium.reader_profile_correction import LEGACY, EXPANDED, git_blob
from scriptorium.reader_current_snapshot import RECEIPT_PATH, DASH

ROOT = Path(__file__).resolve().parents[1]
# Expected byte digests independently recorded using the unmodified base modules.
VARIANTS = (
    (LEGACY, '47682a950c44a80d130fb0a38755ad6525a27267', 298,
     '5415721f5662cae48b50e826b13f830523b3ed99a60b5aaf5d13ed415a6d888d',
     '2df44e56e49522bc7d1d73f660d923e7882334cb5f956e730493849bfe2a6359'),
    (EXPANDED, '8dd37baec9489195613a4e9617c4d73a0c734a54', 316,
     'f4494bfeeb9b5c4ba608fbbcf3220e3c2bcfacb8f5a46c1ada772dcabd29b3da',
     'e2b21874952f56fac5df0f6981f3fb2ba80eac30bc219f30f82f2275ec244b6c'),
)


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))


class RealCurrentAnnaCatalogueReplayTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.receipt = str(ROOT / RECEIPT_PATH)

    def cli(self, module, *args, expected=0):
        argv = ['--receipt', self.receipt, *map(str, args)]
        if any(Path(arg).name == 'fifo' for arg in argv):
            result = subprocess.run([sys.executable, '-m', 'scriptorium.' + module, *argv],
                                    cwd=ROOT, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, expected, result.stderr.decode(errors='replace'))
            self.assertEqual(result.stdout, b'')
            return
        main = importlib.import_module('scriptorium.' + module).main
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            if expected:
                with self.assertRaises(SystemExit) as exc:
                    main(argv)
                self.assertEqual(exc.exception.code, expected)
            else:
                self.assertEqual(main(argv), 0)
        self.assertEqual(stdout.getvalue(), '')

    def test_exact_csv_and_json_replays(self):
        for path, digest, count, csv_sha, json_sha in VARIANTS:
            with self.subTest(path=path):
                raw = (ROOT / path).read_bytes()
                self.assertEqual(git_blob(raw), digest)
                original = rows(raw)
                dest = self.root / (Path(path).stem + '.csv')
                snap = dest.with_suffix('.json')
                args = ['--catalog', ROOT / path]
                self.cli('reader_current_catalog', *args, '--output', dest)
                result = dest.read_bytes()
                self.assertEqual(sha256(result).hexdigest(), csv_sha)
                self.cli('reader_current_catalog', *args, '--check', dest)
                self.assertEqual(dest.read_bytes(), result)
                self.cli('reader_current_catalog', *args, '--output', dest, expected=2)
                self.assertEqual(dest.read_bytes(), result)
                actual = rows(result)
                self.assertEqual(len(original), count)
                self.assertEqual(len(actual), count)
                deltas = []
                for a, b in zip(original, actual, strict=True):
                    for field in ('book_key', 'candidate_id', 'source_sha256', 'metric_id', 'unit',
                                  'actual_status', 'fantlab_reference_display', 'reference_status',
                                  'scientific_claim', 'fantlab_input_identity', 'm2_source_matched'):
                        self.assertEqual(a[field], b[field])
                    if a['actual'] != b['actual']:
                        deltas.append((a['book_key'], a['metric_id'], a['actual'], b['actual']))
                self.assertEqual(deltas, [('anna', DASH, '46.57370488346364', '40.59281699448318')])
                self.assertEqual((ROOT / path).read_bytes(), raw)
                flags = ['--expanded-beketova'] if path == EXPANDED else []
                self.cli('reader_current_snapshot', *flags, '--output', snap)
                data = snap.read_bytes()
                self.assertEqual(sha256(data).hexdigest(), json_sha)
                self.cli('reader_current_snapshot', *flags, '--check', snap)
                self.assertEqual(snap.read_bytes(), data)
                self.cli('reader_current_snapshot', *flags, '--output', snap, expected=2)
                self.assertEqual(snap.read_bytes(), data)

    def test_real_input_and_saved_report_refusals(self):
        for path, _, _, _, _ in VARIANTS:
            raw = (ROOT / path).read_bytes()
            dest = self.root / (Path(path).stem + '.csv')
            snap = dest.with_suffix('.json')
            flags = ['--expanded-beketova'] if path == EXPANDED else []
            self.cli('reader_current_catalog', '--catalog', ROOT / path, '--output', dest)
            self.cli('reader_current_snapshot', *flags, '--output', snap)
            for module, data, args in (
                ('reader_current_catalog', dest.read_bytes(), ['--catalog', ROOT / path]),
                ('reader_current_snapshot', snap.read_bytes(), flags),
            ):
                for i, bad in enumerate((data[:-1], data+b'\n', bytes([data[0]^1])+data[1:])):
                    with self.subTest(module=module, path=path, variant=i):
                        p = self.root / 'bad-report'; p.write_bytes(bad)
                        self.cli(module, *args, '--check', p, expected=2)
                        self.assertEqual(p.read_bytes(), bad)
            for i, bad in enumerate((raw[:-1], raw+b'\n', bytes([raw[0]^1])+raw[1:])):
                with self.subTest(path=path, variant=i):
                    p = self.root / 'bad-catalog'; p.write_bytes(bad)
                    unused = self.root / 'unused.csv'
                    self.cli('reader_current_catalog', '--catalog', p, '--output', unused, expected=2)
                    self.assertFalse(unused.exists()); self.assertEqual(p.read_bytes(), bad)

    def reject_special(self, p):
        unused = self.root / 'unused.csv'
        self.cli('reader_current_catalog', '--catalog', p, '--output', unused, expected=2)
        self.assertFalse(unused.exists())
        for path, _, _, _, _ in VARIANTS:
            self.cli('reader_current_catalog', '--catalog', ROOT / path, '--check', p, expected=2)
            flags = ['--expanded-beketova'] if path == EXPANDED else []
            self.cli('reader_current_snapshot', *flags, '--check', p, expected=2)

    @unittest.skipUnless(hasattr(os, 'mkfifo') and hasattr(os, 'O_NONBLOCK'), 'POSIX FIFO test')
    def test_fifo_without_writer(self):
        p = self.root / 'fifo'; os.mkfifo(p)
        self.reject_special(p)

    def test_symlink_and_directory(self):
        self.reject_special(self.root)
        p = self.root / 'link'
        try:
            p.symlink_to(ROOT / LEGACY)
        except (OSError, NotImplementedError):
            self.skipTest('symlink creation unavailable')
        self.reject_special(p)
