"""Capture the literal Page dependency inventory for Veresaev's 1913 route."""
from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys

from .veresaev_doctor_page_seams import SCAN, SECTION, COMMENT, WRAPPED, one_variant

# Independently accepted ranges in #825, comment 7773015255.
RANGES = ((165, 169), (169, 177), (177, 186), (186, 198), (198, 209),
          (209, 211), (212, 222), (222, 231), (231, 251), (251, 260),
          (260, 269), (269, 276), (276, 283), (283, 289), (289, 296),
          (296, 303), (303, 310), (310, 318), (318, 323), (323, 331),
          (332, 338), (338, 341), (341, 345))
# Independently accepted exact Page pins in merge 8c96dde1 (#828).
ANCHORS = {
    169: (1231106, 5759098, '2026-10-23T15:29:06Z', '67fa54fa6597f11b56df8bcec6df5e8b3700e6cd'),
    341: (1232014, 5758940, '2026-10-22T23:07:48Z', 'a33914e2fb69f79f795a6e6bcb8bafea8b701c15'),
    345: (1232028, 5758902, '2026-10-22T21:59:11Z', 'f374ced519d0b89adea257498b372fb4ea2ffc36'),
}
IDENTITY_KEYS = ('page_id', 'revision_id', 'revision_timestamp', 'mediawiki_sha1')
REF = re.compile(r'<\s*ref\b', re.I)
SECTION_OPEN = re.compile(r'<\s*section\b', re.I)
UNSUPPORTED = re.compile(r'<\s*(?:nowiki|onlyinclude|includeonly|noinclude)\b', re.I)


def expected_pages():
    numbers = sorted({p for first, last in RANGES for p in range(first, last + 1)})
    if numbers != list(range(165, 346)):
        raise ValueError('RANGE_COVERAGE')
    return [{'physical_page': n, 'title': f'Страница:{SCAN}/{n}'} for n in numbers]


def expected_markers(number):
    # Literal selector expectations, not an assertion about the renderer.
    events = []
    for ordinal, (first, last) in enumerate(RANGES):
        if number == first:
            events.append(('begin', f's{ordinal}'))
        if number == last:
            events.append(('end', f's{ordinal}'))
    return events


def verify_routes(rows):
    if [r['ordinal'] for r in rows] != list(range(len(RANGES))):
        raise ValueError('ROUTE_INVENTORY')
    for ordinal, row in enumerate(rows):
        digest = sha256(f's{ordinal}'.encode()).hexdigest()
        if not row['single_literal_candidate'] or len(row['selectors']) != 1:
            raise ValueError('ROUTE_SHAPE')
        selector = row['selectors'][0]
        if (selector['candidate_range'] != list(RANGES[ordinal]) or
                selector['section_label_sha256'] != {'fromsection': digest, 'tosection': digest}):
            raise ValueError('ROUTE_SELECTOR')


def inspect(number, raw):
    expected = expected_markers(number)
    result = {'expected_markers': expected, 'marker_status': 'NOT_RUN',
              'variant_status': 'NOT_RUN', 'literal_variant_blocks': None,
              'raw_ref_openings': len(REF.findall(raw)), 'scoped_ref_openings': None,
              'raw_section_openings': len(SECTION_OPEN.findall(raw))}
    wrapper = WRAPPED.fullmatch(raw)
    if not wrapper or raw.count('<noinclude>') != 2 or raw.count('</noinclude>') != 2:
        result['marker_status'] = 'PAGE_WRAPPER'
        return result
    scoped = COMMENT.sub('', wrapper[1])
    if '<!--' in scoped or '-->' in scoped or UNSUPPORTED.search(scoped):
        result['marker_status'] = 'UNSUPPORTED_SCOPE'
        return result
    result['scoped_ref_openings'] = len(REF.findall(scoped))
    markers = list(SECTION.finditer(scoped))
    if ([m.groups() for m in markers] != expected or
            result['raw_section_openings'] != len(markers)):
        result['marker_status'] = 'SECTION_SEQUENCE'
        return result
    result['marker_status'] = 'MATCH'
    pieces = SECTION.split(scoped)[::3]
    # Before/after each marker, material may occur only inside the selected
    # chapter interval. A shared Page owns two nonempty outer VAR candidates.
    owners = [n for n, (first, last) in enumerate(RANGES) if first <= number <= last]
    expected_nonempty = []
    active = owners[0] if not expected or expected[0][0] != 'begin' else None
    for kind, label in expected:
        expected_nonempty.append(active is not None)
        active = int(label[1:]) if kind == 'begin' else None
    expected_nonempty.append(active is not None)
    if [bool(p.strip()) for p in pieces] != expected_nonempty:
        result['variant_status'] = 'BLOCK_OWNERSHIP'
        return result
    blocks = [p.strip() for p in pieces if p.strip()]
    if len(blocks) != len(owners) or not all(map(one_variant, blocks)):
        result['variant_status'] = 'VAR_BLOCK_SHAPE'
        return result
    result['variant_status'] = 'LITERAL_CANDIDATE'
    result['literal_variant_blocks'] = len(blocks)
    return result


def capture(*, metadata_fetcher, pinned_fetcher, route_rows):
    verify_routes(route_rows)
    pages = expected_pages()
    records = metadata_fetcher(pages)
    if set(records) != {p['title'] for p in pages}:
        raise ValueError('PAGE_INVENTORY')
    rows = []
    page_ids, rev_ids = set(), set()
    for page in pages:
        record = records[page['title']]
        if set(record) != set(IDENTITY_KEYS):
            raise ValueError('IDENTITY_FIELDS')
        pid, rid, stamp, digest = (record[k] for k in IDENTITY_KEYS)
        if (type(pid) is not int or pid <= 0 or pid in page_ids or
                type(rid) is not int or rid <= 0 or rid in rev_ids):
            raise ValueError('PAGE_IDENTITY')
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', stamp):
            raise ValueError('PAGE_TIMESTAMP')
        datetime.fromisoformat(stamp[:-1] + '+00:00')
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{40}', digest):
            raise ValueError('PAGE_DIGEST')
        if page['physical_page'] in ANCHORS and (pid, rid, stamp, digest) != ANCHORS[page['physical_page']]:
            raise ValueError('ACCEPTED_ANCHOR_DRIFT')
        page_ids.add(pid)
        rev_ids.add(rid)
        rows.append({**page, **record})

    # Replay the captured identities in bounded batches. Never emit prose.
    for offset in range(0, len(rows), 20):
        batch = rows[offset:offset + 20]
        sources = pinned_fetcher(batch)
        if set(sources) != {p['title'] for p in batch}:
            raise ValueError('REPLAY_INVENTORY')
        for row in batch:
            raw = sources[row['title']]
            if not isinstance(raw, str) or sha1(raw.encode('utf-8')).hexdigest() != row['mediawiki_sha1']:
                raise ValueError('REPLAY_DIGEST')
            row.update(inspect(row['physical_page'], raw))
        del sources
    return {'schema': 'scriptorium-veresaev-page-inventory-v1',
            'route_count': len(RANGES), 'pages': rows,
            'page_count': len(rows), 'accepted_anchor_count': len(ANCHORS),
            'marker_match_count': sum(r['marker_status'] == 'MATCH' for r in rows),
            'variant_candidate_count': sum(r['variant_status'] == 'LITERAL_CANDIDATE' for r in rows),
            'pages_with_raw_ref_openings': sum(r['raw_ref_openings'] > 0 for r in rows),
            'effective_page_graph_verified': False, 'editorial_rights': 'UNVERIFIED',
            'literary_body': 'NOT_RUN', 'character_threshold': 'NOT_RUN',
            'corpus_admitted': False, 'fantlab_input_identity': 'UNKNOWN',
            'source_text_included': False}


def main(argv=None):
    from .running_waves_revisions import fetch_page_revisions
    from .veresaev_doctor_route_scope import capture as capture_routes
    from .wikisource_replay import fetch_pinned_chapter_revisions

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    stage = 'ROUTES'
    try:
        routes = capture_routes()['routes']
        stage = 'PAGE_INVENTORY'
        receipt = capture(metadata_fetcher=fetch_page_revisions,
                          pinned_fetcher=fetch_pinned_chapter_revisions, route_rows=routes)
        stage = 'OUTPUT'
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8', newline='\n') as out:
            out.write(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    except Exception:
        print(f'Veresaev inventory refused at {stage}; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
