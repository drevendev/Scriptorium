"""Audit explicit typo/NB templates in the unchanged frozen Karamazov body.

Only structural counts and revision identities leave this diagnostic. The sentinel
projection is an in-memory attribution check, not an alternative corpus or metric run.
"""
from __future__ import annotations

import argparse
from hashlib import sha1
import json
from pathlib import Path
import re

from . import karamazov_freeze as freeze
from . import karamazov_diagnostic as diagnostic
from .wikisource_replay import fetch_pinned_chapter_revisions

_START = re.compile(r"\{\{\s*(?:опечатка|nb)(?=\s*[|}])", re.IGNORECASE)
_MARKER_PREFIX = "SCRIPTORIUMEDITORIALPROBE"
VERSION = "scriptorium-karamazov-editorial-scope-v1"


class AuditRefusal(ValueError):
    """Fixed diagnostic codes; never interpolate source content."""


def segment_inventory(raw: str, kind: str) -> dict:
    """Prove template retention by unique substitution and exact body restoration."""
    baseline = freeze.extract_karamazov_body(raw, kind=kind)
    raw_count = len(_START.findall(raw))
    if kind == "front_matter":
        if _START.search(baseline):
            raise AuditRefusal("INDEX_MARKUP_RETAINED")
        return {
            "raw_candidate_starts": raw_count,
            "after_noinclude_starts": None,
            "after_editor_notes_starts": None,
            "scope": "INDEX_FRONT_MATTER_NOT_TEMPLATE_EXPANDED",
            "events": [],
        }

    noinclude = freeze._NOINCLUDE_RE.sub("", raw)
    cleaned = freeze._strip_wikisource_editor_notes(noinclude)
    if _MARKER_PREFIX in raw or _MARKER_PREFIX in baseline:
        raise AuditRefusal("SENTINEL_COLLISION")
    pieces = []
    events = []
    cursor = 0
    while match := _START.search(cleaned, cursor):
        end = freeze._find_balanced_template_end(cleaned, match.start())
        invocation = cleaned[match.start():end]
        parts = freeze._split_template_parts(invocation[2:-2])
        name = parts[0].strip().casefold()
        sentinel = f"{_MARKER_PREFIX}{len(events):06d}END"
        if name == "опечатка":
            # Use the production parser as the shape authority, not a second parser.
            replacement = freeze._unwrap_typo_templates(invocation)
            original = parts[1].strip()
            rendered = freeze.extract_transcription_body(
                '<div class="text">' + replacement + '</div>'
            )
            event = {
                "kind": "TYPO",
                "correction_class": parts[3].strip().upper(),
                "original_argument_chars": len(original),
                "corrected_argument_chars": len(replacement),
                "arguments_equal": original == replacement,
            }
            projected = sentinel
        elif name == "nb":
            if freeze._unwrap_nb_templates(invocation) != "NB ":
                raise AuditRefusal("NB_RENDER_DRIFT")
            rendered = "NB"
            event = {"kind": "NB"}
            projected = sentinel + " "
        else:
            raise AuditRefusal("UNKNOWN_TEMPLATE")
        pieces.extend((cleaned[cursor:match.start()], projected))
        events.append((sentinel, rendered, event))
        cursor = end
    pieces.append(cleaned[cursor:])
    if len(events) != len(_START.findall(cleaned)):
        raise AuditRefusal("NESTED_CANDIDATE")
    tagged = freeze.extract_karamazov_body("".join(pieces), kind=kind)
    for sentinel, rendered, event in events:
        count = tagged.count(sentinel)
        if count > 1:
            raise AuditRefusal("DUPLICATED_SENTINEL")
        event["retained_in_body"] = count == 1
        tagged = tagged.replace(sentinel, rendered)
    if tagged != baseline:
        raise AuditRefusal("BODY_RESTORATION_MISMATCH")
    return {
        "raw_candidate_starts": raw_count,
        "after_noinclude_starts": len(_START.findall(noinclude)),
        "after_editor_notes_starts": len(events),
        "scope": "EXACT_BODY_RESTORED",
        "events": [event for _, _, event in events],
    }


def build_receipt(manifest: dict, *, fetcher=fetch_pinned_chapter_revisions) -> dict:
    identities = diagnostic._pinned_manifest(manifest)
    sources = fetcher(identities)
    titles = {str(row["title"]) for row in identities}
    if not isinstance(sources, dict) or set(sources) != titles:
        raise AuditRefusal("SOURCE_INVENTORY_MISMATCH")
    for ordinal, identity in enumerate(identities, 1):
        raw = sources[str(identity["title"])]
        if (not isinstance(raw, str)
                or sha1(raw.encode("utf-8")).hexdigest() != identity["mediawiki_sha1"]):
            raise AuditRefusal(f"RAW_SHA1_MISMATCH ordinal={ordinal}")
    replay = freeze.replay_manifest(manifest, fetcher=lambda _: sources)
    rows = []
    for ordinal, identity in enumerate(identities, 1):
        try:
            inventory = segment_inventory(sources[str(identity["title"])], str(identity["kind"]))
        except AuditRefusal as exc:
            raise AuditRefusal(f"{exc} ordinal={ordinal}") from None
        except ValueError:
            raise AuditRefusal(f"SEGMENT_PROJECTION_REFUSED ordinal={ordinal}") from None
        rows.append({
            "ordinal": ordinal,
            "revision_id": identity["revision_id"],
            **inventory,
        })
    events = [event for row in rows for event in row["events"]]
    return {
        "receipt_version": VERSION,
        "candidate_id": freeze.CANDIDATE_ID,
        "extraction_profile": freeze.EXTRACTION_PROFILE,
        "baseline_body_identity": replay["composite_identity"],
        "raw_sha1_verified_segments": len(rows),
        "segments": rows,
        "retained_typo_count": sum(e["kind"] == "TYPO" and e["retained_in_body"] for e in events),
        "retained_nb_count": sum(e["kind"] == "NB" and e["retained_in_body"] for e in events),
        "discarded_processed_count": sum(not e["retained_in_body"] for e in events),
        "print_collation": "NOT_RUN",
        "editorial_attribution": "UNKNOWN",
        "metric_impact": "NOT_RUN",
        "public_tag_rights_cleared": False,
        "m2_parity_admissible": False,
        "source_text_included": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = build_receipt(json.loads(args.manifest.read_text(encoding="utf-8")))
        diagnostic.write_new(args.output, receipt)
    except AuditRefusal as exc:
        parser.exit(2, f"KARAMAZOV_EDITORIAL_SCOPE_REFUSED {exc}\n")
    except Exception:
        parser.exit(2, "KARAMAZOV_EDITORIAL_SCOPE_REFUSED REPLAY_OR_IO\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
