"""Offline descriptive metric neighbours with corrected, pinned Reader profiles."""
from __future__ import annotations

import argparse
import csv
import io
from decimal import Decimal, localcontext
from fractions import Fraction
import json
from pathlib import Path

from .analyze import _read_bounded_regular_file, _write_new
from .csv_safety import safe_csv_text, write_csv_stdout
from .measured_pair import _books, _identity, _observation, packaged_snapshot
from .reader_snapshot import git_blob, packaged_expanded_snapshot
from .reader_profile_snapshot import correct_snapshot
from .reader_current_snapshot import packaged_anna_receipt, read_anna_receipt, refresh_anna_snapshot

SCHEMA = "scriptorium-measured-neighbors-v2"
SENSITIVITY_SCHEMA = "scriptorium-measured-neighbors-sensitivity-v1"
CURRENT_SCHEMA = "scriptorium-measured-neighbors-current-v1"
CURRENT_SENSITIVITY_SCHEMA = "scriptorium-measured-neighbors-current-sensitivity-v1"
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


def build_report(raw: bytes, anchor_key: str, *, sensitivity: bool = False,
                 anna_receipt: bytes | None = None, all_peers: bool = False) -> dict:
    """Rank complete same-profile witnesses; opt in to the accepted current Anna replay."""
    _books(raw)  # Existing pinned Reader/scientific contract.
    corrected = (correct_snapshot(raw) if anna_receipt is None else
                 refresh_anna_snapshot(raw, anna_receipt))
    doc = json.loads(corrected, parse_float=Decimal)
    books = [b for b in doc["books"] if b["text_status"] == "measured"]
    anchor = next((b for b in books if b["key"] == anchor_key), None)
    if anchor is None:
        raise ValueError("select a measured edition key; see measured-pair --list")
    values = {b["key"]: _values(b) for b in books}
    pool = [b for b in books if b["profiles"] == anchor["profiles"]
            and all(v is not None for v in values[b["key"]])]
    report = {
        "schema": SENSITIVITY_SCHEMA if sensitivity else SCHEMA,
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
    if anna_receipt is not None:
        report["schema"] = CURRENT_SENSITIVITY_SCHEMA if sensitivity else CURRENT_SCHEMA
        for key in ("anna_current_receipt_git_blob_sha1", "anna_current_receipt_url"):
            report[key] = doc[key]
    if all_peers:
        report["schema"] = report["schema"] + "-all-peers-v1"
        report["rank_scope"] = "all-compatible-peers"
        report["method"] += " Return every compatible peer, not just the first three."
    if sensitivity:
        report["sensitivity"] = {
            "method": "Omit one metric at a time; retain the complete baseline pool and its ranges; "
                      "equally weight the remaining two metrics. Descriptive, not confidence.",
            "status": "NOT_RUN",
            "folds": [],
            "baseline_top1_retained_in_all_folds": None,
            "baseline_top3_membership_retained_in_all_folds": None,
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
    def distance(book, indices=tuple(range(len(METRICS)))):
        return sum((abs(numbers[anchor_key][j] - numbers[book["key"]][j]) / spans[j]
                    if spans[j] else Fraction(0) for j in indices), Fraction(0)) / len(indices)
    peers = [b for b in pool if b is not anchor]
    limit = None if all_peers else 3
    ranked = sorted(peers, key=distance)[:limit]
    report["status"] = "RANKED"
    report["neighbors"] = [
        {"edition": {**_identity(b), "profiles": b["profiles"]},
         "distance": _decimal(distance(b)),
         "values": list(values[b["key"]])}
        for b in ranked
    ]
    if sensitivity:
        audit = report["sensitivity"]
        baseline_keys = [b["key"] for b in ranked[:3]]
        for omitted, (metric_id, _) in enumerate(METRICS):
            indices = tuple(j for j in range(len(METRICS)) if j != omitted)
            fold = {"omitted_metric_id": metric_id, "status": "NO_VARIATION", "neighbors": []}
            if any(spans[j] for j in indices):
                order = sorted(peers, key=lambda b: distance(b, indices))[:limit]
                fold["status"] = "RANKED"
                fold["neighbors"] = [
                    {"edition": {**_identity(b), "profiles": b["profiles"]},
                     "distance": _decimal(distance(b, indices))} for b in order
                ]
            audit["folds"].append(fold)
        complete = all(f["status"] == "RANKED" for f in audit["folds"])
        audit["status"] = "COMPLETE" if complete else "PARTIAL"
        if complete:
            keys = [[n["edition"]["key"] for n in f["neighbors"][:3]] for f in audit["folds"]]
            audit["baseline_top1_retained_in_all_folds"] = all(k[0] == baseline_keys[0] for k in keys)
            audit["baseline_top3_membership_retained_in_all_folds"] = all(set(k) == set(baseline_keys) for k in keys)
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
    if "anna_current_receipt_url" in report:
        evidence_end = lines.index("Profile correction: " + report["profile_correction_evidence_url"]) + 1
        lines[evidence_end:evidence_end] = [
            "Current Anna receipt: " + report["anna_current_receipt_url"],
            "Current Anna receipt blob: " + report["anna_current_receipt_git_blob_sha1"],
            "Snapshot mode: current Anna replay (not historical measurements).",
        ]
    def name(book):
        translator = book["translator"]
        return book["display_title"] + (" (" + translator["name"] + ")" if translator else "")
    def row(book, values, distance):
        return "| " + " | ".join([name(book), *(v if v is not None else "NOT_RUN" for v in values), distance]) + " |"
    lines.append(row(anchor, [m["anchor_value"] for m in report["metrics"]], "anchor"))
    for neighbor in report["neighbors"]:
        lines.append(row(neighbor["edition"], neighbor["values"], neighbor["distance"]))
    if "sensitivity" in report:
        audit = report["sensitivity"]
        lines += ["", "## Metric sensitivity", "", audit["method"], "",
                  "Status: " + audit["status"], "",
                  "| Omitted metric | Status | Ranked neighbors (distance) |",
                  "| --- | --- | --- |"]
        for fold in audit["folds"]:
            names = "; ".join(name(n["edition"]) + " (" + n["distance"] + ")"
                              for n in fold["neighbors"])
            lines.append("| " + " | ".join([fold["omitted_metric_id"], fold["status"], names or "—"]) + " |")
        def verdict(value):
            return "NOT_RUN" if value is None else ("yes" if value else "no")
        lines += ["", "Baseline first neighbor retained in all folds: " +
                  verdict(audit["baseline_top1_retained_in_all_folds"]),
                  "Baseline top-three membership retained in all folds (ignoring order): " +
                  verdict(audit["baseline_top3_membership_retained_in_all_folds"])]
    if "pool_sensitivity" in report:
        from .neighbor_pool_sensitivity import summary
        audit = report["pool_sensitivity"]
        names = {n["edition"]["key"]: name(n["edition"]) for n in report["neighbors"]}
        lines += ["", "## Catalogue sensitivity", "", audit["method"], "", "Status: " + audit["status"],
                  summary(audit), "", "| Omitted edition | Fixed-scale first | Recomputed first | Max rank shift | Status |",
                  "| --- | --- | --- | ---: | --- |"]
        for f in audit["folds"]:
            lines.append("| " + " | ".join([names[f["omitted_key"]], names.get(f["fixed_first_key"], "NOT_RUN"),
                         names.get(f["recomputed_first_key"], "NOT_RUN"),
                         str(f["max_rank_shift"]) if f["max_rank_shift"] is not None else "NOT_RUN", f["status"]]) + " |")
    return "\n".join(lines) + "\n"


def render_csv(report: dict) -> str:
    """Export the pinned ranking as spreadsheet-safe rows, including empty states."""
    fields = (
        "csv_schema", "report_schema", "record", "status", "anchor_key",
        "omitted_metric_id", "rank", "edition_key", "title", "author", "translator",
        "dialogue_percent", "sentence_characters", "commas_per_1000_words", "distance",
        "source_snapshot_git_blob_sha1", "snapshot_git_blob_sha1",
        "anna_current_receipt_git_blob_sha1", "anna_current_receipt_url",
        "profile_correction_evidence_url", "edition_identity_json", "pool_keys_json",
        "excluded_mixed_profile_keys_json", "excluded_missing_keys_json", "ranges_json",
        "sensitivity_status", "top1_retained", "top3_membership_retained",
        "method", "sensitivity_method", "scientific_boundary",
    )
    def encoded(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

    audit = report.get("sensitivity", {})
    common = {
        "csv_schema": "scriptorium-measured-neighbors-csv-v1",
        "report_schema": report["schema"],
        "anchor_key": report["anchor"]["key"],
        "source_snapshot_git_blob_sha1": report["source_snapshot_git_blob_sha1"],
        "snapshot_git_blob_sha1": report["snapshot_git_blob_sha1"],
        "anna_current_receipt_git_blob_sha1": report.get("anna_current_receipt_git_blob_sha1", ""),
        "anna_current_receipt_url": report.get("anna_current_receipt_url", ""),
        "profile_correction_evidence_url": report["profile_correction_evidence_url"],
        "scientific_boundary": report["scientific_boundary"],
    }
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\r\n")
    writer.writeheader()

    def emit(record, status, *, edition=None, values=None, rank=None, distance=None, omitted="", **extra):
        row = {**common, "record": record, "status": status, "omitted_metric_id": omitted, **extra}
        if edition is not None:
            translator = edition["translator"]
            row.update(edition_key=edition["key"], title=edition["display_title"],
                       author=edition["display_author"],
                       translator=translator["name"] if translator else "",
                       edition_identity_json=encoded(edition))
        # Only exact source decimals from the validated report are numeric.
        row = {key: safe_csv_text(value) if isinstance(value, str) else value for key, value in row.items()}
        if values is not None:
            row.update(zip(("dialogue_percent", "sentence_characters", "commas_per_1000_words"), values))
        row.update(rank=rank, distance=distance)
        writer.writerow(row)

    def verdict(key):
        value = audit.get(key)
        return "" if value is None else str(value).lower()

    emit("anchor", report["status"], edition=report["anchor"],
         values=[m["anchor_value"] for m in report["metrics"]],
         pool_keys_json=encoded(report["pool_keys"]),
         excluded_mixed_profile_keys_json=encoded(report["excluded_mixed_profile_keys"]),
         excluded_missing_keys_json=encoded(report["excluded_missing_keys"]),
         ranges_json=encoded(report["ranges"]), sensitivity_status=audit.get("status", ""),
         top1_retained=verdict("baseline_top1_retained_in_all_folds"),
         top3_membership_retained=verdict("baseline_top3_membership_retained_in_all_folds"),
         method=report["method"], sensitivity_method=audit.get("method", ""))
    for rank, neighbor in enumerate(report["neighbors"], 1):
        emit("neighbor", report["status"], edition=neighbor["edition"],
             values=neighbor["values"], rank=rank, distance=neighbor["distance"])
    for fold in audit.get("folds", []):
        omitted = fold["omitted_metric_id"]
        if not fold["neighbors"]:
            emit("omission", fold["status"], omitted=omitted)
        for rank, neighbor in enumerate(fold["neighbors"], 1):
            emit("omission", fold["status"], edition=neighbor["edition"],
                 rank=rank, distance=neighbor["distance"], omitted=omitted)
    return "\ufeff" + buffer.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Rank measured editions with corrected compatible profiles.")
    parser.add_argument("anchor")
    parser.add_argument("--expanded-beketova", action="store_true")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--current-anna-receipt", type=Path,
                          help="opt in to exact reviewed current-profile Anna JSON (#817)")
    profiles.add_argument("--bundled-current", action="store_true",
                          help="use the installed exact #817 receipt; no download")
    sensitivity_mode = parser.add_mutually_exclusive_group()
    sensitivity_mode.add_argument("--sensitivity", action="store_true", help="show three leave-one-metric-out rankings")
    sensitivity_mode.add_argument("--pool-sensitivity", action="store_true",
                                  help="audit leave-one-edition-out rankings (implies all peers)")
    parser.add_argument("--all-peers", action="store_true",
                        help="rank every compatible peer; sensitivity verdicts still use the top three")
    parser.add_argument("--format", choices=("json", "markdown", "html", "csv"), default="markdown")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path)
    mode.add_argument("--check", type=Path,
                      help="verify a saved ranking byte-for-byte; never modify")
    args = parser.parse_args(argv)
    try:
        raw = packaged_expanded_snapshot() if args.expanded_beketova else packaged_snapshot()
        receipt = (packaged_anna_receipt() if args.bundled_current else
                   read_anna_receipt(args.current_anna_receipt) if args.current_anna_receipt else None)
        report = build_report(raw, args.anchor, sensitivity=args.sensitivity, anna_receipt=receipt,
                              all_peers=args.all_peers or args.pool_sensitivity)
        if args.pool_sensitivity:
            from .neighbor_pool_sensitivity import add_pool_sensitivity
            add_pool_sensitivity(report, _decimal)
        if args.format == "html":
            from .measured_neighbors_html import render_html
            output = render_html(report)
        elif args.format == "csv":
            if args.pool_sensitivity:
                from .neighbor_pool_sensitivity import render_csv as pool_csv
                output = pool_csv(report)
            else:
                output = render_csv(report)
        else:
            output = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                      if args.format == "json" else render_markdown(report))
        if args.check is not None:
            expected = output.encode("utf-8")
            if _read_bounded_regular_file(args.check, len(expected), "saved ranking") != expected:
                parser.error("report differs from the exact metric-neighbors replay")
        elif args.output is None:
            if args.format == "csv":
                write_csv_stdout(output)
            else:
                print(output, end="")
        else:
            _write_new(args.output, output)
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except (OSError, ValueError, TypeError, KeyError):
        parser.error("unable to rank the requested edition from the pinned snapshots")
    return 0
