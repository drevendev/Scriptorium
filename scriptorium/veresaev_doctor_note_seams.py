"""Verify pinned literal note continuations; never render or export note prose."""
from hashlib import sha1
import argparse
import json
from pathlib import Path
import re
import sys

# Accepted #829 inventory, artifact 17023814514, SHA256 3a14780d…3306.
PINS = {
    233: (1231335, 5832380, '2026-11-24T02:55:09Z', '2818a65fbd015a9802e47fb30451ce396a677263'),
    290: (1231724, 5758004, '2026-10-18T10:33:06Z', '58b638074e9362b3f99367570c82bac43f3947fc'),
    291: (1231726, 5758007, '2026-10-18T10:46:57Z', '742e470f1847c0c137a73de5e4d94210fcd52326'),
    295: (1231754, 5758045, '2026-10-18T13:31:31Z', 'c80958830281b5e07bef0db8b951a2aa2045782f'),
    308: (1231796, 5758104, '2026-10-18T19:43:37Z', '02aacc51ce188e64e502a1b8b876900ca5d3045a'),
    309: (1231797, 5758108, '2026-10-18T20:11:18Z', '72144744f39efccb2ac293d530bc3ad8e3d34fd3'),
}
SEAMS = ((290, 291, 's14'), (308, 309, 's16'))
SEP = '<!-- -->|<!-- -->'
TAG = re.compile(r'<ref(?: (name|follow)="(s\d+)")?>(.*?)</ref>', re.S)
OPEN = re.compile(r'<\s*ref\b', re.I)
CLOSE = re.compile(r'</\s*ref\b', re.I)
WORD = r'([^\W\d_]+)'
END = re.compile(r'\{\{перенос\|' + WORD + r'\|' + WORD + r'\}\}\Z')
START = re.compile(r'\A\{\{перенос2\|' + WORD + r'\|' + WORD + r'\}\}')


# Only locally generated codes may reach hosted logs. In particular, never
# forward errors from the provider, parser, filesystem or source text.
PAGE_CODES = frozenset({
    'REPLAY_DIGEST', 'ACCEPTED_SCOPE_DRIFT', 'VAR_SEPARATOR', 'VAR_WRAPPER',
    'VAR_BRANCH_DEPTH', 'REF_SHAPE', 'EMPTY_REF',
    'VAR_SEPARATOR_MISSING', 'VAR_SEPARATOR_AMBIGUOUS',
})


class AuditRefusal(ValueError):
    """Fixed source-free stage, physical page and branch (zero based)."""


def _page_refusal(number, exc):
    code = exc.args[0] if type(exc) is ValueError and len(exc.args) == 1 else None
    if not isinstance(code, str) or code not in PAGE_CODES:
        code = 'UNCLASSIFIED'
    return AuditRefusal(f'PAGE {number} {code}')


def _branch_separator(body, comment):
    """Find one pipe between adjacent blank comments, preserving whitespace."""
    comments = list(comment.finditer(body))
    candidates = []
    for left, right in zip(comments, comments[1:]):
        if (left.group()[4:-3].strip() or right.group()[4:-3].strip()):
            continue
        gap = body[left.end():right.start()]
        if gap.strip() == '|':
            candidates.append(left.end() + gap.index('|'))
    if not candidates:
        raise ValueError('VAR_SEPARATOR_MISSING')
    if len(candidates) != 1:
        raise ValueError('VAR_SEPARATOR_AMBIGUOUS')
    return candidates[0]


def note_blocks(scoped):
    """Only the observed comment-delimited two-branch shape is supported."""
    from .veresaev_doctor_page_seams import COMMENT, one_variant
    scoped = scoped.strip()
    if not scoped.startswith('{{ВАР|') or not scoped.endswith('}}'):
        raise ValueError('VAR_WRAPPER')
    if not one_variant(COMMENT.sub('', scoped)):
        raise ValueError('VAR_SEPARATOR')
    body = scoped[6:-2]
    pipe = _branch_separator(body, COMMENT)
    blocks = []
    for branch in (body[:pipe], body[pipe + 1:]):
        branch = COMMENT.sub('', branch)
        if not one_variant('{{ВАР|' + branch + '}}'):
            raise ValueError('VAR_BRANCH_DEPTH')
        matches = list(TAG.finditer(branch))
        if len(OPEN.findall(branch)) != len(matches) or len(CLOSE.findall(branch)) != len(matches):
            raise ValueError('REF_SHAPE')
        if any(not m[3].strip() for m in matches):
            raise ValueError('EMPTY_REF')
        blocks.append([m.groups() for m in matches])
    return blocks


def verify(notes):
    """Return only fixed locators and counts, never names or note contents."""
    if set(notes) != set(PINS):
        raise AuditRefusal('VERIFY NOTE_INVENTORY')
    for number, count in ((233, 2), (295, 1)):
        if any(len(b) != count or any(k is not None or n is not None for k, n, _ in b)
               for b in notes[number]) or len(notes[number]) != 2:
            raise AuditRefusal(f'CONTROL {number} CONTROL_SHAPE')
    receipts = []
    for left, right, key in SEAMS:
        for p in (left, right):
            if len(notes[p]) != 2 or any(len(b) != 1 for b in notes[p]):
                raise AuditRefusal(f'VERIFY {p} SEAM_NOTE_COUNT')
        for index, (a, b) in enumerate(zip(notes[left], notes[right], strict=True)):
            k1, n1, t1 = a[0]
            k2, n2, t2 = b[0]
            if (k1, n1, k2, n2) != ('name', key, 'follow', key):
                raise AuditRefusal(f'SEAM {left}-{right} BRANCH {index} SEAM_KEY')
            end, start = END.search(t1.rstrip()), START.match(t2.lstrip())
            if not end or not start or end.groups() != start.groups():
                raise AuditRefusal(f'SEAM {left}-{right} BRANCH {index} NOTE_WORD_SEAM')
        receipts.append({'physical_pages': [left, right], 'branches_matched': 2,
                         'named_definitions': 2, 'follow_fragments': 2,
                         'literal_word_seams_matched': 2})
    return receipts


def capture(pinned_fetcher):
    from .veresaev_doctor_page_seams import SCAN, WRAPPED
    from .veresaev_doctor_page_inventory import inspect
    rows = [dict(physical_page=n, title=f'Страница:{SCAN}/{n}', page_id=p[0],
                 revision_id=p[1], revision_timestamp=p[2], mediawiki_sha1=p[3])
            for n, p in PINS.items()]
    try:
        sources = pinned_fetcher(rows)
    except Exception:
        raise AuditRefusal('FETCH PINNED_REVISIONS') from None
    if not isinstance(sources, dict) or set(sources) != {r['title'] for r in rows}:
        raise AuditRefusal('FETCH REPLAY_INVENTORY')
    notes = {}
    for row in rows:
        n = row['physical_page']
        try:
            raw = sources[row['title']]
            if not isinstance(raw, str) or sha1(raw.encode()).hexdigest() != row['mediawiki_sha1']:
                raise ValueError('REPLAY_DIGEST')
            prior = inspect(n, raw)
            count = 4 if n == 233 else 2
            if (prior['marker_status'], prior['variant_status']) != ('MATCH', 'LITERAL_CANDIDATE') or prior['expected_markers'] or prior['raw_ref_openings'] != count or prior['scoped_ref_openings'] != count:
                raise ValueError('ACCEPTED_SCOPE_DRIFT')
            notes[n] = note_blocks(WRAPPED.fullmatch(raw)[1])
            row['ref_fragments_per_branch'] = [len(b) for b in notes[n]]
        except Exception as exc:
            raise _page_refusal(n, exc) from None
    return {'schema': 'scriptorium-veresaev-note-seams-v1', 'pages': rows,
            'seams': verify(notes), 'source_text_included': False,
            'literal_note_ownership': 'REVIEW_ONLY', 'rendered_equivalence': 'NOT_RUN',
            'print_attribution': 'NOT_RUN', 'editorial_rights': 'UNVERIFIED',
            'literary_body': 'NOT_RUN', 'character_threshold': 'NOT_RUN',
            'corpus_admitted': False, 'fantlab_input_identity': 'UNKNOWN'}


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
    except AuditRefusal as exc:
        print(f'Veresaev note seam audit refused at {exc}; no verified receipt.', file=sys.stderr)
        return 2
    except Exception:
        print('Veresaev note seam audit refused at UNCLASSIFIED; no verified receipt.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
