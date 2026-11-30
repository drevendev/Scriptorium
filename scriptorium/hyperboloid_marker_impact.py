"""Marker-only sensitivity experiment; never a replacement for the frozen body."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re

from . import hyperboloid_diagnostic as diagnostic
from . import hyperboloid_editorial_scope as scope
from . import hyperboloid_freeze as freeze
from .metrics import analyze_deterministic_metrics, METRIC_CONTRACT_ID, SCHEMA_VERSION

_WRAPPER = re.compile(
    r"\[https?://[^\s\[\]]+[ \t]+<sup>\s*<u>\[([1-9])\]</u>\s*</sup>\]",
    re.IGNORECASE,
)
_PROFILE = "scriptorium-hyperboloid-marker-only-sensitivity-v1"


def _render(literary: str) -> str:
    # The same post-validation rendering operations as the frozen v1 extractor.
    literary = freeze._COMMENT_RE.sub("", literary)
    literary = freeze._HEADING3_RE.sub(freeze._plain_heading, literary)
    literary = freeze._U_TAG_RE.sub("", literary)
    return freeze.extract_transcription_body(f'<div class="text">{literary}</div>')


def _reflow(body: str) -> str:
    """Only the existing renderer's paragraph/space collapse, not wiki parsing."""
    paragraphs = re.split(r"\n[ \t]*\n+", body.strip())
    output = []
    for paragraph in paragraphs:
        line = re.sub(r"[ \t]*\n[ \t]*", " ", paragraph)
        line = re.sub(r"[ \t]+", " ", line).strip(" \t")
        if line:
            output.append(line)
    return "\n\n".join(output)


def project_without_markers(raw: str) -> tuple[str, str]:
    """Prove nine source-bound deletions, with a rendered sentinel control."""
    inventory = scope.scope_inventory(raw)
    if (inventory["marker_count"] != 9
            or inventory["marker_inner_character_count"] != 27
            or inventory["marker_shapes"] != {"bracketed_digit": 9}
            or not inventory["marker_labels_exact_1_to_9"]
            or inventory["explicit_external_link_wrapper_count"] != 9):
        raise ValueError("marker inventory differs from accepted pinned scope")
    source = freeze._strip_leading_template(raw, "Отексте")
    freeze._validate_observed_markup(source)
    literary = freeze._strip_trailing_categories(source)
    matches = list(_WRAPPER.finditer(literary))
    if [m.group(1) for m in matches] != list("123456789"):
        raise ValueError("marker wrapper sequence drift")
    sentinels = {str(i): f"SCRIPTORIUMMARKERSENTINEL{i}END" for i in range(1, 10)}
    if any(token in literary for token in sentinels.values()):
        raise ValueError("marker sentinel collision")
    marked = _render(_WRAPPER.sub(lambda m: sentinels[m.group(1)], literary))
    baseline = freeze.extract_literary_body(raw)
    restored = marked
    removed = marked
    for ordinal, token in sentinels.items():
        if marked.count(token) != 1:
            raise ValueError("marker sentinel not uniquely retained")
        start = marked.index(token)
        end = start + len(token)
        if start and end < len(marked) and marked[start-1].isalnum() and marked[end].isalnum():
            raise ValueError("marker deletion would join lexical content")
        restored = restored.replace(token, f"[{ordinal}]", 1)
        removed = removed.replace(token, "", 1)
    if restored != baseline:
        raise ValueError("marker reconstruction differs from frozen renderer")
    candidate = _render(_WRAPPER.sub("", literary))
    if candidate != _reflow(removed) or candidate == baseline:
        raise ValueError("marker-only projection or whitespace control failed")
    return baseline, candidate


def _numeric(value):
    return value is None or (type(value) in (int, float) and math.isfinite(value))


def compare_metrics(baseline: dict, candidate: dict) -> list[dict]:
    """Retain units, nulls, raw punctuation counts and signed measured deltas."""
    for analysis in (baseline, candidate):
        if (analysis.get("schema_version") != SCHEMA_VERSION
                or analysis.get("metric_contract_id") != METRIC_CONTRACT_ID
                or analysis.get("dependencies", {}).get("vocabulary_dictionary") is not None):
            raise ValueError("analyzer profile drift")
    if baseline["profiles"] != candidate["profiles"]:
        raise ValueError("comparison profile mismatch")
    left, right = baseline["metrics"], candidate["metrics"]
    if len(left) != 29 or left.keys() != right.keys():
        raise ValueError("metric inventory drift")
    rows = []
    for key in sorted(left):
        a, b = left[key], right[key]
        x, y = a["value"], b["value"]
        if (a["unit"] != b["unit"]
                or a["compatibility_status"] != b["compatibility_status"]
                or not _numeric(x) or not _numeric(y)):
            raise ValueError("metric comparison contract drift")
        if key in diagnostic._UNBOUND and (x is not None or y is not None):
            raise ValueError("unbound dictionary metric unexpectedly measured")
        row = {"metric_id": key, "unit": a["unit"],
               "compatibility_status": a["compatibility_status"],
               "baseline": x, "marker_excluded": y,
               "delta": y - x if x is not None and y is not None else None}
        if "raw_count" in a or "raw_count" in b:
            ac, bc = a.get("raw_count"), b.get("raw_count")
            if type(ac) is not int or type(bc) is not int or min(ac, bc) < 0:
                raise ValueError("raw punctuation counts missing")
            row.update(baseline_raw_count=ac, marker_excluded_raw_count=bc,
                       raw_count_delta=bc-ac)
        rows.append(row)
    return rows


def build_receipt(revision: dict, body: dict, *, fetcher=freeze.fetch_pinned_wikitext) -> dict:
    diagnostic._validate_pins(revision, body)
    observed = fetcher(title=freeze.TITLE, revision_id=freeze.REVISION_ID)
    audit = scope.build_receipt(revision, body, fetcher=lambda **_: dict(observed))
    baseline, candidate = project_without_markers(observed["wikitext"])
    if freeze._body_identity(baseline) != body["literary_body_identity"]:
        raise ValueError("baseline body identity drift")
    a, b = map(analyze_deterministic_metrics, (baseline, candidate))
    baseline_identity, candidate_identity = map(freeze._body_identity, (baseline, candidate))
    if (a["normalized_sha256"] != baseline_identity["normalized_sha256"]
            or b["normalized_sha256"] != candidate_identity["normalized_sha256"]):
        raise ValueError("analysis normalization identity drift")
    rows = compare_metrics(a, b)
    if next(row["baseline"] for row in rows if row["metric_id"] == "fantlab.general.words") != 71921:
        raise ValueError("retained baseline word count drift")
    return {
        "receipt_version": _PROFILE,
        "revision_id": freeze.REVISION_ID,
        "wikitext_sha256": audit["wikitext_sha256"],
        "baseline_extraction_profile": freeze.EXTRACTION_PROFILE,
        "baseline_identity": baseline_identity,
        "marker_excluded_identity": candidate_identity,
        "marker_count": 9, "removed_marker_inner_characters": 27,
        "rendered_reconstruction_verified": True,
        "whitespace_reflow_verified": True,
        "heading_policy": "UNCHANGED",
        "analyzer": {"schema_version": SCHEMA_VERSION,
                     "metric_contract_id": METRIC_CONTRACT_ID,
                     "profiles": a["profiles"], "vocabulary_dictionary_dependency": None},
        "metric_rows": rows,
        "status": "DIAGNOSTIC_ONLY_NOT_ADOPTED",
        "print_collation": "NOT_RUN", "editorial_attribution": "UNKNOWN",
        "public_tag_rights_cleared": False, "m2_parity_admissible": False,
        "source_text_included": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision-manifest", type=Path, required=True)
    parser.add_argument("--body-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = build_receipt(json.loads(args.revision_manifest.read_text(encoding="utf-8")),
                                json.loads(args.body_manifest.read_text(encoding="utf-8")))
        diagnostic.write_new(args.output, receipt)
    except Exception:
        parser.exit(2, "HYPERBOLOID_MARKER_IMPACT_REFUSED\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
