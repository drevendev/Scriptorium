"""Source-free editorial-scope diagnostic for the frozen Hyperboloid witness.

This is an inventory, not a new extraction policy or rights decision.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from . import hyperboloid_freeze as freeze

_MARKER = re.compile(r"<sup>\s*<u>(.*?)</u>\s*</sup>", re.IGNORECASE | re.DOTALL)
_LABEL = re.compile(r"\[([1-9])(\]|\})")
_NUMBER = re.compile(r"[1-9][0-9]{0,2}")
_LINK_PREFIX = re.compile(r"\[https?://[^\s\[\]]+[ \t]+$", re.IGNORECASE)


def scope_inventory(wikitext: str) -> dict:
    """Classify only source-bound structural spans; never return their contents."""
    source = freeze._strip_leading_template(wikitext, "Отексте")
    freeze._validate_observed_markup(source)
    source = freeze._strip_trailing_categories(source)
    headings = list(freeze._HEADING3_RE.finditer(source))
    positions = [heading.start() for heading in headings]
    labels = [heading.group("text").strip() for heading in headings]
    markers = list(_MARKER.finditer(source))
    shapes = Counter()
    ordinals = []
    locations = Counter()
    link_wrappers = 0
    for marker in markers:
        label = _LABEL.fullmatch(marker.group(1).strip())
        if label:
            ordinals.append(int(label.group(1)))
            shapes["bracketed_digit" if label.group(2) == "]" else "mixed_closer_digit"] += 1
        else:
            shapes["unclassified"] += 1
        # Count the preceding heading ordinal (0 means pre-heading), not text.
        locations[bisect_right(positions, marker.start())] += 1
        line_start = source.rfind("\n", 0, marker.start()) + 1
        if (_LINK_PREFIX.search(source[line_start:marker.start()])
                and source[marker.end():marker.end()+1] == "]"):
            link_wrappers += 1
    return {
        "heading_count": len(headings),
        "numeric_heading_count": sum(bool(_NUMBER.fullmatch(label)) for label in labels),
        "first_heading_is_nonnumeric": bool(labels) and not bool(_NUMBER.fullmatch(labels[0])),
        "after_first_heading_exact_1_to_131": labels[1:] == [str(i) for i in range(1, 132)],
        "marker_count": len(markers),
        "marker_inner_character_count": sum(len(marker.group(1)) for marker in markers),
        "marker_shapes": dict(sorted(shapes.items())),
        "marker_labels_exact_1_to_9": ordinals == list(range(1, 10)),
        "markers_by_preceding_heading_ordinal": sorted(locations.items()),
        "explicit_external_link_wrapper_count": link_wrappers,
    }


def build_receipt(revision_manifest: dict, body_manifest: dict, *,
                  fetcher=freeze.fetch_pinned_wikitext) -> dict:
    """Bind the inventory to actual revision bytes and the unchanged frozen body."""
    observed = fetcher(title=freeze.TITLE, revision_id=freeze.REVISION_ID)
    if not isinstance(observed, dict):
        raise ValueError("missing pinned revision")
    raw = observed.get("wikitext")
    if not isinstance(raw, str):
        raise ValueError("missing pinned revision bytes")
    identity = revision_manifest.get("source_identity")
    encoded = raw.encode("utf-8")
    if not isinstance(identity, dict) or any(
        identity.get(key) != value for key, value in {
            "wikitext_character_count": len(raw),
            "wikitext_utf8_byte_count": len(encoded),
            "wikitext_sha256": sha256(encoded).hexdigest(),
        }.items()
    ):
        raise ValueError("pinned revision byte identity mismatch")
    freeze.validate_body_manifest(body_manifest)
    replayed = freeze.build_body_manifest(
        revision_manifest, fetcher=lambda **_: dict(observed)
    )
    if replayed != body_manifest:
        raise ValueError("frozen body replay mismatch")
    return {
        "receipt_version": "scriptorium-hyperboloid-editorial-scope-v1",
        "revision_id": freeze.REVISION_ID,
        "wikitext_sha256": identity["wikitext_sha256"],
        "baseline_body_sha256": replayed["literary_body_identity"]["raw_sha256"],
        "baseline_body_replayed": True,
        "inventory": scope_inventory(raw),
        "print_collation": "NOT_RUN",
        "editorial_attribution": "UNKNOWN",
        "metric_impact": "NOT_RUN",
        "public_tag_rights_cleared": False,
        "m2_parity_admissible": False,
        "source_text_included": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision-manifest", type=Path, required=True)
    parser.add_argument("--body-manifest", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = build_receipt(
            json.loads(args.revision_manifest.read_text(encoding="utf-8")),
            json.loads(args.body_manifest.read_text(encoding="utf-8")),
        )
    except Exception:
        # Do not echo provider responses, unexpected markup, or source fragments.
        parser.exit(2, "HYPERBOLOID_EDITORIAL_SCOPE_REFUSED\n")
    args.receipt.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
