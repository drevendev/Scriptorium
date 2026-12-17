import json
import unittest
from hashlib import sha1
from unittest.mock import patch

from scriptorium.veresaev_doctor_editor_notes import (
    PINS, branch_counts, capture, page_counts, route_counts,
)
from scriptorium.veresaev_doctor_route_scope import identities, SCAN


def var(a, b):
    return '{{ВАР|' + a + '<!-- -->|<!-- -->' + b + '}}'


def note(value='private sample'):
    return '{{примечание ВТ|' + value + '}}'


def page(body):
    return '<noinclude></noinclude>' + body + '<noinclude>{{примечания ВТ}}</noinclude>'


def route(n, start, end):
    return (f'<pages index="{SCAN}" from={start} to={end} '
            f'fromsection="s{n}" tosection="s{n}" /> ' + '{{примечания ВТ}}')


class EditorNoteTests(unittest.TestCase):
    def test_literal_candidates(self):
        value = var('before ' + note() + ' after', '{{перенос2|а|б}} ' + note('different'))
        self.assertEqual(branch_counts(value), [1, 1])
        self.assertEqual(page_counts(170, page(value)), [1, 1])

    def test_refusals(self):
        for a, b in ((note(), 'missing'), (note()+note(), note()),
                     (note(' '), note()), (note('x|name=y'), note()),
                     ('{{wrapper|' + note() + '}}', note()),
                     (note() + '<ref>x</ref>', note()),
                     (note() + '|extra', note()),
                     ('<!--' + note() + '-->', note())):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                branch_counts(var(a, b))
        with self.assertRaises(ValueError):
            page_counts(170, page(var(note(), note())) + note())

    def test_routes(self):
        self.assertEqual(route_counts(1, route(1, 169, 177)), 1)
        self.assertEqual(route_counts(6, route(6, 212, 222)), 1)
        for raw in (route(1, 169, 176), route(1, 169, 177) + note(),
                    route(1, 169, 177) + '{{примечания ВТ}}',
                    route(1, 169, 177).replace('{{примечания ВТ}}', '')):
            with self.assertRaises(ValueError):
                route_counts(1, raw)

    def test_capture_binding_and_privacy(self):
        routes = [r for r in identities() if r['ordinal'] in (1, 6)]
        sources = {}
        for row, interval in zip(routes, ((169,177), (212,222))):
            raw = route(row['ordinal'], *interval)
            sources[row['title']] = raw
            row['mediawiki_sha1'] = sha1(raw.encode()).hexdigest()
        pins = dict(PINS)
        for n in pins:
            raw = page(var(note(), note()))
            sources[f'Страница:{SCAN}/{n}'] = raw
            pins[n] = (*pins[n][:-1], sha1(raw.encode()).hexdigest())
        target = 'scriptorium.veresaev_doctor_editor_notes.'
        with patch(target+'identities', return_value=routes), patch(target+'PINS', pins):
            receipt = capture(lambda rows: sources)
            self.assertEqual(receipt['literal_template_calls'], 4)
            self.assertNotIn('private sample', json.dumps(receipt))
            self.assertFalse(receipt['corpus_admitted'])
            self.assertEqual(receipt['literary_body'], 'NOT_RUN')
            with self.assertRaisesRegex(ValueError, 'REPLAY_INVENTORY'):
                capture(lambda rows: {})
            with self.assertRaisesRegex(ValueError, 'REPLAY_DIGEST'):
                capture(lambda rows: {k: v+'x' for k,v in sources.items()})
