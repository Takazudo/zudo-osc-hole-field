"""Collect one DS-281 run into the record kept with the study (result-ds281.json): per board the hand rule (moved parts,
each part's distance before and after), the remaining strays over 10 mm named with distances, those over 40 mm first,
their distances re-measured on the oracle extract of the copy, the census on today's board and on the candidate (with
the DS-280 owners, and with owners chosen on each placement) split three ways (ICs; parts whose owner net has more than four pads; all other parts), and the acceptance read against
the DS-281 terms:
  0 unplaced, 0 overlaps by box test and DRC, parity 0, fixed hashes, fixed parts, reserve and zone hits, every link of
  the board clear, and at most 7 failures across all 62 links, all net-only;
  M1 at most 4 misses, "M1 by via" reported; M2 met not below DS-280; ratsnest (signals) not above DS-280.
There is no stray limit; a board passing every item is a candidate.
Host python. Usage: result281.py RUN_DIR RUN280_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from result280 import NON_NET, remeasure  # noqa: E402

M1_MISSES_MAX = 4
LINK_FAILS_MAX = 7
OVER_MM = 40.0


def main(run, run280, out):
    run, run280 = Path(run), Path(run280)
    res = {'brief': C.BRIEF, 'decision': 'DS-281', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'unvalidated draft hand rule on copies of the DS-280 candidates; routing NOT RUN; physical fit NOT RUN; nothing adopted',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        rp = C.jload(run / b / 'repair' / 'repair.json')
        a = C.jload(run / b / 'acceptance.json')['acceptance']
        a0 = C.jload(run280 / b / 'acceptance.json')['acceptance']
        st = rp['remaining']
        items = {
            'placement': a['placement'], 'fixed_inputs': a['fixed_inputs'], 'links': a['links'],
            'M1': dict(a['M1'], limit=M1_MISSES_MAX),
            'M2': {'met': a['M2']['met'], 'pads': a['M2']['pads'], 'fraction': a['M2']['fraction'], 'ds280_met': a0['M2']['met'],
                   'pass': a['M2']['met'] >= a0['M2']['met']},
            'ratsnest': {'signals_mm': a['ratsnest']['signals_mm'], 'ds280_mm': a0['ratsnest']['signals_mm'],
                         'today_mm': a['ratsnest']['signals_today_mm'], 'pass': a['ratsnest']['signals_mm'] <= a0['ratsnest']['signals_mm']},
            'fill': a['fill'], 'M3': a['M3']}
        items['M1']['pass'] = len(a['M1']['missed']) <= M1_MISSES_MAX
        misses = [k for k, v in items.items() if v.get('pass') is False]
        ct = C.jload(run / b / 'census-today.json')
        cc = C.jload(run / b / 'census-candidate.json')
        cto = C.jload(run / b / 'census-today-own-owners.json')
        cco = C.jload(run / b / 'census-candidate-own-owners.json')
        res['boards'][b] = {
            'source': rp['source'], 'parts_in': rp['parts_in'], 'moved_parts': rp['moved_parts'], 'log': rp['log'],
            'remaining_count': len(st),
            'remaining_over_40_mm_named': [f"{x['ref']} ({x['function']}, {x['face']}, {x['distance_mm']} mm to {x['owner']})"
                                           for x in st if x['distance_mm'] > OVER_MM],
            'remaining_named': [f"{x['ref']} ({x['function']}, {x['face']}, {x['distance_mm']} mm to {x['owner']}; was {x['distance_at_start_mm']} mm)"
                                for x in st],
            'remaining_distance_oracle_check_worst_mm': remeasure(C.jload(run / b / 'after.json'), st),
            'census': {'today': {'total': ct['total'], 'split': ct['split']},
                       'candidate': {'total': cc['total'], 'split': cc['split']},
                       'today_own_owners': {'total': cto['total'], 'split': cto['split']},
                       'candidate_own_owners': {'total': cco['total'], 'split': cco['split']}},
            'acceptance': items, 'misses': misses}
    lk = C.jload(run / 'link-check-all.json')
    passing = set(lk['summary']['links_passing'])
    failing = [x['id'] for x in lk['links'] if x['id'] not in passing]
    non_net = sorted({i for k in NON_NET for i in lk['summary'].get(k, [])})
    res['links_all_62'] = {'failing': len(failing), 'failing_ids': failing, 'non_net_failures': non_net,
                           'pass': len(failing) <= LINK_FAILS_MAX and not non_net}
    res['verdict'] = {b: ('candidate' if not v['misses'] and res['links_all_62']['pass'] else
                          'not a candidate: ' + ', '.join(v['misses'] + ([] if res['links_all_62']['pass'] else ['links_all_62'])))
                      for b, v in res['boards'].items()}
    res['run_files'] = [{'path': str(q.relative_to(run)), 'sha256': hashlib.sha256(q.read_bytes()).hexdigest()}
                        for q in sorted(run.rglob('*')) if q.is_file()]
    C.write(out, res)
    print(res['verdict'], {b: (v['remaining_count'], v['remaining_over_40_mm_named']) for b, v in res['boards'].items()},
          res['links_all_62']['failing'])


if __name__ == '__main__':
    main(*sys.argv[1:4])
