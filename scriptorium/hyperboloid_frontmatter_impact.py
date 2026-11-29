"""Source-bound frontmatter sensitivity; never changes the frozen witness."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import hyperboloid_diagnostic as diagnostic
from . import hyperboloid_editorial_scope as scope
from . import hyperboloid_freeze as freeze
from . import hyperboloid_marker_impact as impact
from .metrics import analyze_deterministic_metrics, METRIC_CONTRACT_ID, SCHEMA_VERSION


_TITLE = "Алексей Николаевич Толстой. Гиперболоид инженера Гарина"


def project_without_frontmatter(raw: str) -> tuple[str, str, dict]:
    """Split only at the first numbered chapter; verify the entire rendered suffix."""
    source = freeze._strip_leading_template(raw, "Отексте")
    freeze._validate_observed_markup(source)
    literary = freeze._strip_trailing_categories(source)
    headings = list(freeze._HEADING3_RE.finditer(literary))
    labels = [h.group("text").strip() for h in headings]
    if (len(labels) != 132
            or labels[1:-1] != [str(i) for i in range(1, 131)]
            or " ".join(labels[-1].split()) != "* * *"):
        raise ValueError("chapter or final ornament shape drift")
    title = impact._render(headings[0].group())
    if " ".join(title.split()) != _TITLE:
        raise ValueError("frontmatter title shape drift")
    cut = headings[1].start()
    prefix = impact._render(literary[:cut])
    candidate = impact._render(literary[cut:])
    baseline = freeze.extract_literary_body(raw)
    if not prefix or not candidate.startswith("1\n\n"):
        raise ValueError("frontmatter or first chapter boundary drift")
    if baseline != prefix + "\n\n" + candidate:
        raise ValueError("frontmatter split does not reconstruct baseline")
    if not prefix.startswith(title) or not prefix[len(title):].strip():
        raise ValueError("frontmatter note missing")
    return baseline, candidate, {
        "numbered_chapters": 130,
        "numbered_sequence_exact": True,
        "title_heading_verified": True,
        "final_ornament_preserved": True,
        "removed_rendered_prefix_character_count": len(prefix),
        "removed_separator_character_count": 2,
        "removed_title_character_count": len(title),
        "remaining_frontmatter_character_count": len(prefix) - len(title),
        "complete_suffix_byte_identity_verified": True,
    }


def build_receipt(revision: dict, body: dict, *, fetcher=freeze.fetch_pinned_wikitext) -> dict:
    diagnostic._validate_pins(revision, body)
    observed = fetcher(title=freeze.TITLE, revision_id=freeze.REVISION_ID)
    audit = scope.build_receipt(revision, body, fetcher=lambda **_: dict(observed))
    baseline, candidate, structure = project_without_frontmatter(observed["wikitext"])
    baseline_identity = freeze._body_identity(baseline)
    candidate_identity = freeze._body_identity(candidate)
    if baseline_identity != body["literary_body_identity"]:
        raise ValueError("baseline identity drift")
    a, b = map(analyze_deterministic_metrics, (baseline, candidate))
    if (a["normalized_sha256"] != baseline_identity["normalized_sha256"]
            or b["normalized_sha256"] != candidate_identity["normalized_sha256"]):
        raise ValueError("normalization identity drift")
    rows = impact.compare_metrics(a, b)
    return {
        "receipt_version": "scriptorium-hyperboloid-frontmatter-sensitivity-v1",
        "revision_id": freeze.REVISION_ID,
        "wikitext_sha256": audit["wikitext_sha256"],
        "baseline_extraction_profile": freeze.EXTRACTION_PROFILE,
        "baseline_identity": baseline_identity,
        "frontmatter_excluded_identity": candidate_identity,
        "structure": structure,
        "marker_policy": "UNCHANGED",
        "chapter_and_ornament_policy": "UNCHANGED",
        "analyzer": {"schema_version": SCHEMA_VERSION,
                     "metric_contract_id": METRIC_CONTRACT_ID,
                     "profiles": a["profiles"], "vocabulary_dictionary_dependency": None},
        "metric_rows": [
            {("frontmatter_excluded" + key[len("marker_excluded"):]
              if key.startswith("marker_excluded") else key): value
             for key, value in row.items()}
            for row in rows
        ],
        "status": "DIAGNOSTIC_ONLY_NOT_ADOPTED",
        "print_collation": "NOT_RUN",
        "editorial_attribution": "UNKNOWN",
        "public_tag_rights_cleared": False,
        "m2_parity_admissible": False,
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
        parser.exit(2, "HYPERBOLOID_FRONTMATTER_IMPACT_REFUSED\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
