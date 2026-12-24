"""Exercise exact historical profile-correction CSVs through the public module CLI."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scriptorium.reader_profile_correction import (
    CATALOG_BYTES_LIMIT, EXPANDED, LEGACY, git_blob, correct_catalog,
)

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = (
    (LEGACY, False, '47682a950c44a80d130fb0a38755ad6525a27267',
     '82a774de78ac86d158ecbb6585e17428692c4731d992b90657c251e1b13cf3c0'),
    (EXPANDED, True, '8dd37baec9489195613a4e9617c4d73a0c734a54',
     'd73c69035f3525f48525f23f1f2b0eadf0fb8958dd2abb881400403d1a273000'),
)


class HistoricalCorrectionReplayTests(unittest.TestCase):
    def run_cli(self, cwd, *args, expected=0):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        result = subprocess.run([sys.executable, '-m', 'scriptorium.reader_profile_correction',
                                 *map(str, args)], cwd=cwd, env=env, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, expected, result.stderr.decode(errors='replace'))
        self.assertEqual(result.stdout, b'')
        return result

    def test_exact_variants_root_and_downloaded_replay(self):
        for source, expanded, blob, output_digest in VARIANTS:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                original = (ROOT / source).read_bytes()
                self.assertEqual(git_blob(original), blob)
                downloaded = root / 'download.csv'
                downloaded.write_bytes(original)
                first, second = root / 'root.csv', root / 'downloaded.csv'
                flag = ['--expanded'] if expanded else []
                self.run_cli(root, '--root', ROOT, *flag, '--output', first)
                self.run_cli(root, '--catalog', downloaded, '--output', second)
                result = first.read_bytes()
                self.assertEqual(hashlib.sha256(result).hexdigest(), output_digest)
                self.assertEqual(result, second.read_bytes())
                self.assertEqual(result, correct_catalog(original))
                self.run_cli(root, '--root', ROOT, *flag, '--check', second)
                self.run_cli(root, '--catalog', downloaded, '--check', first)
                self.assertEqual(downloaded.read_bytes(), original)
                self.assertEqual(first.read_bytes(), result)
                self.assertEqual(second.read_bytes(), result)
                self.run_cli(root, '--catalog', downloaded, '--output', first, expected=2)
                self.assertEqual(first.read_bytes(), result)
                self.assertEqual((ROOT / source).read_bytes(), original)

    def test_reject_bad_saved_bytes_without_modification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = ROOT / LEGACY
            expected = correct_catalog(source.read_bytes())
            target = root / 'saved.csv'
            for changed in (expected[:-1], expected + b'\n', b'X' + expected[1:]):
                with self.subTest(size=len(changed)):
                    target.write_bytes(changed)
                    self.run_cli(root, '--catalog', source, '--check', target, expected=2)
                    self.assertEqual(target.read_bytes(), changed)

    def test_refuse_mutated_and_oversized_input_without_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, dest = root / 'bad.csv', root / 'out.csv'
            raw = (ROOT / LEGACY).read_bytes()
            for changed in (b'X' + raw[1:], b'X' * (CATALOG_BYTES_LIMIT + 1)):
                source.write_bytes(changed)
                self.run_cli(root, '--catalog', source, '--output', dest, expected=2)
                self.assertFalse(dest.exists())
                self.assertEqual(source.read_bytes(), changed)

    def test_conflicting_flags_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, out = ROOT / LEGACY, root / 'out.csv'
            for args in (('--catalog', source, '--root', ROOT, '--output', out),
                         ('--catalog', source, '--expanded', '--output', out),
                         ('--catalog', source, '--output', out, '--check', out),
                         ('--catalog', source)):
                self.run_cli(root, *args, expected=2)
                self.assertFalse(out.exists())

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO test')
    def test_refuse_fifo_input_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fifo, out = root / 'pipe.csv', root / 'out.csv'
            os.mkfifo(fifo)
            self.run_cli(root, '--catalog', fifo, '--output', out, expected=2)
            self.run_cli(root, '--catalog', ROOT / LEGACY, '--check', fifo, expected=2)
            self.assertFalse(out.exists())

    def test_refuse_directory_input_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / 'out.csv'
            self.run_cli(root, '--catalog', root, '--output', out, expected=2)
            self.run_cli(root, '--catalog', ROOT / LEGACY, '--check', root, expected=2)
            self.assertFalse(out.exists())

    def test_refuse_symlink_input_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            link, out = root / 'link.csv', root / 'out.csv'
            try:
                link.symlink_to(ROOT / LEGACY)
            except (OSError, NotImplementedError):
                self.skipTest('symlinks unavailable')
            self.run_cli(root, '--catalog', link, '--output', out, expected=2)
            self.run_cli(root, '--catalog', ROOT / LEGACY, '--check', link, expected=2)
            self.assertFalse(out.exists())
            self.assertTrue(link.is_symlink())


if __name__ == '__main__':
    unittest.main()
