"""Source-free literal section-boundary audit, not a ProofreadPage renderer."""
from hashlib import sha1, sha256
import argparse
import json
from pathlib import Path
import re
import sys

SCAN = "ПСС В. В. Вересаева (1913) том 1.pdf"
PAGES = {169: 5759098, 341: 5758940, 345: 5758902, 346: 5874639}
MARKERS = {169: [("end", "s0"), ("begin", "s1")],
           341: [("end", "s21"), ("begin", "s22")],
           345: [("end", "s22")], 346: []}
ROUTES = {0: [165, 169], 1: [169, 177], 21: [338, 341], 22: [341, 345]}
SECTION = re.compile(r'<section\s+(end|begin)="(s[0-9]+)"\s*/>')
COMMENT = re.compile(r'<!--.*?-->', re.S)
WRAPPED = re.compile(r'\A<noinclude>.*?</noinclude>(.*?)<noinclude>.*?</noinclude>\s*\Z', re.S)


def one_variant(source):
    """Recognize a single balanced outer VAR candidate; do not expand either branch."""
    source = source.strip()
    if not source.startswith('{{ВАР|') or '{{{' in source:
        return False
    depth = 0
    for token in re.finditer(r'\{\{|\}\}', source):
        if token.group() == '{{':
            if depth == 0 and token.start() != 0:
                return False
            depth += 1
        else:
            depth -= 1
            if depth < 0 or (depth == 0 and token.end() != len(source)):
                return False
    return depth == 0 and source.endswith('}}')


def inspect_page(number, raw):
    wrapper = WRAPPED.fullmatch(raw)
    if not wrapper or raw.count('<noinclude>') != 2 or raw.count('</noinclude>') != 2:
        raise ValueError('PAGE_WRAPPER')
    scoped = COMMENT.sub('', wrapper[1])
    if any(x in scoped for x in ('<!--', '-->', '<nowiki', '<onlyinclude', '<includeonly')):
        raise ValueError('UNSUPPORTED_SCOPE')
    markers = list(SECTION.finditer(scoped))
    expected = MARKERS[number]
    if ([m.groups() for m in markers] != expected or
            len(re.findall(r'<\s*section\b', raw, re.I)) != len(markers)):
        raise ValueError('SECTION_SEQUENCE')
    pieces = SECTION.split(scoped)
    blocks = [p.strip() for p in pieces[::3] if p.strip()]
    if len(blocks) != (2 if number in (169, 341) else 1) or not all(map(one_variant, blocks)):
        raise ValueError('VAR_BLOCK_SHAPE')
    if number in (169, 341) and pieces[3].strip():
        raise ValueError('INTER_SECTION_CONTENT')
    if number == 345 and pieces[-1].strip():
        raise ValueError('POST_END_CONTENT')
    return {'physical_page': number, 'markers': expected, 'literal_variant_blocks': len(blocks),
            'raw_ref_openings': len(re.findall(r'<\s*ref\b', raw, re.I)),
            'source_text_included': False}


def capture_pages(query):
    payload = query({'action': 'query', 'prop': 'revisions',
                     'revids': '|'.join(map(str, PAGES.values())),
                     'rvprop': 'ids|timestamp|sha1|content', 'rvslots': 'main'})
    expected = {rid: n for n, rid in PAGES.items()}
    found = {}
    for page in payload['query']['pages']:
        rev, = page['revisions']
        rid = rev['revid']
        n = expected[rid]
        if n in found or page['title'] != f'Страница:{SCAN}/{n}':
            raise ValueError('PAGE_IDENTITY')
        pid, stamp, digest = page['pageid'], rev['timestamp'], rev['sha1']
        raw = rev['slots']['main']['content']
        if (type(pid) is not int or pid <= 0 or not isinstance(stamp, str) or
                not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', stamp) or
                sha1(raw.encode()).hexdigest() != digest):
            raise ValueError('PAGE_DIGEST')
        found[n] = {**inspect_page(n, raw), 'page_id': pid, 'revision_id': rid,
                    'timestamp': stamp, 'mediawiki_sha1': digest}
    if set(found) != set(PAGES) or len({r['page_id'] for r in found.values()}) != len(PAGES):
        raise ValueError('PAGE_INVENTORY')
    return [found[n] for n in PAGES]


def verify_routes(rows):
    if [r['ordinal'] for r in rows] != list(ROUTES):
        raise ValueError('ROUTE_INVENTORY')
    for row in rows:
        n = row['ordinal']
        digest = sha256(f's{n}'.encode()).hexdigest()
        if not row['single_literal_candidate'] or len(row['selectors']) != 1:
            raise ValueError('ROUTE_SHAPE')
        selector = row['selectors'][0]
        if (selector['candidate_range'] != ROUTES[n] or
                selector['section_label_sha256'] != {'fromsection': digest, 'tosection': digest}):
            raise ValueError('ROUTE_SELECTOR')


def main(argv=None):
    from .veresaev_doctor_route_scope import capture, identities
    from .wikisource_freeze import _api_query
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    stage = 'ROUTES'
    try:
        routes = capture(rows=[r for r in identities() if r['ordinal'] in ROUTES])['routes']
        verify_routes(routes)
        stage = 'PAGES'
        pages = capture_pages(_api_query)
        stage = 'OUTPUT'
        receipt = {'schema': 'scriptorium-veresaev-page-seams-v1', 'pages': pages,
                   'route_ordinals': list(ROUTES), 'literal_marker_binding': True,
                   'effective_page_graph_verified': False, 'literary_body': 'NOT_RUN',
                   'editorial_rights': 'UNVERIFIED', 'character_threshold': 'NOT_RUN',
                   'corpus_admitted': False, 'fantlab_input_identity': 'UNKNOWN',
                   'source_text_included': False}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as out:
            out.write(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    except Exception:
        print(f'Veresaev seam audit refused at {stage}; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
