"""Compare four pinned editorial events to a separate electronic edition, source-free.

No corpus edits: this is local context agreement, not print collation or rights clearance.
"""
from __future__ import annotations

import argparse
from hashlib import sha1, sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

from . import karamazov_diagnostic as diagnostic
from . import karamazov_editorial_scope as audit
from . import karamazov_freeze as freeze
from .wikisource_replay import fetch_pinned_chapter_revisions

_ROOT = "https://rvb.ru"
_UA = "ScriptoriumEditorialDiagnostic/1.0 (+https://github.com/drevendev/Scriptorium)"
_LIMIT = 2 * 1024 * 1024
_ANCHOR = 24
_TARGETS = {
    75: (4012443, "35_2-10.htm", "ГИМН И СЕКРЕТ", [("TYPO", "О1"), ("TYPO", "О1")]),
    82: (4012446, "35_2-17.htm", "РОКОВОЙ ДЕНЬ", [("TYPO", "О3")]),
    84: (3473559, "35_2-19.htm", "МЕДИЦИНСКАЯ ЭКСПЕРТИЗА И ОДИН ФУНТ ОРЕХОВ", [("NB", None)]),
}


class AttributionRefusal(ValueError):
    """Fixed diagnostic codes only."""


def _space(text: str) -> str:
    return " ".join(text.split())


def _count(text: str, pattern: str) -> int:
    """Count overlapping occurrences, saturated at two."""
    first = text.find(pattern)
    if first < 0:
        return 0
    return 2 if text.find(pattern, first + 1) >= 0 else 1


def compare_windows(baseline: str, alternate: str, reference: str) -> dict:
    """Require unique, two-sided exact contexts; normalize whitespace only.

    The common prefix/suffix bounds the single isolated rendered change.
    A match is to the supplied electronic comparator, not a physical page.
    """
    if baseline == alternate:
        return {"result": "RENDERED_IDENTICAL"}
    a, b, ref = map(_space, (baseline, alternate, reference))
    if a == b:
        return {"result": "WHITESPACE_EQUIVALENT"}
    left = 0
    while left < min(len(a), len(b)) and a[left] == b[left]:
        left += 1
    right = 0
    while (right < min(len(a), len(b)) - left
           and a[len(a) - right - 1] == b[len(b) - right - 1]):
        right += 1
    if left < _ANCHOR or right < _ANCHOR:
        return {"result": "INSUFFICIENT_CONTEXT"}
    end_a, end_b = len(a) - right, len(b) - right
    wa = a[left - _ANCHOR:end_a + _ANCHOR]
    wb = b[left - _ANCHOR:end_b + _ANCHOR]
    if _count(a, wa) != 1 or _count(b, wb) != 1:
        return {"result": "AMBIGUOUS_SOURCE_CONTEXT"}
    ca, cb = _count(ref, wa), _count(ref, wb)
    if ca == 1 and cb == 0:
        result = "BASELINE_CONTEXT_MATCH"
    elif cb == 1 and ca == 0:
        result = "COUNTERFACTUAL_CONTEXT_MATCH"
    elif ca == cb == 0:
        result = "NO_EXACT_CONTEXT_MATCH"
    else:
        result = "AMBIGUOUS_COMPARATOR_CONTEXT"
    return {
        "result": result,
        "baseline_matches_capped_at_two": ca,
        "counterfactual_matches_capped_at_two": cb,
        "anchor_chars_each_side": _ANCHOR,
        "baseline_changed_span_chars": end_a - left,
        "counterfactual_changed_span_chars": end_b - left,
    }


class _VisibleText(HTMLParser):
    """Collect visible text without evaluating scripts or fetching subresources."""

    _BLOCK = frozenset(("p", "div", "br", "li", "tr", "td", "h1", "h2", "h3",
                        "h4", "h5", "h6", "section", "article", "hr"))
    _SKIP = frozenset(("script", "style", "head", "noscript", "template"))

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self.skip.append(tag)
        elif not self.skip and tag in self._BLOCK:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
        elif tag in self._BLOCK:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def comparator_text(html: str, heading: str) -> str:
    parser = _VisibleText()
    parser.feed(html)
    parser.close()
    visible = _space("".join(parser.parts))
    # Bound the comparison to the chapter's heading and its bibliographic footer.
    # Do not silently search the navigation, other works or page metadata.
    heading = _space(heading)
    footer = "Собрание сочинений в 15 томах."
    if (parser.skip or _count(visible, heading) != 1
            or _count(visible, footer) != 1):
        raise AttributionRefusal("COMPARATOR_HEADING_OR_HTML")
    start = visible.index(heading) + len(heading)
    end = visible.index(footer)
    if start >= end or "Наука, 1991." not in visible[end:end + 180]:
        raise AttributionRefusal("COMPARATOR_EDITION_FOOTER")
    return visible[start:end]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _read(url: str) -> tuple[bytes, str | None]:
    opener = build_opener(_NoRedirect())
    with opener.open(Request(url, headers={"User-Agent": _UA}), timeout=20) as response:
        if response.status != 200 or response.geturl() != url:
            raise AttributionRefusal("COMPARATOR_HTTP")
        data = response.read(_LIMIT + 1)
        if not data or len(data) > _LIMIT:
            raise AttributionRefusal("COMPARATOR_SIZE")
        return data, response.headers.get_content_charset()


def _decode(data: bytes, charset: str | None) -> str:
    if charset:
        return data.decode(charset, errors="strict")
    try:
        return data.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError:
        # Legacy RVB HTML may explicitly declare Windows-1251 in the head.
        if b"windows-1251" not in data[:4096].lower():
            raise
        return data.decode("cp1251", errors="strict")


def fetch_comparators() -> dict:
    """Fetch at most three public pages; refuse if robots cannot be checked."""
    try:
        raw, charset = _read(_ROOT + "/robots.txt")
        robots = RobotFileParser()
        robot_text = _decode(raw, charset)
        if not any(line.strip().lower().startswith("user-agent:") for line in robot_text.splitlines()):
            raise AttributionRefusal("COMPARATOR_ROBOTS_FORMAT")
        robots.parse(robot_text.splitlines())
        delay = robots.crawl_delay(_UA) or 0
        rate = robots.request_rate(_UA)
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        if delay > 15:
            raise AttributionRefusal("COMPARATOR_RATE_LIMIT")
    except Exception:
        return {ordinal: {"status": "NOT_RUN_ROBOTS_UNVERIFIED"} for ordinal in _TARGETS}
    output = {}
    for ordinal, (_, path, heading, _) in _TARGETS.items():
        url = _ROOT + "/dostoevski/01text/vol10/01br_karamazov/" + path
        if not robots.can_fetch(_UA, url):
            output[ordinal] = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
            continue
        time.sleep(max(2, delay))
        try:
            raw, charset = _read(url)
            visible = comparator_text(_decode(raw, charset), heading)
            output[ordinal] = {
                "status": "AVAILABLE", "text": visible,
                "response_sha256": sha256(raw).hexdigest(),
            }
        except Exception:
            output[ordinal] = {"status": "NOT_RUN_COMPARATOR_UNAVAILABLE"}
    return output


def build_receipt(manifest: dict, *, fetcher=fetch_pinned_chapter_revisions,
                  comparator_fetcher=fetch_comparators) -> dict:
    identities = diagnostic._pinned_manifest(manifest)
    selected = [identities[ordinal - 1] for ordinal in _TARGETS]
    sources = fetcher(selected)
    if set(sources) != {str(row["title"]) for row in selected}:
        raise AttributionRefusal("SOURCE_INVENTORY")
    prepared = {}
    for ordinal, identity in zip(_TARGETS, selected, strict=True):
        revision, _, _, expected = _TARGETS[ordinal]
        raw = sources[str(identity["title"])]
        if (identity["revision_id"] != revision or not isinstance(raw, str)
                or sha1(raw.encode("utf-8")).hexdigest() != identity["mediawiki_sha1"]):
            raise AttributionRefusal("SOURCE_PIN")
        variants = []
        inventory = audit.segment_inventory(raw, str(identity["kind"]), _variants=variants)
        retained = [(i, e) for i, e in enumerate(inventory["events"]) if e["retained_in_body"]]
        if ([(e["kind"], e.get("correction_class")) for _, e in retained] != expected
                or [i for i, _ in retained] != [i for i, _ in variants]):
            raise AttributionRefusal("EVENT_INVENTORY")
        baseline = freeze.extract_karamazov_body(raw, kind=str(identity["kind"]))
        prepared[ordinal] = (baseline, retained, variants)
    comparators = comparator_fetcher()
    rows = []
    for ordinal, (baseline, retained, variants) in prepared.items():
        revision, path, _, _ = _TARGETS[ordinal]
        comp = comparators[ordinal]
        status = comp["status"]
        if status not in ("AVAILABLE", "NOT_RUN_ROBOTS_UNVERIFIED",
                          "NOT_RUN_ROBOTS_DISALLOWED", "NOT_RUN_COMPARATOR_UNAVAILABLE"):
            raise AttributionRefusal("COMPARATOR_STATUS")
        digest = comp.get("response_sha256")
        if status == "AVAILABLE":
            if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
                raise AttributionRefusal("COMPARATOR_DIGEST")
        elif digest is not None:
            raise AttributionRefusal("COMPARATOR_DIGEST")
        for (index, event), (_, variant) in zip(retained, variants, strict=True):
            result = (compare_windows(baseline, variant, comp["text"])
                      if status == "AVAILABLE" else {"result": status})
            rows.append({
                "ordinal": ordinal, "revision_id": revision, "event_index": index,
                "kind": event["kind"], "correction_class": event.get("correction_class"),
                "comparator_url": _ROOT + "/dostoevski/01text/vol10/01br_karamazov/" + path,
                "comparator_response_sha256": digest,
                **result,
            })
    if len(rows) != 4:
        raise AttributionRefusal("EVENT_COUNT")
    return {
        "receipt_version": "scriptorium-karamazov-editorial-attribution-v1",
        "canonical_body_sha256": diagnostic.FROZEN_BODY_SHA256,
        "raw_sha1_verified_target_segments": len(selected),
        "comparison_scope": "LOCAL_ELECTRONIC_CONTEXT_ONLY",
        "cases": rows,
        "print_collation": "NOT_RUN",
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
    except Exception:
        parser.exit(2, "KARAMAZOV_ATTRIBUTION_REFUSED SOURCE_OR_IO\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
