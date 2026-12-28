"""Canonical redirected reports are portable across text-stream settings."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from scriptorium import cli


class LexicalReportStdoutTests(unittest.TestCase):
    def test_redirected_bytes_equal_file_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            left, right = root / "left.txt", root / "right.txt"
            left.write_text("Ёж кот кот", encoding="utf-8")
            right.write_text("Ёж пёс пёс", encoding="utf-8")
            pair = [str(left), str(right)]
            contrast = ["distinctives", *pair, "--left-edition", "a",
                        "--right-edition", "b", "--left-translator", "Иван"]
            source = root / "contrast.json"
            self.assertEqual(cli.main(contrast + ["--format", "json", "--output", str(source)]), 0)
            commands = (
                contrast,
                ["distinctives", "--report", str(source)],
                ["lexical-windows", *pair, "--window-size", "2", "--dispersion", "--random-baseline"],
                ["lexical-richness", *pair, "--sample-size", "2"],
            )
            for index, command in enumerate(commands):
                for fmt in ("json", "csv", "html", "markdown"):
                    args = command + ["--format", fmt]
                    expected_path = root / f"{index}.{fmt}"
                    self.assertEqual(cli.main(args + ["--output", str(expected_path)]), 0)
                    expected = expected_path.read_bytes()
                    for encoding in ("utf-8", "cp1251", "ascii"):
                        for newline in ("\r\n", "\n"):
                            with self.subTest(command=command[0], fmt=fmt,
                                              encoding=encoding, newline=newline):
                                with io.TextIOWrapper(io.BytesIO(), encoding=encoding,
                                                      newline=newline) as stream:
                                    with contextlib.redirect_stdout(stream):
                                        self.assertEqual(cli.main(args), 0)
                                    stream.flush()
                                    actual = stream.buffer.getvalue()
                                self.assertEqual(actual, expected)
                                redirected = root / "redirected"
                                redirected.write_bytes(actual)
                                with contextlib.redirect_stdout(io.StringIO()) as out:
                                    self.assertEqual(cli.main(args + ["--check", str(redirected)]), 0)
                                self.assertEqual(out.getvalue(), "")
                                self.assertEqual(redirected.read_bytes(), expected)
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(cli.main(args), 0)
                    self.assertEqual(out.getvalue().encode("utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
