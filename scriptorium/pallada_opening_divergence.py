"""Bounded, source-free opening divergence probe; never a text correction."""
from hashlib import sha256
import re
from unicodedata import category

# FEB 1952 prefixes, independently checked against all five #727 normalized windows.
PREFIX6 = "e4127e59bbaed7b5213fcc379301a49883858e2f5b06071fef1cd1c4876249b4"
PREFIX7 = "64c03d6ec0bdac36bb942f8e1e34d25e8fb6ab7fae22089addba757a11982db2"


def digest(tokens):
    return sha256(" ".join(tokens).encode("utf-8")).hexdigest()


def strip_edges(token):
    start, end = 0, len(token)
    while start < end and category(token[start]).startswith("P"):
        start += 1
    while end > start and category(token[end - 1]).startswith("P"):
        end -= 1
    return token[start:end]


def candidates(text, suffix, width):
    """One transformation at most, in the next one or two reference tokens."""
    raw = [m.group() for m in suffix]
    if len(raw) >= width:
        yield "EXACT", raw[:width], width
        for i in range(width):
            stripped = strip_edges(raw[i])
            if stripped and stripped != raw[i]:
                yield "EDGE_PUNCTUATION", raw[:i] + [stripped] + raw[i + 1:width], width
    if len(raw) < width + 1:
        return
    for i in range(width):
        left, right = raw[i:i + 2]
        gap = text[suffix[i].end():suffix[i + 1].start()]
        if "\n" in gap or "\r" in gap:
            hyphen = left[-1] in "-\u00ad\u2010"
            stem = left[:-1] if hyphen else left
            if stem and stem.isalpha() and right.isalpha():
                kind = "LINE_WRAP_HYPHEN" if hyphen else "LINE_WRAP_NO_HYPHEN"
                yield kind, raw[:i] + [stem + right] + raw[i + 2:width + 1], width + 1
        if all(category(c).startswith("P") for c in left):
            yield "STANDALONE_PUNCTUATION", raw[:i] + raw[i + 1:width + 1], width + 1


def diagnose_divergence(pages, normalize, prefix8, *, prefix6=PREFIX6, prefix7=PREFIX7):
    if list(pages) != [11, 12, 13]:
        raise ValueError("PAGE_SCOPE_MISMATCH")
    anchors = []
    for page, payload in pages.items():
        text = payload.decode("utf-8", errors="strict")
        tokens = list(re.finditer(r"\S+", text))
        for i in range(len(tokens) - 5):
            prefix = [normalize(m.group()) for m in tokens[i:i + 6]]
            if digest(prefix) == prefix6:
                anchors.append((page, text, tokens, i, prefix))
    receipt = {"schema": "scriptorium-pallada-opening-divergence-v1",
               "prefix6_matches": len(anchors), "status": "ANCHOR_NOT_UNIQUE_OR_WRONG_PAGE",
               "prefix_results": [], "body_selection": "NOT_RUN", "reference_accuracy": "NOT_RUN",
               "source_text_included": False, "admitted_for_calibration": False,
               "m2_parity_admissible": False}
    if len(anchors) != 1 or anchors[0][0] != 12:
        return receipt
    page, text, tokens, i, prefix = anchors[0]
    start = tokens[i].start()
    suffix = tokens[i + 6:i + 9]
    receipt.update(physical_page=page, start_codepoint=start,
                   start_utf8_byte=len(text[:start].encode("utf-8")),
                   status="BOUNDED_COMPARISON_COMPLETE")
    for width, expected in ((1, prefix7), (2, prefix8)):
        hits = set()
        for kind, values, consumed in candidates(text, suffix, width):
            if digest(prefix + [normalize(v) for v in values]) == expected:
                hits.add((kind, consumed, suffix[consumed - 1].end()))
        receipt["prefix_results"].append({
            "reference_tokens": 6 + width,
            "matches": [{"comparison": kind, "raw_suffix_tokens": consumed,
                         "end_codepoint_exclusive": end}
                        for kind, consumed, end in sorted(hits)],
            "status": "MATCH" if hits else "UNRESOLVED"})
    return receipt
