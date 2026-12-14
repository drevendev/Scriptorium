"""Offline descriptive metric neighbours with corrected, pinned Reader profiles."""
from __future__ import annotations

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import json
from pathlib import Path

from .analyze import _write_new
from .measured_pair import _books, _identity, _observation, packaged_snapshot
from .reader_snapshot import git_blob, packaged_expanded_snapshot
from .reader_profile_snapshot import correct_snapshot

SCHEMA = "scriptorium-measured-neighbors-v2"
METRICS = (
    ("fantlab.dialogue.share_percent", "percent"),
    ("fantlab.general.mean_sentence_length_chars", "characters/sentence"),
    ("fantlab.punctuation.comma.per_1000_words", "occurrences/1000_words"),
)


def _values(book: dict) -> tuple[str | None, ...]:
    rows = {r["id"]: r for r in book["metrics"]}
    return tuple(_observation(rows.get(mid))[1] for mid, _ in METRICS)


def _decimal(value: Fraction) -> str:
    with localcontext() as ctx:
        ctx.prec = 80
        return format(Decimal(value.numerator) / Decimal(value.denominator), ".6f")


def build_report(raw: bytes, anchor_key: str) -> dict:
    """Rank only complete same-profile witnesses; historical numbers stay unchanged."""
    _books(raw)  # Existing pinned Reader/scientific contract.
    corrected = correct_snapshot(raw)
    doc = json.loads(corrected, parse_float=Decimal)
    books = [b for b in doc["books"] if b["text_status"] == "measured"]
    anchor = next((b for b in books if b["key"] == anchor_key), None)
    if anchor is None:
        raise ValueError("select a measured edition key; see measured-pair --list")
    values = {b["key"]: _values(b) for b in books}
    pool = [b for b in books if b["profiles"] == anchor["profiles"]
            and all(v is not None for v in values[b["key"]])]
    report = {
        "schema": SCHEMA,
        "source_snapshot_git_blob_sha1": git_blob(raw),
        "snapshot_git_blob_sha1": git_blob(corrected),
        "profile_correction_evidence_url": doc["profile_correction_evidence_url"],
        "scientific_boundary": "DIAGNOSTIC_ONLY; FantLab input UNKNOWN; M2 0/5",
        "method": "Mean of three absolute differences divided by same-profile pool ranges; "
                  "constant columns contribute zero; exact rational rank, catalogue-order ties.",
        "distance_unit": "dimensionless",
        "source_text_included": False,
        "anchor": {**_identity(anchor), "profiles": anchor["profiles"]},
        "metrics": [{"id": mid, "unit": unit, "anchor_value": value}
                    for (mid, unit), value in zip(METRICS, values[anchor_key])],
        "pool_keys": [b["key"] for b in pool],
        "excluded_mixed_profile_keys": [b["key"] for b in books if b["profiles"] != anchor["profiles"]],
        "excluded_missing_keys": [b["key"] for b in books if b["profiles"] == anchor["profiles"]
                                  and any(v is None for v in values[b["key"]])],
        "ranges": None,
        "neighbors": [],
        "status": "INSUFFICIENT_METRICS",
    }
    if anchor not in pool:
        return report
    if len(pool) < 2:
        report["status"] = "NO_COMPATIBLE_PEERS"
        return report
    numbers = {b["key"]: tuple(Fraction(v) for v in values[b["key"]]) for b in pool}
    columns = list(zip(*numbers.values()))
    spans = [max(col) - min(col) for col in columns]
    report["ranges"] = [{"minimum": str(min(col)), "maximum": str(max(col))}
                        for col in columns]
    if not any(spans):
        report["status"] = "NO_VARIATION"
        return report
    def distance(book):
        return sum((abs(a - b) / span if span else Fraction(0)
                    for a, b, span in zip(numbers[anchor_key], numbers[book["key"]], spans)),
                   Fraction(0)) / len(METRICS)
    ranked = sorted((b for b in pool if b is not anchor), key=distance)[:3]
    report["status"] = "RANKED"
    report["neighbors"] = [
        {"edition": {**_identity(b), "profiles": b["profiles"]},
         "distance": _decimal(distance(b)),
         "values": list(values[b["key"]])}
        for b in ranked
    ]
    return report


def render_markdown(report: dict) -> str:
    anchor = report["anchor"]
    lines = ["# Metric neighbors: " + anchor["display_title"], "",
             report["scientific_boundary"], "",
             "Descriptive metric distance, not authorship, quality or statistical confidence.",
             report["method"], "",
             "Status: " + report["status"],
             "Compatible measured pool: " + str(len(report["pool_keys"])) + " (including anchor if eligible).",
             "Excluded mixed profiles: " + (", ".join(report["excluded_mixed_profile_keys"]) or "none"),
             "Excluded missing metrics: " + (", ".join(report["excluded_missing_keys"]) or "none"),
             "", "Historical snapshot: " + report["source_snapshot_git_blob_sha1"],
             "Corrected snapshot: " + report["snapshot_git_blob_sha1"],
             "Profile correction: " + report["profile_correction_evidence_url"],
             "", "| Edition | Dialogue (%) | Sentence (characters) | Commas / 1000 words | Distance |",
             "| --- | ---: | ---: | ---: | ---: |"]
    def name(book):
        translator = book["translator"]
        return book["display_title"] + (" (" + translator["name"] + ")" if translator else "")
    def row(book, values, distance):
        return "| " + " | ".join([name(book), *(v if v is not None else "NOT_RUN" for v in values), distance]) + " |"
    lines.append(row(anchor, [m["anchor_value"] for m in report["metrics"]], "anchor"))
    for neighbor in report["neighbors"]:
        lines.append(row(neighbor["edition"], neighbor["values"], neighbor["distance"]))
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Rank up to three measured editions with corrected compatible profiles.")
    parser.add_argument("anchor")
    parser.add_argument("--expanded-beketova", action="store_true")
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = packaged_expanded_snapshot() if args.expanded_beketova else packaged_snapshot()
        report = build_report(raw, args.anchor)
        output = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                  if args.format == "json" else render_markdown(report))
        if args.output is None:
            print(output, end="")
        else:
            _write_new(args.output, output)
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except (OSError, ValueError, TypeError, KeyError):
        parser.error("unable to rank the requested edition from the pinned snapshots")
    return 0
