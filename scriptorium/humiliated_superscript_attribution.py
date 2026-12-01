"""Source-free, exact-context comparison of pinned retained decimal superscripts."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from urllib.robotparser import RobotFileParser

from . import humiliated_inline_audit as audit
from . import humiliated_diagnostic as diag
from . import humiliated_superscript_sensitivity as sensitivity
from . import karamazov_editorial_attribution as shared

# Ordinal -> RVB chapter number, rendered heading, inclusive printed-page range.
# The next chapter may share its first printed page.
_TARGETS = {
    3: (1, "Глава I", 5, 15),
    19: (16, "Глава I", 85, 96),
    23: (20, "Глава V", 117, 124),
    24: (21, "Глава VI", 124, 131),
    38: (34, "Глава VIII", 214, 217),
    39: (35, "Глава IX", 217, 230),
    40: (36, "Глава X", 230, 249),
    52: (46, "Последние воспоминания", 314, 338),
}
_ROOT = "https://rvb.ru/dostoevski/01text/vol4/"
_ANCHOR = 24
_UNAVAILABLE = frozenset(("NOT_RUN_ROBOTS_UNVERIFIED", "NOT_RUN_ROBOTS_DISALLOWED",
                          "NOT_RUN_COMPARATOR_UNAVAILABLE"))


def _url(section):
    return _ROOT + f"21-{_TARGETS[section][0]:02d}.htm"


def _collapse(value):
    # Preserve edge whitespace: it determines whether the digit joins a word.
    return re.sub(r"\s+", " ", value)


def _windows(body, left, right):
    before = _collapse(body[max(0, left - 256):left])
    after = _collapse(body[right:right + 256])
    if len(before) < _ANCHOR or len(after) < _ANCHOR:
        return None
    a, b = before[-_ANCHOR:], after[:_ANCHOR]
    return a + body[left:right] + b, _collapse(a + b)


class _SupText(shared._VisibleText):
    """Retain positions of actual visible sup elements; no text in receipts."""

    def __init__(self):
        super().__init__()
        self.spans = []
        self.start = None

    def _offset(self):
        return sum(map(len, self.parts))

    def handle_starttag(self, tag, attrs):
        if not self.skip and tag == "sup":
            if self.start is not None:
                raise ValueError("COMPARATOR_NESTED_SUP")
            self.start = self._offset()
        super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.skip and tag == "sup":
            if self.start is None:
                raise ValueError("COMPARATOR_UNBALANCED_SUP")
            self.spans.append((self.start, self._offset()))
            self.start = None
        super().handle_endtag(tag)


def _unique_boundary(text, value):
    expression = r"(?<!\w)" + r"\s+".join(map(re.escape, value.split())) + r"(?!\w)"
    hits = list(re.finditer(expression, text))
    if len(hits) != 1:
        raise ValueError("COMPARATOR_SCOPE")
    return hits[0]


def comparator(html, heading):
    parsed = _SupText()
    parsed.feed(html)
    parsed.close()
    if parsed.skip or parsed.start is not None:
        raise ValueError("COMPARATOR_HTML")
    visible = "".join(parsed.parts)
    start = _unique_boundary(visible, heading).end()
    end = _unique_boundary(visible, "Собрание сочинений в 15 томах.").start()
    if start >= end or "Л.: Наука. Ленинградское отделение, 1989. Т. 4." not in _collapse(visible[end:end + 240]):
        raise ValueError("COMPARATOR_EDITION")
    scoped = visible[start:end]
    spans = [(a - start, b - start) for a, b in parsed.spans if start <= a <= b <= end]
    return scoped, spans


def compare_event(canonical, left, right, reference, spans):
    """Compare the exact event, not an arbitrary identical digit elsewhere."""
    windows = _windows(canonical, left, right)
    if windows is None:
        return "INSUFFICIENT_CONTEXT"
    baseline, removed = windows
    source = _collapse(canonical)
    if shared._count(source, baseline) != 1:
        return "AMBIGUOUS_SOURCE_CONTEXT"
    # If the removed form already occurs elsewhere, the counterfactual is ambiguous.
    if shared._count(source, removed):
        return "AMBIGUOUS_SOURCE_CONTEXT"
    ref = _collapse(reference)
    a, b = shared._count(ref, baseline), shared._count(ref, removed)
    if a == 1 and b == 0:
        marked = 0
        for x, y in spans:
            if reference[x:y] != canonical[left:right]:
                continue
            candidate = _windows(reference, x, y)
            if candidate is not None and candidate[0] == baseline:
                marked += 1
        if marked == 1:
            return "SUPERSCRIPT_CONTEXT_MATCH"
        if marked == 0:
            return "DIGIT_CONTEXT_MATCH_MARKUP_UNVERIFIED"
        return "AMBIGUOUS_COMPARATOR_CONTEXT"
    if a == 0 and b == 1:
        return "REMOVED_CONTEXT_MATCH"
    if a == b == 0:
        return "NO_EXACT_CONTEXT_MATCH"
    return "AMBIGUOUS_COMPARATOR_CONTEXT"


def fetch_comparators():
    # Reuse the bounded reader, strict decoding, no redirects and agent policy
    # already used for the Karamazov electronic comparison.
    try:
        raw, charset = shared._read("https://rvb.ru/robots.txt")
        robot_text = shared._decode(raw, charset)
        if not any(line.strip().lower().startswith("user-agent:") for line in robot_text.splitlines()):
            raise ValueError("ROBOTS_FORMAT")
        robots = RobotFileParser()
        robots.parse(robot_text.splitlines())
        delay = robots.crawl_delay(shared._UA) or 0
        rate = robots.request_rate(shared._UA)
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        if delay > 15:
            raise ValueError("ROBOTS_RATE")
    except Exception:
        return {s: {"status": "NOT_RUN_ROBOTS_UNVERIFIED"} for s in _TARGETS}
    output = {}
    for section, (_, heading, _, _) in _TARGETS.items():
        url = _url(section)
        if not robots.can_fetch(shared._UA, url):
            output[section] = {"status": "NOT_RUN_ROBOTS_DISALLOWED"}
            continue
        time.sleep(max(2, delay))
        try:
            raw, charset = shared._read(url)
            body, spans = comparator(shared._decode(raw, charset), heading)
            output[section] = {"status": "AVAILABLE", "text": body, "spans": spans,
                               "response_sha256": sha256(raw).hexdigest()}
        except Exception:
            output[section] = {"status": "NOT_RUN_COMPARATOR_UNAVAILABLE"}
    return output


def build_receipt(*, fetcher=diag.fetch_pinned_wikitext, comparator_fetcher=fetch_comparators):
    raw, canonical = audit._pinned_body(fetcher=fetcher)
    # Validate exactly the already accepted inventory and all overlap/shape gates.
    sensitivity._counterfactual(raw, canonical, sensitivity._EXPECTED)
    events = sorted((s, a, b) for s, tag, a, b in audit._projection_events(raw, canonical)
                    if tag == "sup")
    if set(_TARGETS) != set(sensitivity._EXPECTED):
        raise ValueError("TARGET_INVENTORY")
    comparators = comparator_fetcher()
    if set(comparators) != set(_TARGETS):
        raise ValueError("COMPARATOR_INVENTORY")
    counts = Counter()
    rows = []
    for section, left, right in events:
        counts[section] += 1
        comp = comparators[section]
        status = comp["status"]
        digest = comp.get("response_sha256")
        if status == "AVAILABLE":
            if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
                raise ValueError("COMPARATOR_DIGEST")
            result = compare_event(canonical, left, right, comp["text"], comp["spans"])
        elif status in _UNAVAILABLE and digest is None:
            result = status
        else:
            raise ValueError("COMPARATOR_STATUS")
        _, _, first, last = _TARGETS[section]
        rows.append({"section_ordinal": section, "event_ordinal": counts[section],
                     "comparator_url": _url(section), "response_sha256": digest,
                     "printed_page_range": [first, last], "result": result})
    if dict(counts) != sensitivity._EXPECTED:
        raise ValueError("EVENT_INVENTORY")
    return {"version": "scriptorium-humiliated-superscript-attribution-v1",
            "revision_id": diag.REVISION_ID, "canonical_body_sha256": audit._BODY,
            "comparison_scope": "LOCAL_ELECTRONIC_CONTEXT_ONLY",
            "events": rows, "result_counts": dict(sorted(Counter(r["result"] for r in rows).items())),
            "editorial_authorship": "UNKNOWN", "print_collation": "NOT_RUN",
            "canonical_body_changed": False, "source_text_included": False,
            "public_rights_clearance": False, "m2_weight": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = build_receipt()
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
    except Exception:
        parser.exit(2, "HUMILIATED_ATTRIBUTION_REFUSED SOURCE_OR_IO\n")
    print("HUMILIATED_ATTRIBUTION_RESULTS=" + json.dumps(receipt["result_counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
