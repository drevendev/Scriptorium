"""Source-free audit of the asymmetric editorial gloss on pinned Page 246."""
from hashlib import sha1
import argparse
import json
from pathlib import Path
import re
import sys

from .veresaev_doctor_editor_notes import NOTE, NOTE_START
from .veresaev_doctor_note_seams import TAG, note_blocks, _branch_separator
from .veresaev_doctor_page_inventory import inspect
from .veresaev_doctor_page_seams import SCAN, WRAPPED, COMMENT, one_variant

# Independently verified #829 inventory, artifact 17023814514.
PIN = dict(physical_page=246, title=f"Страница:{SCAN}/246",
           page_id=1231420, revision_id=5759088,
           revision_timestamp="2026-10-23T15:04:59Z",
           mediawiki_sha1="7ba7181bb73aa691d6157d26645938152f82ad20")
UNIT = re.compile(r"\{\{ы\|([0-9]+—[0-9]+) (ст|см)\}\}")


def classify(raw):
    prior = inspect(246, raw)
    if (prior["marker_status"], prior["variant_status"]) != ("MATCH", "LITERAL_CANDIDATE"):
        raise ValueError("PAGE_SCOPE")
    if prior["expected_markers"] or prior["raw_ref_openings"] != 6 or prior["scoped_ref_openings"] != 6:
        raise ValueError("REF_INVENTORY")
    scoped = WRAPPED.fullmatch(raw)[1].strip()
    if not one_variant(COMMENT.sub("", scoped)):
        raise ValueError("VAR_SHAPE")
    body = scoped[6:-2]
    separator = _branch_separator(body, COMMENT)
    parts = [COMMENT.sub("", branch) for branch in (body[:separator], body[separator+1:])]
    refs = note_blocks(scoped)
    if len(refs) != 2 or any(len(b) != 3 or any(k is not None or n is not None
                            for k, n, _ in b) for b in refs):
        raise ValueError("REF_SHAPE")
    units = []
    counts = []
    for index, part in enumerate(parts):
        notes = list(NOTE.finditer(part))
        expected = 1 - index
        if len(notes) != expected or len(NOTE_START.findall(part)) != expected:
            raise ValueError("EDITOR_NOTE_COUNT")
        matches = list(UNIT.finditer(part))
        if len(matches) != 1 or matches[0][2] != ("ст" if index == 0 else "см"):
            raise ValueError("UNIT_SHAPE")
        unit = matches[0]
        if part[:unit.start()].count("{{") != part[:unit.start()].count("}}"):
            raise ValueError("NESTED_UNIT")
        if any(m.start() <= unit.start() < m.end() for m in TAG.finditer(part)):
            raise ValueError("UNIT_INSIDE_REF")
        if notes:
            note = notes[0]
            if (not note[1].strip() or unit.end() != note.start()
                    or part[note.end():note.end()+1] != "."):
                raise ValueError("EDITOR_NOTE_LOCATION")
        elif part[unit.end():unit.end()+1] == ".":
            raise ValueError("MODERN_UNIT_PUNCTUATION")
        units.append(unit[1])
        counts.append(len(notes))
    if units[0] != units[1]:
        raise ValueError("MEASUREMENT_DRIFT")
    if len(NOTE_START.findall(raw)) != 1:
        raise ValueError("RAW_EDITOR_NOTE_COUNT")
    return {"ordinary_ref_counts": [3, 3], "editor_note_calls": counts,
            "unit_abbreviation_change_observed": True,
            "numeric_range_equal": True, "historical_gloss_adjacent": True}


def capture(fetcher):
    sources = fetcher([dict(PIN)])
    if not isinstance(sources, dict) or set(sources) != {PIN["title"]}:
        raise ValueError("REPLAY_INVENTORY")
    raw = sources[PIN["title"]]
    if not isinstance(raw, str) or sha1(raw.encode("utf-8")).hexdigest() != PIN["mediawiki_sha1"]:
        raise ValueError("REPLAY_DIGEST")
    return {"schema": "scriptorium-veresaev-note-asymmetry-v1", "page": dict(PIN),
            "branch_order": ["historical", "modern"], **classify(raw),
            "status": "LITERAL_EDITOR_GLOSS_ASYMMETRY",
            "print_attribution": "NOT_RUN", "historical_render_equivalence": "NOT_RUN",
            "editorial_rights": "UNVERIFIED", "literary_body": "NOT_VERIFIED",
            "corpus_admitted": False, "fantlab_input_identity": "UNKNOWN",
            "source_text_included": False}


def main(argv=None):
    from .wikisource_replay import fetch_pinned_chapter_revisions
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = capture(fetch_pinned_chapter_revisions)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    except Exception:
        print("Pinned Page 246 note audit refused; no verified receipt.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
