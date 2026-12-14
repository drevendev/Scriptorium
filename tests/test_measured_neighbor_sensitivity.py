import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest
from scriptorium import cli, measured_neighbors as m

EXPECTED = {
    'waves': (('oblomov','humiliated','road'), ('oblomov','resurrection','road'), ('beketova','hyperboloid','oblomov')),
    'silver': (('hyperboloid','beketova','shishmareva'), ('hyperboloid','shishmareva','beketova'), ('resurrection','beketova','waves')),
    'karamazov': (('resurrection','waves','oblomov'), ('resurrection','oblomov','road'), ('road','humiliated','waves')),
    'hyperboloid': (('beketova','silver','road'), ('beketova','silver','shishmareva'), ('oblomov','beketova','waves')),
    'beketova': (('hyperboloid','silver','road'), ('hyperboloid','silver','shishmareva'), ('waves','hyperboloid','resurrection')),
    'resurrection': (('karamazov','waves','oblomov'), ('waves','karamazov','oblomov'), ('silver','beketova','waves')),
    'road': (('humiliated','oblomov','waves'), ('oblomov','humiliated','waves'), ('oblomov','humiliated','waves')),
    'oblomov': (('waves','humiliated','road'), ('waves','road','karamazov'), ('road','hyperboloid','waves')),
    'humiliated': (('road','oblomov','waves'), ('road','oblomov','karamazov'), ('road','oblomov','karamazov')),
    'shishmareva': (('silver','hyperboloid','beketova'), ('silver','hyperboloid','beketova'), ('silver','resurrection','beketova')),
}

class SensitivityTests(unittest.TestCase):
    def test_pinned_folds(self):
        for raw in (m.packaged_snapshot(), m.packaged_expanded_snapshot()):
            for anchor, expected in EXPECTED.items():
                with self.subTest(anchor=anchor):
                    report = m.build_report(raw, anchor, sensitivity=True)
                    audit = report.pop('sensitivity')
                    self.assertEqual(report['schema'], m.SENSITIVITY_SCHEMA)
                    report['schema'] = m.SCHEMA
                    self.assertEqual(report, m.build_report(raw, anchor))
                    self.assertEqual(audit['status'], 'COMPLETE')
                    self.assertEqual(tuple(f['omitted_metric_id'] for f in audit['folds']), tuple(mid for mid,_ in m.METRICS))
                    self.assertEqual(tuple(tuple(n['edition']['key'] for n in f['neighbors']) for f in audit['folds']), expected)
                    self.assertEqual(audit['baseline_top1_retained_in_all_folds'], anchor in ('humiliated','shishmareva'))
                    self.assertEqual(audit['baseline_top3_membership_retained_in_all_folds'], anchor == 'road')
                    for fold in audit['folds']:
                        self.assertEqual(fold['status'], 'RANKED')
                        self.assertTrue(all(n['edition']['profiles'] == report['anchor']['profiles'] for n in fold['neighbors']))
                        self.assertTrue(all(0 <= float(n['distance']) <= 1 for n in fold['neighbors']))
    def test_unrankable_and_refusal(self):
        raw = m.packaged_snapshot()
        report = m.build_report(raw, 'anna', sensitivity=True)
        self.assertEqual(report['status'], 'NO_COMPATIBLE_PEERS')
        self.assertEqual(report['sensitivity']['status'], 'NOT_RUN')
        self.assertEqual(report['sensitivity']['folds'], [])
        self.assertIsNone(report['sensitivity']['baseline_top1_retained_in_all_folds'])
        self.assertIsNone(report['sensitivity']['baseline_top3_membership_retained_in_all_folds'])
        for bad in (raw+b' ', b'{}'):
            with self.assertRaises(ValueError):
                m.build_report(bad, 'waves', sensitivity=True)
        with self.assertRaises(ValueError):
            m.build_report(raw, 'unknown', sensitivity=True)
    def test_cli_and_exact_example(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(['metric-neighbors','waves','--sensitivity','--format','json']),0)
        report=json.loads(out.getvalue())
        self.assertEqual(report['sensitivity']['folds'][2]['neighbors'][0]['distance'],'0.040008')
        self.assertIn('Metric sensitivity', m.render_markdown(report))
        self.assertIn('not confidence', m.render_markdown(report))

if __name__ == '__main__':
    unittest.main()
