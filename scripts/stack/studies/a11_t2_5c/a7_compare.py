"""Addendum 11 T2 (DS-387 (2)): differences between the tracked S3 allocation and the A7 dry run (DS-348).

Reads design/stack/geometry/links/fh12-allocation-candidate-s3.json and scripts/stack/studies/s3_a7_dryrun/records/
a7-dryrun.json; writes records/a7-compare.json. Usage (repository root): python3 scripts/stack/studies/a11_t2_5c/a7_compare.py
Unvalidated draft tooling; nothing is adopted.
"""
import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
S3 = ROOT / 'design/stack/geometry/links/fh12-allocation-candidate-s3.json'
A7 = ROOT / 'scripts/stack/studies/s3_a7_dryrun/records/a7-dryrun.json'
OUT = Path(__file__).resolve().parent / 'records/a7-compare.json'


def where(links):
    return {p['net']: (l['id'], p['pos'], p['class']) for l in links for p in l['positions'] or [] if p['kind'] == 'signal'}


def main():
    s3 = json.loads(S3.read_text())
    a7 = json.loads(A7.read_text())
    s = {k: v for k, v in where([l for l in s3['links'] if l['front_board'] == 'JR']).items()}
    a = where(a7['links'])
    both = sorted(set(s) & set(a))
    out = {
        'status': 'desk comparison; unvalidated; nothing adopted',
        'nets': {'S3_allocation': len(s), 'A7': len(a), 'only_in_S3_allocation': sorted(set(s) - set(a)),
                 'only_in_A7': sorted(set(a) - set(s))},
        'why_counts_differ': 'A7 took JR-K crossings whose io-partition regions are exactly core and jack; the tracked '
                             'allocation takes every net with a part on JR and a part on K (partition.json assignment), '
                             'so nets that also reach P (regions control, core and jack) stay carried',
        'same_link': sum(1 for n in both if s[n][0] == a[n][0]),
        'other_link': [{'net': n, 'S3': s[n][0], 'A7': a[n][0]} for n in both if s[n][0] != a[n][0]],
        'same_link_and_contact': sum(1 for n in both if s[n][:2] == a[n][:2]),
        'class_differences': [{'net': n, 'S3': s[n][2], 'A7': a[n][2]} for n in both if s[n][2] != a[n][2]],
        'held_contacts': {'S3_allocation': s3['s3']['held_unmoved_same_contact'],
                          'A7_kept_nets_whose_position_changed': a7.get('kept_nets_whose_position_changed_within_their_link')},
        'clip_links': {'S3_allocation': sorted({s[n][0] for n in s if s[n][2] == 'CLIP'}),
                       'A7': sorted({a[n][0] for n in a if a[n][2] == 'CLIP'}),
                       'gate4_study_reference': 'both clip pairs on L07 (DS-357 scratch scenario)'},
        'per_link_classes': {lid: {'S3': dict(sorted(collections.Counter(c for l2, _, c in s.values() if l2 == lid).items())),
                                   'A7': dict(sorted(collections.Counter(c for l2, _, c in a.values() if l2 == lid).items()))}
                             for lid in sorted({v[0] for v in s.values()})},
    }
    OUT.write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in out.items() if k != 'per_link_classes'}, indent=1)[:2500])


if __name__ == '__main__':
    main()
