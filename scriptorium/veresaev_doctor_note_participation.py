"""Trace five sampled note payloads through the accepted review-only render.

No source text, note IDs or individual payload hashes leave this diagnostic.
Literal matching is not a proof of historical template/render equivalence.
"""
from hashlib import sha1
import re

from .kropotkin_rendered import _clean
from .veresaev_doctor_editor_notes import NOTE, PINS, page_counts
from .veresaev_doctor_note_asymmetry import PIN, classify
from .veresaev_doctor_note_seams import note_blocks, _branch_separator
from .veresaev_doctor_page_seams import SCAN, WRAPPED, COMMENT
from .veresaev_doctor_rendered_scope import ScopeProbe, digest
from .veresaev_doctor_terminal_scope import BASELINES


class NoteProbe(ScopeProbe):
    """Observe item boundaries in the very same body/notes partition."""

    def __init__(self):
        super().__init__()
        self.items = []
        self.active = None
        self.nested = False
        self.body_chunks_from_notes = 0

    def handle_starttag(self, tag, attrs):
        start = tag == "li" and (dict(attrs).get("id") or "").startswith("cite_note-")
        if start:
            if self.active is not None:
                self.nested = True
            else:
                self.active = (len(self.stack) + 1, len(self.notes), len(self.body))
        super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        close = self.active is not None and tag == "li" and len(self.stack) == self.active[0]
        super().handle_endtag(tag)
        if close:
            _, note_start, body_start = self.active
            self.items.append(_clean(self.notes[note_start:]))
            self.body_chunks_from_notes += len(self.body) - body_start
            self.active = None


def _space(value):
    return " ".join(value.split())


def _occurrences(text, needle):
    # Count overlapping occurrences as ambiguity; no fuzzy matching.
    return sum(1 for _ in re.finditer(r"(?=" + re.escape(needle) + r")", text))


def _markup_counts(value):
    """Fixed delimiter inventory only; never return source tokens or payload hashes.

    Counts are diagnostic, not a parser or permission to strip markup.
    Apostrophe runs are counted separately from singleton lexical apostrophes.
    """
    runs = [len(m.group()) for m in re.finditer(r"'{2,}", value)]
    return {
        "template_open_pairs": value.count("{{"),
        "template_close_pairs": value.count("}}"),
        "link_open_pairs": value.count("[["),
        "link_close_pairs": value.count("]]"),
        "opening_brackets": value.count("["),
        "closing_brackets": value.count("]"),
        "opening_angles": value.count("<"),
        "closing_angles": value.count(">"),
        "ampersands": value.count("&"),
        "apostrophe_runs_2": runs.count(2),
        "apostrophe_runs_3": runs.count(3),
        "apostrophe_runs_5": runs.count(5),
        "apostrophe_runs_other": sum(n not in (2, 3, 5) for n in runs),
    }


def _project_spacing_typo(payload):
    """Only a single O1 correction moving one ASCII space; no prose export."""
    matches = list(re.finditer(
        r"\{\{опечатка\|([A-Za-z]+ [A-Za-z]+)\|([A-Za-z]+ [A-Za-z]+)\|О1\}\}", payload))
    if len(matches) != 1 or payload.count("{{") != 1 or payload.count("}}") != 1:
        return None
    match = matches[0]
    before, after = payload[:match.start()], payload[match.end():]
    original, corrected = match.groups()
    if (not before or not after or not before[-1].isspace() or not after[0].isspace()
            or original == corrected or original.replace(" ", "") != corrected.replace(" ", "")
            or any(c in before + after for c in "{}[]<>&|\r\n")
            or "''" in before or len(re.findall(r"'{2,}", after)) != 2):
        return None
    return before + corrected + after


def _payload_needle(payload, *, project_italics=False, project_typo_spacing=False):
    """Project only one or two balanced, nonempty pairs of italic delimiters.

    No general template expansion, entity decoding, link removal or source rewriting.
    Only the explicitly selected pinned Page 246 first reference may use the
    O1 spacing projection. The candidate must still match a unique rendered item.
    """
    if project_typo_spacing:
        candidate = _project_spacing_typo(payload)
        if candidate is None:
            return None, None
        needle, comparison = _payload_needle(candidate, project_italics=True)
        if comparison != "PAIRED_ITALIC_DELIMITERS_ONLY":
            return None, None
        return needle, "PINNED_O1_SPACING_AND_ITALICS"
    needle = _space(payload)
    if not needle:
        return None, None
    if not any(x in needle for x in ("{{", "}}", "[[", "]]", "<", ">", "&", "''", "[", "]")):
        return needle, "LITERAL_WHITESPACE_ONLY"
    if not project_italics or any(c in payload for c in "{}[]<>&|\r\n"):
        return None, None
    runs = list(re.finditer(r"'{2,}", payload))
    if len(runs) not in (2, 4) or any(len(m.group()) != 2 for m in runs):
        return None, None
    for opening, closing in zip(runs[::2], runs[1::2], strict=True):
        inner = payload[opening.end():closing.start()]
        if not inner or inner != inner.strip() or not any(c.isalnum() for c in inner):
            return None, None
        # Do not silently join lexical pieces across an italic edge.
        if (opening.start() and payload[opening.start() - 1].isalnum()
                or closing.end() < len(payload) and payload[closing.end()].isalnum()):
            return None, None
    projected = _space(re.sub(r"'{2}", "", payload))
    return projected, "PAIRED_ITALIC_DELIMITERS_ONLY"


def match_payload(payload, items, body, *, project_italics=False, project_typo_spacing=False):
    """Report only counts and closed statuses for literal/projected candidates."""
    needle, comparison = _payload_needle(
        payload, project_italics=project_italics, project_typo_spacing=project_typo_spacing)
    if needle is None:
        return {"status": "LITERAL_MARKUP_UNSUPPORTED", "note_item_matches": None,
                "note_payload_occurrences": None, "body_payload_occurrences": None,
                "literal_markup_counts": _markup_counts(_space(payload))}
    counts = [_occurrences(_space(item), needle) for item in items]
    matches = sum(n > 0 for n in counts)
    occurrences = sum(counts)
    in_body = _occurrences(_space(body), needle)
    return {
        "status": ("UNIQUE_NOTE_PAYLOAD" if matches == occurrences == 1
                   else "NOTE_PAYLOAD_NOT_UNIQUE_OR_MISSING"),
        "comparison": comparison,
        "note_item_matches": matches,
        "note_payload_occurrences": occurrences,
        "body_payload_occurrences": in_body,
    }

def observe_route(html, expected_body, payloads, expected_items, *,
                  project_first_spacing_typo=False):
    probe = NoteProbe()
    probe.feed(html)
    probe.close()
    if (probe.bad or probe.stack or probe.active is not None or probe.nested
            or probe.containers != 1 or probe.errors or probe.duplicate_notes
            or probe.note_items != expected_items or len(probe.items) != expected_items
            or any(not item for item in probe.items)
            or _clean(probe.body) != expected_body):
        raise ValueError("ROUTE_PARTITION")
    options = [
        dict(project_italics=True, project_typo_spacing=project_first_spacing_typo and i == 0)
        for i in range(len(payloads))
    ]
    rows = [match_payload(payload, probe.items, expected_body, **option)
            for payload, option in zip(payloads, options, strict=True)]
    # Use the same candidate and projection options for the distinct-item guard.
    indices = [
        [i for i, item in enumerate(probe.items) if _occurrences(_space(item), needle)]
        if row["status"] == "UNIQUE_NOTE_PAYLOAD" and needle is not None else []
        for (needle, _), row in zip(
            (_payload_needle(p, **option) for p, option in zip(payloads, options, strict=True)),
            rows, strict=True)
    ]
    identified = [index[0] for index in indices if len(index) == 1]
    distinct = len(identified) == len(set(identified))
    return {
        "rendered_note_items": expected_items,
        "body_chunks_emitted_during_note_items": probe.body_chunks_from_notes,
        "distinct_matched_note_items": distinct,
        "payloads": rows,
    }


def _pins():
    rows = [
        dict(physical_page=n, ordinal=p[0], title=f"Страница:{SCAN}/{n}",
             page_id=p[1], revision_id=p[2], revision_timestamp=p[3], mediawiki_sha1=p[4])
        for n, p in PINS.items()
    ]
    return rows + [{**PIN, "ordinal": 8}]


def _payloads(pin, raw):
    number = pin["physical_page"]
    if number == 246:
        classify(raw)
        return [text for _, _, text in note_blocks(WRAPPED.fullmatch(raw)[1])[1]]
    page_counts(number, raw)
    scoped = WRAPPED.fullmatch(raw)[1].strip()
    body = scoped[6:-2]
    separator = _branch_separator(body, COMMENT)
    modern = COMMENT.sub("", body[separator + 1:])
    return [NOTE.search(modern)[1]]


def audit(selected, baseline, rows, html_by_ordinal, *, pinned_fetcher):
    report = {
        "schema": "scriptorium-veresaev-note-participation-v3",
        "status": "BASELINE_DRIFT",
        "routes": [],
        "comparison": "LITERAL_OR_PAIRED_ITALICS_OR_PINNED_O1_SPACING",
        "body_occurrence_scope": "CLEANED_ROUTE",
        "sampled_print_controls": "#841",
        "source_text_included": False,
        "effective_dependencies_verified": False,
        "editorial_rights": "UNVERIFIED",
        "literary_body": "NOT_VERIFIED",
        "qualified_character_threshold": "NOT_RUN",
        "corpus_admitted": False,
        "fantlab_input_identity": "UNKNOWN",
    }
    if len(selected) != 23 or len(rows) != 23:
        return report
    for key, texts in (("with_s0_candidate", selected), ("without_s0_counterfactual", selected[1:])):
        joined = "\n\n".join(texts)
        expected = BASELINES[key]
        if (len(joined), digest(joined)) != expected or baseline.get(key, {}).get("sha256") != expected[1]:
            return report
    report["status"] = "PAGE_FETCH_OR_DIGEST_REFUSED"
    pins = _pins()
    try:
        sources = pinned_fetcher(pins)
    except Exception:
        return report
    if not isinstance(sources, dict) or set(sources) != {p["title"] for p in pins}:
        return report
    for pin in pins:
        raw = sources[pin["title"]]
        if not isinstance(raw, str) or sha1(raw.encode()).hexdigest() != pin["mediawiki_sha1"]:
            return report
    report["status"] = "SAMPLED_SCOPE_REFUSED"
    for pin in pins:
        ordinal = pin["ordinal"]
        html = html_by_ordinal.get(ordinal)
        try:
            if (not isinstance(html, str) or digest(html) != rows[ordinal]["html_sha256"]
                    or digest(selected[ordinal]) != rows[ordinal]["body_sha256"]):
                return report
            payloads = _payloads(pin, sources[pin["title"]])
            expected_count = 3 if ordinal == 8 else 1
            if len(payloads) != expected_count:
                return report
            evidence = observe_route(
                html, selected[ordinal], payloads, 59 if ordinal == 8 else 1,
                project_first_spacing_typo=pin["physical_page"] == 246 and ordinal == 8)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            return report
        report["routes"].append({
            "physical_page": pin["physical_page"], "page_revision_id": pin["revision_id"],
            "ordinal": ordinal, "route_revision_id": rows[ordinal]["revision_id"],
            "note_kind": "PRINT_BACKED_ORDINARY" if ordinal == 8 else "WIKISOURCE_EDITOR_GLOSS",
            **evidence,
        })
    samples = [p for route in report["routes"] for p in route["payloads"]]
    report["status"] = (
        "SAMPLED_NOTE_PAYLOADS_OBSERVED"
        if len(samples) == 5 and all(p["status"] == "UNIQUE_NOTE_PAYLOAD" for p in samples)
        and all(r["distinct_matched_note_items"] and r["body_chunks_emitted_during_note_items"] == 0
                for r in report["routes"])
        else "SAMPLED_NOTE_PAYLOAD_MATCH_INCOMPLETE"
    )
    return report
