"""Counterfactual sensitivity to 35 retained decimal superscripts, not cleanup."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from . import humiliated_inline_audit as audit
from . import humiliated_diagnostic as diag
from .text import normalize_text

_EXPECTED = {3: 4, 19: 8, 23: 3, 24: 2, 38: 2, 39: 2, 40: 12, 52: 2}
_VERSION = "scriptorium-humiliated-superscript-counterfactual-v1"


def _counterfactual(raw: str, canonical: str, expected: dict[int, int]) -> str:
    events = audit._projection_events(raw, canonical)
    spans: list[tuple[int, int]] = []
    counts: Counter = Counter()
    for section, tag, left, right in events:
        if tag != "sup":
            continue
        if right - left != 1 or not canonical[left:right].isdecimal():
            raise ValueError("superscript shape drift")
        if any(a < right and left < b for _, other, a, b in events
               if other != "sup"):
            raise ValueError("superscript overlaps other retained formatting")
        spans.append((left, right))
        counts[section] += 1
    if dict(counts) != expected:
        raise ValueError("superscript section inventory drift")
    chunks: list[str] = []
    cursor = 0
    for left, right in sorted(spans):
        if left < cursor:
            raise ValueError("overlapping superscript spans")
        chunks.append(canonical[cursor:left])
        cursor = right
    chunks.append(canonical[cursor:])
    result = "".join(chunks)
    if len(canonical) - len(result) != sum(expected.values()):
        raise ValueError("counterfactual deletion count drift")
    if normalize_text(result) != result:
        raise ValueError("counterfactual normalization drift")
    return result


def _metric_rows(canonical: str, variant: str) -> tuple[dict, list[dict]]:
    original = diag.analyze_deterministic_metrics(canonical)
    changed = diag.analyze_deterministic_metrics(variant)
    for result, body in ((original, canonical), (changed, variant)):
        if (result["schema_version"] != diag.SCHEMA_VERSION
                or result["metric_contract_id"] != diag.METRIC_CONTRACT_ID
                or result["dependencies"]["vocabulary_dictionary"] is not None
                or result["normalized_sha256"] != sha256(normalize_text(body).encode()).hexdigest()
                or len(result["metrics"]) != 29
                or result["metrics"]["fantlab.general.characters"]["value"] != len(normalize_text(body))):
            raise ValueError("counterfactual metric contract drift")
    if (original["profiles"] != changed["profiles"]
            or original["metrics"].keys() != changed["metrics"].keys()):
        raise ValueError("counterfactual profiles differ")
    rows = []
    for key in sorted(original["metrics"]):
        a, b = original["metrics"][key], changed["metrics"][key]
        if (a["unit"], a["compatibility_status"]) != (b["unit"], b["compatibility_status"]):
            raise ValueError("counterfactual metric metadata drift")
        x, y = a["value"], b["value"]
        for value in (x, y):
            if value is not None and (type(value) not in (int, float) or not isfinite(value)):
                raise ValueError("counterfactual metric is not finite")
            if key in diag._UNBOUND and value is not None:
                raise ValueError("dictionary field unexpectedly available")
        rows.append({"metric_id": key, "unit": a["unit"],
                     "compatibility_status": a["compatibility_status"],
                     "canonical": x, "counterfactual": y,
                     "delta": None if x is None or y is None else y - x})
    return {"schema_version": original["schema_version"],
            "metric_contract_id": original["metric_contract_id"],
            "profiles": original["profiles"]}, rows


def build_sensitivity(*, fetcher=diag.fetch_pinned_wikitext) -> dict:
    raw, canonical = audit._pinned_body(fetcher=fetcher)
    variant = _counterfactual(raw, canonical, _EXPECTED)
    metadata, rows = _metric_rows(canonical, variant)
    return {
        "version": _VERSION, "candidate_id": diag.CANDIDATE,
        "revision_id": diag.REVISION_ID, "wikitext_sha256": audit._RAW,
        "canonical_body_sha256": audit._BODY,
        "canonical_characters": len(canonical),
        "counterfactual_body_sha256": sha256(variant.encode()).hexdigest(),
        "counterfactual_characters": len(variant),
        "removed_decimal_superscripts": sum(_EXPECTED.values()),
        "sections": [{"section_ordinal": section, "removed": count}
                     for section, count in sorted(_EXPECTED.items())],
        "section_ordinal_basis": "one_based_expected_headings",
        "scriptorium": metadata, "metric_rows": rows,
        "comparison_class": "COUNTERFACTUAL_ONLY",
        "editorial_attribution": "NOT_RUN", "print_collation": "NOT_RUN",
        "public_rights_clearance": False, "canonical_body_changed": False,
        "fantlab_input_identity": "UNKNOWN", "m2_weight": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = build_sensitivity()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print("HUMILIATED_SUPERSCRIPT_COUNTERFACTUAL=PASS; removed=35; M2=0/5")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
