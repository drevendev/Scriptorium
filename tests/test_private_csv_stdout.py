"""Byte-identical CSV transport through the actual private Reader commands."""
import contextlib
import csv
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli
from test_epub import book


class PrivateCsvStdoutTests(unittest.TestCase):
    def test_private_cli_csv_file_and_stdout_are_identical(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right, epub = (root / name for name in ("left.txt", "right.txt", "book.epub"))
            left.write_bytes("Кот, кот! — Привет.".encode("utf-8"))
            right.write_bytes("Собака спит. Луна светит.".encode("utf-8"))
            epub.write_bytes(book())
            commands = (
                ["analyze", str(left), "--scriptorium-revision", "ревизия"],
                ["compare", str(left), str(right), "--texts"],
                ["epub", str(epub)],
            )
            for args in commands:
                output = root / (args[0] + ".csv")
                args = [*args, "--format", "csv"]
                self.assertEqual(cli.main([*args, "--output", str(output)]), 0)
                expected = output.read_bytes()
                self.assertEqual(len(list(csv.DictReader(io.StringIO(
                    expected.decode("utf-8"), newline="")))), 29)
                self.assertNotIn("Кот, кот!".encode("utf-8"), expected)
                for encoding in ("utf-8", "cp1251"):
                    with self.subTest(command=args[0], encoding=encoding):
                        with io.TextIOWrapper(io.BytesIO(), encoding=encoding,
                                              newline="\r\n") as stream:
                            with contextlib.redirect_stdout(stream):
                                self.assertEqual(cli.main(args), 0)
                            stream.flush()
                            self.assertEqual(stream.buffer.getvalue(), expected)
                with contextlib.redirect_stdout(io.StringIO()) as capture:
                    self.assertEqual(cli.main(args), 0)
                self.assertEqual(capture.getvalue().encode("utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
