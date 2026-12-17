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


def page293_residual(html, *, pinned_fetcher):
    """Bind the suspected residual to #831's accepted, unrepaired Page bytes."""
    from hashlib import sha1
    from .veresaev_doctor_variant_diagnostic import PINS
    from .veresaev_doctor_page_seams import COMMENT, WRAPPED
    from .veresaev_doctor_variant_repair import OPEN_EDGES, candidate_receipt

    page_id, revision, stamp, digest_sha1, _ = PINS[293]
    pin = dict(physical_page=293, title=f"Страница:{SCAN}/293",
               page_id=page_id, revision_id=revision,
               revision_timestamp=stamp, mediawiki_sha1=digest_sha1)
    sources = pinned_fetcher([pin])
    if set(sources) != {pin["title"]}:
        raise ValueError("RESIDUAL_PAGE_INVENTORY")
    raw = sources[pin["title"]]
    if not isinstance(raw, str) or sha1(raw.encode("utf-8")).hexdigest() != digest_sha1:
        raise ValueError("RESIDUAL_PAGE_DIGEST")
    wrapper = WRAPPED.fullmatch(raw)
    if wrapper is None:
        raise ValueError("RESIDUAL_PAGE_WRAPPER")
    block = COMMENT.sub("", wrapper[1]).strip()
    candidate_receipt(293, block)
    match = OPEN_EDGES.fullmatch(block)
    if match is None:
        raise ValueError("RESIDUAL_PAGE_SHAPE")
    probe = ScopeProbe()
    probe.feed(html)
    probe.close()
    if probe.bad or probe.stack or probe.containers != 1 or probe.errors:
        raise ValueError("RESIDUAL_HTML_SCOPE")
    return {**pin, **residual_comparison(_clean(probe.body),
                                         (match.group(3), match.group(8))),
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


def capture(routes, *, query, pinned_fetcher=None):
    verify_routes(routes)
    pins = identities()
    if any(any(row.get(key) != pin[key] for key in pin)
           for row, pin in zip(routes, pins, strict=True)):
        raise ValueError("ROUTE_PIN_DRIFT")
    rows, bodies = [], []
    residual = None
    for pin, (first, last) in zip(pins, RANGES, strict=True):
        ordinal = pin["ordinal"]
        result = query({"action": "parse", "oldid": str(pin["revision_id"]),
                        "prop": "text|revid|templates", "disableeditsection": "1"}).get("parse", {})
        if (result.get("revid") != pin["revision_id"] or result.get("pageid") != pin["page_id"]
                or result.get("title") != pin["title"]):
            raise ValueError("RENDER_IDENTITY")
        dependencies = inspect_dependencies(result.get("templates"), set(range(first, last + 1)))
        observation, body = inspect_html(result.get("text"))
        if (ordinal == 14 and observation["status"] == "UNEXPANDED_BRACES"
                and pinned_fetcher is not None):
            residual = page293_residual(result["text"], pinned_fetcher=pinned_fetcher)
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
    args = parser.parse_args(argv)
    stage = "ROUTES"
    try:
        routes = capture_routes()["routes"]
        stage = "RENDER"
        receipt = capture(routes, query=_api_query,
                          pinned_fetcher=fetch_pinned_chapter_revisions)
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
