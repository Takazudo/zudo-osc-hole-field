"""Collect one DS-280 run into the record kept with the study (result-ds280.json): per board the jack-side strays, the
widened repair (rules used, moved parts, unanchored strays named with distances), the census of parts over 10 mm from
their owner and not jack-side (recorded, not gated), the unanchored distances re-measured on the oracle extract of the
repaired copy, and the acceptance read against the DS-280 terms:
  unanchored strays at most 10 per board and none over 40 mm; a board missing only the 40 mm item is still a candidate
  with at most 3 unanchored strays over 40 mm, named for hand poses; jack-side parts reported;
  every DS-277 item still passing (0 unplaced, 0 overlaps by box test and DRC, parity 0, fixed hashes, fixed parts,
  reserve and zone hits, every link of the board clear) and at most 7 failures across all 62 links, all net-only;
  M1 at most 4 misses, "M1 by via" reported; M2 met not below DS-277 (JL 38 of 131, JR 58 of 156);
  ratsnest (signals) not above DS-277.
Host python. Usage: result280.py RUN_DIR RUN277_DIR OUT.json"""
import hashlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

STRAY_MAX_COUNT = 10
OVER_40_ALLOWED = 3
STRAY_MAX_MM = 40.0
NON_NET = ('cable_mismatch', 'loop_under_2mm', 'tail_offset', 'front_body', 'front_latch_margin', 'front_tail_zone',
           'K_body', 'K_latch_margin', 'K_tail_zone', 'K_tail_zone_in_cut_out', 'K_front_over_slot')


def remeasure(after, rows):
    fps = {f['ref']: f for f in after['footprints'] if f['ref']}
    worst = 0.0
    for x in rows:
        if not x['owner']:
            continue
        d = min(math.dist(p['wxy'], q['wxy']) for p in fps[x['ref']]['pads'] if p['net'] == x['net']
                for q in fps[x['owner']]['pads'] if q['net'] == x['net'])
        worst = max(worst, abs(d - x['distance_mm']))
    return round(worst, 4)


def main(run, run277, out):
    run, run277 = Path(run), Path(run277)
    res = {'brief': C.BRIEF, 'decision': 'DS-280', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'unvalidated draft repair on copies of the DS-279 candidates; routing NOT RUN; physical fit NOT RUN; nothing adopted',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        rp = C.jload(run / b / 'repair' / 'repair.json')
        a = C.jload(run / b / 'acceptance.json')['acceptance']
        a7 = C.jload(run277 / b / 'acceptance.json')['acceptance']
        st = rp['unanchored']
        over = [x['ref'] for x in st if x['distance_mm'] > STRAY_MAX_MM]
        items = {
            'unanchored_count': {'count': len(st), 'limit': STRAY_MAX_COUNT, 'pass': len(st) <= STRAY_MAX_COUNT},
            'unanchored_over_40_mm': {'refs': over, 'max_mm': st[0]['distance_mm'] if st else None, 'pass': not over},
            'placement': a['placement'], 'fixed_inputs': a['fixed_inputs'], 'links': a['links'],
            'M1': dict(a['M1'], pass_=len(a['M1']['missed']) <= 4),
            'M2': {'met': a['M2']['met'], 'pads': a['M2']['pads'], 'fraction': a['M2']['fraction'], 'ds277_met': a7['M2']['met'],
                   'pass': a['M2']['met'] >= a7['M2']['met']},
            'ratsnest': {'signals_mm': a['ratsnest']['signals_mm'], 'ds277_mm': a7['ratsnest']['signals_mm'],
                         'today_mm': a['ratsnest']['signals_today_mm'], 'pass': a['ratsnest']['signals_mm'] <= a7['ratsnest']['signals_mm']},
            'fill': a['fill'], 'M3': a['M3']}
        items['M1']['pass'] = items['M1'].pop('pass_')
        misses = [k for k, v in items.items() if v.get('pass') is False]
        res['boards'][b] = {
            'source': rp['source'], 'jack_side': rp['jack_side'],
            'jack_side_named': [f"{x['ref']} ({x['function']}, {x['face']}, {x['jack_distance_mm']} mm to a jack pin; {x['owner_distance_mm']} mm to {x['owner']})"
                                for x in rp['jack_side']],
            'repaired_strays_in': rp['repaired_strays_in'], 'rules_used': rp['rules_used'], 'moved_parts': rp['moved_parts'], 'log': rp['log'],
            'unanchored_named': [f"{x['ref']} ({x['function']}, {x['face']}, {x['distance_mm']} mm to {x['owner']})" for x in st],
            'census_over_10mm_not_jack_side': rp['census_over_10mm_not_jack_side'],
            'unanchored_distance_oracle_check_worst_mm': remeasure(C.jload(run / b / 'after.json'), st),
            'acceptance': items, 'misses': misses,
            'candidate': not misses or (misses == ['unanchored_over_40_mm'] and len(over) <= OVER_40_ALLOWED),
            'named_for_hand_poses': over if misses == ['unanchored_over_40_mm'] and len(over) <= OVER_40_ALLOWED else []}
    lk = C.jload(run / 'link-check-all.json')
    passing = set(lk['summary']['links_passing'])
    failing = [x['id'] for x in lk['links'] if x['id'] not in passing]
    non_net = sorted({i for k in NON_NET for i in lk['summary'].get(k, [])})
    res['links_all_62'] = {'failing': len(failing), 'failing_ids': failing, 'non_net_failures': non_net,
                           'pass': len(failing) <= 7 and not non_net}
    res['verdict'] = {b: ('candidate' + (f" (hand poses: {', '.join(v['named_for_hand_poses'])})" if v['named_for_hand_poses'] else '')
                          if v['candidate'] and res['links_all_62']['pass'] else 'not a candidate: ' + ', '.join(v['misses']))
                      for b, v in res['boards'].items()}
    res['run_files'] = [{'path': str(q.relative_to(run)), 'sha256': hashlib.sha256(q.read_bytes()).hexdigest()}
                        for q in sorted(run.rglob('*')) if q.is_file()]
    C.write(out, res)
    print(res['verdict'], {b: v['misses'] for b, v in res['boards'].items()}, res['links_all_62']['failing'])


if __name__ == '__main__':
    main(*sys.argv[1:4])
