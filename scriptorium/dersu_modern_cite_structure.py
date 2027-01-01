"""Source-free structural diagnostic of literal Cite tags on pinned Dersu chapters.

No template expansion, rendered ownership, synopsis/body extraction or rights inference.
Group/name values stay in memory and never enter the receipt.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .dersu_modern_apparatus import describe, HEADING, HEADINGS
from .dersu_modern_pinned_replay import load_receipt, RECEIPT_SHA256
from .wikisource_replay import fetch_pinned_chapter_revisions

PROFILE = "scriptorium-dersu-literal-cite-structure-v1"
START = re.compile(r"<!--|<\s*/?\s*(?:references|ref|nowiki|pre|syntaxhighlight|source|math)\b", re.I)
TAG = re.compile(r"<(/?)(references|ref|nowiki|pre|syntaxhighlight|source|math)\b((?:[^<>\"']|\"[^\"<>]*\"|'[^'<>]*')*)>", re.I)
ATTR = re.compile(r"""\s+([A-Za-z][A-Za-z0-9_-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>/]+))""")
OPAQUE = {"nowiki", "pre", "syntaxhighlight", "source", "math"}


def attributes(tail, allowed):
    attrs = {}
    while tail.strip():
        match = ATTR.match(tail)
        if not match:
            raise ValueError("ATTRIBUTE_SHAPE")
        key = match[1].lower()
        value = next(v for v in match.groups()[1:] if v is not None)
        if key not in allowed or key in attrs or not value.strip() or any(c in value for c in "{}&\r\n"):
            raise ValueError("ATTRIBUTE_SHAPE")
        attrs[key] = value
        tail = tail[match.end():]
    return attrs


def scan(source):
    counts = Counter(dict.fromkeys((
        "ref_definitions", "ref_uses", "named_definitions", "anonymous_definitions",
        "grouped_refs", "default_refs", "references_lists", "grouped_lists",
        "definitions_inside_list", "opaque_regions", "comments",
        "author_heading_lists", "publisher_heading_lists", "mixed_heading_lists",
        "generic_heading_lists", "other_heading_lists",
    ), 0))
    labels = {"author_note_heading": "author_heading_lists",
              "publisher_note_heading": "publisher_heading_lists",
              "publisher_editor_note_heading": "mixed_heading_lists",
              "generic_note_heading": "generic_heading_lists"}
    definitions, uses, groups, list_groups = Counter(), Counter(), set(), set()
    # Mask excluded spans without changing character offsets or line boundaries.
    masked = list(source)
    def mask(start, end):
        for i in range(start, end):
            if masked[i] not in "\r\n":
                masked[i] = " "
    pos = 0
    ref = None
    listing = None
    lists = []
    while match := START.search(source, pos):
        start = match.start()
        if match[0] == "<!--":
            end = source.find("-->", start + 4)
            if end < 0:
                raise ValueError("UNCLOSED_COMMENT")
            pos = end + 3
            mask(start, pos)
            counts["comments"] += 1
            continue
        tag = TAG.match(source, start)
        if not tag:
            raise ValueError("TAG_SHAPE")
        close, kind, tail = tag.groups()
        kind = kind.lower()
        tail = tail.rstrip()
        self_closing = tail.endswith("/")
        if self_closing:
            tail = tail[:-1]
        pos = tag.end()
        if kind in OPAQUE:
            if close:
                raise ValueError("OPAQUE_SHAPE")
            if not self_closing:
                ending = re.compile(r"</" + kind + r"\s*>", re.I).search(source, pos)
                if ending is None:
                    raise ValueError("OPAQUE_SHAPE")
                pos = ending.end()
            mask(start, pos)
            counts["opaque_regions"] += 1
            continue
        if close:
            if tail.strip() or self_closing:
                raise ValueError("TAG_SHAPE")
            if kind == "ref":
                if ref is None:
                    raise ValueError("REF_NESTING")
                mask(ref, pos)
                ref = None
            else:
                if listing is None or ref is not None:
                    raise ValueError("LIST_NESTING")
                mask(listing[0], pos)
                listing = None
            continue
        if ref is not None:
            raise ValueError("REF_NESTING")
        attrs = attributes(tail, {"group", "name"} if kind == "ref" else {"group"})
        group = attrs.get("group", "")
        if kind == "references":
            if listing is not None:
                raise ValueError("LIST_NESTING")
            counts["references_lists"] += 1
            counts["grouped_lists"] += bool(group)
            list_groups.add(group)
            lists.append((start, group))
            if self_closing:
                mask(start, pos)
            else:
                listing = (start, group)
            continue
        groups.add(group)
        counts["grouped_refs" if group else "default_refs"] += 1
        name = attrs.get("name")
        key = (group, name)
        if self_closing:
            if not name or listing is not None:
                raise ValueError("REF_USE_SHAPE")
            uses[key] += 1
            counts["ref_uses"] += 1
            mask(start, pos)
        else:
            counts["ref_definitions"] += 1
            counts["named_definitions" if name else "anonymous_definitions"] += 1
            if name:
                definitions[key] += 1
            if listing is not None:
                counts["definitions_inside_list"] += 1
                # Do not silently inherit a group's semantics from its container.
                if group != listing[1]:
                    raise ValueError("LIST_GROUP_MISMATCH")
            ref = start
    if ref is not None or listing is not None:
        raise ValueError("UNCLOSED_CITE")
    headings = [(m.start(), HEADINGS.get(m[2].strip())) for m in HEADING.finditer("".join(masked))]
    for offset, _ in lists:
        preceding = [label for start, label in headings if start < offset]
        label = preceding[-1] if preceding else None
        counts[labels.get(label, "other_heading_lists")] += 1
    return {
        **counts,
        "distinct_ref_groups_including_default": len(groups),
        "distinct_list_groups_including_default": len(list_groups),
        "ref_groups_without_literal_list": len(groups - list_groups),
        "list_groups_without_literal_ref": len(list_groups - groups),
        "named_uses_without_literal_definition": sum(n for k, n in uses.items() if k not in definitions),
        "duplicate_named_definition_keys": sum(n > 1 for n in definitions.values()),
    }


REFUSALS = {"ATTRIBUTE_SHAPE", "UNCLOSED_COMMENT", "TAG_SHAPE", "OPAQUE_SHAPE",
            "REF_NESTING", "LIST_NESTING", "REF_USE_SHAPE", "LIST_GROUP_MISMATCH",
            "UNCLOSED_CITE"}


def audit(raw, *, fetcher=fetch_pinned_chapter_revisions):
    rows = load_receipt(raw)[1:]
    try:
        sources = fetcher(rows)
        if not isinstance(sources, dict) or set(sources) != {row["title"] for row in rows}:
            raise ValueError("inventory mismatch")
        records = []
        for row in rows:
            source = sources[row["title"]]
            identity = describe(row, source)
            result = {k: identity[k] for k in ("ordinal", "revision_id", "raw_sha256")}
            try:
                result.update(status="PARSED_LITERAL_SUBSET", counts=scan(source))
            except ValueError as exc:
                result.update(status="REFUSED", reason=str(exc) if str(exc) in REFUSALS else "UNCLASSIFIED")
            records.append(result)
    except (TypeError, ValueError, RuntimeError, OSError, KeyError) as exc:
        raise ValueError("pinned cite inventory refused") from None
    return {
        "profile": PROFILE,
        "receipt_sha256": RECEIPT_SHA256,
        "scope": "LITERAL_CITE_SUBSET_NO_TEMPLATE_EXPANSION",
        "verified_raw_chapters": len(records),
        "parsed_chapters": sum(row["status"] == "PARSED_LITERAL_SUBSET" for row in records),
        "chapters": records,
        "author_editor_attribution": "UNVERIFIED",
        "rendered_scope": "NOT_RUN",
        "synopsis_scope": "NOT_RUN",
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "size_threshold": "NOT_RUN",
        "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = audit(args.manifest.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
