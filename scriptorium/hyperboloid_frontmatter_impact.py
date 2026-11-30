"""Source-bound frontmatter sensitivity; never changes the frozen witness."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from enum import Enum
import json
from pathlib import Path

from . import hyperboloid_diagnostic as diagnostic
from . import hyperboloid_editorial_scope as scope
from . import hyperboloid_freeze as freeze
from . import hyperboloid_marker_impact as impact
from .metrics import analyze_deterministic_metrics, METRIC_CONTRACT_ID, SCHEMA_VERSION


_TITLE = "Алексей Николаевич Толстой. Гиперболоид инженера Гарина"


class RefusalCode(Enum):
    INPUT_MANIFEST = "INPUT_MANIFEST"
    PIN_VALIDATION = "PIN_VALIDATION"
    SOURCE_FETCH = "SOURCE_FETCH"
    SOURCE_BINDING = "SOURCE_BINDING"
    STRUCTURE_PRECHECK = "STRUCTURE_PRECHECK"
    HEADING_COUNT = "HEADING_COUNT"
    NUMBERED_SEQUENCE = "NUMBERED_SEQUENCE"
    FINAL_ORNAMENT = "FINAL_ORNAMENT"
    TITLE_RENDER = "TITLE_RENDER"
    TITLE_MISMATCH = "TITLE_MISMATCH"
    PART_RENDER = "PART_RENDER"
    EMPTY_PREFIX = "EMPTY_PREFIX"
    FIRST_CHAPTER_BOUNDARY = "FIRST_CHAPTER_BOUNDARY"
    BASELINE_RECONSTRUCTION = "BASELINE_RECONSTRUCTION"
    TITLE_PREFIX = "TITLE_PREFIX"
    NOTE_MISSING = "NOTE_MISSING"
    PREFIX_MARKER = "PREFIX_MARKER"
    BODY_IDENTITY = "BODY_IDENTITY"
    BASELINE_IDENTITY = "BASELINE_IDENTITY"
    ANALYSIS = "ANALYSIS"
    NORMALIZATION_IDENTITY = "NORMALIZATION_IDENTITY"
    METRIC_COMPARISON = "METRIC_COMPARISON"
    OUTPUT = "OUTPUT"
    UNCLASSIFIED = "UNCLASSIFIED"


class FrontmatterRefusal(ValueError):
    def __init__(self, code: RefusalCode):
        self.code = code
        super().__init__(code.value)


@contextmanager
def _stage(code: RefusalCode):
    """Translate upstream exceptions into fixed source-free stage codes."""
    try:
        yield
    except FrontmatterRefusal:
        raise
    except Exception:
        raise FrontmatterRefusal(code) from None


def project_without_frontmatter(raw: str) -> tuple[str, str, dict]:
    """Split only at the first numbered chapter; verify the entire rendered suffix."""
    with _stage(RefusalCode.STRUCTURE_PRECHECK):
        source = freeze._strip_leading_template(raw, "Отексте")
        freeze._validate_observed_markup(source)
        literary = freeze._strip_trailing_categories(source)
    headings = list(freeze._HEADING3_RE.finditer(literary))
    labels = [h.group("text").strip() for h in headings]
    if len(labels) != 132:
        raise FrontmatterRefusal(RefusalCode.HEADING_COUNT)
    if labels[1:-1] != [str(i) for i in range(1, 131)]:
        raise FrontmatterRefusal(RefusalCode.NUMBERED_SEQUENCE)
    # The pinned rendered view identifies the final heading as three separated
    # asterisks. Compare the same rendered surface as the title, not raw wiki
    # markup (which may contain spacing entities or emphasis). The full suffix
    # reconstruction below still preserves the frozen rendering byte-for-byte.
    with _stage(RefusalCode.FINAL_ORNAMENT):
        ornament = impact._render(headings[-1].group())
    if " ".join(ornament.split()) != "* * *":
        raise FrontmatterRefusal(RefusalCode.FINAL_ORNAMENT)
    with _stage(RefusalCode.TITLE_RENDER):
        title = impact._render(headings[0].group())
    if " ".join(title.split()) != _TITLE:
        raise FrontmatterRefusal(RefusalCode.TITLE_MISMATCH)
    cut = headings[1].start()
    if any(m.start() < cut for m in freeze._SUP_U_PAIR_RE.finditer(literary)):
        raise FrontmatterRefusal(RefusalCode.PREFIX_MARKER)
    with _stage(RefusalCode.PART_RENDER):
        prefix = impact._render(literary[:cut])
        candidate = impact._render(literary[cut:])
        baseline = freeze.extract_literary_body(raw)
    if not prefix:
        raise FrontmatterRefusal(RefusalCode.EMPTY_PREFIX)
    if not candidate.startswith("1\n\n"):
        raise FrontmatterRefusal(RefusalCode.FIRST_CHAPTER_BOUNDARY)
    if baseline != prefix + "\n\n" + candidate:
        raise FrontmatterRefusal(RefusalCode.BASELINE_RECONSTRUCTION)
    if not prefix.startswith(title):
        raise FrontmatterRefusal(RefusalCode.TITLE_PREFIX)
    if not prefix[len(title):].strip():
        raise FrontmatterRefusal(RefusalCode.NOTE_MISSING)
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
    with _stage(RefusalCode.PIN_VALIDATION):
        diagnostic._validate_pins(revision, body)
    with _stage(RefusalCode.SOURCE_FETCH):
        observed = fetcher(title=freeze.TITLE, revision_id=freeze.REVISION_ID)
    with _stage(RefusalCode.SOURCE_BINDING):
        audit = scope.build_receipt(revision, body, fetcher=lambda **_: dict(observed))
    baseline, candidate, structure = project_without_frontmatter(observed["wikitext"])
    with _stage(RefusalCode.BODY_IDENTITY):
        baseline_identity = freeze._body_identity(baseline)
        candidate_identity = freeze._body_identity(candidate)
    if baseline_identity != body["literary_body_identity"]:
        raise FrontmatterRefusal(RefusalCode.BASELINE_IDENTITY)
    with _stage(RefusalCode.ANALYSIS):
        a, b = map(analyze_deterministic_metrics, (baseline, candidate))
    if (a["normalized_sha256"] != baseline_identity["normalized_sha256"]
            or b["normalized_sha256"] != candidate_identity["normalized_sha256"]):
        raise FrontmatterRefusal(RefusalCode.NORMALIZATION_IDENTITY)
    with _stage(RefusalCode.METRIC_COMPARISON):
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
        with _stage(RefusalCode.INPUT_MANIFEST):
            revision = json.loads(args.revision_manifest.read_text(encoding="utf-8"))
            body = json.loads(args.body_manifest.read_text(encoding="utf-8"))
        receipt = build_receipt(revision, body)
        with _stage(RefusalCode.OUTPUT):
            diagnostic.write_new(args.output, receipt)
    except FrontmatterRefusal as exc:
        code = exc.code if isinstance(exc.code, RefusalCode) else RefusalCode.UNCLASSIFIED
        parser.exit(2, f"HYPERBOLOID_FRONTMATTER_IMPACT_REFUSED {code.value}\n")
    except Exception:
        parser.exit(2, "HYPERBOLOID_FRONTMATTER_IMPACT_REFUSED UNCLASSIFIED\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
