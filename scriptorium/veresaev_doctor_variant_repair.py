"""Pin two review-only VAR repairs; never expand templates or publish prose."""
from hashlib import sha1
import argparse
import json
from pathlib import Path
import re
import sys

LAYOUT = '{{---|width=23%}}'
PLAIN = r'[^{}|<>]+'
WORD = r'[^\W\d_]+'
EDGE_START = rf'\{{\{{перенос2\|({WORD})\|({WORD})\}}\}}'
EDGE_END = rf'\{{\{{перенос\|({WORD})\|({WORD})\}}\}}'
TWO_BRANCHES = re.compile(r'\{\{ВАР\|(' + PLAIN + r')\|(' + PLAIN + r')\}\}')
OPEN_EDGES = re.compile(r'\{\{ВАР\|' + EDGE_START + '(' + PLAIN + ')' + EDGE_END
                        + r'\|\s*' + EDGE_START + '(' + PLAIN + ')' + EDGE_END)


def repair_block(number, block):
    """Return a literal candidate and separately retained layout, not rendered text."""
    if number == 168:
        if not block.endswith(LAYOUT):
            raise ValueError('PAGE168_LAYOUT')
        prefix = block[:-len(LAYOUT)]
        variant = prefix.rstrip()
        gap = prefix[len(variant):]
        if len(gap) != 2 or not gap.isspace():
            raise ValueError('PAGE168_GAP')
        match = TWO_BRANCHES.fullmatch(variant)
        if not match or not all(any(c.isalpha() for c in branch) for branch in match.groups()):
            raise ValueError('PAGE168_BRANCHES')
        return variant, gap + LAYOUT
    if number == 293:
        match = OPEN_EDGES.fullmatch(block)
        if not match:
            raise ValueError('PAGE293_SHAPE')
        groups = match.groups()
        if not all(groups[i].isalpha() for i in (0, 1, 3, 4, 5, 6, 8, 9)):
            raise ValueError('PAGE293_EDGE_ARGUMENT')
        if not all(any(c.isalpha() for c in groups[i]) for i in (2, 7)):
            raise ValueError('PAGE293_EMPTY_BRANCH')
        # Preserve every existing character, including all four edge templates.
        return block + '}}', ''
    raise ValueError('UNSUPPORTED_PAGE')


def candidate_receipt(number, block):
    from .veresaev_doctor_page_seams import one_variant
    if one_variant(block):
        raise ValueError('EXPECTED_ORIGINAL_REFUSAL')
    candidate, layout = repair_block(number, block)
    if not one_variant(candidate):
        raise ValueError('CANDIDATE_SHAPE')
    if number == 168 and candidate + layout != block:
        raise ValueError('PAGE168_PARTITION')
    if number == 293 and (candidate != block + '}}' or layout):
        raise ValueError('PAGE293_PARTITION')
    return {
        'original_characters': len(block),
        'candidate_characters': len(candidate),
        'retained_layout_characters': len(layout),
        'added_delimiter_characters': 2 if number == 293 else 0,
        'removed_original_characters': 0,
        'operation': 'SEPARATE_COMMON_LAYOUT' if number == 168 else 'APPEND_OUTER_CLOSE',
        'candidate_status': 'REVIEW_ONLY_LITERAL_CANDIDATE',
        'rendered_equivalence': 'NOT_RUN',
    }


def capture(pinned_fetcher):
    from .veresaev_doctor_variant_diagnostic import PINS, SCAN
    from .veresaev_doctor_page_inventory import inspect
    from .veresaev_doctor_page_seams import COMMENT, WRAPPED
    rows = [dict(physical_page=n, title=f'Страница:{SCAN}/{n}', page_id=PINS[n][0],
                 revision_id=PINS[n][1], revision_timestamp=PINS[n][2],
                 mediawiki_sha1=PINS[n][3]) for n in (168, 293)]
    sources = pinned_fetcher(rows)
    if set(sources) != {row['title'] for row in rows}:
        raise ValueError('REPLAY_INVENTORY')
    for row in rows:
        number = row['physical_page']
        raw = sources[row['title']]
        if not isinstance(raw, str) or sha1(raw.encode()).hexdigest() != row['mediawiki_sha1']:
            raise ValueError('REPLAY_DIGEST')
        prior = inspect(number, raw)
        if (prior['marker_status'], prior['variant_status']) != ('MATCH', 'VAR_BLOCK_SHAPE'):
            raise ValueError('ACCEPTED_STATUS_DRIFT')
        if prior['expected_markers'] or prior['raw_ref_openings'] or prior['scoped_ref_openings']:
            raise ValueError('ACCEPTED_SCOPE_DRIFT')
        wrapper = WRAPPED.fullmatch(raw)
        if wrapper is None:
            raise ValueError('PAGE_WRAPPER')
        row.update(candidate_receipt(number, COMMENT.sub('', wrapper[1]).strip()))
    return {'schema': 'scriptorium-veresaev-variant-repair-v1', 'pages': rows,
            'source_text_included': False, 'effective_page_graph_verified': False,
            'literary_body': 'NOT_RUN', 'editorial_rights': 'UNVERIFIED',
            'character_threshold': 'NOT_RUN', 'corpus_admitted': False,
            'fantlab_input_identity': 'UNKNOWN'}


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
        print('Veresaev repair candidate refused; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
