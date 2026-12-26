"""The bundled current receipt must be the already accepted aggregate bytes."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium import cohort_sensitivity, measured_neighbors, measured_pair
from scriptorium.reader_current_snapshot import (
    RECEIPT_PATH, RECEIPT_BYTES, RECEIPT_BLOB, packaged_anna_receipt,
)
from scriptorium.reader_snapshot import git_blob

ROOT = Path(__file__).resolve().parents[1]


class BundledCurrentTests(unittest.TestCase):
    def test_exact_package_data(self):
        raw = packaged_anna_receipt()
        self.assertEqual(raw, (ROOT / RECEIPT_PATH).read_bytes())
        self.assertEqual(len(raw), RECEIPT_BYTES)
        self.assertEqual(git_blob(raw), RECEIPT_BLOB)

    def test_cli_byte_equivalence_and_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            for main, args, formats in (
                (measured_pair.main, ["anna", "beketova", "--expanded-beketova"],
                 ("json", "csv", "markdown", "html")),
                (measured_neighbors.main, ["anna", "--pool-sensitivity", "--expanded-beketova"],
                 ("json", "csv", "markdown", "html")),
                (cohort_sensitivity.main, [], ("json", "html")),
            ):
                for kind in formats:
                    with self.subTest(command=main.__module__, kind=kind):
                        left = Path(directory) / "bundled"
                        right = Path(directory) / "explicit"
                        common = [*args, "--format", kind]
                        explicit = ["--current-anna-receipt", str(ROOT / RECEIPT_PATH)]
                        self.assertEqual(main([*common, "--bundled-current", "--output", str(left)]), 0)
                        self.assertEqual(main([*common, *explicit, "--output", str(right)]), 0)
                        self.assertEqual(left.read_bytes(), right.read_bytes())
                        left.unlink()
                        right.unlink()
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                            main([*common, "--bundled-current", *explicit, "--output", str(left)])
                        self.assertEqual(exc.exception.code, 2)
                        self.assertFalse(left.exists())

    def test_altered_packaged_bytes_rejected(self):
        raw = packaged_anna_receipt()
        for changed in (raw[:-1], raw + b" ", bytes([raw[0] ^ 1]) + raw[1:]):
            with patch("importlib.resources.files") as resource:
                resource.return_value.joinpath.return_value.read_bytes.return_value = changed
                with self.assertRaises(ValueError):
                    packaged_anna_receipt()
                for main, args in (
                    (measured_pair.main, ["anna", "waves"]),
                    (measured_neighbors.main, ["anna"]),
                    (cohort_sensitivity.main, []),
                ):
                    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        main([*args, "--bundled-current"])
                    self.assertEqual(out.getvalue(), "")

    def test_pair_list_and_historical_profile_excluded(self):
        for args in (["--list"], ["anna", "waves", "--corrected-profiles"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                measured_pair.main([*args, "--bundled-current"])
