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


def audit(raw, v3_raw, *, query=_api_query, group_records=None, dependency_records=None):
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
        if group_records is not None:
            private_groups = {}
            counts = scan(sources[row["title"]], quoted_group_candidates=True,
                          chapter14_brace_probe=(row["ordinal"], row["revision_id"],
                                                row["mediawiki_sha1"]) == CHAPTER14_PIN,
                          group_inventory=private_groups)
            if counts != prior["counts"]:
                raise ValueError("group scan baseline mismatch")
            group_records.append({**record, "group_graph": compare_group_membership(
                html, private_groups, record["graph"])})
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
    args = parser.parse_args(argv)
    dependency_records = [] if args.dependency_output is not None else None
    group_records = [] if args.group_output is not None else None
    try:
        report = audit(args.manifest.read_bytes(), args.baseline.read_bytes(),
                       group_records=group_records, dependency_records=dependency_records)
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
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        print("Dersu rendered inventory capture refused")
        return 2
    # Differences are data in this diagnostic, never silently promoted to parity.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
