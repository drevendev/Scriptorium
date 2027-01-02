"""Compare current rendered Cite cardinalities against accepted Dersu v3.

This is a chapter-level diagnostic, not group identity, attribution or body extraction.
Oldid pins source revisions, not current template expansion. No source prose is emitted.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .dersu_modern_apparatus import describe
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


def render(row, *, query):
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
    return html, len(deps)


def audit(raw, v3_raw, *, query=_api_query):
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
        html, deps = render(row, query=query)
        records.append({
            "ordinal": row["ordinal"], "revision_id": row["revision_id"],
            "page_id": row["page_id"], "raw_sha256": identity["raw_sha256"],
            "rendered_html_sha256": sha256(html.encode("utf-8")).hexdigest(),
            "reported_dependencies": deps,
            "graph": compare_graph(html, prior["counts"]),
        })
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
    args = parser.parse_args(argv)
    try:
        report = audit(args.manifest.read_bytes(), args.baseline.read_bytes())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        print("Dersu rendered inventory capture refused")
        return 2
    # Differences are data in this diagnostic, never silently promoted to parity.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
