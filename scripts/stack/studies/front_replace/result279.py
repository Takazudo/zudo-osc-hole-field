"""Collect one DS-279 run into the record kept with the study (result-ds279.json): per board the repair (steps, moved
parts, remaining strays named with distances), the stray distances re-measured on the oracle extract of the repaired
copy, and the acceptance read against the DS-279 terms:
  strays at most 15 per board and none over 40 mm;
  every DS-277 item still passing (0 unplaced, 0 overlaps by box test and DRC, parity 0, fixed hashes, fixed parts,
  reserve and zone hits, every link of the board clear) and at most 7 failures across all 62 links, all net-only;
  M1 at most 4 misses, "M1 by via" reported; M2 met not below DS-277 (JL 38 of 131, JR 58 of 156);
  ratsnest (signals) not above DS-277.
Host python. Usage: result279.py RUN_DIR RUN277_DIR OUT.json"""
import hashlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

STRAY_MAX_COUNT = 15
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
    res = {'brief': C.BRIEF, 'decision': 'DS-279', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'unvalidated draft repair on copies of the DS-277 candidates; routing NOT RUN; physical fit NOT RUN; nothing adopted',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        rp = C.jload(run / b / 'repair' / 'repair.json')
        a = C.jload(run / b / 'acceptance.json')['acceptance']
        a7 = C.jload(run277 / b / 'acceptance.json')['acceptance']
        st = rp['strays']
        items = {
            'strays': {'count': len(st), 'max_mm': rp['stray_max_mm'], 'over_40_mm': [x['ref'] for x in st if x['distance_mm'] > STRAY_MAX_MM],
                       'pass': len(st) <= STRAY_MAX_COUNT and all(x['distance_mm'] <= STRAY_MAX_MM for x in st)},
            'placement': a['placement'], 'fixed_inputs': a['fixed_inputs'], 'links': a['links'],
            'M1': dict(a['M1'], pass_=len(a['M1']['missed']) <= 4),
            'M2': {'met': a['M2']['met'], 'pads': a['M2']['pads'], 'fraction': a['M2']['fraction'], 'ds277_met': a7['M2']['met'],
                   'pass': a['M2']['met'] >= a7['M2']['met']},
            'ratsnest': {'signals_mm': a['ratsnest']['signals_mm'], 'ds277_mm': a7['ratsnest']['signals_mm'],
                         'today_mm': a['ratsnest']['signals_today_mm'], 'pass': a['ratsnest']['signals_mm'] <= a7['ratsnest']['signals_mm']},
            'fill': a['fill'], 'M3': a['M3']}
        items['M1']['pass'] = items['M1'].pop('pass_')
        res['boards'][b] = {
            'source': rp['source'], 'steps': rp['steps'], 'moved_parts': rp['moved_parts'], 'log': rp['log'],
            'strays_named': [f"{x['ref']} ({x['function']}, {x['face']}, {x['distance_mm']} mm to {x['owner']})" for x in st],
            'spills_near': rp['spills_near'],
            'stray_distance_oracle_check_worst_mm': remeasure(C.jload(run / b / 'after.json'), rp['spills']),
            'acceptance': items, 'misses': [k for k, v in items.items() if v.get('pass') is False]}
    lk = C.jload(run / 'link-check-all.json')
    passing = set(lk['summary']['links_passing'])
    failing = [x['id'] for x in lk['links'] if x['id'] not in passing]
    non_net = sorted({i for k in NON_NET for i in lk['summary'].get(k, [])})
    res['links_all_62'] = {'failing': len(failing), 'failing_ids': failing, 'non_net_failures': non_net,
                           'pass': len(failing) <= 7 and not non_net}
    res['verdict'] = ('pass: JL and JR are candidates' if all(not v['misses'] for v in res['boards'].values()) and res['links_all_62']['pass']
                      else 'miss: a placement on record; the remaining strays return for hand placement')
    res['run_files'] = [{'path': str(q.relative_to(run)), 'sha256': hashlib.sha256(q.read_bytes()).hexdigest()}
                        for q in sorted(run.rglob('*')) if q.is_file()]
    C.write(out, res)
    print(res['verdict'], {b: v['misses'] for b, v in res['boards'].items()}, res['links_all_62']['failing'])


if __name__ == '__main__':
    main(*sys.argv[1:4])
