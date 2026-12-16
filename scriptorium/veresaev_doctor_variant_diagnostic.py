"""Diagnose two pinned VAR refusals without projecting or emitting prose."""
from hashlib import sha1
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

# Accepted #829 inventory, artifact 17023814514. Adjacent literal controls.
SCAN = 'ПСС В. В. Вересаева (1913) том 1.pdf'
PINS = {
    167: (1231058, 5770876, '2026-11-12T02:19:09Z', '0a2913395dba4037ed6b144e501cb4c8cfd6a031', 'LITERAL_CANDIDATE'),
    168: (1231059, 5800350, '2026-11-20T06:55:09Z', 'b74cf562cc0e52ea46ee0b22e26e47a49bba23c5', 'VAR_BLOCK_SHAPE'),
    292: (1231727, 5758008, '2026-10-18T10:56:51Z', '813eaefcc22ed1aae2b802611a0337b860d5772b', 'LITERAL_CANDIDATE'),
    293: (1231736, 5827578, '2026-11-23T13:59:19Z', 'f849db79f624c38085a48f14135300a255b0daf0', 'VAR_BLOCK_SHAPE'),
}
TOKENS = re.compile(r'\{\{|\}\}|\|')
VAR_LIKE = re.compile(r'\{\{\s*ВАР\s*\|', re.I)


def counts(span):
    result = dict(characters=len(span), letters=0, whitespace=0, punctuation=0, other=0)
    for char in span:
        category = ('whitespace' if char.isspace() else 'letters' if char.isalpha()
                    else 'punctuation' if unicodedata.category(char).startswith('P') else 'other')
        result[category] += 1
    return result


def describe_block(block):
    """Lexical brace/pipe inventory only; not a MediaWiki parser."""
    result = {'block_characters': len(block), 'triple_openings': block.count('{{{'),
              'exact_var_openings': block.count('{{ВАР|'),
              'var_like_openings': len(VAR_LIKE.findall(block)),
              'top_level_templates': [], 'outside_regions': [],
              'outside_literal_pipes': 0, 'brace_status': 'BALANCED'}
    if result['triple_openings']:
        result['brace_status'] = 'TRIPLE_OPENING_UNRESOLVED'
        result['outside_literal_pipes'] = None
        return result
    depth = 0
    start = end = pipes = maximum = 0
    for token in TOKENS.finditer(block):
        value = token.group()
        if value == '{{':
            if depth == 0:
                start = token.start()
                pipes = maximum = 0
            depth += 1
            maximum = max(maximum, depth)
        elif value == '}}':
            depth -= 1
            if depth < 0:
                result['brace_status'] = 'UNMATCHED_CLOSE'
                break
            if depth == 0:
                if len(result['top_level_templates']) >= 64:
                    raise ValueError('TEMPLATE_LIMIT')
                result['outside_regions'].append(counts(block[end:start]))
                end = token.end()
                kind = ('VAR_EXACT' if block.startswith('{{ВАР|', start) else
                        'VAR_NONEXACT' if VAR_LIKE.match(block, start) else 'OTHER')
                result['top_level_templates'].append({'kind': kind, 'characters': end - start,
                    'depth_one_literal_pipes': pipes, 'maximum_depth': maximum})
        elif depth == 1:
            pipes += 1
        elif depth == 0:
            result['outside_literal_pipes'] += 1
    if result['brace_status'] == 'BALANCED' and depth:
        result['brace_status'] = 'UNCLOSED_TEMPLATE'
    if result['brace_status'] == 'BALANCED':
        result['outside_regions'].append(counts(block[end:]))
        if (sum(x['characters'] for x in result['outside_regions']) +
                sum(x['characters'] for x in result['top_level_templates']) != len(block)):
            raise ValueError('PARTITION_MISMATCH')
    else:
        # Do not present an incomplete partition as an exhaustive inventory.
        result['outside_regions'] = []
        result['top_level_templates'] = []
        result['outside_literal_pipes'] = None
    return result


def capture(pinned_fetcher):
    from .veresaev_doctor_page_inventory import inspect
    from .veresaev_doctor_page_seams import COMMENT, WRAPPED
    rows = [dict(physical_page=n, title=f'Страница:{SCAN}/{n}', page_id=p[0],
                 revision_id=p[1], revision_timestamp=p[2], mediawiki_sha1=p[3])
            for n, p in PINS.items()]
    sources = pinned_fetcher(rows)
    if set(sources) != {r['title'] for r in rows}:
        raise ValueError('REPLAY_INVENTORY')
    for row in rows:
        n = row['physical_page']
        raw = sources[row['title']]
        if not isinstance(raw, str) or sha1(raw.encode()).hexdigest() != row['mediawiki_sha1']:
            raise ValueError('REPLAY_DIGEST')
        prior = inspect(n, raw)
        if (prior['marker_status'], prior['variant_status']) != ('MATCH', PINS[n][4]):
            raise ValueError('ACCEPTED_STATUS_DRIFT')
        if prior['expected_markers'] or prior['raw_ref_openings'] or prior['scoped_ref_openings']:
            raise ValueError('ACCEPTED_SCOPE_DRIFT')
        wrapper = WRAPPED.fullmatch(raw)
        if wrapper is None:
            raise ValueError('PAGE_WRAPPER')
        row.update(variant_status=prior['variant_status'],
                   shape=describe_block(COMMENT.sub('', wrapper[1]).strip()))
    return {'schema': 'scriptorium-veresaev-variant-diagnostic-v1', 'pages': rows,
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
        print('Veresaev variant diagnostic refused; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
