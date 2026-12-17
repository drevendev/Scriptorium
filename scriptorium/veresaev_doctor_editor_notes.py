"""Verify two pinned Wikisource editor-note candidates without exporting prose."""
from hashlib import sha1, sha256
import argparse
import json
from pathlib import Path
import re
import sys

from .veresaev_doctor_page_inventory import inspect, RANGES
from .veresaev_doctor_page_seams import SCAN, WRAPPED, COMMENT, one_variant
from .veresaev_doctor_note_seams import _branch_separator
from .veresaev_doctor_route_scope import identities, observe

# Accepted #829 archive 17023814514, independently CRC/digest checked.
PINS = {
    170: (1, 1231110, 5758906, '2026-10-22T22:39:00Z', 'f9c14cb888fab857274cc63e41a6ad17550a89d6'),
    221: (6, 1231275, 5756440, '2026-10-10T18:03:33Z', 'edca86c56368409a55cd25e221e1301b132e268a'),
}
# This is a deliberately narrow anonymous, single-argument template shape,
# not a general template parser or an instruction to remove all notes.
NOTE_START = re.compile(r'\{\{\s*примечание\s+ВТ\b', re.I)
NOTE = re.compile(r"\{\{примечание ВТ\|([^{}<>|\[\]=]+)\}\}")
LIST = '{{примечания ВТ}}'


def branch_counts(scoped):
    scoped = scoped.strip()
    if not one_variant(COMMENT.sub('', scoped)):
        raise ValueError('VAR_SHAPE')
    body = scoped[6:-2]
    pipe = _branch_separator(body, COMMENT)
    result = []
    for part in (body[:pipe], body[pipe+1:]):
        part = COMMENT.sub('', part)
        if not one_variant('{{ВАР|' + part + '}}'):
            raise ValueError('VAR_BRANCH')
        depth = 0
        for match in re.finditer(r'\{\{|\}\}|\|', part):
            token = match.group()
            if token == '{{':
                depth += 1
            elif token == '}}':
                depth -= 1
            elif depth == 0:
                raise ValueError('EXTRA_BRANCH')
        notes = list(NOTE.finditer(part))
        if (len(notes) != 1 or len(NOTE_START.findall(part)) != 1
                or not notes[0][1].strip()
                or re.search(r'<\s*/?\s*ref\b', part, re.I)):
            raise ValueError('EDITOR_NOTE_SHAPE')
        # Refuse nested calls, which need a separate attribution decision.
        prefix = part[:notes[0].start()]
        if prefix.count('{{') != prefix.count('}}'):
            raise ValueError('EDITOR_NOTE_NESTED')
        result.append(1)
    return result


def page_counts(number, raw):
    previous = inspect(number, raw)
    if (previous['marker_status'], previous['variant_status']) != ('MATCH', 'LITERAL_CANDIDATE'):
        raise ValueError('PAGE_SCOPE')
    if previous['expected_markers'] or previous['raw_ref_openings'] or previous['scoped_ref_openings']:
        raise ValueError('PAGE_SCOPE')
    if len(NOTE_START.findall(raw)) != 2:
        raise ValueError('RAW_NOTE_COUNT')
    return branch_counts(WRAPPED.fullmatch(raw)[1])


def route_counts(ordinal, raw):
    observed = observe(raw)
    if not observed['single_literal_candidate'] or observed['raw_ref_openings']:
        raise ValueError('ROUTE_SHAPE')
    selector = observed['selectors'][0]
    digest = sha256(f's{ordinal}'.encode()).hexdigest()
    if (selector['candidate_range'] != list(RANGES[ordinal])
            or selector['section_label_sha256'] != {'fromsection': digest, 'tosection': digest}
            or raw.count(LIST) != 1 or not raw.rstrip().endswith(LIST)
            or NOTE_START.search(raw)):
        raise ValueError('ROUTE_EDITOR_LIST')
    return 1


def capture(fetcher):
    routes = [r for r in identities() if r['ordinal'] in (1, 6)]
    pages = [dict(physical_page=n, ordinal=p[0], title=f'Страница:{SCAN}/{n}',
                  page_id=p[1], revision_id=p[2], revision_timestamp=p[3],
                  mediawiki_sha1=p[4]) for n, p in PINS.items()]
    rows = routes + pages
    sources = fetcher(rows)
    if not isinstance(sources, dict) or set(sources) != {r['title'] for r in rows}:
        raise ValueError('REPLAY_INVENTORY')
    for row in rows:
        raw = sources[row['title']]
        if not isinstance(raw, str) or sha1(raw.encode()).hexdigest() != row['mediawiki_sha1']:
            raise ValueError('REPLAY_DIGEST')
    for row in routes:
        row['editor_list_calls'] = route_counts(row['ordinal'], sources[row['title']])
    for row in pages:
        row['editor_note_calls_per_branch'] = page_counts(row['physical_page'], sources[row['title']])
    return {'schema': 'scriptorium-veresaev-editor-note-candidates-v1',
            'routes': routes, 'pages': pages,
            'literal_editor_note_candidates': 2, 'literal_template_calls': 4,
            'template_render_equivalence': 'NOT_RUN', 'print_attribution': 'NOT_RUN',
            'other_note_ownership': 'UNVERIFIED', 'editorial_rights': 'UNVERIFIED',
            'literary_body': 'NOT_RUN', 'character_threshold': 'NOT_RUN',
            'corpus_admitted': False, 'fantlab_input_identity': 'UNKNOWN',
            'source_text_included': False}


def main(argv=None):
    from .wikisource_replay import fetch_pinned_chapter_revisions
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = capture(fetch_pinned_chapter_revisions)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8', newline='\n') as out:
            out.write(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    except Exception:
        print('Pinned editor-note audit refused; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
