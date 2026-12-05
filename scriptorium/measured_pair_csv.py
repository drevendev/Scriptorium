"""Source-free spreadsheet export of the installed measured-pair report."""
from __future__ import annotations

import csv
import io
import json
import re

from .csv_safety import safe_csv_text

SCHEMA = "scriptorium-measured-pair-csv-v1"
METADATA = ("schema", "report_schema", "snapshot_git_blob_sha1", "metric_contract_id",
            "scientific_boundary", "source_text_included", "value_encoding", "profiles")
IDENTITY = ("key", "candidate_id", "display_title", "display_author", "family_id",
            "edition_id", "original_language", "language", "translator_id", "translator_name",
            "translator_json", "source_sha256", "blob_sha1", "evidence_url")
FIELDS = ("id", "label", "unit", "definition_evidence", "compatibility_status",
          "dictionary_required", "left_status", "right_status", "delta_unit")
NUMBERS = ("left_value", "right_value", "delta_right_minus_left")


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _identity(book):
    translator = book["translator"]
    values = {**book, "translator_id": None if translator is None else translator["id"],
              "translator_name": None if translator is None else translator["name"],
              "translator_json": _json(translator)}
    return [values[key] for key in IDENTITY]


def _text(value):
    if value is None:
        return ""
    return safe_csv_text(_json(value) if isinstance(value, bool) else str(value))


def _number(value):
    if value is None:
        return ""
    if not isinstance(value, str) or re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value) is None:
        raise ValueError("invalid exact decimal CSV value")
    return value


def render_csv(report: dict) -> str:
    """Export all definitions, exact decimals and explicit missing states without floats."""
    if report["source_text_included"] is not False:
        raise ValueError("expected a source-free measured pair")
    metadata = {**report, "report_schema": report["schema"], "schema": SCHEMA,
                "profiles": _json(report["profiles"])}
    prefix = [metadata[key] for key in METADATA] + _identity(report["left"]) + _identity(report["right"])
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow([*METADATA, *(f"{side}_{key}" for side in ("left", "right") for key in IDENTITY),
                     *FIELDS, *NUMBERS])
    for row in report["rows"]:
        writer.writerow([*map(_text, prefix + [row[key] for key in FIELDS]),
                         *(_number(row[key]) for key in NUMBERS)])
    return "\ufeff" + output.getvalue()
