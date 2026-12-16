"""Inspect literal ProofreadPage selectors for the accepted Veresaev 1913 route pins."""
from __future__ import annotations

import argparse
from hashlib import sha1, sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

# Accepted #826, retained in #825 comment 7769774604. Preface + chapters only.
PINS = """0 1232509 5760674 2026-10-29T20:47:54Z da246b08cf9061746eeaa24b487cfaa1d572100c
1 1232534 5760665 2026-10-29T20:26:04Z 71da3426ee85030a7f55e04f4ad8734e50cf9f1b
2 1232537 5760680 2026-10-29T20:58:16Z e62e6254e8005caed3eb2b5c20cfb368d6a15871
3 1232542 5760693 2026-10-29T22:04:34Z b8c1096f9ab018c58787d2b4843baac7e0cf28f9
4 1232544 5760692 2026-10-29T21:59:54Z 125bf8d8655a3016114837b5e997c34057700fd6
5 1232558 5760739 2026-10-30T09:42:43Z 24ca893cbacae744d7ae3af226e71db53102f3b9
6 1232560 5760741 2026-10-30T09:46:13Z 16c1143462d86f49c3f9a882cfabcc1306252557
7 1232562 5760743 2026-10-30T09:48:37Z 41876af0976ccdf6b75cf53c2c27f22e001ac83e
8 1232564 5760745 2026-10-30T09:52:52Z 812417fd1d9b4bcea5baad5f189a1690ba3fa4db
9 1232566 5760747 2026-10-30T09:55:01Z cef8492ff5fe9b1ff4cbac29e56f9641519cb9ff
10 1232569 5760750 2026-10-30T09:57:56Z 0d60219632c75de8c245fe6b7d4ac3cbd83590aa
11 1232571 5760752 2026-10-30T10:00:00Z e9c0e5e9cb29ad95bbda76e79c654a200d4d6624
12 1232573 5760754 2026-10-30T10:01:45Z fa491081ab6397d785d23f792e2f6de7cb70fd0c
13 1232575 5760756 2026-10-30T10:03:55Z b67304ce48c8b93f052186a3eb71985bd49ab06a
14 1232581 5760771 2026-10-30T12:11:03Z fe095c25a60b01233e48fb64615edc1e7d7d666d
15 1232583 5760773 2026-10-30T12:13:06Z 81c297dcadcc32980e7700b3e2c3bfcc64036364
16 1232585 5760775 2026-10-30T12:17:01Z ecfcaf6d4e41559e46901e4c53cff71e9d0038c2
17 1232587 5760777 2026-10-30T12:19:08Z bbfdcb21e7bdf1141cef4a2874c203d113deebb0
18 1232589 5760783 2026-10-30T12:24:27Z 4530ae5be9be2348d83d203ab3ec9cd7bd82a6b7
19 1232591 5760785 2026-10-30T12:27:02Z 987090199f547f2394c8dba8d37b4d26658fab29
20 1232593 5760787 2026-10-30T12:30:09Z c08919d3292df985b7ba8b6c44df26630d2c5a42
21 1232595 5760793 2026-10-30T12:38:28Z 8823f30745f28d0e7408f11119b245e661c7dc72
22 1232597 5760795 2026-10-30T12:39:55Z adbfd509e1e02a7df8bcfc4f9ed3a3e3a56dff52"""
SCAN = "ПСС В. В. Вересаева (1913) том 1.pdf"
EDITION = "Записки врача (Вересаев)/1913 (ВТ:Ё)"
SECTIONS = {"fromsection", "tosection", "onlysection"}
KNOWN = {"index", "from", "to", "header", "current", "prev", "next"} | SECTIONS


def identities():
    rows = []
    for line in PINS.splitlines():
        n, pid, rid, stamp, digest = line.split()
        n = int(n)
        rows.append(dict(ordinal=n, title=EDITION if n == 0 else f"{EDITION}/{n:02d}",
                         page_id=int(pid), revision_id=int(rid), revision_timestamp=stamp,
                         mediawiki_sha1=digest))
    if [r["ordinal"] for r in rows] != list(range(23)):
        raise ValueError("pin order mismatch")
    return rows


def classify(attrs):
    fields = dict(attrs)
    names = set(fields)
    row = {"known_attributes": sorted(names & KNOWN),
           "unknown_attribute_count": len(names - KNOWN),
           "duplicate_attribute_count": len(attrs) - len(fields),
           "candidate_range": None, "section_label_sha256": {}, "reason": None}
    def refuse(reason):
        row["reason"] = reason
        return row
    if row["duplicate_attribute_count"] or row["unknown_attribute_count"]:
        return refuse("UNSUPPORTED_ATTRIBUTES")
    if fields.get("index") != SCAN:
        return refuse("INDEX_MISMATCH")
    first, last = fields.get("from"), fields.get("to")
    if not all(isinstance(v, str) and re.fullmatch(r"[0-9]{1,3}", v) for v in (first, last)):
        return refuse("NON_LITERAL_RANGE")
    first, last = int(first), int(last)
    if not 1 <= first <= last <= 389:
        return refuse("OUTSIDE_CARRIER")
    if "onlysection" in names and names & {"fromsection", "tosection"}:
        return refuse("MIXED_SECTION_SELECTORS")
    labels = {}
    for key in sorted(names & SECTIONS):
        label = fields[key]
        if (not isinstance(label, str) or not label.strip() or len(label) > 256
                or any(c in label for c in "{}<>|") or any(ord(c) < 32 for c in label)):
            return refuse("NON_LITERAL_SECTION")
        labels[key] = sha256(label.encode("utf-8")).hexdigest()
    row["candidate_range"] = [first, last]
    row["section_label_sha256"] = labels
    return row


class Probe(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.selectors = []

    def handle_starttag(self, tag, attrs):
        if tag != "pages":
            return
        raw = self.get_starttag_text()
        compact = re.search(r"\s(from|to)\s*=\s*([0-9]{1,3})/>$", raw, re.I)
        if compact:
            key, number = compact.group(1).lower(), compact.group(2)
            if attrs and attrs[-1] == (key, number + "/"):
                attrs = [*attrs[:-1], (key, number)]
        self.selectors.append(classify(attrs))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def observe(source):
    probe = Probe()
    probe.feed(source)
    probe.close()
    openings = len(re.findall(r"<\s*pages\b", source, re.I))
    nowiki = len(re.findall(r"<\s*nowiki\b", source, re.I))
    usable = (openings == len(probe.selectors) == 1 and not nowiki
              and probe.selectors[0]["candidate_range"] is not None)
    return {"raw_pages_openings": openings, "raw_nowiki_openings": nowiki,
            "raw_ref_openings": len(re.findall(r"<\s*ref\b", source, re.I)),
            "raw_template_openings": source.count("{{"),
            "selectors": probe.selectors,
            "single_literal_candidate": usable}


def capture(*, fetcher=None, rows=None):
    if fetcher is None:
        from .wikisource_replay import fetch_pinned_chapter_revisions
        fetcher = fetch_pinned_chapter_revisions
    rows = identities() if rows is None else rows
    sources = fetcher(rows)
    if set(sources) != {r["title"] for r in rows}:
        raise ValueError("pinned inventory mismatch")
    result = []
    for row in rows:
        source = sources[row["title"]]
        if sha1(source.encode("utf-8")).hexdigest() != row["mediawiki_sha1"]:
            raise ValueError("pinned content digest mismatch")
        result.append({**row, **observe(source)})
    final = result[-1]
    interval = final["selectors"][0]["candidate_range"] if final["single_literal_candidate"] else None
    return {"schema": "scriptorium-veresaev-doctor-route-scope-v1", "routes": result,
            "single_literal_candidate_count": sum(r["single_literal_candidate"] for r in result),
            "final_route_candidate_pages_345_347": [p for p in (345, 346, 347)
                if interval is not None and interval[0] <= p <= interval[1]] if interval is not None else None,
            "effective_page_graph_verified": False, "print_boundary_verified": False,
            "preface_inclusion": "UNDECIDED", "editorial_rights": "UNVERIFIED",
            "literary_body": "NOT_RUN", "character_threshold": "NOT_RUN",
            "corpus_admitted": False, "fantlab_input_identity": "UNKNOWN",
            "source_text_included": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = capture()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    except Exception:
        print("Pinned Veresaev route-scope preflight failed; no verified receipt.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
