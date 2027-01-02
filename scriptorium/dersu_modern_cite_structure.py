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



NOTE_LIST_PREFIX = re.compile(r"^[ \t]*\{\{[ \t]*[Пп]римечания(?=[ \t|}]|$)")
NOTE_LIST = re.compile(
    r"^[ \t]*\{\{[ \t]*[Пп]римечания[ \t]*"
    r"(?:\|[ \t]*group[ \t]*=[ \t]*([\w-]+)[ \t]*)?\}\}[ \t]*$"
)
# Observed in the public current chapter I (revision 5835352):
# double-quoted dotted group argument, not an HTML attribute.
# Compare the inner spelling only as a candidate; never assert expansion.
QUOTED_NOTE_LIST = re.compile(
    r'^[ \t]*\{\{[ \t]*[Пп]римечания[ \t]*\|[ \t]*group[ \t]*=[ \t]*'
    r'"([\w-]+(?:\.[\w-]+)*\.)"[ \t]*\}\}[ \t]*$'
)
BRACE_RUN = re.compile(r"\{(?:\{)+|\}(?:\})+")


def _note_list_candidates(source, masked, groups, list_groups, *, quoted_group_candidates=False):
    """Match only standalone literal template lines; never expand templates.

    The nearest visible literal heading is a candidate label, not attribution.
    Unknown syntax, nested calls and masked regions are not group matches.
    """
    counts = Counter(dict.fromkeys((
        "standalone_template_candidates", "unsupported_candidate_lines",
        "nested_or_uncertain_candidate_lines", "author_heading_candidates",
        "publisher_heading_candidates", "mixed_heading_candidates",
        "generic_heading_candidates", "other_heading_candidates",
    ), 0))
    labels = {
        "author_note_heading": "author_heading_candidates",
        "publisher_note_heading": "publisher_heading_candidates",
        "publisher_editor_note_heading": "mixed_heading_candidates",
        "generic_note_heading": "generic_heading_candidates",
    }
    by_group = Counter()
    by_label = {}
    quoted_by_group = Counter()
    quoted_labels = Counter(dict.fromkeys(labels.values(), 0))
    quoted_labels["other_heading_candidates"] = 0
    heading = None
    depth = 0
    uncertain = False
    for original, line in zip(source.split("\n"), masked.split("\n"), strict=True):
        original, line = original.rstrip("\r"), line.rstrip("\r")
        if depth == 0 and not uncertain:
            match = HEADING.fullmatch(line)
            if match:
                heading = HEADINGS.get(match[2].strip())
        if NOTE_LIST_PREFIX.match(line):
            candidate = NOTE_LIST.fullmatch(line)
            if depth or uncertain:
                counts["nested_or_uncertain_candidate_lines"] += 1
            elif candidate is None or line != original:
                counts["unsupported_candidate_lines"] += 1
                if quoted_group_candidates and line == original:
                    quoted = QUOTED_NOTE_LIST.fullmatch(line)
                    if quoted is not None:
                        quoted_by_group[quoted[1]] += 1
                        quoted_labels[labels.get(heading, "other_heading_candidates")] += 1
            else:
                group = candidate[1] or ""
                label = labels.get(heading, "other_heading_candidates")
                counts["standalone_template_candidates"] += 1
                counts[label] += 1
                by_group[group] += 1
                by_label.setdefault(group, set()).add(label)
        # Lexical brace balance is deliberately conservative, not MediaWiki
        # grammar. Odd runs or unmatched closures make subsequent depth unknown.
        for run in BRACE_RUN.finditer(line):
            token = run[0]
            if len(token) % 2:
                uncertain = True
            depth += len(token) // 2 * (1 if token[0] == "{" else -1)
            if depth < 0:
                uncertain = True
    candidates = set(by_group)
    missing = groups - list_groups
    result = {
        **counts,
        "distinct_candidate_groups_including_default": len(candidates),
        "missing_literal_list_groups_with_candidate": len(missing & candidates),
        "missing_literal_list_groups_without_candidate": len(missing - candidates),
        "candidate_groups_without_literal_ref": len(candidates - groups),
        "groups_with_multiple_candidate_lists": sum(n > 1 for n in by_group.values()),
        "groups_with_conflicting_candidate_heading_labels": sum(
            len(values) > 1 for values in by_label.values()
        ),
        "lexical_brace_balance_uncertain": uncertain or depth != 0,
    }
    if quoted_group_candidates:
        quoted_groups = set(quoted_by_group)
        still_missing = missing - candidates
        result["quoted_group_candidates"] = {
            "scope": "DOUBLE_QUOTED_TERMINAL_DOT_INNER_SPELLING_ONLY",
            "standalone_candidates": sum(quoted_by_group.values()),
            "distinct_groups": len(quoted_groups),
            "previously_unmatched_groups_with_candidate": len(still_missing & quoted_groups),
            "remaining_unmatched_groups": len(still_missing - quoted_groups),
            "groups_without_literal_ref": len(quoted_groups - groups),
            "groups_already_matched_by_v1": len(quoted_groups & candidates),
            "groups_with_multiple_quoted_candidates": sum(n > 1 for n in quoted_by_group.values()),
            **quoted_labels,
        }
    return result



# Chapter XIV's current source view and permanent-link footer show an
# extra closing pair after a literal comment invocation. This probe changes
# only the diagnostic mask, not the source or historical candidate profiles.
CHAPTER14_COMMENT_CLOSE = re.compile(
    r"\{\{comment\|1=[^{}\r\n|]+\|2=[^{}\r\n|]+(\}\}\}\})(?=\.)"
)
CHAPTER14_PIN = (14, 5644954, "7d14f621fa8edb7c2c29e74291cca3f3abb9b90d")


def _chapter14_brace_probe(source, masked, groups, list_groups):
    matches = list(CHAPTER14_COMMENT_CLOSE.finditer(masked))
    if len(matches) != 1:
        return {"status": "REFUSED_COMMENT_CLOSE_COUNT"}
    match = matches[0]
    if source[match.start():match.end()] != match[0]:
        return {"status": "REFUSED_MASKED_COMMENT"}
    start, end = match.span(1)
    depth = 0
    for run in BRACE_RUN.finditer(masked):
        token = run[0]
        if len(token) % 2:
            return {"status": "REFUSED_ODD_BRACE_RUN"}
        if run.span() == (start, end):
            if depth != 1:
                return {"status": "REFUSED_CLOSE_DEPTH"}
            depth -= 1
        else:
            depth += len(token) // 2 * (1 if token[0] == "{" else -1)
        if depth < 0:
            return {"status": "REFUSED_OTHER_UNDERFLOW"}
    if depth:
        return {"status": "REFUSED_REMAINING_DEPTH"}
    # Keep offsets and newlines; the extra pair is ignored only for the
    # lexical depth experiment. It remains in the source and rendered view.
    projected = masked[:end - 2] + "  " + masked[end:]
    candidate = _note_list_candidates(
        source, projected, groups, list_groups, quoted_group_candidates=True
    )
    if candidate["lexical_brace_balance_uncertain"]:
        return {"status": "REFUSED_PROJECTED_BALANCE"}
    return {
        "status": "SINGLE_SURPLUS_CLOSE_PAIR_MASK_PROBE",
        "surplus_closing_pairs": 1,
        "projected_note_list_candidates": candidate,
    }


def scan(source, *, template_candidates=False, quoted_group_candidates=False,
         chapter14_brace_probe=False, group_inventory=None, payload_inventory=None):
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
    private_groups = {}
    private_payloads = []
    ref_payload = None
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
                if payload_inventory is not None:
                    payload_group, payload_start = ref_payload
                    private_payloads.append((payload_group, source[payload_start:start]))
                mask(ref, pos)
                ref = None
                ref_payload = None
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
        private_groups.setdefault(group, Counter())["uses" if self_closing else "definitions"] += 1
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
            ref_payload = (group, pos)
    if ref is not None or listing is not None:
        raise ValueError("UNCLOSED_CITE")
    headings = [(m.start(), HEADINGS.get(m[2].strip())) for m in HEADING.finditer("".join(masked))]
    for offset, _ in lists:
        preceding = [label for start, label in headings if start < offset]
        label = preceding[-1] if preceding else None
        counts[labels.get(label, "other_heading_lists")] += 1
    result = {
        **counts,
        "distinct_ref_groups_including_default": len(groups),
        "distinct_list_groups_including_default": len(list_groups),
        "ref_groups_without_literal_list": len(groups - list_groups),
        "list_groups_without_literal_ref": len(list_groups - groups),
        "named_uses_without_literal_definition": sum(n for k, n in uses.items() if k not in definitions),
        "duplicate_named_definition_keys": sum(n > 1 for n in definitions.values()),
    }
    if template_candidates or quoted_group_candidates or chapter14_brace_probe:
        result["note_list_template_candidates"] = _note_list_candidates(
            source, "".join(masked), groups, list_groups,
            quoted_group_candidates=quoted_group_candidates or chapter14_brace_probe,
        )
    if chapter14_brace_probe:
        result["chapter14_brace_probe"] = _chapter14_brace_probe(
            source, "".join(masked), groups, list_groups
        )
    # Optional transient caller-owned inventory; never part of the public result.
    if group_inventory is not None:
        group_inventory.update(private_groups)
    if payload_inventory is not None:
        payload_inventory.extend(private_payloads)
    return result


REFUSALS = {"ATTRIBUTE_SHAPE", "UNCLOSED_COMMENT", "TAG_SHAPE", "OPAQUE_SHAPE",
            "REF_NESTING", "LIST_NESTING", "REF_USE_SHAPE", "LIST_GROUP_MISMATCH",
            "UNCLOSED_CITE"}


def audit(raw, *, fetcher=fetch_pinned_chapter_revisions, template_candidates=False,
          quoted_group_candidates=False, chapter14_brace_probe=False):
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
                result.update(status="PARSED_LITERAL_SUBSET", counts=scan(
                    source, template_candidates=template_candidates,
                    quoted_group_candidates=quoted_group_candidates or chapter14_brace_probe,
                    chapter14_brace_probe=chapter14_brace_probe and (
                        row["ordinal"], row["revision_id"], row["mediawiki_sha1"]
                    ) == CHAPTER14_PIN,
                ))
            except ValueError as exc:
                result.update(status="REFUSED", reason=str(exc) if str(exc) in REFUSALS else "UNCLASSIFIED")
            records.append(result)
    except (TypeError, ValueError, RuntimeError, OSError, KeyError) as exc:
        raise ValueError("pinned cite inventory refused") from None
    return {
        "profile": ("scriptorium-dersu-note-list-candidates-v3" if chapter14_brace_probe
                    else "scriptorium-dersu-note-list-candidates-v2" if quoted_group_candidates
                    else "scriptorium-dersu-note-list-candidates-v1" if template_candidates else PROFILE),
        "receipt_sha256": RECEIPT_SHA256,
        "scope": ("PINNED_XIV_SURPLUS_CLOSE_MASK_PROBE_NO_EXPANSION"
                  if chapter14_brace_probe else
                  "LITERAL_CITE_AND_QUOTED_GROUP_INNER_SPELLING_CANDIDATES_NO_EXPANSION"
                  if quoted_group_candidates else
                  "LITERAL_CITE_AND_STANDALONE_NOTE_LIST_CANDIDATES_NO_EXPANSION"
                  if template_candidates else "LITERAL_CITE_SUBSET_NO_TEMPLATE_EXPANSION"),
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
    parser.add_argument("--template-candidates", action="store_true",
                        help="include standalone literal note-list group candidates")
    parser.add_argument("--quoted-group-candidates", action="store_true",
                        help="include separate double-quoted dotted group spelling candidates")
    parser.add_argument("--chapter14-brace-probe", action="store_true",
                        help="include pinned XIV diagnostic-only surplus closing pair probe")
    args = parser.parse_args(argv)
    result = audit(args.manifest.read_bytes(), template_candidates=args.template_candidates,
                   quoted_group_candidates=args.quoted_group_candidates,
                   chapter14_brace_probe=args.chapter14_brace_probe)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
