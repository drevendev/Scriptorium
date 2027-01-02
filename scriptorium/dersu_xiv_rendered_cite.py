"""Source-free audit of current rendered Cite edges for pinned Dersu XIV.

Oldid pins the chapter, not the current template expansion. No body extraction.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote

from .dersu_modern_pinned_replay import load_receipt, RECEIPT_SHA256
from .wikisource_freeze import _api_query
from .wikisource_replay import fetch_pinned_chapter_revisions

REVISION = 5644954
PAGE = 466100
RAW_SHA256 = "9818bbc9393f84d523c735808cec0601e8851e2e35d0656d73eb2d145a09133b"
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class CiteGraph(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.ids = Counter()
        self.markers = Counter()
        self.notes = Counter()
        self.forward = Counter()
        self.back = Counter()
        self.list_sizes = []
        self.bad = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if len(fields) != len(attrs):
            self.bad = True
        classes = set((fields.get("class") or "").split())
        marker, note, list_index, hidden = self.stack[-1][1:] if self.stack else (None, None, None, False)
        hidden = hidden or tag in {"script", "style", "template", "noscript"} or "hidden" in fields or fields.get("aria-hidden") == "true"
        ident = fields.get("id") or ""
        if ident.startswith(("cite_ref-", "cite_note-")):
            self.ids[ident] += 1
        if tag == "ol" and "references" in classes:
            if list_index is not None or hidden:
                self.bad = True
            list_index = len(self.list_sizes)
            self.list_sizes.append(0)
        if ident.startswith("cite_ref-"):
            if tag != "sup" or "reference" not in classes or marker is not None or note is not None or hidden:
                self.bad = True
            marker = ident
            self.markers[ident] += 1
        elif tag == "sup" and "reference" in classes:
            self.bad = True
        if ident.startswith("cite_note-"):
            if tag != "li" or list_index is None or note is not None or marker is not None or hidden:
                self.bad = True
            else:
                self.list_sizes[list_index] += 1
            note = ident
            self.notes[ident] += 1
        if tag == "a":
            href = fields.get("href") or ""
            target = unquote(href[1:]) if href.startswith("#") else ""
            if marker is not None:
                if not target.startswith("cite_note-") or hidden:
                    self.bad = True
                else:
                    self.forward[(marker, target)] += 1
            if note is not None and target.startswith("cite_ref-"):
                if hidden:
                    self.bad = True
                self.back[(target, note)] += 1
        if tag not in VOID:
            self.stack.append((tag, marker, note, list_index, hidden))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1][0] != tag:
            self.bad = True
        else:
            self.stack.pop()


def inspect_graph(html):
    parser = CiteGraph()
    parser.feed(html)
    parser.close()
    expected_markers, expected_notes = set(parser.markers), set(parser.notes)
    forward_markers = Counter()
    forward_notes = Counter()
    dangling = 0
    for (marker, note), count in parser.forward.items():
        forward_markers[marker] += count
        forward_notes[note] += count
        dangling += count if note not in expected_notes else 0
    for marker, note in parser.back:
        dangling += parser.back[(marker, note)] if marker not in expected_markers else 0
    duplicates = sum(n - 1 for n in parser.ids.values() if n > 1)
    reciprocal = parser.forward == parser.back
    one_to_one = (forward_markers == Counter(dict.fromkeys(expected_markers, 1))
                  and forward_notes == Counter(dict.fromkeys(expected_notes, 1)))
    shape_ok = not parser.bad and not parser.stack
    matched = (shape_ok and not duplicates and not dangling and reciprocal and one_to_one
               and len(expected_markers) == len(expected_notes) == 4
               and sorted(parser.list_sizes) == [2, 2])
    return {
        "status": "GRAPH_MATCH" if matched else "GRAPH_NOT_QUALIFIED",
        "html_structure_ok": shape_ok,
        "distinct_markers": len(expected_markers),
        "distinct_notes": len(expected_notes),
        "list_item_counts": parser.list_sizes,
        "forward_edges": sum(parser.forward.values()),
        "back_edges": sum(parser.back.values()),
        "duplicate_cite_ids": duplicates,
        "dangling_edges": dangling,
        "reciprocal_edges": reciprocal,
        "one_to_one_forward_edges": one_to_one,
    }


def audit(raw, *, query=_api_query):
    row = load_receipt(raw)[14]
    if (row["ordinal"], row["revision_id"], row["page_id"]) != (14, REVISION, PAGE):
        raise ValueError("chapter identity mismatch")
    sources = fetch_pinned_chapter_revisions([row], query=query)
    if sha256(sources[row["title"]].encode("utf-8")).hexdigest() != RAW_SHA256:
        raise ValueError("chapter byte mismatch")
    response = query({"action": "parse", "oldid": str(REVISION),
                      "prop": "text|revid|templates", "disableeditsection": "1"})
    if any(key in response for key in ("error", "warnings", "continue")):
        raise ValueError("render response refused")
    result = response.get("parse", {})
    html, deps = result.get("text"), result.get("templates")
    if (result.get("revid") != REVISION or result.get("title") != row["title"]
            or result.get("pageid") != PAGE or not isinstance(html, str)
            or not isinstance(deps, list)):
        raise ValueError("render identity mismatch")
    for dep in deps:
        if not isinstance(dep, dict) or type(dep.get("ns")) is not int or not isinstance(dep.get("title"), str):
            raise ValueError("render dependency metadata refused")
    return {
        "profile": "scriptorium-dersu-xiv-current-rendered-cite-graph-v1",
        "receipt_sha256": RECEIPT_SHA256,
        "revision_id": REVISION,
        "page_id": PAGE,
        "raw_sha256": RAW_SHA256,
        "rendered_html_sha256": sha256(html.encode("utf-8")).hexdigest(),
        "graph": inspect_graph(html),
        "reported_dependencies": len(deps),
        "note_template_reported": any(d["ns"] == 10 and d["title"] == "Шаблон:Примечания" for d in deps),
        "dependency_revisions": "NOT_RUN",
        "historical_render_equivalence": "NOT_VERIFIED",
        "literary_body": "NOT_RUN",
        "size_threshold": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit(args.manifest.read_bytes())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
            out.write("\n")
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        print("Dersu XIV rendered graph capture refused")
        return 2
    return 0 if report["graph"]["status"] == "GRAPH_MATCH" else 1


if __name__ == "__main__":
    raise SystemExit(main())
