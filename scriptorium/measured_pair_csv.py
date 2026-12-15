"""Source-free spreadsheet export of the installed measured-pair report."""
from __future__ import annotations

import csv
import io
import json
import re

from .csv_safety import safe_csv_text

SCHEMA = "scriptorium-measured-pair-csv-v1"
CORRECTED_SCHEMA = "scriptorium-measured-pair-csv-v2"
CURRENT_SCHEMA = "scriptorium-measured-pair-csv-v3"
METADATA = ("schema", "report_schema", "snapshot_git_blob_sha1", "metric_contract_id",
            "scientific_boundary", "source_text_included", "value_encoding", "profiles")
CORRECTED_METADATA = (*METADATA[:-1], "source_snapshot_git_blob_sha1",
                      "profile_correction_evidence_url", "profile_relation", "delta_policy",
                      "left_profiles", "right_profiles")
CURRENT_METADATA = (*CORRECTED_METADATA, "anna_current_receipt_git_blob_sha1",
                    "anna_current_receipt_url")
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
    if report["schema"] in ("scriptorium-measured-pair-v2", "scriptorium-measured-pair-v3"):
        left_profiles, right_profiles = (report[side]["profiles"] for side in ("left", "right"))
        same = left_profiles == right_profiles
        expected_relation = "SAME_PROFILE" if same else "MIXED_PROFILE"
        if report["profile_relation"] != expected_relation or (
                not same and any(row["delta_right_minus_left"] is not None for row in report["rows"])):
            raise ValueError("inconsistent corrected profile relation or delta")
        metadata = {**report, "report_schema": report["schema"], "schema": CORRECTED_SCHEMA,
                    "left_profiles": _json(left_profiles), "right_profiles": _json(right_profiles)}
        columns = CORRECTED_METADATA
        if report["schema"] == "scriptorium-measured-pair-v3":
            if not same:
                raise ValueError("current pair requires matching profiles")
            metadata["schema"] = CURRENT_SCHEMA
            columns = CURRENT_METADATA
    elif report["schema"] == "scriptorium-measured-pair-v1":
        metadata = {**report, "report_schema": report["schema"], "schema": SCHEMA,
                    "profiles": _json(report["profiles"])}
        columns = METADATA
    else:
        raise ValueError("unsupported measured pair schema")
    prefix = [metadata[key] for key in columns] + _identity(report["left"]) + _identity(report["right"])
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow([*columns, *(f"{side}_{key}" for side in ("left", "right") for key in IDENTITY),
                     *FIELDS, *NUMBERS])
    for row in report["rows"]:
        writer.writerow([*map(_text, prefix + [row[key] for key in FIELDS]),
                         *(_number(row[key]) for key in NUMBERS)])
    return "\ufeff" + output.getvalue()
