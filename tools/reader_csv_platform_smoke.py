"""Binary-pipe CSV contract check for an installed Reader; synthetic input only."""
from __future__ import annotations

import argparse
import codecs
import csv
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile

REVISION = "Ревизия, Ω"


def checked_rows(raw: bytes, *, bom: bool, crlf: bool, count: int):
    if raw.startswith(codecs.BOM_UTF8) != bom:
        raise ValueError("unexpected BOM policy")
    if crlf:
        remainder = raw.replace(b"\r\n", b"")
        if b"\r" in remainder or b"\n" in remainder or not raw.endswith(b"\r\n"):
            raise ValueError("expected exclusively CRLF record boundaries")
    elif b"\r" in raw or not raw.endswith(b"\n"):
        raise ValueError("expected exclusively LF record boundaries")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    rows = list(reader)
    if (not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames)
            or len(rows) != count or any(None in row or None in row.values() for row in rows)):
        raise ValueError("unexpected CSV shape")
    return rows


def require_equal(file_bytes: bytes, stdout_bytes: bytes) -> None:
    if file_bytes != stdout_bytes:
        raise ValueError("file and binary stdout differ")


def self_test() -> None:
    fixture = codecs.BOM_UTF8 + 'id,label\r\n1,"Ревизия, Ω"\r\n'.encode("utf-8")
    assert checked_rows(fixture, bom=True, crlf=True, count=1) == [{"id": "1", "label": REVISION}]
    require_equal(fixture, fixture)
    mutations = (fixture[3:], fixture.replace(b"\r\n", b"\r\r\n"),
                 fixture.replace(b"\r\n", b"\n"), fixture.replace(b'"', b""),
                 fixture + b"2,extra\r\n", fixture[:-2])
    for changed in mutations:
        try:
            checked_rows(changed, bom=True, crlf=True, count=1)
        except ValueError:
            pass
        else:
            raise AssertionError("mutated fixture accepted")
    try:
        require_equal(fixture, fixture.replace(b"1,", b"2,"))
    except ValueError:
        pass
    else:
        raise AssertionError("changed stdout accepted")
    lf = fixture[3:].replace(b"\r\n", b"\n")
    assert checked_rows(lf, bom=False, crlf=False, count=1)[0]["label"] == REVISION
    print("CSV guard controls: 2 valid formats, 7 intentional mutations refused")


def smoke_multiline_dictionary(cli: Path, work: Path) -> None:
    (work / "dictionary.txt").write_bytes("слово\n".encode("utf-8"))
    for name, newline in (("lf", "\n"), ("crlf", "\r\n")):
        profile = f'Словарь, "тест"{newline}версия'
        cmd = [str(cli), "analyze", "sample.txt", "--dictionary", "dictionary.txt",
               "--dictionary-profile", profile, "--format", "csv"]
        target = work / f"dictionary-{name}.csv"
        subprocess.run([*cmd, "--output", str(target)], cwd=work, check=True, capture_output=True)
        raw = target.read_bytes()
        # The existing boundary checker deliberately rejects CR in LF exports.
        # Mask only the exact, quoted profile field, then check record boundaries.
        quoted = ('"' + profile.replace('"', '""') + '"').encode("utf-8")
        assert raw.count(quoted) == 29
        checked_rows(raw.replace(quoted, b"fixture"), bom=False, crlf=False, count=29)
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
        rows = list(reader)
        assert len(reader.fieldnames) == 18 and len(set(reader.fieldnames)) == 18
        assert len(rows) == 29 and len({row["metric_id"] for row in rows}) == 29
        assert all(len(row) == 18 and None not in row and None not in row.values()
                   and row["dictionary_profile"] == profile for row in rows)
        for encoding in ("utf-8", "cp1251"):
            env = {**os.environ, "PYTHONIOENCODING": encoding}
            result = subprocess.run(cmd, cwd=work, env=env, check=True, capture_output=True)
            require_equal(raw, result.stdout)
        print(f"dictionary-{name}: 29 logical rows x 18 fields; two binary stdout matches")


def smoke(cli: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="scriptorium-csv-platform-") as temp:
        work = Path(temp)
        (work / "sample.txt").write_bytes("Слово, другое.\r\n— Тихо!\r\n".encode("utf-8"))
        cases = (
            ("analysis", ["analyze", "sample.txt", "--scriptorium-revision", REVISION], False, False, "metric_id"),
            ("pair-v1", ["measured-pair", "anna", "beketova"], True, True, "id"),
            ("pair-v2", ["measured-pair", "anna", "beketova", "--corrected-profiles", "--expanded-beketova"], True, True, "id"),
        )
        for name, args, bom, crlf, key in cases:
            cmd = [str(cli), *args, "--format", "csv"]
            target = work / (name + ".csv")
            subprocess.run([*cmd, "--output", str(target)], cwd=work, check=True, capture_output=True)
            raw = target.read_bytes()
            rows = checked_rows(raw, bom=bom, crlf=crlf, count=29)
            assert len({row[key] for row in rows}) == 29
            if name == "analysis":
                assert all(row["scriptorium_revision"] == REVISION for row in rows)
                assert b'"' + REVISION.encode("utf-8") + b'"' in raw
            else:
                assert all(row["right_translator_id"] == "alexandra-a-beketova" for row in rows)
                if name == "pair-v2":
                    assert all(row["profile_relation"] == "MIXED_PROFILE" and not row["delta_right_minus_left"] for row in rows)
            for encoding in ("utf-8", "cp1251"):
                env = {**os.environ, "PYTHONIOENCODING": encoding}
                result = subprocess.run(cmd, cwd=work, env=env, check=True, capture_output=True)
                require_equal(raw, result.stdout)
            print(f"{name}: 29 rows; two binary stdout matches; SHA-256 {hashlib.sha256(raw).hexdigest()}")
        smoke_multiline_dictionary(cli, work)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not args.self_test and args.cli is None:
        parser.error("--cli or --self-test required")
    self_test()
    if args.cli is not None:
        smoke(args.cli.resolve(strict=True))
