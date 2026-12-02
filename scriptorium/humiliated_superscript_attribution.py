"""Source-free, exact-context comparison of pinned retained decimal superscripts."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import time
import unicodedata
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
# Independently CRC/SHA-256 checked #689 artifact 15539491554.
_PRIOR_ARTIFACT_SHA256 = "590cdca96f37d913bd080b2c9e336c9490acf217d0314bb78a67d4e5c47d9b5c"
_PRIOR_COMPARATOR_SHA256 = {
    3: "0ff69b693e34b961685ba293b42877b5f36dffaa49d5181eda46101654cb485c",
    19: "8c1e3d0b9d0d0c7785aca2f3eaec92d363e05ccf83496a9de1b51ab0b66948b0",
    23: "4a722a1d5c1ada7d5713a8783259d2066480f415d74077916b329d4a1647cb11",
    24: "5379c951138a514a4afbade5b92f40ad79d90cea176b408ab955190d265c36a7",
    38: "4c755043cbe3cab48cc94a2cd396f1c87169132b4aefefea3f3d2600323d269d",
    39: "820b3f88e74627fa9dea02cd4622592726198603d3e1d52e10ef6ba9c1343f48",
    40: "817f68e2151b7ff47cc295d29e8302063d882c5ae37ab1efa82790e3824ff311",
    52: "397eed9b50f114c9de340c62e338f5bedd9e493e507642a3c7d211e5dc27f55b",
}
_PRIOR_UNMATCHED = frozenset({
    (3, 2), (3, 4), (19, 2), (19, 5), (19, 6), (19, 8), (23, 2),
    (24, 2), (38, 1), (38, 2), (39, 2), (40, 1), (40, 2), (40, 6),
    (40, 7), (40, 9), (40, 11), (40, 12), (52, 2),
})
_UNAVAILABLE = frozenset(("NOT_RUN_ROBOTS_UNVERIFIED", "NOT_RUN_ROBOTS_DISALLOWED",
                          "NOT_RUN_COMPARATOR_UNAVAILABLE"))


def _url(section):
    return _ROOT + f"21-{_TARGETS[section][0]:02d}.htm"


def _collapse(value):
    # Preserve edge whitespace: it determines whether the digit joins a word.
    return re.sub(r"\s+", " ", value)


def _fold_punctuation(value):
    """Treat punctuation as a separator, never concatenate adjacent words.

    Case, letters, digits, marks and symbols stay literal. This is diagnostic,
    not a spelling normalization or evidence of whole-chapter identity.
    """
    return _collapse("".join(
        " " if unicodedata.category(char).startswith("P") else char
        for char in value
    ))


def _windows(body, left, right, normalize=_collapse):
    before = normalize(body[max(0, left - 256):left])
    after = normalize(body[right:right + 256])
    if len(before) < _ANCHOR or len(after) < _ANCHOR:
        return None
    a, b = before[-_ANCHOR:], after[:_ANCHOR]
    return a + body[left:right] + b, normalize(a + b)


class _SupText(shared._VisibleText):
    """Retain positions of actual visible sup elements; no text in receipts."""

    def __init__(self):
        super().__init__()
        self.spans = []
        self.start = None
        self.paragraph_start = None
        self.paragraphs = []
        self.boundaries = []

    def _offset(self):
        return sum(map(len, self.parts))

    def handle_starttag(self, tag, attrs):
        if not self.skip and tag == "sup":
            if self.start is not None:
                raise ValueError("COMPARATOR_NESTED_SUP")
            self.start = self._offset()
        super().handle_starttag(tag, attrs)
        if not self.skip and tag in self._BLOCK:
            self.boundaries.append((self._offset(), tag, "START"))
        if not self.skip and tag == "p":
            self.paragraph_start = self._offset()

    def handle_endtag(self, tag):
        if not self.skip and tag == "sup":
            if self.start is None:
                raise ValueError("COMPARATOR_UNBALANCED_SUP")
            self.spans.append((self.start, self._offset()))
            self.start = None
        if not self.skip and tag == "p" and self.paragraph_start is not None:
            self.paragraphs.append((self.paragraph_start, self._offset()))
            self.paragraph_start = None
        if not self.skip and tag in self._BLOCK:
            self.boundaries.append((self._offset(), tag, "END"))
        super().handle_endtag(tag)


def _unique_boundary(text, value):
    expression = r"(?<!\w)" + r"\s+".join(map(re.escape, value.split())) + r"(?!\w)"
    hits = list(re.finditer(expression, text))
    if len(hits) != 1:
        raise ValueError("COMPARATOR_SCOPE")
    return hits[0]


def comparator(html, heading, *, note_blocks=None, layout_blocks=None):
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
    if note_blocks is not None:
        # Only explicitly delimited paragraphs whose first visible item is a
        # retained superscript. Do not infer note layout from digit text alone.
        for p, q in parsed.paragraphs:
            if not start <= p <= q <= end:
                continue
            for a, b in parsed.spans:
                if p <= a < b <= q and not visible[p:a].strip():
                    note_blocks.append((a - start, b - start, q - start))
    if layout_blocks is not None:
        # Keep actual block edges (including BR/HR), never infer them from
        # punctuation or flattened text. Multiple tags at one offset form
        # one boundary, not multiple candidate notes.
        edges = {}
        for offset, tag, side in parsed.boundaries:
            if start <= offset <= end:
                edges.setdefault(offset - start, set()).add(tag + ":" + side)
        ordered = sorted(edges)
        for p, q in zip(ordered, ordered[1:]):
            marks = [(a, b) for a, b in spans if p <= a < b <= q]
            if len(marks) != 1:
                continue
            a, b = marks[0]
            if scoped[p:a].strip():
                continue
            layout_blocks.append((a, b, q, sorted(edges[p]), sorted(edges[q])))
    return scoped, spans


def compare_event(canonical, left, right, reference, spans, *, normalize=_collapse):
    """Compare a unique two-sided event with the selected diagnostic projection."""
    windows = _windows(canonical, left, right, normalize)
    if windows is None:
        return "INSUFFICIENT_CONTEXT"
    baseline, removed = windows
    if normalize is _fold_punctuation and any(
        sum(char.isalpha() for char in anchor) < 12
        for anchor in (baseline[:_ANCHOR], baseline[-_ANCHOR:])
    ):
        return "INSUFFICIENT_CONTEXT"
    source = normalize(canonical)
    if shared._count(source, baseline) != 1:
        return "AMBIGUOUS_SOURCE_CONTEXT"
    # If the removed form already occurs elsewhere, the counterfactual is ambiguous.
    if shared._count(source, removed):
        return "AMBIGUOUS_SOURCE_CONTEXT"
    ref = normalize(reference)
    a, b = shared._count(ref, baseline), shared._count(ref, removed)
    if a == 1 and b == 0:
        marked = 0
        for x, y in spans:
            if reference[x:y] != canonical[left:right]:
                continue
            candidate = _windows(reference, x, y, normalize)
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
            note_blocks, layout_blocks = [], []
            body, spans = comparator(shared._decode(raw, charset), heading,
                                     note_blocks=note_blocks, layout_blocks=layout_blocks)
            output[section] = {"status": "AVAILABLE", "text": body, "spans": spans,
                               "note_blocks": note_blocks, "layout_blocks": layout_blocks,
                               "response_sha256": sha256(raw).hexdigest()}
        except Exception:
            output[section] = {"status": "NOT_RUN_COMPARATOR_UNAVAILABLE"}
    return output


def _followup_result(section, ordinal, exact, comp, canonical, left, right):
    """Only revisit the historical unresolved events on byte-identical witnesses."""
    key = (section, ordinal)
    if comp["status"] in _UNAVAILABLE:
        return comp["status"]
    if comp["response_sha256"] != _PRIOR_COMPARATOR_SHA256[section]:
        return "NOT_RUN_COMPARATOR_DRIFT"
    expected = ("NO_EXACT_CONTEXT_MATCH" if key in _PRIOR_UNMATCHED
                else "SUPERSCRIPT_CONTEXT_MATCH")
    if exact != expected:
        raise ValueError("PRIOR_EXACT_RESULT_DRIFT")
    if key not in _PRIOR_UNMATCHED:
        return None
    return "FOLDED_" + compare_event(canonical, left, right, comp["text"],
                                    comp["spans"], normalize=_fold_punctuation)


def followup_receipt(rows):
    keys = [(r["section_ordinal"], r["event_ordinal"]) for r in rows]
    if len(keys) != len(_PRIOR_UNMATCHED) or set(keys) != _PRIOR_UNMATCHED:
        raise ValueError("FOLLOWUP_INVENTORY")
    return {
        "version": "scriptorium-humiliated-superscript-punctuation-v1",
        "prior_artifact_id": 15539491554,
        "prior_artifact_sha256": _PRIOR_ARTIFACT_SHA256,
        "revision_id": diag.REVISION_ID,
        "canonical_body_sha256": audit._BODY,
        "comparison_scope": "PUNCTUATION_SPACE_FOLDED_LOCAL_CONTEXT_ONLY",
        "normalization": "Unicode P categories to space; collapse whitespace; preserve other codepoints",
        "anchor_chars_each_side": _ANCHOR,
        "minimum_letters_each_side": 12,
        "events": rows,
        "result_counts": dict(sorted(Counter(r["result"] for r in rows).items())),
        "editorial_authorship": "UNKNOWN",
        "print_collation": "NOT_RUN",
        "canonical_body_changed": False,
        "source_text_included": False,
        "public_rights_clearance": False,
        "m2_weight": 0,
    }



_GLOSS_SUFFIX = re.compile(r"\((?:нем|франц|англ|лат|итал|греч)\.\)\.?\s*$")


def _note_line(canonical, left, right):
    """Report source line shape, not authorship or authority to remove text."""
    if not (0 <= left < right <= len(canonical)
            and len(canonical[left:right]) == 1
            and canonical[left:right].isdecimal()):
        raise ValueError("NOTE_EVENT_SHAPE")
    start = canonical.rfind("\n", 0, left) + 1
    end = canonical.find("\n", right)
    if end == -1:
        end = len(canonical)
    if canonical[start:left].strip():
        return "INLINE", None
    tail = canonical[right:end]
    if (not tail or not tail[0].isspace() or len(tail) > 256
            or not any(c.isalpha() for c in tail)):
        return "LINE_LEADING_OTHER", None
    shape = ("LINE_LEADING_TRANSLATION_GLOSS" if _GLOSS_SUFFIX.search(tail)
             else "LINE_LEADING_OTHER")
    return shape, canonical[left:end]


def _note_result(section, comp, canonical, left, right):
    shape, line = _note_line(canonical, left, right)
    if line is None:
        return shape, "NOT_APPLICABLE"
    if comp["status"] in _UNAVAILABLE:
        return shape, comp["status"]
    if comp["response_sha256"] != _PRIOR_COMPARATOR_SHA256[section]:
        return shape, "NOT_RUN_COMPARATOR_DRIFT"
    if "note_blocks" not in comp:
        return shape, "NOT_RUN_NOTE_BLOCKS_UNAVAILABLE"
    reference = comp["text"]
    candidates = []
    for a, b, q in comp["note_blocks"]:
        if not (0 <= a < b <= q <= len(reference)):
            raise ValueError("NOTE_BLOCK_SCOPE")
        if reference[a:b] == canonical[left:right]:
            candidates.append(reference[a:q])
    for normalize, result in ((_collapse, "NOTE_PARAGRAPH_EXACT_MATCH"),
                              (_fold_punctuation, "NOTE_PARAGRAPH_FOLDED_MATCH")):
        target = normalize(line).strip()
        # A match requires uniqueness on both sides. A paragraph prefix,
        # ordinary unmarked digit or a duplicate gloss is not sufficient.
        if shared._count(normalize(canonical), target) != 1:
            return shape, "AMBIGUOUS_SOURCE_NOTE"
        matches = sum(normalize(value).strip() == target for value in candidates)
        if matches > 1:
            return shape, "AMBIGUOUS_COMPARATOR_NOTE"
        if matches == 1:
            return shape, result
    return shape, "NO_NOTE_PARAGRAPH_MATCH"


def _layout_result(section, comp, canonical, left, right):
    """Compare the label and entire gloss payload independently of label spacing.

    This is a separate, stricter structural diagnostic. It does not replace
    the earlier paragraph/context evidence or establish print/author identity.
    """
    shape, line = _note_line(canonical, left, right)
    empty = {"marked_blocks": None, "same_label_blocks": None,
             "exact_payload_matches": None, "folded_payload_matches": None,
             "matched_edges": None}
    def result(status, **counts):
        return {"source_shape": shape, "layout_result": status, **empty, **counts}
    if shape != "LINE_LEADING_TRANSLATION_GLOSS" or line is None:
        return result("NOT_APPLICABLE")
    if comp["status"] in _UNAVAILABLE:
        return result(comp["status"])
    if comp["response_sha256"] != _PRIOR_COMPARATOR_SHA256[section]:
        return result("NOT_RUN_COMPARATOR_DRIFT")
    if "layout_blocks" not in comp:
        return result("NOT_RUN_LAYOUT_UNAVAILABLE")
    reference = comp["text"]
    marker = canonical[left:right]
    candidates = []
    for a, b, q, leading, trailing in comp["layout_blocks"]:
        if not (0 <= a < b <= q <= len(reference)):
            raise ValueError("LAYOUT_BLOCK_SCOPE")
        if reference[a:b] == marker:
            candidates.append((reference[b:q], leading, trailing))
    counts = {"marked_blocks": len(comp["layout_blocks"]),
              "same_label_blocks": len(candidates)}
    # Scope uniqueness to complete source lines carrying the same label.
    # Do not let an ordinary substring or a repeated gloss establish a match.
    source_lines = [value.lstrip()[1:] for value in canonical.splitlines()
                    if value.lstrip().startswith(marker)
                    and len(value.lstrip()) > 1
                    and value.lstrip()[1].isspace()
                    and _GLOSS_SUFFIX.search(value)]
    exact = _collapse(line[1:]).strip()
    folded = _fold_punctuation(line[1:]).strip()
    eligible = [(value, leading, trailing) for value, leading, trailing in candidates
                if _GLOSS_SUFFIX.search(value) and len(value) <= 256]
    exact_hits = [(a, b) for value, a, b in eligible if _collapse(value).strip() == exact]
    folded_hits = [(a, b) for value, a, b in eligible if _fold_punctuation(value).strip() == folded]
    counts.update(exact_payload_matches=len(exact_hits), folded_payload_matches=len(folded_hits))
    for target, normalize, hits, status in (
        (exact, _collapse, exact_hits, "EXACT_PAYLOAD_MATCH"),
        (folded, _fold_punctuation, folded_hits, "FOLDED_PAYLOAD_MATCH"),
    ):
        if sum(normalize(value).strip() == target for value in source_lines) != 1:
            return result("AMBIGUOUS_SOURCE_GLOSS", **counts)
        if len(hits) > 1:
            return result("AMBIGUOUS_COMPARATOR_GLOSS", **counts)
        if len(hits) == 1:
            leading, trailing = hits[0]
            return result(status, **counts, matched_edges=[leading, trailing])
    return result("NO_PAYLOAD_MATCH" if candidates else "NO_SAME_LABEL_BLOCK", **counts)



# The two inline events left unresolved after the exact, punctuation and
# layout diagnostics. These are navigation leads, not confirmed matches.
_INLINE_TARGETS = frozenset({(38, 1), (40, 7)})
_INLINE_ANCHOR = 16
_INLINE_EXTENT = 48


def _inline_sides(text, a, b):
    # Trim only the marker-facing whitespace after the existing diagnostic
    # punctuation fold. Preserve lexical boundaries within each side.
    return (_fold_punctuation(text[max(0, a-256):a]).rstrip()[-_INLINE_EXTENT:],
            _fold_punctuation(text[b:b+256]).lstrip()[:_INLINE_EXTENT])


def _inline_locus(section, comp, canonical, left, right):
    """Locate unique independent anchors at actual decimal superscripts.

    A shorter or one-sided anchor is only a collation lead. Neither confirms
    editorial attribution nor permits changes to the frozen body.
    """
    shape, _ = _note_line(canonical, left, right)
    if shape != "INLINE":
        raise ValueError("INLINE_SOURCE_SHAPE_DRIFT")
    fields = ("source_anchor_occurrences", "reference_anchor_occurrences",
              "decimal_spans", "left_hits", "right_hits", "joint_hits",
              "candidate_same_label", "matching_context_chars")
    empty = dict.fromkeys(fields)
    def result(status, **values):
        return {"locus_result": status, **empty, **values}
    if comp["status"] in _UNAVAILABLE:
        return result(comp["status"])
    if comp["response_sha256"] != _PRIOR_COMPARATOR_SHA256[section]:
        return result("NOT_RUN_COMPARATOR_DRIFT")
    reference = comp["text"]
    before, after = _inline_sides(canonical, left, right)
    anchors = (before[-_INLINE_ANCHOR:], after[:_INLINE_ANCHOR])
    if any(len(x) != _INLINE_ANCHOR or sum(c.isalpha() for c in x) < 12
           for x in anchors):
        return result("INSUFFICIENT_ANCHOR")
    source_fold, ref_fold = _fold_punctuation(canonical), _fold_punctuation(reference)
    source_counts = [shared._count(source_fold, x) for x in anchors]
    ref_counts = [shared._count(ref_fold, x) for x in anchors]
    candidates = []
    last = -1
    for a, b in sorted(comp["spans"]):
        if not (0 <= a < b <= len(reference)) or a < last:
            raise ValueError("INLINE_COMPARATOR_SPAN")
        last = b
        if b-a == 1 and reference[a:b].isdecimal():
            pre, post = _inline_sides(reference, a, b)
            candidates.append((a, b, pre, post))
    lhs = {i for i, (_, _, pre, _) in enumerate(candidates)
           if pre.endswith(anchors[0])}
    rhs = {i for i, (_, _, _, post) in enumerate(candidates)
           if post.startswith(anchors[1])}
    counts = dict(source_anchor_occurrences=source_counts,
                  reference_anchor_occurrences=ref_counts,
                  decimal_spans=len(candidates), left_hits=len(lhs),
                  right_hits=len(rhs), joint_hits=len(lhs & rhs))
    # Every selected side must be unique in the complete source and scoped
    # reference, not merely unique among same-number superscripts.
    unique = [source_counts[i] == ref_counts[i] == 1 and len(hits) == 1
              for i, hits in enumerate((lhs, rhs))]
    if all(unique) and lhs != rhs:
        return result("CONFLICTING_MARKED_ANCHORS", **counts)
    if not any(unique):
        return result("NO_UNIQUE_MARKED_ANCHOR", **counts)
    index = next(iter(lhs if unique[0] else rhs))
    a, b, pre, post = candidates[index]
    def common(x, y):
        return next((i for i, (u, v) in enumerate(zip(x, y)) if u != v),
                    min(len(x), len(y)))
    status = ("TWO_SIDED_MARKED_LEAD" if all(unique) else
              "LEFT_MARKED_LEAD" if unique[0] else "RIGHT_MARKED_LEAD")
    return result(status, **counts,
                  candidate_same_label=reference[a:b] == canonical[left:right],
                  matching_context_chars=[common(before[::-1], pre[::-1]),
                                          common(after, post)])


def inline_locus_receipt(rows):
    keys = [(r["section_ordinal"], r["event_ordinal"]) for r in rows]
    if len(keys) != len(_INLINE_TARGETS) or set(keys) != _INLINE_TARGETS:
        raise ValueError("INLINE_LOCUS_INVENTORY")
    return {
        "version": "scriptorium-humiliated-inline-locus-v1",
        "prior_layout_artifact_id": 15564609730,
        "prior_layout_artifact_sha256": "f3917dfe457bd61387d356f9f8dae9a6dce39ff10774d799092e7b7f3a6390f9",
        "revision_id": diag.REVISION_ID,
        "canonical_body_sha256": audit._BODY,
        "comparison_scope": "INDEPENDENT_SHORT_ANCHORS_NAVIGATION_ONLY",
        "anchor_chars_each_side": _INLINE_ANCHOR,
        "minimum_letters_each_side": 12,
        "context_extent": _INLINE_EXTENT,
        "events": rows,
        "result_counts": dict(sorted(Counter(r["locus_result"] for r in rows).items())),
        "editorial_authorship": "UNKNOWN",
        "print_collation": "NOT_RUN",
        "canonical_body_changed": False,
        "source_text_included": False,
        "public_rights_clearance": False,
        "m2_weight": 0,
    }


def layout_receipt(rows):
    keys = [(r["section_ordinal"], r["event_ordinal"]) for r in rows]
    expected = {(section, n) for section, count in sensitivity._EXPECTED.items()
                for n in range(1, count + 1)}
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("LAYOUT_INVENTORY")
    return {
        "version": "scriptorium-humiliated-note-layout-v1",
        "prior_note_artifact_id": 15555919052,
        "prior_note_artifact_sha256": "4bbb36ba13ff5004d632db03042c28829a541f7c0da2e05114561e223165e45e",
        "revision_id": diag.REVISION_ID,
        "canonical_body_sha256": audit._BODY,
        "comparison_scope": "EXPLICIT_BLOCK_EDGES_AND_SEPARATE_LABEL_PAYLOAD",
        "events": rows,
        "result_counts": dict(sorted(Counter(r["layout_result"] for r in rows).items())),
        "editorial_authorship": "UNKNOWN",
        "print_collation": "NOT_RUN",
        "canonical_body_changed": False,
        "source_text_included": False,
        "public_rights_clearance": False,
        "m2_weight": 0,
    }


def note_receipt(rows):
    keys = [(r["section_ordinal"], r["event_ordinal"]) for r in rows]
    expected = {(section, n) for section, count in sensitivity._EXPECTED.items()
                for n in range(1, count + 1)}
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("NOTE_INVENTORY")
    return {
        "version": "scriptorium-humiliated-note-paragraphs-v1",
        "prior_punctuation_artifact_id": 15549116066,
        "prior_punctuation_artifact_sha256": "31814b4bf37361f9c87932f4f525faef73cf4d15e719c4d1502e26b459b4fdf3",
        "revision_id": diag.REVISION_ID,
        "canonical_body_sha256": audit._BODY,
        "comparison_scope": "LINE_LEADING_SOURCE_AND_EXPLICIT_ELECTRONIC_PARAGRAPH_ONLY",
        "events": rows,
        "shape_counts": dict(sorted(Counter(r["source_shape"] for r in rows).items())),
        "result_counts": dict(sorted(Counter(r["note_result"] for r in rows).items())),
        "editorial_authorship": "UNKNOWN",
        "print_collation": "NOT_RUN",
        "canonical_body_changed": False,
        "source_text_included": False,
        "public_rights_clearance": False,
        "m2_weight": 0,
    }


def build_receipt(*, fetcher=diag.fetch_pinned_wikitext, comparator_fetcher=fetch_comparators,
                  followup=None, notes=None, layout=None, inline=None):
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
        row = {"section_ordinal": section, "event_ordinal": counts[section],
               "comparator_url": _url(section), "response_sha256": digest,
               "printed_page_range": [first, last], "result": result}
        rows.append(row)
        if notes is not None:
            shape, note_result = _note_result(section, comp, canonical, left, right)
            notes.append({**row, "source_shape": shape, "note_result": note_result})
        if layout is not None:
            layout.append({**row, **_layout_result(section, comp, canonical, left, right)})
        if inline is not None and (section, counts[section]) in _INLINE_TARGETS:
            if status == "AVAILABLE" and digest == _PRIOR_COMPARATOR_SHA256[section]:
                if (result != "NO_EXACT_CONTEXT_MATCH"
                        or _followup_result(section, counts[section], result, comp,
                                            canonical, left, right) != "FOLDED_NO_EXACT_CONTEXT_MATCH"):
                    raise ValueError("INLINE_PRIOR_RESULT_DRIFT")
            inline.append({**row, **_inline_locus(section, comp, canonical, left, right)})
        if followup is not None:
            folded = _followup_result(section, counts[section], result, comp,
                                      canonical, left, right)
            if (section, counts[section]) in _PRIOR_UNMATCHED:
                followup.append({**row, "exact_result": result, "result": folded})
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
    parser.add_argument("--followup-output", type=Path)
    parser.add_argument("--note-output", type=Path)
    parser.add_argument("--layout-output", type=Path)
    parser.add_argument("--inline-locus-output", type=Path)
    args = parser.parse_args()
    try:
        rows = [] if args.followup_output is not None else None
        notes = [] if args.note_output is not None else None
        layout = [] if args.layout_output is not None else None
        inline = [] if args.inline_locus_output is not None else None
        destinations = [p for p in (args.output, args.followup_output, args.note_output, args.layout_output, args.inline_locus_output)
                        if p is not None]
        if len({p.resolve() for p in destinations}) != len(destinations) or any(
            p.exists() for p in destinations
        ):
            raise ValueError("OUTPUT_DESTINATION")
        receipt = build_receipt(followup=rows, notes=notes, layout=layout, inline=inline)
        followup = followup_receipt(rows) if rows is not None else None
        note_data = note_receipt(notes) if notes is not None else None
        layout_data = layout_receipt(layout) if layout is not None else None
        inline_data = inline_locus_receipt(inline) if inline is not None else None
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
        if followup is not None:
            with args.followup_output.open("x", encoding="utf-8") as handle:
                json.dump(followup, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
            print("HUMILIATED_FOLDED_RESULTS=" + json.dumps(followup["result_counts"]))
        if note_data is not None:
            with args.note_output.open("x", encoding="utf-8") as handle:
                json.dump(note_data, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
            print("HUMILIATED_NOTE_RESULTS=" + json.dumps(note_data["result_counts"]))
        if layout_data is not None:
            with args.layout_output.open("x", encoding="utf-8") as handle:
                json.dump(layout_data, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
            print("HUMILIATED_LAYOUT_RESULTS=" + json.dumps(layout_data["result_counts"]))
        if inline_data is not None:
            with args.inline_locus_output.open("x", encoding="utf-8") as handle:
                json.dump(inline_data, handle, sort_keys=True, indent=2, allow_nan=False)
                handle.write("\n")
            print("HUMILIATED_INLINE_LOCUS_RESULTS=" + json.dumps(inline_data["result_counts"]))
    except Exception:
        parser.exit(2, "HUMILIATED_ATTRIBUTION_REFUSED SOURCE_OR_IO\n")
    print("HUMILIATED_ATTRIBUTION_RESULTS=" + json.dumps(receipt["result_counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
