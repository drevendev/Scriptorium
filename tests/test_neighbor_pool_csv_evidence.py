"""A pool-sensitivity CSV must carry enough evidence to recalculate its rankings."""
import csv
import io
import json
from fractions import Fraction
from decimal import Decimal, localcontext
import unittest
from scriptorium.measured_neighbors import build_report, _decimal
from scriptorium.measured_pair import packaged_snapshot
from scriptorium.reader_snapshot import packaged_expanded_snapshot
from scriptorium.neighbor_pool_sensitivity import add_pool_sensitivity, render_csv


def verify_csv(report, data):
    rows = list(csv.DictReader(io.StringIO(data.removeprefix('\ufeff'))))
    base, *folds = rows
    assert base['record'] == 'baseline'
    for field in ('anchor', 'metrics', 'pool_keys', 'excluded_mixed_profile_keys', 'excluded_missing_keys', 'ranges'):
        assert json.loads(base[field + '_json']) == report[field], field
    for field in ('method', 'profile_correction_evidence_url'):
        assert base['baseline_method' if field == 'method' else field] == report[field], field
    assert base['anna_current_receipt_url'] == report.get('anna_current_receipt_url', '')
    assert base['source_snapshot_git_blob_sha1'] == report['source_snapshot_git_blob_sha1']
    assert base['snapshot_git_blob_sha1'] == report['snapshot_git_blob_sha1']
    assert base['anna_current_receipt_git_blob_sha1'] == report.get('anna_current_receipt_git_blob_sha1', '')
    assert base['scientific_boundary'] == report['scientific_boundary']
    assert base['distance_unit'] == report['distance_unit']
    assert base['source_text_included'] == 'false'
    assert json.loads(base['neighbors_json']) == report['neighbors']
    assert len(folds) == len(report['pool_sensitivity']['folds'])
    if base['status'] != 'RANKED':
        assert not folds
        return 0
    # Reconstruct the model using only the CSV, independently of the fold builder.
    anchor = json.loads(base['anchor_json'])['key']
    metrics = json.loads(base['metrics_json'])
    keys = json.loads(base['pool_keys_json'])
    peers = json.loads(base['neighbors_json'])
    values = {item['edition']['key']: [Fraction(v) for v in item['values']] for item in peers}
    values[anchor] = [Fraction(m['anchor_value']) for m in metrics]
    def ordering(pool):
        spans = [max(col) - min(col) for col in zip(*(values[k] for k in pool))]
        if not any(spans):
            return []
        def distance(k):
            return sum(abs(x-y)/s if s else 0 for x,y,s in zip(values[anchor], values[k], spans))/len(spans)
        with localcontext() as ctx:
            ctx.prec = 80
            return [{'key': k, 'distance': format(Decimal(distance(k).numerator)/Decimal(distance(k).denominator), '.6f')}
                    for k in sorted([k for k in pool if k != anchor], key=distance)]
    ranked = ordering(keys)
    assert [(n['edition']['key'], n['distance']) for n in peers] == [(n['key'], n['distance']) for n in ranked]
    for fold in folds:
        omitted = fold['omitted_key']
        remaining = [k for k in keys if k != omitted]
        fixed = [n['key'] for n in ranked if n['key'] != omitted]
        recomputed = ordering(remaining)
        assert json.loads(fold['neighbors_json']) == recomputed
        assert fold['fixed_first_key'] == (fixed[0] if fixed else '')
        assert fold['recomputed_first_key'] == (recomputed[0]['key'] if recomputed else '')
        assert fold['max_rank_shift'] == (str(max(abs(i-fixed.index(n['key'])) for i,n in enumerate(recomputed))) if recomputed else '')
        assert fold['first_changed_vs_fixed'] == (str(fixed[0] != recomputed[0]['key']) if recomputed else '')
    return len(folds)


class PoolCSVEvidenceTest(unittest.TestCase):
    def test_both_packaged_modes(self):
        for snapshot in (packaged_snapshot(), packaged_expanded_snapshot()):
            keys = [b['key'] for b in json.loads(snapshot)['books'] if b['text_status'] == 'measured']
            for key in keys:
                with self.subTest(key=key):
                    report = add_pool_sensitivity(build_report(snapshot, key, all_peers=True), _decimal)
                    data = render_csv(report)
                    self.assertTrue(data.startswith('\ufeff'))
                    self.assertEqual(data, render_csv(report))
                    verify_csv(report, data)

if __name__ == '__main__':
    unittest.main()
