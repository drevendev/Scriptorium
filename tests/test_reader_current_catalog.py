"""The current export changes only the verified Anna observation and provenance."""
import contextlib
import csv
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium.reader_current_catalog import SCHEMA, current_catalog, main, packaged_catalog
from scriptorium.reader_current_snapshot import DASH, RECEIPT_BLOB, RECEIPT_PATH, RECEIPT_URL
from scriptorium.reader_profile_correction import ANNA_EVIDENCE, EXPANDED, LEGACY, correct_catalog, git_blob

ROOT = Path(__file__).resolve().parents[1]


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


class CurrentCatalogueTests(unittest.TestCase):
    def test_exact_pinned_catalogues(self):
        receipt = (ROOT / RECEIPT_PATH).read_bytes()
        for path, total, numeric in ((LEGACY, 298, 249), (EXPANDED, 316, 262)):
            with self.subTest(path=path):
                raw = (ROOT / path).read_bytes()
                historical = correct_catalog(raw)
                result = current_catalog(raw, receipt)
                self.assertEqual(result, current_catalog(raw, receipt))
                self.assertTrue(result.startswith(b"\xef\xbb\xbf"))
                self.assertNotIn(b"\n", result.replace(b"\r\n", b""))
                before, after = rows(raw), rows(result)
                self.assertEqual(len(after), total)
                self.assertEqual(sum(bool(r["actual"]) for r in after), numeric)
                self.assertEqual(len({r["book_key"] for r in after}), 11)
                changes = []
                for old, new in zip(before, after, strict=True):
                    expected = dict(old, export_schema=SCHEMA,
                                    source_catalog_git_blob_sha1=git_blob(raw),
                                    profile_correction_evidence_url="",
                                    anna_current_receipt_git_blob_sha1="",
                                    anna_current_receipt_url="")
                    if old["book_key"] == "anna":
                        expected.update(profile_correction_evidence_url=ANNA_EVIDENCE,
                                        anna_current_receipt_git_blob_sha1=RECEIPT_BLOB,
                                        anna_current_receipt_url=RECEIPT_URL,
                                        source_evidence_url=RECEIPT_URL)
                        if old["metric_id"] == DASH:
                            expected["actual"] = "40.59281699448318"
                    if old["actual"] != new["actual"]:
                        changes.append((old["book_key"], old["metric_id"]))
                    self.assertEqual(new, expected)
                self.assertEqual(changes, [("anna", DASH)])
                self.assertEqual((ROOT / path).read_bytes(), raw)
                self.assertEqual(correct_catalog(raw), historical)
                for bad_raw, bad_receipt in ((raw + b" ", receipt),
                                             (raw, receipt + b" "),
                                             (result, receipt),
                                             (historical, receipt)):
                    with self.assertRaises(ValueError):
                        current_catalog(bad_raw, bad_receipt)

    def test_check_is_byte_exact_read_only_and_bound_to_inputs(self):
        receipt = ROOT / RECEIPT_PATH
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "current.csv"
            bad = Path(directory) / "bad.json"
            bad.write_bytes(receipt.read_bytes() + b" ")
            for path, flags in ((LEGACY, []), (EXPANDED, ["--expanded"])):
                with self.subTest(path=path):
                    args = ["--root", str(ROOT), *flags]
                    valid = args + ["--receipt", str(receipt)]
                    expected = current_catalog((ROOT / path).read_bytes(), receipt.read_bytes())
                    dest.write_bytes(expected)
                    self.assertEqual(main(valid + ["--check", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    for changed in (expected[:-1], expected + b" ", expected.replace(b"40.59281699448318", b"40.59281699448319", 1), expected.replace(b"\r\n", b"\n")):
                        self.assertNotEqual(changed, expected)
                        dest.write_bytes(changed)
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(valid + ["--check", str(dest)])
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(dest.read_bytes(), changed)
                    dest.write_bytes(expected)
                    opposite = EXPANDED if path == LEGACY else LEGACY
                    opposite_bytes = current_catalog((ROOT / opposite).read_bytes(), receipt.read_bytes())
                    dest.write_bytes(opposite_bytes)
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        main(valid + ["--check", str(dest)])
                    self.assertEqual(dest.read_bytes(), opposite_bytes)
                    dest.write_bytes(expected)
                    for invalid in (
                        args + ["--receipt", str(bad), "--check", str(dest)],
                        valid + ["--check", str(dest), "--output", str(dest)],
                        valid,
                        valid + ["--check", str(Path(directory) / "missing.csv")],
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                            main(invalid)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertFalse((Path(directory) / "missing.csv").exists())

    def test_explicit_downloaded_catalogue_without_repository_layout(self):
        receipt_bytes = (ROOT / RECEIPT_PATH).read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            receipt = folder / "replay.json"
            receipt.write_bytes(receipt_bytes)
            source = folder / "arbitrary-name.csv"
            dest = folder / "current.csv"
            for path, opposite in ((LEGACY, EXPANDED), (EXPANDED, LEGACY)):
                with self.subTest(path=path):
                    raw = (ROOT / path).read_bytes()
                    source.write_bytes(raw)
                    expected = current_catalog(raw, receipt_bytes)
                    args = ["--catalog", str(source), "--receipt", str(receipt)]
                    self.assertEqual(main(args + ["--output", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(main(args + ["--check", str(dest)]), 0)
                    for invalid in (
                        args + ["--output", str(dest)],
                        args + ["--output", str(source)],
                        args + ["--root", str(ROOT), "--check", str(dest)],
                        args + ["--expanded", "--check", str(dest)],
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(invalid)
                        self.assertEqual(failure.exception.code, 2)
                    self.assertEqual(source.read_bytes(), raw)
                    for changed in (raw + b" ", (ROOT / opposite).read_bytes(), expected):
                        source.write_bytes(changed)
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(args + ["--check", str(dest)])
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(source.read_bytes(), changed)
                        self.assertEqual(dest.read_bytes(), expected)
                    source.unlink()
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                        main(args + ["--check", str(dest)])
                    self.assertEqual(failure.exception.code, 2)
                    self.assertEqual(dest.read_bytes(), expected)
                    dest.unlink()

    def test_bundled_current_with_downloaded_catalogue(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "historical.csv"
            dest = folder / "current.csv"
            for path in (LEGACY, EXPANDED):
                with self.subTest(path=path):
                    raw = (ROOT / path).read_bytes()
                    source.write_bytes(raw)
                    expected = current_catalog(raw, (ROOT / RECEIPT_PATH).read_bytes())
                    valid = ["--catalog", str(source), "--bundled-current"]
                    self.assertEqual(main(valid + ["--output", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(main(valid + ["--check", str(dest)]), 0)
                    for invalid in (
                        valid + ["--receipt", str(ROOT / RECEIPT_PATH), "--check", str(dest)],
                        valid + ["--output", str(dest)],
                        valid + ["--output", str(source)],
                        valid + ["--expanded", "--check", str(dest)],
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(invalid)
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(dest.read_bytes(), expected)
                    with patch("scriptorium.reader_current_catalog.packaged_anna_receipt",
                               return_value=b"{}"):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                            main(valid + ["--check", str(dest)])
                    self.assertEqual(source.read_bytes(), raw)
                    self.assertEqual(dest.read_bytes(), expected)
                    dest.write_bytes(expected + b" ")
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        main(valid + ["--check", str(dest)])
                    self.assertEqual(dest.read_bytes(), expected + b" ")
                    dest.unlink()

    def test_fully_bundled_catalogue(self):
        from unittest.mock import patch

        receipt = (ROOT / RECEIPT_PATH).read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            data = folder / "data"
            data.mkdir()
            for variant, path, other in (("historical", LEGACY, EXPANDED),
                                         ("expanded", EXPANDED, LEGACY)):
                with self.subTest(variant=variant):
                    raw = (ROOT / path).read_bytes()
                    self.assertEqual(packaged_catalog(variant), raw)
                    expected = current_catalog(raw, receipt)
                    dest = folder / f"{variant}.csv"
                    args = ["--bundled-catalog", variant, "--bundled-current"]
                    self.assertEqual(main(args + ["--output", str(dest)]), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(main(args + ["--check", str(dest)]), 0)
                    for invalid in (
                        args + ["--output", str(dest)],
                        args + ["--root", str(ROOT), "--check", str(dest)],
                        args + ["--catalog", str(ROOT / path), "--check", str(dest)],
                        args + ["--expanded", "--check", str(dest)],
                    ):
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                            main(invalid)
                        self.assertEqual(failure.exception.code, 2)
                    resource = data / Path(path).name
                    with patch("scriptorium.reader_current_catalog.files", return_value=folder):
                        for invalid_bytes in (raw + b" ", (ROOT / other).read_bytes()):
                            resource.write_bytes(invalid_bytes)
                            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                                main(args + ["--check", str(dest)])
                            self.assertEqual(failure.exception.code, 2)
                        resource.unlink()
                        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                            main(args + ["--check", str(dest)])
                    self.assertEqual(dest.read_bytes(), expected)

    def test_output_is_atomic_on_io_failure_and_preserves_exact_bytes(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for variant, path in (("historical", LEGACY), ("expanded", EXPANDED)):
                with self.subTest(variant=variant):
                    dest = folder / "current.csv"
                    expected = current_catalog((ROOT / path).read_bytes(),
                                               (ROOT / RECEIPT_PATH).read_bytes())
                    args = ["--bundled-catalog", variant, "--bundled-current",
                            "--output", str(dest)]
                    for operation in ("fsync", "link"):
                        with patch(f"scriptorium.analyze.os.{operation}",
                                   side_effect=OSError("simulated publication failure")):
                            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                                main(args)
                        self.assertEqual(failure.exception.code, 2)
                        self.assertEqual(list(folder.iterdir()), [])
                    self.assertEqual(main(args), 0)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(list(folder.iterdir()), [dest])
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                        main(args)
                    self.assertEqual(failure.exception.code, 2)
                    self.assertEqual(dest.read_bytes(), expected)
                    self.assertEqual(list(folder.iterdir()), [dest])
                    dest.unlink()

    def test_create_only_and_invalid_receipt(self):
        receipt = ROOT / RECEIPT_PATH
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "current.csv"
            bad = Path(directory) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            args = ["--root", str(ROOT), "--expanded", "--output", str(dest)]
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args + ["--receipt", str(bad)])
            self.assertFalse(dest.exists())
            self.assertEqual(main(args + ["--receipt", str(receipt)]), 0)
            expected = current_catalog((ROOT / EXPANDED).read_bytes(), receipt.read_bytes())
            self.assertEqual(dest.read_bytes(), expected)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args + ["--receipt", str(receipt)])
            self.assertEqual(dest.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
