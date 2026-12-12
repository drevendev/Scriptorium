"""Opt-in provenance correction for the immutable Reader catalogue exports."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha1
import io
from pathlib import Path

LEGACY = "assets/scriptorium-ru-measured-metrics.csv"
EXPANDED = "assets/scriptorium-ru-expanded-metrics.csv"
PINNED = {
    "47682a950c44a80d130fb0a38755ad6525a27267": 298,
    "8dd37baec9489195613a4e9617c4d73a0c734a54": 316,
}
ANNA_SOURCE = "1dcf2af815f6288099f77a038d873690fb0dc72edf81d2094fd29f3d5a30c205"
ANNA_EVIDENCE = (
    "https://github.com/drevendev/Scriptorium/blob/"
    "9ba8f36440b15fc41374209437048ae2e486d579/scriptorium/metrics.py"
)
SCHEMA = "scriptorium-ru-metric-catalog-csv-v2"
EXTRA = ("source_catalog_git_blob_sha1", "profile_correction_evidence_url")


def git_blob(raw: bytes) -> str:
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def correct_catalog(raw: bytes) -> bytes:
    """Change provenance only; preserve all measurement and reference lexemes."""
    digest = git_blob(raw)
    if digest not in PINNED:
        raise ValueError("unrecognized historical catalogue bytes")
    header, *rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if len(rows) != PINNED[digest] or len(set(header)) != len(header):
        raise ValueError("catalogue shape mismatch")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow([*header, *EXTRA])
    corrected = 0
    for cells in rows:
        row = dict(zip(header, cells, strict=True))
        if row["export_schema"] != "scriptorium-ru-metric-catalog-csv-v1":
            raise ValueError("catalogue schema mismatch")
        row["export_schema"] = SCHEMA
        evidence = ""
        if row["book_key"] == "anna":
            if (row["candidate_id"] != "tolstoy-anna-karenina-ru"
                    or row["source_sha256"] != ANNA_SOURCE
                    or row["metrics_profile"] != "scriptorium-metrics-v4"
                    or row["punctuation_profile"] != "scriptorium-punctuation-v2"):
                raise ValueError("historical Anna identity mismatch")
            row["metrics_profile"] = "scriptorium-metrics-v3"
            row["punctuation_profile"] = "scriptorium-punctuation-v1"
            evidence = ANNA_EVIDENCE
            corrected += 1
        writer.writerow([*(row[k] for k in header), digest, evidence])
    if corrected != 28:
        raise ValueError("historical Anna row count mismatch")
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--expanded", action="store_true", help="use the expanded Beketova catalogue")
    parser.add_argument("--output", type=Path, required=True, help="create a new CSV; never overwrite")
    args = parser.parse_args(argv)
    try:
        corrected = correct_catalog((args.root / (EXPANDED if args.expanded else LEGACY)).read_bytes())
        with args.output.open("xb") as destination:
            destination.write(corrected)
    except FileExistsError:
        parser.error("output already exists; choose another filename")
    except (OSError, UnicodeError, ValueError, KeyError, csv.Error):
        parser.error("catalogue identity invalid or destination unavailable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
