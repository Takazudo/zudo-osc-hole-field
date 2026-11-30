"""Collect one DS-277 run into the record kept with the study (result-ds277.json): per board the plan (seats, bypass with
"M1 by via", carried misses, kept ICs moved for bypass, JL F2 remedies, named compromises, fills), the three plan
rounds and the best one, the acceptance table and STOP list of the best round; the link check on all 62 links; the
hashes of every run file. Host python. Usage: result277.py RUN_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

NON_NET = ('cable_mismatch', 'loop_under_2mm', 'tail_offset', 'front_body', 'front_latch_margin', 'front_tail_zone',
           'K_body', 'K_latch_margin', 'K_tail_zone', 'K_tail_zone_in_cut_out', 'K_front_over_slot')


def main(run, out):
    run = Path(run)
    res = {'brief': C.BRIEF, 'revision': 3, 'decision': 'DS-277',
           'status': 'unvalidated draft placement on board copies; routing NOT RUN; physical fit NOT RUN; nothing adopted',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        best = C.jload(run / b / 'best.json')
        p = C.jload(run / b / best['best_dir'] / 'plan.json')
        p1 = C.jload(run / b / 'round1' / 'plan.json')
        a = C.jload(run / b / 'acceptance.json')
        res['boards'][b] = {
            'plan': {'ics_kept': len(p1['ics_kept']), 'ics_moved': len(p1['ics_moved']), 'face_changes': p1['face_changes'],
                     'kept_ics_moved_for_bypass': p1['kept_ics_moved_for_bypass'], 'bypass_by_via': p1['bypass_by_via'],
                     'bypass_carried_misses': p1['bypass_carried_misses'], 'remedies': p1['remedies'],
                     'named_compromises': p1['gate']['named_compromises_below_1_00'], 'named_fallbacks': p1['gate']['named_fallbacks'],
                     'fills_round1': p1['fills']},
            'rounds': best['rounds'], 'best_round': best['best_round'],
            'best_round_plan': {'quota_boost': p['quota_boost'], 'fills': p['fills'], 'remedies': p['remedies'],
                                'named_compromises': p['gate']['named_compromises_below_1_00']},
            'acceptance': a['acceptance'], 'misses': a['misses'], 'stop_list': a['stop_list'],
            'drc_violations_by_type': a['drc_violations_by_type'], 'unconnected_items': a['unconnected_items'],
            'applied': C.jload(run / b / 'applied.json')}
    lk = C.jload(run / 'link-check-all.json')['summary']
    passing = set(lk['links_passing'])
    ids = [x['id'] for x in C.jload(run / 'link-check-all.json')['links']]
    failing = [i for i in ids if i not in passing]
    non_net = sorted({i for k in NON_NET for i in lk.get(k, [])})
    res['links_all_62'] = {'links': lk['links'], 'failing': len(failing), 'failing_ids': failing, 'non_net_failures': non_net,
                           'net_only_failures': sorted(set(failing) - set(non_net)),
                           'pass': len(failing) <= 7 and not non_net, 'summary': lk}
    res['run_files'] = [{'path': str(q.relative_to(run)), 'sha256': hashlib.sha256(q.read_bytes()).hexdigest()}
                        for q in sorted(run.rglob('*')) if q.is_file()]
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
