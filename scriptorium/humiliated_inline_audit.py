"""Source-free inventory of retained inline markup in the pinned Dostoevsky witness."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re

from . import humiliated_diagnostic as diag
from .text import normalize_text

_RAW = "c8e46b8a1948d34b5fc0fb6db8091c990701eeae0c09a8ef83d941dce6131d68"
_SHA1 = "66ded54ed2d25446ed515a5ab5a418dece2de68d"
_BODY = "ffc6825db7f442c7df93136e8ddf90ce44be8801cdbaa727d5fe642db3fad8fa"
_TAG = re.compile(r"</?(?:sup|u)>")
_VERSION = "scriptorium-humiliated-inline-audit-v1"


def _classify(value: str) -> str:
    compact = "".join(value.split())
    if not compact:
        return "EMPTY_OR_SPACE"
    if compact.isdecimal():
        return "DECIMAL"
    if compact.isalpha():
        return "LETTERS"
    if any(c.isalpha() or c.isnumeric() for c in compact):
        return "MIXED"
    return "OTHER_SYMBOLS"


def _projection_events(wikitext: str, canonical: str) -> list[tuple[int, str, int, int]]:
    """Independently reconstruct the extractor projection and locate tag spans.

    Section ordinals are one-based in expected_headings(), not printed pages.
    Nested tags count separately; character totals may overlap.
    """
    title = diag._TITLE_HEADING.search(wikitext)
    if title is None:
        raise ValueError("missing title boundary")
    novel = wikitext[title.end():].partition("=== Комментарии ===")[0]
    start = novel.find("=== Глава I ===")
    if start < 0:
        raise ValueError("missing opening chapter")
    novel = novel[start:]
    headings = list(diag._HEADINGS.finditer(novel))
    if tuple(m.group(1).strip().replace("\u00a0", " ") for m in headings) != diag.expected_headings()[2:]:
        raise ValueError("inline audit section inventory drift")
    chunks: list[str] = []
    events: list[tuple[int, str, int, int]] = []
    offset = 0
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(novel)
        segment = "\n" + re.sub(r"'{2,5}", "", novel[heading.end():end])
        stack: list[tuple[str, int]] = []
        cursor = 0
        for match in _TAG.finditer(segment):
            chunk = segment[cursor:match.start()]
            chunks.append(chunk)
            offset += len(chunk)
            token = match.group()
            name = token.strip("</>")
            if token.startswith("</"):
                if not stack or stack[-1][0] != name:
                    raise ValueError("inline audit mismatched or cross-section tag")
                _, left = stack.pop()
                events.append((i + 3, name, left, offset))
            else:
                stack.append((name, offset))
            cursor = match.end()
        if stack:
            raise ValueError("inline audit unclosed or cross-section tag")
        chunk = segment[cursor:]
        chunks.append(chunk)
        offset += len(chunk)
    projected = "".join(chunks)
    if projected.strip() + "\n" != canonical:
        raise ValueError("inline audit projection differs from canonical body")
    left_trim = len(projected) - len(projected.lstrip())
    right_trim = len(projected.rstrip())
    # Clamp to the retained body, then express offsets in canonical coordinates.
    return [(section, tag, min(max(left, left_trim), right_trim) - left_trim,
             min(max(right, left_trim), right_trim) - left_trim)
            for section, tag, left, right in events]


def _inventory(wikitext: str, canonical: str) -> list[dict]:
    counts: Counter = Counter()
    chars: Counter = Counter()
    for section, tag, left, right in _projection_events(wikitext, canonical):
        value = canonical[left:right]
        key = (section, tag, _classify(value))
        counts[key] += 1
        chars[key] += len(value)
    return [
        {"section_ordinal": section, "tag": tag, "structural_class": kind,
         "occurrences": counts[(section, tag, kind)],
         "retained_characters": chars[(section, tag, kind)]}
        for section, tag, kind in sorted(counts)
    ]


def _pinned_body(*, fetcher=diag.fetch_pinned_wikitext) -> tuple[str, str]:
    observed = fetcher(title=diag.TITLE, revision_id=diag.REVISION_ID)
    raw = observed.get("wikitext")
    if not isinstance(raw, str):
        raise ValueError("missing pinned wikitext")
    encoded = raw.encode("utf-8")
    expected = {
        "title": diag.TITLE, "revision_id": diag.REVISION_ID,
        "page_id": 1016220, "revision_timestamp": "2025-08-29T08:05:37Z",
        "mediawiki_sha1": _SHA1, "wikitext_sha256": _RAW,
        "wikitext_character_count": len(raw), "wikitext_utf8_byte_count": len(encoded),
    }
    if any(observed.get(key) != value for key, value in expected.items()) or (
        sha256(encoded).hexdigest() != _RAW or sha1(encoded).hexdigest() != _SHA1
    ):
        raise ValueError("inline audit source pin mismatch")
    canonical = diag.extract_literary_body(raw)
    if (len(canonical) != 713925 or sha256(canonical.encode("utf-8")).hexdigest() != _BODY
            or sha256(normalize_text(canonical).encode("utf-8")).hexdigest() != _BODY):
        raise ValueError("inline audit canonical body pin mismatch")
    return raw, canonical


def build_audit(*, fetcher=diag.fetch_pinned_wikitext) -> dict:
    raw, canonical = _pinned_body(fetcher=fetcher)
    rows = _inventory(raw, canonical)
    return {
        "version": _VERSION, "candidate_id": diag.CANDIDATE,
        "revision_id": diag.REVISION_ID, "wikitext_sha256": _RAW,
        "canonical_body_sha256": _BODY, "extraction_profile": diag.PROFILE,
        "section_ordinal_basis": "one_based_expected_headings",
        "nested_tag_totals_may_overlap": True,
        "rows": rows, "total_occurrences": sum(row["occurrences"] for row in rows),
        "editorial_attribution": "NOT_RUN", "print_collation": "NOT_RUN",
        "public_rights_clearance": False, "m2_weight": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = build_audit()
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print("HUMILIATED_INLINE_AUDIT=PASS; occurrences=" + str(receipt["total_occurrences"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
