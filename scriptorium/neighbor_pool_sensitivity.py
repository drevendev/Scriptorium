"""Opt-in descriptive catalogue sensitivity, from an exact full-pool ranking."""
from fractions import Fraction
import csv
import io
import json
from .csv_safety import safe_csv_text


def add_pool_sensitivity(report, decimal):
    """Use unrounded observations, not the displayed distances, for every fold."""
    report['schema'] += '-pool-sensitivity-v1'
    audit = report['pool_sensitivity'] = {
        'method': 'Omit one non-anchor edition; recompute ranges. Compare to the full-pool ranking filtered to surviving peers (fixed ranges). Not statistical confidence.',
        'status': 'NOT_RUN', 'folds': [], 'winner_preserving_ranked_folds': 0,
        'winner_preserving_unranked_folds': 0, 'winner_preserving_changes': 0,
        'max_rank_shift': None,
    }
    if report['status'] != 'RANKED':
        return report
    anchor = report['anchor']['key']
    peers = report['neighbors']
    baseline = [n['edition']['key'] for n in peers]
    keys = report['pool_keys']
    if len(baseline) != len(keys)-1 or set(baseline) != set(keys)-{anchor}:
        raise ValueError('pool sensitivity requires all compatible peers')
    values = {n['edition']['key']: tuple(map(Fraction, n['values'])) for n in peers}
    values[anchor] = tuple(Fraction(m['anchor_value']) for m in report['metrics'])
    def ranges(pool):
        return tuple(max(values[k][j] for k in pool)-min(values[k][j] for k in pool) for j in range(len(report['metrics'])))
    original_spans = ranges(keys)
    winner = baseline[0]
    for omitted in keys:
        if omitted == anchor:
            continue
        remaining = [k for k in keys if k != omitted]
        filtered = [k for k in baseline if k != omitted]
        spans = ranges(remaining)
        fold = {'omitted_key': omitted, 'baseline_winner_removed': omitted == winner,
                'fixed_first_key': filtered[0] if filtered else None, 'recomputed_first_key': None,
                'first_changed_vs_fixed': None, 'max_rank_shift': None,
                'changed_range_metric_ids': [m['id'] for m,a,b in zip(report['metrics'], original_spans, spans) if a != b],
                'status': 'NO_COMPATIBLE_PEERS' if not filtered else 'NO_VARIATION', 'neighbors': []}
        if filtered and any(spans):
            def distance(key):
                return sum((abs(a-b)/s if s else Fraction(0) for a,b,s in zip(values[anchor],values[key],spans)),Fraction(0))/len(spans)
            ranked = sorted((k for k in remaining if k != anchor), key=distance)
            shift = max(abs(i-filtered.index(k)) for i,k in enumerate(ranked))
            fold.update(status='RANKED', recomputed_first_key=ranked[0],
                        first_changed_vs_fixed=ranked[0]!=filtered[0], max_rank_shift=shift,
                        neighbors=[{'key':k,'distance':decimal(distance(k))} for k in ranked])
            if audit['max_rank_shift'] is None or shift > audit['max_rank_shift']:
                audit['max_rank_shift'] = shift
        if omitted != winner:
            if fold['status'] == 'RANKED':
                audit['winner_preserving_ranked_folds'] += 1
                audit['winner_preserving_changes'] += int(fold['first_changed_vs_fixed'])
            else:
                audit['winner_preserving_unranked_folds'] += 1
        audit['folds'].append(fold)
    audit['status'] = 'COMPLETE' if all(f['status']=='RANKED' for f in audit['folds']) else 'PARTIAL'
    return report


def summary(audit):
    return (f"First-neighbor changes when the original winner survives: {audit['winner_preserving_changes']} / "
            f"{audit['winner_preserving_ranked_folds']} ranked folds; "
            f"{audit['winner_preserving_unranked_folds']} unranked winner-preserving folds. "
            f"Maximum rank shift: {audit['max_rank_shift'] if audit['max_rank_shift'] is not None else 'NOT_RUN'}.")


def render_csv(report):
    """Separate opt-in CSV schema. Each fold includes all ranked survivors as JSON."""
    audit = report['pool_sensitivity']
    stream = io.StringIO(newline='')
    columns = ('schema','source_snapshot_git_blob_sha1','snapshot_git_blob_sha1','anna_current_receipt_git_blob_sha1','anchor_key','record','status','audit_status','omitted_key',
               'baseline_winner_removed','fixed_first_key','recomputed_first_key','first_changed_vs_fixed',
               'max_rank_shift','changed_range_metric_ids_json','neighbors_json','summary','method','scientific_boundary',
               'anchor_json','metrics_json','pool_keys_json','excluded_mixed_profile_keys_json',
               'excluded_missing_keys_json','ranges_json','baseline_method','distance_unit',
               'profile_correction_evidence_url','anna_current_receipt_url','source_text_included')
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator='\r\n')
    writer.writeheader()
    common = dict(schema=report['schema'],snapshot_git_blob_sha1=report['snapshot_git_blob_sha1'],
                  source_snapshot_git_blob_sha1=report['source_snapshot_git_blob_sha1'],
                  anna_current_receipt_git_blob_sha1=report.get('anna_current_receipt_git_blob_sha1',''),
                  anchor_key=report['anchor']['key'], audit_status=audit['status'],
                  method=audit['method'],scientific_boundary=report['scientific_boundary'])
    def emit(**row):
        writer.writerow({k:safe_csv_text(v) if isinstance(v,str) else v for k,v in (common|row).items()})
    encode = lambda x: json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    # Preserve the same identity, scope and exact inputs as the ordinary CSV.
    # The anchor values and ordered pool are needed to reproduce fold distances and ties.
    evidence = {key + '_json': encode(report[key]) for key in (
        'anchor', 'metrics', 'pool_keys', 'excluded_mixed_profile_keys',
        'excluded_missing_keys', 'ranges')}
    emit(record='baseline', status=report['status'], neighbors_json=encode(report['neighbors']),
         summary=summary(audit), max_rank_shift=audit['max_rank_shift'],
         baseline_method=report['method'], distance_unit=report['distance_unit'],
         profile_correction_evidence_url=report['profile_correction_evidence_url'],
         anna_current_receipt_url=report.get('anna_current_receipt_url', ''),
         source_text_included=encode(report['source_text_included']), **evidence)
    for f in audit['folds']:
        emit(record='fold',**{k:v for k,v in f.items() if k not in ('neighbors','changed_range_metric_ids')},
             neighbors_json=encode(f['neighbors']),changed_range_metric_ids_json=encode(f['changed_range_metric_ids']))
    return '\ufeff'+stream.getvalue()
