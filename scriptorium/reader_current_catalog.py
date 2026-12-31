"""Export the verified current Anna replay as a separate, source-bound CSV v3."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
import io
from importlib.resources import files
import json
from pathlib import Path

from .reader_profile_correction import ANNA_SOURCE, EXPANDED, LEGACY, correct_catalog, git_blob
from .reader_current_snapshot import (
    DASH, RECEIPT_BLOB, RECEIPT_URL, packaged_anna_receipt, read_anna_receipt,
)
from .analyze import _read_bounded_regular_file, _write_new

SCHEMA = "scriptorium-ru-metric-catalog-csv-v3"
# Largest of the two immutable historical inputs; digest validation still applies.
CATALOG_BYTES_LIMIT = 236066
EXTRA = ("anna_current_receipt_git_blob_sha1", "anna_current_receipt_url")
# Exact aggregate-only CSV inputs, identical to the existing public assets.
_BUNDLED_CATALOGS = {
    "historical": ("scriptorium-ru-measured-metrics.csv", "47682a950c44a80d130fb0a38755ad6525a27267"),
    "expanded": ("scriptorium-ru-expanded-metrics.csv", "8dd37baec9489195613a4e9617c4d73a0c734a54"),
}


def packaged_catalog(variant: str) -> bytes:
    """Load only the selected immutable historical catalogue; never fall back."""
    name, expected = _BUNDLED_CATALOGS[variant]
    raw = files("scriptorium").joinpath("data", name).read_bytes()
    if len(raw) > CATALOG_BYTES_LIMIT or git_blob(raw) != expected:
        raise ValueError("bundled historical catalogue identity mismatch")
    return raw


def current_catalog(raw: bytes, receipt: bytes) -> bytes:
    """Keep the pinned catalogue and v2 provenance; refresh only Anna's replay."""
    corrected = correct_catalog(raw)
    if git_blob(receipt) != RECEIPT_BLOB:
        raise ValueError("current Anna receipt digest mismatch")
    evidence = json.loads(receipt, parse_float=Decimal, parse_int=Decimal)
    metrics = evidence["metrics"]
    profiles = evidence["profiles"]
    if (evidence["candidate_id"] != "tolstoy-anna-karenina-ru"
            or evidence["source_text"]["raw_sha256"] != ANNA_SOURCE
            or evidence["source_text"]["normalized_sha256"] != ANNA_SOURCE
            or evidence["source_text"]["edition_match"] != "unknown"
            or evidence["diagnostic_boundary"]["m2_parity_admissible"] is not False
            or profiles != {"metrics": "scriptorium-metrics-v4",
                            "punctuation": "scriptorium-punctuation-v2",
                            "normalization": "scriptorium-text-v1"}
            or len(metrics) != 28
            or sum(m["actual"] is not None for m in metrics.values()) != 23):
        raise ValueError("current Anna receipt identity mismatch")
    header, *rows = csv.reader(io.StringIO(corrected.decode("utf-8-sig"), newline=""))
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow([*header, *EXTRA])
    seen = set()
    changed = set()
    for cells in rows:
        row = dict(zip(header, cells, strict=True))
        row["export_schema"] = SCHEMA
        replay = ("", "")
        if row["book_key"] == "anna":
            key = row["metric_id"]
            if key in seen or key not in metrics:
                raise ValueError("unexpected Anna metric coverage")
            seen.add(key)
            item = metrics[key]
            prior = Decimal(row["actual"]) if row["actual"] else None
            if (Decimal(row["fantlab_reference_display"]) != item["expected"]
                    or (prior is None) != (item["actual"] is None)
                    or (prior is not None) != (row["actual_status"] == "measured")
                    or row["normalization_profile"] != profiles["normalization"]):
                raise ValueError("current Anna metric identity mismatch")
            if prior != item["actual"]:
                if (key != DASH or prior != Decimal("46.57370488346364")
                        or item["actual"] != Decimal("40.59281699448318")):
                    raise ValueError("unexpected changed Anna metric")
                row["actual"] = str(item["actual"])
                changed.add(key)
            row.update(metrics_profile=profiles["metrics"],
                       punctuation_profile=profiles["punctuation"],
                       source_evidence_url=RECEIPT_URL)
            replay = (RECEIPT_BLOB, RECEIPT_URL)
        writer.writerow([*(row[k] for k in header), *replay])
    if seen != set(metrics) or changed != {DASH}:
        raise ValueError("current Anna projection incomplete")
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--root", type=Path, help="repository root (default: current directory)")
    source.add_argument("--catalog", type=Path, help="exact downloaded historical CSV; variant identified by digest")
    source.add_argument("--bundled-catalog", choices=tuple(_BUNDLED_CATALOGS),
                        help="use the exact historical or expanded CSV included in the installed Reader")
    parser.add_argument("--expanded", action="store_true", help="use expanded Beketova evidence with repository root")
    receipt = parser.add_mutually_exclusive_group(required=True)
    receipt.add_argument("--receipt", type=Path, help="exact reviewed #817 Anna JSON")
    receipt.add_argument("--bundled-current", action="store_true",
                         help="use the exact reviewed receipt included in the installed Reader")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="create a new CSV; never overwrite")
    mode.add_argument("--check", type=Path, help="verify an existing CSV byte-for-byte; never modify")
    args = parser.parse_args(argv)
    if args.catalog is not None and args.expanded:
        parser.error("--expanded cannot be combined with --catalog; the input digest selects the variant")
    if args.bundled_catalog is not None and args.expanded:
        parser.error("--expanded cannot be combined with --bundled-catalog; choose the variant directly")
    try:
        if args.bundled_catalog is not None:
            raw = packaged_catalog(args.bundled_catalog)
        else:
            path = args.catalog if args.catalog is not None else (args.root or Path(".")) / (EXPANDED if args.expanded else LEGACY)
            raw = _read_bounded_regular_file(path, CATALOG_BYTES_LIMIT, "historical catalogue")
        evidence = packaged_anna_receipt() if args.bundled_current else read_anna_receipt(args.receipt)
        result = current_catalog(raw, evidence)
        if args.check is not None:
            if _read_bounded_regular_file(args.check, len(result), "saved catalogue") != result:
                parser.error("CSV differs from the exact current catalogue replay")
        else:
            # Preserve the UTF-8 BOM and CRLF bytes while staging the complete CSV.
            _write_new(args.output, result.decode("utf-8"))
    except FileExistsError:
        parser.error("output already exists; choose another filename")
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, InvalidOperation, csv.Error):
        parser.error("catalogue or current Anna receipt identity invalid, or destination unavailable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
