"""Compare current rendered Cite cardinalities against accepted Dersu v3.

This is a chapter-level diagnostic, not group identity, attribution or body extraction.
Oldid pins source revisions, not current template expansion. No source prose is emitted.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from pathlib import Path

from .dersu_current_dependencies import dependency_keys, dependency_report
from .dersu_modern_apparatus import describe
from .dersu_modern_cite_structure import scan, CHAPTER14_PIN
from .dersu_modern_pinned_replay import load_receipt, RECEIPT_SHA256
from .dersu_xiv_rendered_cite import CiteGraph
from .wikisource_freeze import _api_query
from .wikisource_replay import fetch_pinned_chapter_revisions

V3_SHA256 = "88f3db81333e82e0464c6c4095af89fd4000c3e26328c90bbb0518c7482bd01c"


def compare_graph(html, counts):
    parser = CiteGraph()
    parser.feed(html)
    parser.close()
    markers, notes = set(parser.markers), set(parser.notes)
    outgoing, incoming = Counter(), Counter()
    dangling = 0
    for (marker, note), count in parser.forward.items():
        outgoing[marker] += count
        incoming[note] += count
        if note not in notes or marker not in markers:
            dangling += count
    for (marker, note), count in parser.back.items():
        if marker not in markers or note not in notes:
            dangling += count
    duplicates = sum(n - 1 for n in parser.ids.values() if n > 1)
    reciprocal = parser.forward == parser.back
    marker_once = outgoing == Counter(dict.fromkeys(markers, 1))
    all_notes_reached = set(incoming) == notes
    graph_ok = (not parser.bad and not parser.stack and not duplicates
                and not dangling and reciprocal and marker_once and all_notes_reached
                and sum(parser.list_sizes) == len(notes))
    expected = {
        "markers": counts["ref_definitions"] + counts["ref_uses"],
        "notes": counts["ref_definitions"],
        "lists": counts["distinct_ref_groups_including_default"],
        "repeat_edges": counts["ref_uses"],
    }
    observed = {
        "markers": len(markers),
        "notes": len(notes),
        "lists": len(parser.list_sizes),
        "repeat_edges": sum(max(0, n - 1) for n in incoming.values()),
    }
    delta = {key: observed[key] - expected[key] for key in expected}
    if not graph_ok:
        status = "GRAPH_NOT_QUALIFIED"
    elif any(delta.values()):
        status = "CARDINALITIES_DIFFER"
    elif not expected["markers"]:
        status = "EMPTY_CONTROL"
    else:
        status = "CARDINALITIES_MATCH"
    return {
        "status": status, "expected": expected, "observed": observed, "delta": delta,
        "list_item_counts": parser.list_sizes,
        "forward_edges": sum(parser.forward.values()),
        "back_edges": sum(parser.back.values()),
        "duplicate_cite_ids": duplicates, "dangling_edges": dangling,
        "reciprocal_edges": reciprocal, "marker_has_one_forward_edge": marker_once,
        "all_notes_reached": all_notes_reached,
        "html_structure_ok": not parser.bad and not parser.stack,
        "notes_with_multiple_markers": sum(n > 1 for n in incoming.values()),
        "group_identity": "NOT_RUN",
    }



# The public XIV view shows labels [1] and [изд. 1], with literal group
# "изд." in the pinned source view. Compare exact labels, not ID suffixes.
LABEL = re.compile(r"\[(?:(.+) )?([1-9][0-9]*)\]")


class GroupGraph(CiteGraph):
    def __init__(self):
        super().__init__()
        self.label_parts = {}
        self.note_lists = {}

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        ident = dict(attrs).get("id") or ""
        if tag == "sup" and ident.startswith("cite_ref-"):
            self.label_parts.setdefault(ident, [])
        if tag == "li" and ident.startswith("cite_note-") and self.stack:
            self.note_lists[ident] = self.stack[-1][3]

    def handle_data(self, data):
        if self.stack:
            _, marker, _, _, hidden = self.stack[-1]
            if marker is not None:
                if hidden and data.strip():
                    self.bad = True
                self.label_parts.setdefault(marker, []).append(data)


def compare_group_membership(html, expected, cardinalities):
    """Compare raw group counts to explicit rendered marker labels and list edges.

    This does not identify individual raw note payloads or establish authorship.
    Group strings, rendered IDs and marker text stay transient.
    """
    summary = {"expected_groups": len(expected), "matched_groups": 0,
               "unmatched_groups": len(expected), "unparsed_markers": 0,
               "mixed_or_unbound_lists": 0, "conflicting_note_labels": 0,
               "duplicate_group_numbers": 0, "group_identity": "NOT_VERIFIED",
               "individual_note_identity": "NOT_RUN"}
    if cardinalities["status"] not in {"CARDINALITIES_MATCH", "EMPTY_CONTROL"}:
        return {**summary, "status": "CARDINALITY_GATE_NOT_QUALIFIED"}
    parser = GroupGraph()
    parser.feed(html)
    parser.close()
    if parser.bad or parser.stack:
        return {**summary, "status": "LABEL_STRUCTURE_NOT_QUALIFIED"}
    labels = {}
    for marker in parser.markers:
        label = " ".join("".join(parser.label_parts.get(marker, [])).split())
        match = LABEL.fullmatch(label)
        if match:
            labels[marker] = (match[1] or "", match[2])
    summary["unparsed_markers"] = len(parser.markers) - len(labels)
    if summary["unparsed_markers"]:
        return {**summary, "status": "UNPARSED_MARKER_LABEL"}
    note_labels = {note: set() for note in parser.notes}
    marker_counts = Counter()
    for marker, note in parser.forward:
        pair = labels[marker]
        note_labels[note].add(pair)
        marker_counts[pair[0]] += 1
    summary["conflicting_note_labels"] = sum(len(pairs) != 1 for pairs in note_labels.values())
    if summary["conflicting_note_labels"]:
        return {**summary, "status": "NOTE_LABEL_CONFLICT"}
    note_counts = Counter()
    numbers = Counter()
    list_groups = {i: set() for i in range(len(parser.list_sizes))}
    for note, pairs in note_labels.items():
        group, number = next(iter(pairs))
        note_counts[group] += 1
        numbers[group, number] += 1
        index = parser.note_lists.get(note)
        if index not in list_groups:
            return {**summary, "status": "NOTE_LIST_UNBOUND"}
        list_groups[index].add(group)
    summary["duplicate_group_numbers"] = sum(n - 1 for n in numbers.values() if n > 1)
    summary["mixed_or_unbound_lists"] = sum(len(groups) != 1 for groups in list_groups.values())
    if summary["duplicate_group_numbers"] or summary["mixed_or_unbound_lists"]:
        return {**summary, "status": "LIST_MEMBERSHIP_NOT_QUALIFIED"}
    group_lists = Counter(next(iter(groups)) for groups in list_groups.values())
    observed = set(marker_counts) | set(note_counts) | set(group_lists)
    matched = {group for group, counts in expected.items()
               if note_counts[group] == counts["definitions"]
               and marker_counts[group] == counts["definitions"] + counts["uses"]
               and group_lists[group] == 1}
    summary.update(matched_groups=len(matched), unmatched_groups=len(set(expected) - matched),
                   observed_groups=len(observed), unexpected_groups=len(observed - set(expected)))
    if matched != set(expected) or observed != set(expected):
        return {**summary, "status": "GROUP_CARDINALITIES_DIFFER"}
    return {**summary, "status": "GROUP_LIST_MEMBERSHIP_MATCH" if expected else "EMPTY_CONTROL",
            "group_identity": "EXACT_LABEL_AND_LIST_MEMBERSHIP"}



def link_shape(attrs):
    """Fixed structural categories; never return target, label, or attribute values."""
    fields = dict(attrs)
    href = fields.get("href") or ""
    if not href:
        target = "NO_TARGET"
    elif href.startswith("#"):
        target = "FRAGMENT"
    elif href.startswith("/wiki/") or href.startswith("./"):
        target = "WIKI_PATH_CANDIDATE"
    elif href.startswith(("https://", "http://", "//")):
        target = "NETWORK_TARGET"
    else:
        target = "OTHER_TARGET"
    classes = set((fields.get("class") or "").split())
    known_classes = {"external", "text", "extiw", "new", "mw-redirect", "internal"}
    flags = {target}
    flags.update("CLASS_" + c.upper().replace("-", "_") for c in classes & known_classes)
    if classes - known_classes:
        flags.add("OTHER_CLASS")
    if len(fields) != len(attrs):
        flags.add("DUPLICATE_ATTRIBUTE")
    for key in ("title", "rel", "style", "hidden", "aria-hidden", "target"):
        if key in fields:
            flags.add("ATTR_" + key.upper().replace("-", "_"))
    if fields.keys() - {"href", "class", "title", "rel", "style", "hidden", "aria-hidden", "target"}:
        flags.add("OTHER_ATTRIBUTE")
    return "+".join(sorted(flags))


def raw_delimiter_shape(value):
    """Lexical counts only, not a template parser or expansion."""
    flags = set()
    for left, right, name in (("{{", "}}", "BRACE_PAIR"), ("[[", "]]", "BRACKET_PAIR")):
        opens, closes = value.count(left), value.count(right)
        if not opens and not closes:
            if left[0] in value or right[0] in value:
                flags.add(name + "_SINGLE_ONLY")
        elif opens != closes:
            flags.add(name + "_COUNT_MISMATCH")
        elif opens == 1:
            flags.add(name + "_ONE_EACH")
        else:
            flags.add(name + "_MULTIPLE_EACH")
    pipes = value.count("|")
    flags.add("PIPE_" + ("ZERO" if not pipes else "ONE" if pipes == 1 else "MULTIPLE"))
    return "+".join(sorted(flags))


def residual_shape_inventory(raw_payloads, parser, comparison):
    raw = Counter(raw_delimiter_shape(value) for _, value in raw_payloads
                  if formatted_literal_payload(value) is None)
    links = Counter()
    notes_with_links = 0
    for note in parser.notes:
        if parser.wrappers[note] != 1 or note not in parser.unsupported:
            continue
        shapes = parser.link_shapes.get(note, ())
        if shapes:
            notes_with_links += 1
            links.update(shapes)
    if sum(raw.values()) != comparison["literal_unsupported"]:
        raise ValueError("raw shape partition mismatch")
    if notes_with_links > comparison["rendered_wrapper_unsupported"]:
        raise ValueError("link note count mismatch")
    return {
        "status": "RESIDUAL_SHAPES_OBSERVED",
        "raw_refusals": sum(raw.values()),
        "raw_delimiter_shapes": dict(sorted(raw.items())),
        "rendered_unsupported_with_single_wrapper": comparison["rendered_wrapper_unsupported"],
        "rendered_refused_notes_with_links": notes_with_links,
        "rendered_link_events": sum(links.values()),
        "rendered_link_shapes": dict(sorted(links.items())),
        "projection": "NOT_RUN",
    }


class PayloadGraph(GroupGraph):
    """Observe direct text inside exactly one legacy reference-text span per note.

    No HTML execution or rich-markup projection. This is DOM text, not visibility.
    """
    def __init__(self, *, formatted=False):
        super().__init__()
        self.formatted = formatted
        self.wrappers = Counter()
        self.parts = {}
        self.unsupported = set()
        self.markup_features = {}
        self.link_shapes = {}
        self.active = None
        self.unbound = 0

    def handle_starttag(self, tag, attrs):
        if self.active is not None and not (
            self.formatted and tag in {"i", "b", "em", "strong"} and not attrs
        ):
            note = self.active[0]
            self.unsupported.add(note)
            feature = ("LINK_CHILD" if tag == "a" else "FORMATTING_CHILD"
                       if tag in {"b", "i", "em", "strong", "sup", "sub", "s", "u"}
                       else "OTHER_CHILD")
            features = self.markup_features.setdefault(note, set())
            features.add(feature)
            if self.formatted and tag == "a":
                self.link_shapes.setdefault(note, []).append(link_shape(attrs))
            if self.formatted and feature == "FORMATTING_CHILD":
                if tag in {"i", "b", "em", "strong"}:
                    features.add("EMPHASIS_ATTRIBUTES")
                elif tag in {"sup", "sub"}:
                    features.add("SUP_SUB_CHILD")
                else:
                    features.add("OTHER_FORMATTING_CHILD")
        super().handle_starttag(tag, attrs)
        fields = dict(attrs)
        if "reference-text" not in (fields.get("class") or "").split():
            return
        if tag != "span" or not self.stack or self.stack[-1][0] != tag:
            self.unbound += 1
            return
        _, _, note, _, hidden = self.stack[-1]
        if note is None:
            self.unbound += 1
            return
        self.wrappers[note] += 1
        if hidden or "style" in fields or self.active is not None:
            self.unsupported.add(note)
            features = self.markup_features.setdefault(note, set())
            if hidden:
                features.add("HIDDEN_CONTEXT")
            if "style" in fields:
                features.add("WRAPPER_STYLE")
            if self.active is not None:
                features.add("NESTED_WRAPPER")
        if self.active is None:
            self.active = (note, len(self.stack))
            self.parts.setdefault(note, [])

    def handle_endtag(self, tag):
        if self.active is not None and tag == "span" and len(self.stack) == self.active[1]:
            self.active = None
        super().handle_endtag(tag)

    def handle_data(self, data):
        super().handle_data(data)
        if self.active is not None:
            note, _ = self.active
            if self.stack[-1][4]:
                self.unsupported.add(note)
                self.markup_features.setdefault(note, set()).add("HIDDEN_CONTEXT")
            self.parts[note].append(data)

    def handle_comment(self, data):
        if self.active is not None:
            note = self.active[0]
            self.unsupported.add(note)
            self.markup_features.setdefault(note, set()).add("COMMENT")


def literal_payload(value):
    """Whitespace collapse only; refuse markup rather than guessing expansion."""
    collapsed = " ".join(value.split())
    if not collapsed or any(c in value for c in "{}[]<>&|") or "''" in value:
        return None
    return collapsed


def formatted_literal_payload(value):
    """Project only nonnested, same-line paired wiki italics/bold markers.

    Preserve literal characters and spaces; ambiguous apostrophe runs, other
    markup and unbalanced spans remain unsupported. Not a general wiki parser.
    """
    plain = literal_payload(value)
    if plain is not None:
        return plain
    if any(c in value for c in "{}[]<>&|"):
        return None
    pieces = []
    opened = None
    start = 0
    content_start = 0
    for run in re.finditer(r"'{2,}", value):
        marker = run.group()
        if len(marker) not in (2, 3):
            return None
        pieces.append(value[start:run.start()])
        if opened is None:
            opened = marker
            content_start = run.end()
        else:
            inner = value[content_start:run.start()]
            if marker != opened or not inner.strip() or "\n" in inner or "\r" in inner:
                return None
            opened = None
        start = run.end()
    if opened is not None:
        return None
    pieces.append(value[start:])
    return literal_payload("".join(pieces))


def raw_markup_features(value):
    """Fixed lexical flags, not a MediaWiki grammar or expansion."""
    features = set()
    for symbols, flag in (("{}", "BRACE"), ("[]", "BRACKET"),
                          ("<>", "ANGLE"), ("&", "AMPERSAND"), ("|", "PIPE")):
        if any(c in value for c in symbols):
            features.add(flag)
    if "''" in value:
        features.add("APOSTROPHE_PAIR")
    if not value.split():
        features.add("EMPTY")
    return features


def markup_inventory(raw_payloads, parser, comparison, *, formatted=False):
    """Partition existing refusals by fixed flag combinations; no strings or IDs."""
    raw, rendered = Counter(), Counter()
    project = formatted_literal_payload if formatted else literal_payload
    for _, value in raw_payloads:
        if project(value) is None:
            flags = raw_markup_features(value)
            if not flags:
                raise ValueError("unclassified raw refusal")
            raw["+".join(sorted(flags))] += 1
    for note in parser.notes:
        if parser.wrappers[note] != 1:
            rendered["MISSING_OR_MULTIPLE_WRAPPERS"] += 1
            continue
        value = " ".join("".join(parser.parts.get(note, [])).split())
        if note in parser.unsupported or not value:
            flags = set(parser.markup_features.get(note, ()))
            if not value:
                flags.add("EMPTY")
            if not flags:
                raise ValueError("unclassified rendered refusal")
            rendered["+".join(sorted(flags))] += 1
    if (sum(raw.values()) != comparison["literal_unsupported"]
            or sum(rendered.values()) != comparison["rendered_wrapper_unsupported"]
            + comparison["rendered_wrapper_missing_or_multiple"]):
        raise ValueError("markup count partition mismatch")
    return {
        "status": "REFUSAL_FLAGS_OBSERVED",
        "raw_refusals": sum(raw.values()), "rendered_refusals": sum(rendered.values()),
        "raw_flag_combinations": dict(sorted(raw.items())),
        "rendered_flag_combinations": dict(sorted(rendered.items())),
        "expansion_or_projection": ("SIMPLE_FORMATTING_ONLY" if formatted else "NOT_RUN"),
    }


def compare_payloads(html, raw_payloads, group_graph, *, markup=None, formatted=False, residual=None, shapes=None):
    """Compare exact (group, normalized text) multisets; never publish keys.

    A unique comparable pair is not proof of occurrence identity, authorship,
    editorial rights or full-note equivalence. Unsupported candidates stay unknown.
    """
    if group_graph["status"] not in {"GROUP_LIST_MEMBERSHIP_MATCH", "EMPTY_CONTROL"}:
        return {"status": "GROUP_GATE_NOT_QUALIFIED",
                "literal_definitions": len(raw_payloads), "comparison": "NOT_RUN"}
    if formatted and markup is not None:
        raise ValueError("formatting and baseline refusal inventory are separate")
    if (residual is not None or shapes is not None) and not formatted:
        raise ValueError("residual inventory requires formatting")
    parser = PayloadGraph(formatted=formatted)
    parser.feed(html)
    parser.close()
    if (parser.bad or parser.stack or parser.active is not None or parser.unbound
            or len(raw_payloads) != len(parser.notes)):
        return {"status": "WRAPPER_STRUCTURE_NOT_QUALIFIED",
                "literal_definitions": len(raw_payloads), "comparison": "NOT_RUN"}
    labels = {}
    for marker in parser.markers:
        label = " ".join("".join(parser.label_parts.get(marker, [])).split())
        match = LABEL.fullmatch(label)
        if match is None:
            return {"status": "GROUP_LABEL_NOT_QUALIFIED",
                    "literal_definitions": len(raw_payloads), "comparison": "NOT_RUN"}
        labels[marker] = match[1] or ""
    groups = {note: set() for note in parser.notes}
    for marker, note in parser.forward:
        groups[note].add(labels[marker])
    if any(len(values) != 1 for values in groups.values()):
        return {"status": "GROUP_LABEL_NOT_QUALIFIED",
                "literal_definitions": len(raw_payloads), "comparison": "NOT_RUN"}
    raw_counts = Counter()
    for group, value in raw_payloads:
        candidate = (formatted_literal_payload(value) if formatted else literal_payload(value))
        if candidate is not None:
            raw_counts[group, candidate] += 1
    rendered_counts = Counter()
    missing_or_multiple = 0
    unsupported = 0
    for note in parser.notes:
        if parser.wrappers[note] != 1:
            missing_or_multiple += 1
            continue
        value = " ".join("".join(parser.parts.get(note, [])).split())
        if note in parser.unsupported or not value:
            unsupported += 1
            continue
        rendered_counts[next(iter(groups[note])), value] += 1
    unique = ambiguous = no_equal = 0
    for key, count in raw_counts.items():
        matches = rendered_counts[key]
        if count == matches == 1:
            unique += 1
        elif matches:
            ambiguous += count
        else:
            no_equal += count
    comparable = sum(raw_counts.values())
    rendered_comparable = sum(rendered_counts.values())
    result = {
        "status": "EMPTY_CONTROL" if not raw_payloads else "COMPARABLE_SUBSET_OBSERVED",
        "comparison": ("EXACT_GROUP_AND_WHITESPACE_COLLAPSED_SIMPLE_FORMATTING_TEXT"
                       if formatted else "EXACT_GROUP_AND_WHITESPACE_COLLAPSED_DIRECT_TEXT"),
        "literal_definitions": len(raw_payloads),
        "literal_comparable": comparable,
        "literal_unsupported": len(raw_payloads) - comparable,
        "rendered_notes": len(parser.notes),
        "rendered_comparable": rendered_comparable,
        "rendered_wrapper_missing_or_multiple": missing_or_multiple,
        "rendered_wrapper_unsupported": unsupported,
        "unique_comparable_pairs": unique,
        "ambiguous_literal_definitions": ambiguous,
        "literal_without_equal_comparable_wrapper": no_equal,
        "individual_note_identity": "NOT_VERIFIED",
    }
    if markup is not None:
        markup.update(markup_inventory(raw_payloads, parser, result))
    if residual is not None:
        residual.update(markup_inventory(raw_payloads, parser, result, formatted=True))
    if shapes is not None:
        shapes.update(residual_shape_inventory(raw_payloads, parser, result))
    return result


def formatting_report(records):
    return {
        **payload_report(records),
        "profile": "scriptorium-dersu-simple-formatting-payload-v1",
        "scope": "NONNESTED_WIKI_ITALIC_BOLD_AND_ATTRIBUTE_FREE_DOM_FORMATTING_TEXT_ONLY",
        "chapter_status_counts": dict(Counter(r["formatted_payload_graph"]["status"] for r in records)),
        "chapters": records,
    }


def residual_report(records):
    return {
        **formatting_report(records),
        "profile": "scriptorium-dersu-formatting-residual-flags-v1",
        "scope": "REFUSALS_AFTER_SIMPLE_FORMATTING_PROJECTION_ONLY",
        "chapter_status_counts": dict(Counter(r["residual"]["status"] for r in records)),
        "chapters": records,
    }


def shape_report(records):
    return {
        **formatting_report(records),
        "profile": "scriptorium-dersu-residual-link-shapes-v1",
        "scope": "LEXICAL_DELIMITER_COUNTS_AND_RENDERED_REFUSED_LINK_EVENTS_ONLY",
        "chapter_status_counts": dict(Counter(r["shapes"]["status"] for r in records)),
        "chapters": records,
    }


def markup_report(records):
    return {
        **payload_report(records),
        "profile": "scriptorium-dersu-note-markup-flags-v1",
        "scope": "FIXED_REFUSAL_FLAG_COMBINATIONS_NO_EXPANSION_OR_PROJECTION",
        "chapter_status_counts": dict(Counter(r["markup"]["status"] for r in records)),
        "chapters": records,
    }


def payload_report(records):
    return {
        "profile": "scriptorium-dersu-literal-note-payload-v1",
        "scope": "COMPARABLE_LITERAL_AND_CURRENT_DOM_NOTE_WRAPPERS_ONLY",
        "receipt_sha256": RECEIPT_SHA256, "baseline_v3_sha256": V3_SHA256,
        "verified_raw_chapters": len(records),
        "chapter_status_counts": dict(Counter(r["payload_graph"]["status"] for r in records)),
        "chapters": records,
        "individual_note_identity": "NOT_VERIFIED",
        "effective_dependency_revisions": "NOT_VERIFIED",
        "historical_render_equivalence": "NOT_VERIFIED",
        "author_editor_attribution": "UNVERIFIED", "editorial_rights": "UNVERIFIED",
        "literary_body": "NOT_RUN", "size_threshold": "NOT_RUN",
        "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN", "corpus_admitted": False,
    }


def group_report(records):
    return {
        "profile": "scriptorium-dersu-current-rendered-group-membership-v1",
        "scope": "LITERAL_GROUP_COUNTS_TO_RENDERED_LABELS_AND_RECIPROCAL_LIST_MEMBERSHIP",
        "receipt_sha256": RECEIPT_SHA256, "baseline_v3_sha256": V3_SHA256,
        "verified_raw_chapters": len(records),
        "chapter_status_counts": dict(Counter(r["group_graph"]["status"] for r in records)),
        "chapters": records, "dependency_revisions": "NOT_RUN",
        "historical_render_equivalence": "NOT_VERIFIED",
        "individual_note_identity": "NOT_RUN", "author_editor_attribution": "UNVERIFIED",
        "literary_body": "NOT_RUN", "size_threshold": "NOT_RUN",
        "editorial_rights": "UNVERIFIED", "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN", "corpus_admitted": False,
    }


def render(row, *, query, dependency_inventory=None):
    response = query({"action": "parse", "oldid": str(row["revision_id"]),
                      "prop": "text|revid|templates", "disableeditsection": "1"})
    if not isinstance(response, dict) or any(
        key in response for key in ("error", "warnings", "continue")
    ):
        raise ValueError("render response refused")
    result = response.get("parse", {})
    html, deps = result.get("text"), result.get("templates")
    if (type(result.get("revid")) is not int or result["revid"] != row["revision_id"]
            or type(result.get("pageid")) is not int or result["pageid"] != row["page_id"]
            or result.get("title") != row["title"] or not isinstance(html, str)
            or not isinstance(deps, list)):
        raise ValueError("render identity mismatch")
    if any(not isinstance(d, dict) or type(d.get("ns")) is not int
           or not isinstance(d.get("title"), str) for d in deps):
        raise ValueError("render dependency metadata refused")
    if dependency_inventory is not None:
        dependency_inventory.update(dependency_keys(deps))
    return html, len(deps)


def audit(raw, v3_raw, *, query=_api_query, group_records=None, dependency_records=None,
          payload_records=None, markup_records=None, formatting_records=None,
          residual_records=None, shape_records=None):
    rows = load_receipt(raw)[1:]
    if sha256(v3_raw).hexdigest() != V3_SHA256:
        raise ValueError("accepted v3 digest mismatch")
    baseline = json.loads(v3_raw)
    if (baseline["receipt_sha256"] != RECEIPT_SHA256 or len(rows) != 30
            or len(baseline["chapters"]) != len(rows)):
        raise ValueError("baseline identity mismatch")
    sources = fetch_pinned_chapter_revisions(rows, query=query)
    records = []
    for row, prior in zip(rows, baseline["chapters"], strict=True):
        identity = describe(row, sources[row["title"]])
        if (prior["status"] != "PARSED_LITERAL_SUBSET" or any(
            identity[key] != prior[key] for key in ("ordinal", "revision_id", "raw_sha256")
        )):
            raise ValueError("baseline chapter mismatch")
        keys = set() if dependency_records is not None else None
        html, deps = render(row, query=query, dependency_inventory=keys)
        record = {
            "ordinal": row["ordinal"], "revision_id": row["revision_id"],
            "page_id": row["page_id"], "raw_sha256": identity["raw_sha256"],
            "rendered_html_sha256": sha256(html.encode("utf-8")).hexdigest(),
            "reported_dependencies": deps,
            "graph": compare_graph(html, prior["counts"]),
        }
        records.append(record)
        if dependency_records is not None:
            dependency_records.append(({key: record[key] for key in (
                "ordinal", "revision_id", "page_id", "raw_sha256", "rendered_html_sha256",
                "reported_dependencies")}, keys))
        if any(x is not None for x in (group_records, payload_records, markup_records, formatting_records, residual_records, shape_records)):
            private_groups = {}
            private_payloads = [] if any(x is not None for x in (
                payload_records, markup_records, formatting_records, residual_records, shape_records)) else None
            counts = scan(sources[row["title"]], quoted_group_candidates=True,
                          chapter14_brace_probe=(row["ordinal"], row["revision_id"],
                                                row["mediawiki_sha1"]) == CHAPTER14_PIN,
                          group_inventory=private_groups, payload_inventory=private_payloads)
            if counts != prior["counts"]:
                raise ValueError("group scan baseline mismatch")
            group_graph = compare_group_membership(html, private_groups, record["graph"])
            if group_records is not None:
                group_records.append({**record, "group_graph": group_graph})
            if private_payloads is not None:
                if len(private_payloads) != counts["ref_definitions"]:
                    raise ValueError("payload inventory cardinality mismatch")
                markup = {} if markup_records is not None else None
                payload_graph = compare_payloads(html, private_payloads, group_graph, markup=markup)
                if payload_records is not None:
                    payload_records.append({**record, "payload_graph": payload_graph})
                if markup_records is not None:
                    markup_records.append({**record, "payload_graph": payload_graph,
                                           "markup": markup or {"status": "NOT_RUN"}})
                if any(x is not None for x in (formatting_records, residual_records, shape_records)):
                    residual = {} if residual_records is not None else None
                    shapes = {} if shape_records is not None else None
                    formatted = compare_payloads(html, private_payloads, group_graph,
                                                 formatted=True, residual=residual, shapes=shapes)
                    formatted_record = {**record, "payload_graph": payload_graph,
                                        "formatted_payload_graph": formatted}
                    if formatting_records is not None:
                        formatting_records.append(formatted_record)
                    if residual_records is not None:
                        residual_records.append({**formatted_record,
                                                 "residual": residual or {"status": "NOT_RUN"}})
                    if shape_records is not None:
                        shape_records.append({**formatted_record,
                                              "shapes": shapes or {"status": "NOT_RUN"}})
    return {
        "profile": "scriptorium-dersu-current-rendered-cite-inventory-v1",
        "receipt_sha256": RECEIPT_SHA256, "baseline_v3_sha256": V3_SHA256,
        "verified_raw_chapters": len(records),
        "chapter_status_counts": dict(Counter(r["graph"]["status"] for r in records)),
        "chapters": records, "dependency_revisions": "NOT_RUN",
        "historical_render_equivalence": "NOT_VERIFIED",
        "group_identity": "NOT_RUN", "author_editor_attribution": "UNVERIFIED",
        "literary_body": "NOT_RUN", "size_threshold": "NOT_RUN",
        "editorial_rights": "UNVERIFIED", "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN", "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--group-output", type=Path, help="separate source-free group diagnostic")
    parser.add_argument("--dependency-output", type=Path, help="separate latest dependency metadata diagnostic")
    parser.add_argument("--payload-output", type=Path, help="separate literal payload subset diagnostic")
    parser.add_argument("--markup-output", type=Path, help="separate source-free refusal flag diagnostic")
    parser.add_argument("--formatting-output", type=Path, help="separate simple-formatting text diagnostic")
    parser.add_argument("--residual-output", type=Path, help="separate post-formatting refusal diagnostic")
    parser.add_argument("--shape-output", type=Path, help="separate source-free residual shape diagnostic")
    args = parser.parse_args(argv)
    shape_records = [] if args.shape_output is not None else None
    residual_records = [] if args.residual_output is not None else None
    formatting_records = [] if args.formatting_output is not None else None
    markup_records = [] if args.markup_output is not None else None
    payload_records = [] if args.payload_output is not None else None
    dependency_records = [] if args.dependency_output is not None else None
    group_records = [] if args.group_output is not None else None
    try:
        report = audit(args.manifest.read_bytes(), args.baseline.read_bytes(),
                       group_records=group_records, dependency_records=dependency_records,
                       payload_records=payload_records, markup_records=markup_records,
                       formatting_records=formatting_records, residual_records=residual_records,
                       shape_records=shape_records)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
        if args.group_output is not None:
            with args.group_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(group_report(group_records), out, sort_keys=True, indent=2)
                out.write("\n")
        if args.dependency_output is not None:
            receipt = dependency_report(dependency_records, query=_api_query)
            with args.dependency_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(receipt, out, sort_keys=True, indent=2)
                out.write("\n")
        if args.payload_output is not None:
            with args.payload_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(payload_report(payload_records), out, sort_keys=True, indent=2)
                out.write("\n")
        if args.markup_output is not None:
            with args.markup_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(markup_report(markup_records), out, sort_keys=True, indent=2)
                out.write("\n")
        if args.formatting_output is not None:
            with args.formatting_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(formatting_report(formatting_records), out, sort_keys=True, indent=2)
                out.write("\n")
        if args.residual_output is not None:
            with args.residual_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(residual_report(residual_records), out, sort_keys=True, indent=2)
                out.write("\n")
        if args.shape_output is not None:
            with args.shape_output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(shape_report(shape_records), out, sort_keys=True, indent=2)
                out.write("\n")
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        print("Dersu rendered inventory capture refused")
        return 2
    # Differences are data in this diagnostic, never silently promoted to parity.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
