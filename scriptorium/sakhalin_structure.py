"""Inventory revision-bound parser metadata, never request literary-body content."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from .sakhalin_pinned_revisions import DEFAULT_MANIFEST, MANIFEST_SHA256, load_pins, replay
from .wikisource_freeze import _api_query

PROFILE = "scriptorium-sakhalin-parser-metadata-v1"
HEADING_LABELS = {"примечания": "NOTES_LABEL", "комментарии": "COMMENTARY_LABEL",
                  "содержание": "CONTENTS_LABEL"}


def inspect_chapter(row, payload):
    """Keep counts and fixed labels, not arbitrary headings or dependency titles."""
    if not isinstance(payload, dict) or set(payload) != {"parse"}:
        raise ValueError("unexpected structure response")
    parsed = payload["parse"]
    if not isinstance(parsed, dict) or set(parsed) - {
        "title", "pageid", "revid", "tocdata", "showtoc", "templates"
    }:
        raise ValueError("unexpected parser fields")
    if (type(parsed.get("pageid")) is not int or parsed["pageid"] != row["page_id"]
        or type(parsed.get("revid")) is not int or parsed["revid"] != row["revision_id"]
        or parsed.get("title") != row["title"]):
        raise ValueError("parser revision identity mismatch")
    toc = parsed.get("tocdata")
    if not isinstance(toc, dict) or set(toc) - {"sections", "extensionData"}:
        raise ValueError("unexpected TOC metadata")
    sections, templates = toc.get("sections"), parsed.get("templates")
    if not isinstance(sections, list) or not isinstance(templates, list):
        raise ValueError("missing parser inventories")
    headings = []
    for section in sections:
        if not isinstance(section, dict):
            raise ValueError("invalid section metadata")
        line, origin = section.get("line", ""), section.get("fromTitle")
        level = section.get("hLevel", -1)
        if (not isinstance(line, str) or (origin is not None and not isinstance(origin, str))
            or type(level) is not int or level not in (-1, 1, 2, 3, 4, 5, 6)):
            raise ValueError("invalid heading metadata")
        # Only exact plain labels are recognized. HTML, prose and unknown labels stay OTHER.
        kind = HEADING_LABELS.get(line.strip().casefold(), "OTHER")
        origin_kind = ("UNKNOWN" if not origin else "SAME_PAGE" if
                       origin.replace("_", " ") == row["title"] else "OTHER_PAGE")
        headings.append({"kind": kind, "origin": origin_kind,
                         "heading_level": None if level == -1 else level})
    namespaces = Counter()
    seen = set()
    for template in templates:
        if (not isinstance(template, dict) or type(template.get("ns")) is not int
            or not isinstance(template.get("title"), str) or not template["title"]):
            raise ValueError("invalid dependency metadata")
        identity = (template["ns"], template["title"])
        if identity in seen:
            raise ValueError("duplicate parser dependency")
        seen.add(identity)
        kind = {10: "TEMPLATE", 828: "MODULE"}.get(template["ns"], "OTHER")
        namespaces[kind] += 1
    return {"ordinal": row["ordinal"], "page_id": row["page_id"],
            "revision_id": row["revision_id"], "reported_headings": headings,
            "reported_dependency_counts": dict(sorted(namespaces.items())),
            "reported_dependency_total": len(seen)}


def inventory(raw: bytes, *, query=_api_query):
    rows = load_pins(raw)
    replay(raw, query=query)  # Fail on drift before parsing any historical revision.
    chapters = []
    for row in rows[1:]:
        try:
            payload = query({"action": "parse", "oldid": str(row["revision_id"]),
                             "prop": "tocdata|templates|revid", "parser": "legacy"})
            chapters.append(inspect_chapter(row, payload))
        except (ValueError, RuntimeError) as exc:
            # Never include arbitrary returned data, including provider headings, in logs.
            raise ValueError(f"parser metadata inventory refused: chapter {row['ordinal']}, "
                             f"revision {row['revision_id']}") from None
    return {"profile": PROFILE, "manifest_sha256": MANIFEST_SHA256,
            "chapter_count": len(chapters), "chapters": chapters,
            "scope": "CURRENT_LEGACY_PARSER_METADATA_ON_PINNED_REVISIONS",
            "historical_template_identity": "UNVERIFIED",
            "heading_attribution": "UNVERIFIED", "table_inventory": "NOT_RUN",
            "synopsis_inventory": "NOT_RUN", "literary_body": "NOT_RUN",
            "editorial_rights": "UNVERIFIED", "fantlab_input_identity": "UNKNOWN",
            "corpus_admitted": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = inventory(args.manifest.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
