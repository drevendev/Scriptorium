"""Observe current rendered Veresaev route scopes; never freeze a literary body."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from .kropotkin_rendered import _Rendered, _clean
from .veresaev_doctor_page_inventory import RANGES, verify_routes
from .veresaev_doctor_route_scope import SCAN, identities, capture as capture_routes

# Accepted rendered counts in #825, with #832/#833 explaining the discrepancies.
# Other routes are unclassified, not assumed to contain zero notes.
NOTE_CONTROLS = {1: 1, 3: 1, 6: 1, 8: 59, 10: 2, 13: 1,
                 14: 2, 16: 1, 17: 1, 20: 1}
ERROR_CLASSES = {"error", "mw-error", "scribunto-error", "mw-ext-cite-error"}


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


class ScopeProbe(_Rendered):
    """Reuse the existing body/notes partition, auditing additional failure surfaces."""
    def __init__(self):
        super().__init__()
        self.note_ids = set()
        self.duplicate_notes = 0
        self.errors = 0
        self.orthography_markers = dict.fromkeys(("oldspell", "newspell"), 0)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        classes = set((fields.get("class") or "").split())
        if classes & ERROR_CLASSES:
            self.errors += 1
        for key in self.orthography_markers:
            self.orthography_markers[key] += key in classes
        note_id = fields.get("id") or ""
        if tag == "li" and note_id.startswith("cite_note-"):
            self.duplicate_notes += note_id in self.note_ids
            self.note_ids.add(note_id)
        super().handle_starttag(tag, attrs)


def inspect_html(html):
    if not isinstance(html, str) or len(html.encode("utf-8")) > 2_000_000:
        raise ValueError("HTML_SIZE_OR_TYPE")
    p = ScopeProbe()
    p.feed(html)
    p.close()
    body, notes = _clean(p.body), _clean(p.notes)
    status = (
        "UNBALANCED_HTML" if p.bad or p.stack else
        "BODY_CONTAINER_COUNT" if p.containers != 1 else
        "PARSER_ERROR" if p.errors else
        "DUPLICATE_NOTE_ID" if p.duplicate_notes else
        "EMPTY_BODY" if not body else
        "UNEXPANDED_BRACES" if "{{" in body or "}}" in body else
        "EMPTY_NOTE_SCOPE" if p.note_items and not notes else
        "RENDERED_CANDIDATE"
    )
    good = status == "RENDERED_CANDIDATE"
    return {
        "status": status, "html_sha256": digest(html),
        "body_container_count": p.containers, "parser_error_elements": p.errors,
        "duplicate_note_ids": p.duplicate_notes,
        "orthography_marker_counts": p.orthography_markers,
        "note_item_count": p.note_items,
        "body_characters": len(body) if good else None,
        "body_sha256": digest(body) if good else None,
        "notes_characters": len(notes) if good else None,
        "notes_sha256": digest(notes) if good else None,
        "historical_letter_count": sum(c in "ѣѢіІѳѲѵѴ" for c in body) if good else None,
    }, body if good else None


def residual_comparison(body, interiors):
    """Compare two pinned literal interiors, ignoring whitespace only.

    This diagnoses a mixed render; it does not choose, remove or reconstruct
    either orthography, and never returns any source span.
    """
    compact = lambda value: re.sub(r"\s+", "", value)
    rendered = compact(body)
    cores = tuple(compact(value) for value in interiors)
    if len(cores) != 2 or any(len(core) < 64 for core in cores):
        raise ValueError("RESIDUAL_INTERIOR_SHAPE")
    opener = "{{ВАР|"
    starts = [rendered.find(core) for core in cores]
    # An overlapping second occurrence is also ambiguous.
    unique = [start >= 0 and rendered.find(core, start + 1) < 0
              for core, start in zip(cores, starts, strict=True)]
    left_end = starts[0] + len(cores[0])
    between = rendered[left_end:starts[1]] if all(unique) and left_end <= starts[1] else ""
    opener_at = rendered.find(opener)
    matched = (all(unique) and cores[0] != cores[1]
               and rendered.count("{{") == 1 and rendered.count("}}") == 0
               and rendered.count(opener) == 1 and rendered.count("|") == 2
               and opener_at + len(opener) <= starts[0]
               and left_end <= starts[1] and between.count("|") == 1)
    return {
        "status": "BOTH_PINNED_INTERIORS_IN_ORDER" if matched else "NOT_ESTABLISHED",
        "comparison": "REMOVE_WHITESPACE_ONLY",
        "literal_open_pairs": rendered.count("{{"),
        "literal_close_pairs": rendered.count("}}"),
        "exact_var_openers": rendered.count(opener),
        "literal_pipes": rendered.count("|"),
        "interior_nonspace_characters": [len(core) for core in cores],
        "interior_unique_matches": unique,
        "interior_offsets_nonspace": [start if ok else None
                                      for start, ok in zip(starts, unique, strict=True)],
        "edge_templates_and_render_equivalence_verified": False,
        "source_text_included": False,
    }



def edge_template_pairs(block, *, leading):
    """Read exactly two top-level VAR branches, not nested template arguments."""
    from .veresaev_doctor_page_seams import one_variant
    from .veresaev_doctor_variant_repair import EDGE_START, EDGE_END

    if not one_variant(block):
        raise ValueError("NEIGHBOR_VAR_SHAPE")
    depth, separators = 0, []
    for token in re.finditer(r"\{\{|\}\}|\|", block):
        if token.group() == "{{":
            depth += 1
        elif token.group() == "}}":
            depth -= 1
        elif depth == 1:
            separators.append(token.start())
    if len(separators) != 2 or separators[0] != len("{{ВАР"):
        raise ValueError("NEIGHBOR_VAR_SEPARATOR")
    first, second = separators
    branches = (block[first + 1:second].strip(), block[second + 1:-2].strip())
    pattern = (r"\A" + EDGE_START) if leading else (EDGE_END + r"\Z")
    pairs = []
    for value in branches:
        match = re.search(pattern, value)
        if match is None:
            raise ValueError("NEIGHBOR_EDGE_SHAPE")
        pairs.append(match.groups())
    return tuple(pairs)


def edge_projection(body, interiors, leading, trailing, *, left_pairs, right_pairs):
    """Qualify one narrow, current-render projection; never return source text.

    The source is not rewritten. The surrounding render and modern span are
    retained verbatim, but this counterfactual is not a qualified literary body.
    """
    prior = residual_comparison(body, interiors)
    paired = [left_pairs[i] == leading[i] for i in range(2)] + [
        trailing[i] == right_pairs[i] for i in range(2)]
    result = {
        "status": "NOT_ESTABLISHED",
        "neighbor_argument_matches": paired,
        "left_residual_exact": False, "between_residual_exact": False,
        "right_word_exact": False, "token_boundaries_verified": False,
        "candidate": None, "source_text_included": False,
        "historical_renderer_equivalence": "NOT_RUN",
        "old_route_render_equivalence": "NOT_RUN",
    }
    if prior["status"] != "BOTH_PINNED_INTERIORS_IN_ORDER" or not all(paired):
        return result
    positions = [i for i, char in enumerate(body) if not char.isspace()]
    compact = "".join(body[i] for i in positions)
    old_start, new_start = prior["interior_offsets_nonspace"]
    old_length, new_length = prior["interior_nonspace_characters"]
    old_word, new_word = ("".join(pair) for pair in leading)
    right_word = "".join(trailing[1])
    opener = compact.index("{{ВАР|")
    old_end, new_end = old_start + old_length, new_start + new_length
    result["left_residual_exact"] = compact[opener:old_start] == "{{ВАР|" + old_word
    result["between_residual_exact"] = compact[old_end:new_start] == "|" + new_word
    result["right_word_exact"] = compact.startswith(right_word, new_end)
    if not all(result[key] for key in
               ("left_residual_exact", "between_residual_exact", "right_word_exact")):
        return result
    # Map compact offsets back to the original cleaned render. Never rebuild
    # the prose from the compact comparison or collapse internal whitespace.
    cut = positions[opener]
    old_word_start = positions[old_start - len(old_word)]
    keep = positions[new_start - len(new_word)]
    right_start = positions[new_end]
    right_end = right_start + len(right_word)
    # Require intact edge words and real separators around the lexical spans.
    def word_gap(start, word, next_offset):
        end = start + len(word)
        gap = body[end:positions[next_offset]]
        return body[start:end] == word and bool(gap) and gap.isspace()

    result["token_boundaries_verified"] = (
        (cut == 0 or body[cut - 1].isspace())
        and word_gap(old_word_start, old_word, old_start)
        and word_gap(keep, new_word, new_start)
        and right_start > positions[new_end - 1] + 1
        and body[positions[new_end - 1] + 1:right_start].isspace()
        and body[right_start:right_end] == right_word
        and (right_end == len(body) or not (
            body[right_end].isalnum() or body[right_end] in "_-"
        ))
    )
    if not result["token_boundaries_verified"]:
        return result
    candidate = body[:cut] + body[keep:]
    if "{{" in candidate or "}}" in candidate or "|" in candidate:
        return result
    result["status"] = "REVIEW_ONLY_MODERN_RENDER_PROJECTION"
    result["candidate"] = {
        "characters_including_spaces": len(candidate),
        "sha256": digest(candidate),
        "removed_characters": keep - cut,
        "retained_prefix_characters": cut,
        "retained_suffix_characters": len(body) - keep,
    }
    return result


def page293_residual(html, *, pinned_fetcher):
    """Bind the suspected residual to #831's accepted, unrepaired Page bytes."""
    from hashlib import sha1
    from .veresaev_doctor_variant_diagnostic import PINS
    from .veresaev_doctor_page_seams import COMMENT, WRAPPED
    from .veresaev_doctor_variant_repair import OPEN_EDGES, candidate_receipt

    from .veresaev_doctor_page_inventory import inspect

    # Page 294 identity recovered from the accepted #829 inventory ZIP
    # 17023814514, SHA-256 3a14780dbdfc9d890aadebef0abb89484e365b9a74679e6ba28174383be03306.
    selected = {292: PINS[292], 293: PINS[293],
                294: (1231750, 5758040, "2026-10-18T13:09:06Z",
                      "628b48bf74ec1fc10c2df90527065e3f7a7bd86e", "LITERAL_CANDIDATE")}
    pins = [dict(physical_page=n, title=f"Страница:{SCAN}/{n}",
                 page_id=p[0], revision_id=p[1], revision_timestamp=p[2],
                 mediawiki_sha1=p[3]) for n, p in selected.items()]
    sources = pinned_fetcher(pins)
    if set(sources) != {row["title"] for row in pins}:
        raise ValueError("RESIDUAL_PAGE_INVENTORY")
    blocks = {}
    for row in pins:
        number = row["physical_page"]
        raw = sources[row["title"]]
        if (not isinstance(raw, str)
                or sha1(raw.encode("utf-8")).hexdigest() != row["mediawiki_sha1"]):
            raise ValueError("RESIDUAL_PAGE_DIGEST")
        observed = inspect(number, raw)
        if (observed["marker_status"] != "MATCH"
                or observed["variant_status"] != selected[number][4]
                or observed["expected_markers"] or observed["raw_ref_openings"]
                or observed["scoped_ref_openings"]):
            raise ValueError("RESIDUAL_PAGE_SCOPE")
        wrapper = WRAPPED.fullmatch(raw)
        if wrapper is None:
            raise ValueError("RESIDUAL_PAGE_WRAPPER")
        blocks[number] = COMMENT.sub("", wrapper[1]).strip()
    pin = pins[1]
    block = blocks[293]
    candidate_receipt(293, block)
    match = OPEN_EDGES.fullmatch(block)
    if match is None:
        raise ValueError("RESIDUAL_PAGE_SHAPE")
    probe = ScopeProbe()
    probe.feed(html)
    probe.close()
    if probe.bad or probe.stack or probe.containers != 1 or probe.errors:
        raise ValueError("RESIDUAL_HTML_SCOPE")
    body = _clean(probe.body)
    interiors = (match.group(3), match.group(8))
    leading = ((match.group(1), match.group(2)), (match.group(6), match.group(7)))
    trailing = ((match.group(4), match.group(5)), (match.group(9), match.group(10)))
    edges = edge_projection(body, interiors, leading, trailing,
                            left_pairs=edge_template_pairs(blocks[292], leading=False),
                            right_pairs=edge_template_pairs(blocks[294], leading=True))
    return {**pin, **residual_comparison(body, interiors),
            "edge_projection_diagnostic": edges, "edge_source_pins": pins,
            "effective_page_revision_verified": False}


def inspect_dependencies(deps, expected):
    if not isinstance(deps, list):
        raise ValueError("DEPENDENCY_METADATA")
    prefix = f"Страница:{SCAN}/"
    pages, other = set(), 0
    for dep in deps:
        if (not isinstance(dep, dict) or type(dep.get("ns")) is not int
                or not isinstance(dep.get("title"), str)):
            raise ValueError("DEPENDENCY_METADATA")
        if dep["ns"] == 104:
            name = dep["title"]
            if name.startswith(prefix) and re.fullmatch(r"[0-9]{1,3}", name[len(prefix):]):
                pages.add(int(name[len(prefix):]))
            else:
                other += 1
    return {"reported_page_scans": sorted(pages),
            "missing_candidate_scans": sorted(expected - pages),
            "unexpected_reported_scans": sorted(pages - expected),
            "other_page_dependency_count": other,
            "reported_dependency_count": len(deps),
            "reported_coverage_matches": pages == expected and other == 0}


def composite(bodies):
    text = "\n\n".join(bodies)
    return {"characters_including_spaces": len(text),
            "sha256": digest(text), "candidate_meets_300k": len(text) >= 300_000}


# Independently accepted #836 receipt (issue #825, 2026-12-17).
# A changed current render must be reviewed again, not silently adopted.
ACCEPTED_XIV_PROJECTION = {
    "characters_including_spaces": 16169,
    "sha256": "b9b08e22cd0c27d1e6702b18d98b2169c38f092c4969d1e46c1c1417345a278a",
    "removed_characters": 2437,
    "retained_prefix_characters": 8175,
    "retained_suffix_characters": 7994,
}


def review_only_composite(rows, bodies, residual, mixed_html, *,
                          terminal_sensitivity=False, pinned_fetcher=None, note_html=None):
    """Assemble a separate diagnostic lane; never alter original route results."""
    if (len(rows) != 23 or len(bodies) != 23
            or [row["ordinal"] for row in rows] != list(range(23))
            or [i for i, body in enumerate(bodies) if body is None] != [14]
            or rows[14]["status"] != "UNEXPANDED_BRACES"
            or any(row["status"] != "RENDERED_CANDIDATE"
                   for i, row in enumerate(rows) if i != 14)
            or not all(row["reported_coverage_matches"] for row in rows)
            or not all(rows[i]["note_control"] == "MATCH" for i in NOTE_CONTROLS)
            or not isinstance(residual, dict) or not isinstance(mixed_html, str)):
        return None
    edges = residual.get("edge_projection_diagnostic") or {}
    candidate = edges.get("candidate")
    if (edges.get("status") != "REVIEW_ONLY_MODERN_RENDER_PROJECTION"
            or candidate != ACCEPTED_XIV_PROJECTION
            or digest(mixed_html) != rows[14]["html_sha256"]):
        return None

    # Reconstruct only from the same transient cleaned render. The accepted
    # edge proof supplies the two retained lengths; verify the result again.
    probe = ScopeProbe()
    probe.feed(mixed_html)
    probe.close()
    mixed = _clean(probe.body)
    left = candidate["retained_prefix_characters"]
    right = candidate["retained_suffix_characters"]
    removed = candidate["removed_characters"]
    if len(mixed) != left + removed + right or right <= 0 or removed <= 0:
        return None
    projected = mixed[:left] + mixed[left + removed:]
    if (len(projected) != candidate["characters_including_spaces"]
            or digest(projected) != candidate["sha256"]
            or any(marker in projected for marker in ("{{", "}}", "|"))):
        return None
    selected = list(bodies)
    selected[14] = projected
    report = {
        "status": "REVIEW_ONLY_MODERN_RENDER_COMPOSITE",
        "projection_reference": "#836 / artifact 17102321180",
        "projected_ordinal": 14,
        "projected_body_sha256": digest(projected),
        "route_count": len(selected),
        "with_s0_candidate": composite(selected),
        "without_s0_counterfactual": composite(selected[1:]),
        "source_text_included": False,
        "literary_body": "NOT_VERIFIED",
        "qualified_character_threshold": "NOT_RUN",
    }
    if terminal_sensitivity:
        from .veresaev_doctor_terminal_scope import terminal_diagnostic
        report["terminal_scope_diagnostic"] = terminal_diagnostic(
            selected, report, pinned_fetcher=pinned_fetcher)
    if note_html is not None:
        from .veresaev_doctor_note_participation import audit
        report["sampled_note_participation"] = audit(
            selected, report, rows, note_html, pinned_fetcher=pinned_fetcher)
    return report


def capture(routes, *, query, pinned_fetcher=None, terminal_sensitivity=False,
            note_participation=False):
    verify_routes(routes)
    pins = identities()
    if any(any(row.get(key) != pin[key] for key in pin)
           for row, pin in zip(routes, pins, strict=True)):
        raise ValueError("ROUTE_PIN_DRIFT")
    rows, bodies = [], []
    residual = None
    mixed_html = None
    note_html = {} if note_participation else None
    for pin, (first, last) in zip(pins, RANGES, strict=True):
        ordinal = pin["ordinal"]
        result = query({"action": "parse", "oldid": str(pin["revision_id"]),
                        "prop": "text|revid|templates", "disableeditsection": "1"}).get("parse", {})
        if (result.get("revid") != pin["revision_id"] or result.get("pageid") != pin["page_id"]
                or result.get("title") != pin["title"]):
            raise ValueError("RENDER_IDENTITY")
        dependencies = inspect_dependencies(result.get("templates"), set(range(first, last + 1)))
        observation, body = inspect_html(result.get("text"))
        if note_html is not None and ordinal in (1, 6, 8):
            note_html[ordinal] = result["text"]
        if (ordinal == 14 and observation["status"] == "UNEXPANDED_BRACES"
                and pinned_fetcher is not None):
            mixed_html = result["text"]
            residual = page293_residual(mixed_html, pinned_fetcher=pinned_fetcher)
        expected = NOTE_CONTROLS.get(ordinal)
        observed = observation["note_item_count"]
        note_control = ("NOT_CLASSIFIED" if expected is None else
                        "MATCH" if expected == observed else "DIFFERS")
        rows.append({**pin, **dependencies, **observation,
                     "expected_note_items": expected, "note_control": note_control})
        bodies.append(body)
    # This is only a count of the current render; even exact Page-title coverage
    # cannot prove Page revision identity, template equivalence or print scope.
    complete = all(body is not None for body in bodies)
    return {
        "schema": "scriptorium-veresaev-rendered-scope-v1",
        "scope": "CURRENT_PARSER_ROUTE_CANDIDATES_ONLY",
        "routes": rows, "route_count": len(rows),
        "page293_residual_diagnostic": residual,
        "review_only_modern_composite": review_only_composite(
            rows, bodies, residual, mixed_html, terminal_sensitivity=terminal_sensitivity,
            pinned_fetcher=pinned_fetcher, note_html=note_html),
        "rendered_candidate_count": sum(body is not None for body in bodies),
        "reported_coverage_match_count": sum(r["reported_coverage_matches"] for r in rows),
        "known_note_control_match_count": sum(r["note_control"] == "MATCH" for r in rows),
        "known_note_control_count": len(NOTE_CONTROLS),
        "with_s0_candidate": composite(bodies) if complete else None,
        "without_s0_counterfactual": composite(bodies[1:]) if complete else None,
        "s0_contains_authorial_introduction": True,
        "effective_page_graph_verified": False, "transclusion_dependencies_frozen": False,
        "note_ownership_verified": False, "print_boundary_verified": False,
        "editorial_rights": "UNVERIFIED", "literary_body": "NOT_VERIFIED",
        "qualified_character_threshold": "NOT_RUN",
        "corpus_admitted": False, "fantlab_input_identity": "UNKNOWN",
        "source_text_included": False,
    }


def main(argv=None):
    from .wikisource_freeze import _api_query
    from .wikisource_replay import fetch_pinned_chapter_revisions
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--terminal-sensitivity", action="store_true")
    parser.add_argument("--note-participation", action="store_true")
    args = parser.parse_args(argv)
    stage = "ROUTES"
    try:
        routes = capture_routes()["routes"]
        stage = "RENDER"
        receipt = capture(routes, query=_api_query,
                          pinned_fetcher=fetch_pinned_chapter_revisions,
                          terminal_sensitivity=args.terminal_sensitivity,
                          note_participation=args.note_participation)
        stage = "OUTPUT"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    except Exception:
        print(f"Veresaev rendered scope refused at {stage}; no verified receipt.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
