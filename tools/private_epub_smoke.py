"""Installed-wheel, out-of-checkout EPUB -> Reader reports smoke (synthetic text)."""
from __future__ import annotations

import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


def fixture(body_a: str | None = None, body_b: str | None = None) -> bytes:
    container = ('<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OPS/content.opf" '
                 'media-type="application/oebps-package+xml"/></rootfiles></container>')
    opf = ('<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
           '<manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/>'
           '<item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest>'
           '<spine><itemref idref="a"/><itemref idref="b"/></spine></package>')
    body_a = body_a if body_a is not None else ('<html xmlns="http://www.w3.org/1999/xhtml"><body>'
              '<p>Первый текст. Кот спит.</p></body></html>')
    body_b = body_b if body_b is not None else ('<html xmlns="http://www.w3.org/1999/xhtml"><body>'
              '<p>Вторая глава. Пёс идёт.</p></body></html>')
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", b"application/epub+zip", compress_type=ZIP_STORED)
        archive.writestr("META-INF/container.xml", container, compress_type=ZIP_DEFLATED)
        archive.writestr("OPS/content.opf", opf, compress_type=ZIP_DEFLATED)
        archive.writestr("OPS/b.xhtml", body_b, compress_type=ZIP_DEFLATED)
        archive.writestr("OPS/a.xhtml", body_a, compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def uasz_installed(cli: Path, folder: Path) -> None:
    """Exercise installed UASZ with independently known spine bytes and counts."""
    tokens = ["слово" + "".join(chr(1072 + (i // 32**j) % 32)
                               for j in range(3)) for i in range(3002)]
    paragraphs = [" ".join(tokens[:1501]), " ".join(tokens[1501:])]
    chapters = [
        '<html xmlns="http://www.w3.org/1999/xhtml"><body><p>'
        + paragraph + '</p></body></html>' for paragraph in paragraphs
    ]
    source, staged, dictionary = (folder / name for name in
                                  ("uasz.epub", "uasz.txt", "uasz.dict"))
    source.write_bytes(fixture(*chapters))
    body = "\n\n".join(paragraphs).encode("utf-8")
    staged.write_bytes(body)
    dictionary.write_text("\n".join(tokens[i] for i in (0, 1500, 3001)) + "\n",
                          encoding="utf-8")
    common = ["--dictionary", str(dictionary), "--dictionary-profile", "smoke-v1"]

    def invoke(path: Path | str, kind: str, fmt: str, *args: str,
               success: bool = True):
        proc = subprocess.run(
            [str(cli), "uasz-dynamics", str(path), "--input-kind", kind,
             *common, "--format", fmt, *args], cwd=folder, capture_output=True,
            input=b"", timeout=30)
        assert proc.returncode == (0 if success else 2), proc.stderr
        assert str(folder).encode() not in proc.stderr
        if not success:
            assert not proc.stdout
        return proc

    for fmt in ("json", "csv", "html"):
        target = folder / ("uasz-actual." + fmt)
        expected = folder / ("uasz-expected." + fmt)
        invoke(source, "epub", fmt, "--output", str(target))
        invoke(staged, "text", fmt, "--output", str(expected))
        actual = target.read_bytes()
        assert actual == expected.read_bytes()
        assert tokens[0].encode("utf-8") not in actual
        assert str(folder).encode() not in actual
        if fmt == "json":
            report = json.loads(actual)
            assert report["source"]["raw_sha256"] == sha256(body).hexdigest()
            assert not report["source"]["source_text_embedded"]
            assert report["dynamics"]["window_count"] == 3
            # First/last dictionary form occurs only at the corresponding edge;
            # the middle form occurs in all three complete windows.
            assert report["dynamics"]["counts"] == [2, 1, 2]
        if fmt != "html":
            for path, kind in ((source, "epub"), (staged, "text")):
                invoke(path, kind, fmt, "--check", str(target))
            target.write_bytes(actual + b"x")
            invoke(source, "epub", fmt, "--check", str(target), success=False)
            assert target.read_bytes() == actual + b"x"
            target.write_bytes(actual)
        invoke(source, "epub", fmt, "--output", str(target), success=False)
        assert target.read_bytes() == actual

    rejected = folder / "uasz-rejected.json"
    invoke("-", "epub", "json", "--output", str(rejected), success=False)
    assert not rejected.exists()
    source.write_bytes(b"not an EPUB")
    invoke(source, "epub", "json", "--output", str(rejected), success=False)
    assert not rejected.exists()
    print("Installed EPUB UASZ PASS: 3 formats, independent 3-window oracle, "
          "body identity, replay, invalid input and create-only output")


def main() -> None:
    checkout = Path(sys.argv[1]).resolve()
    assert not Path.cwd().resolve().is_relative_to(checkout)
    import scriptorium
    assert not Path(scriptorium.__file__).resolve().is_relative_to(checkout)
    cli = Path(sys.executable).parent / "scriptorium"
    assert cli.is_file(), "installed console script required"

    with tempfile.TemporaryDirectory(prefix="scriptorium-epub-smoke-") as private:
        folder = Path(private)
        archive = fixture()
        epub = folder / "private.epub"
        epub.write_bytes(archive)

        def run(*args: str, success: bool = True):
            proc = subprocess.run([str(cli), "epub", str(epub), *args],
                                  cwd=folder, capture_output=True, text=True, timeout=30)
            assert (proc.returncode == 0) == success, proc.stderr
            assert str(folder) not in proc.stderr
            return proc

        report = folder / "report.json"
        identity = folder / "identity.json"
        run("--output", str(report), "--provenance-output", str(identity))
        analysis = json.loads(report.read_text(encoding="utf-8"))
        receipt = json.loads(identity.read_text(encoding="utf-8"))
        assert analysis["schema_version"] == "scriptorium-local-analysis-v1"
        assert len(analysis["metrics"]) == 29
        assert receipt["archive_sha256"] == sha256(archive).hexdigest()
        assert receipt["extracted_body_sha256"] == analysis["source"]["raw_sha256"]
        assert receipt["normalized_sha256"] == analysis["source"]["normalized_sha256"]
        assert receipt["spine_documents"] == 2
        assert not receipt["source_text_embedded"]
        for artifact in (report, identity):
            text = artifact.read_text(encoding="utf-8")
            assert "Первый текст" not in text and "Вторая глава" not in text

        html = folder / "report.html"
        csv = folder / "report.csv"
        run("--format", "html", "--output", str(html))
        run("--format", "csv", "--output", str(csv))
        assert "At a glance" in html.read_text(encoding="utf-8")
        assert len(list(csv_rows(csv))) == 29

        # The EPUB-produced JSON must be consumed unchanged by Reader compare.
        comparison = folder / "comparison.json"
        proc = subprocess.run([str(cli), "compare", str(report), str(report),
                               "--format", "json", "--output", str(comparison)], cwd=folder,
                              capture_output=True, text=True, timeout=30)
        assert proc.returncode == 0, proc.stderr
        assert len(json.loads(comparison.read_text(encoding="utf-8"))["metrics"]) == 29
        old = report.read_bytes()
        run("--output", str(report), success=False)
        assert report.read_bytes() == old
        epub.write_bytes(b"not an epub")
        bad = folder / "bad.json"
        run("--output", str(bad), success=False)
        assert not bad.exists()
        uasz_installed(cli, folder)
    print("Installed EPUB Reader PASS: original 2-chapter EPUB, 29 metrics, "
          "JSON/HTML/CSV, source hashes, compare, invalid input and create-only output")


def csv_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


if __name__ == "__main__":
    main()
