"""Collect one DS-282 tidy-pass run into the record kept with the study (result-ds282.json): per board the M2 steps
(JL, JR), the gap step, the gaps re-measured on the oracle extract (pairs under 0.20 mm, locked front under 0.35 mm),
and the acceptance read against the DS-282 terms:
  no DS-277 item fails (0 unplaced, 0 overlaps by box test and DRC, parity 0, footprint count, fixed hashes, fixed
  parts, reserve and zone hits, every link of the board clear, ratsnest of signals not above DS-277), and at most 7
  failures across all 62 links, all net-only; M1 at most 4 misses per board; M2 met not below the DS-281 candidate.
For P the same items read from its own extract, DRC and link check (P has no M2 item and no DS-277 run).
Reported, not gated: M2 against a goal of 50 %, pairs still under 0.20 mm, gaps to locked front parts still under
0.35 mm. A miss leaves the DS-281 and DS-270 candidates in place.
Host python. Usage: result282.py RUN_DIR RUN277_DIR RUN281_DIR P270_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import gaps_282 as GP  # noqa: E402
from front_classes_282 import category  # noqa: E402
from result280 import NON_NET  # noqa: E402

M1_MISSES_MAX = 4
LINK_FAILS_MAX = 7


def oracle_gaps(after):
    fps = [f for f in C.jload(after)['footprints'] if f['ref']]
    mov = {f['ref']: f for f in fps if C.movable(f)}
    face = {r: 'B' if f['back'] else 'F' for r, f in mov.items()}
    rect = {r: C.rect_panel(f) for r, f in mov.items()}
    fixed = {'B': [], 'F': []}
    for f in fps:
        if f['ref'] not in mov:
            rr = C.rect_panel(f)
            if rr is not None:
                fixed['B' if f['back'] else 'F'].append((f['ref'], list(rr)))
    pairs = GP.under(set(mov), face, lambda r: rect[r], fixed)
    return GP.summary(pairs), [p for p in pairs if p[0] < -1e-6]


def board_links(lk, board):
    out = []
    for x in [x for x in lk['links'] if x['front'] == board]:
        fe = x['front_end']
        why = [k for k, v in (('body', fe['body_hits']), ('latch margin', fe['latch_margin_fails']), ('tail', fe['tail_zone_fails'])) if v]
        if not x['cable']['loop_ok'] or not x['cable'].get('tails_ok', True) or not x['cable'].get('offset_ok', True):
            why.append('loop')
        if why:
            out.append({'id': x['id'], 'fails': why})
    return out


def main(run, run277, run281, p270, out):
    run, run277, run281, p270 = Path(run), Path(run277), Path(run281), Path(p270)
    res = {'brief': 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-tidy-and-net-allocation-brief-20261130.md',
           'decision': 'DS-282', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'unvalidated draft tidy pass on copies of the DS-281 (JL, JR) and DS-270 (P) candidates; routing NOT RUN; '
                     'physical fit NOT RUN; nothing adopted',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        t = C.jload(run / b / 'repair' / 'tidy.json')
        a = C.jload(run / b / 'acceptance.json')['acceptance']
        a1 = C.jload(run281 / b / 'acceptance.json')['acceptance']
        a7 = C.jload(run277 / b / 'acceptance.json')['acceptance']
        g_before, _ = oracle_gaps(run281 / b / 'after.json')
        g_after, overl = oracle_gaps(run / b / 'after.json')
        items = {
            'placement': a['placement'], 'fixed_inputs': a['fixed_inputs'], 'links': a['links'],
            'M1': dict(a['M1'], limit=M1_MISSES_MAX, pass_=len(a['M1']['missed']) <= M1_MISSES_MAX),
            'M2': {'met': a['M2']['met'], 'pads': a['M2']['pads'], 'fraction': a['M2']['fraction'], 'ds281_met': a1['M2']['met'],
                   'goal_50_percent_met': a['M2']['fraction'] >= 0.5, 'pass': a['M2']['met'] >= a1['M2']['met']},
            'ratsnest': {'signals_mm': a['ratsnest']['signals_mm'], 'ds277_mm': a7['ratsnest']['signals_mm'],
                         'ds281_mm': a1['ratsnest']['signals_mm'], 'pass': a['ratsnest']['signals_mm'] <= a7['ratsnest']['signals_mm']},
            'fill': a['fill'], 'M3': a['M3']}
        items['M1']['pass'] = items['M1'].pop('pass_')
        misses = [k for k, v in items.items() if v.get('pass') is False]
        H = {r['ref']: r for r in C.jload(run277 / b / 'heights.json')['parts']}
        front = [H[f['ref']] for f in C.jload(run / b / 'after.json')['footprints'] if f['ref'] in H and not f['back']]
        res['boards'][b] = {
            'source': 'DS-281 candidate', 'm2_steps': t['m2'], 'm1_missed': t['m1_missed_after'],
            'log': t['log'], 'moved_parts': len(t['moved_parts']),
            'gaps_model': t['gaps']['before'] | {}, 'gaps_model_after': t['gaps']['after'], 'nudged': t['gaps']['nudged'],
            'gaps_oracle': {'before': g_before, 'after': g_after, 'overlapping_pairs_after': len(overl)},
            'remaining_gaps': t['gaps']['remaining'], 'gap_log': t['gaps']['log'],
            'front_face': {'parts': len(front), 'gated': sum(1 for h in front if h['adoption_gate_if_front']),
                           'by_category': {c: sum(1 for h in front if category(h) == c)
                                           for c in ('A', 'B', 'C', 'C unregistered', 'D', 'D identity unbound')}},
            'acceptance': items, 'misses': misses}
    # P
    t = C.jload(run / 'P' / 'repair' / 'tidy.json')
    bef = {f['ref']: f for f in C.jload(p270 / 'after.json')['footprints'] if f['ref']}
    aft = {f['ref']: f for f in C.jload(run / 'P' / 'after.json')['footprints'] if f['ref']}
    fixed_moved = sorted(r for r, f in bef.items() if not C.movable(f) and
                         (f['xy'], f['angle'], f['back']) != (aft[r]['xy'], aft[r]['angle'], aft[r]['back']))
    d0 = C.jload(p270 / 'drc-after-summary.json')
    d1 = C.jload(run / 'P' / 'drc-after-summary.json')
    g_before, _ = oracle_gaps(p270 / 'after.json')
    g_after, overl = oracle_gaps(run / 'P' / 'after.json')
    lk = C.jload(run / 'P' / 'link-check.json')
    lf = board_links(lk, 'P')
    items = {
        'placement': {'footprints': {'ds270': len(bef), 'candidate': len(aft)}, 'courtyard_overlaps_box_test': len(overl),
                      'courtyard_violations_drc': d1['courtyard_violations'], 'schematic_parity_items_drc': d1['schematic_parity_items'],
                      'pass': len(bef) == len(aft) and not overl and not d1['courtyard_violations'] and d1['schematic_parity_items'] == 0},
        'fixed_parts': {'moved': fixed_moved, 'pass': not fixed_moved},
        'links': {'board_links': len([x for x in lk['links'] if x['front'] == 'P']), 'failing': lf, 'pass': not lf},
        'M1': {'pairs': t['m1_pairs'], 'missed': t['m1_missed_after'], 'ds270_missed': t['m1_missed_before'], 'limit': M1_MISSES_MAX,
               'pass': len(t['m1_missed_after']) <= M1_MISSES_MAX and len(t['m1_missed_after']) <= len(t['m1_missed_before'])}}
    res['boards']['P'] = {
        'source': 'DS-270 P candidate', 'moved_parts': t['moved_parts'], 'nudged': t['gaps']['nudged'],
        'gaps_model': t['gaps']['before'], 'gaps_model_after': t['gaps']['after'],
        'gaps_oracle': {'before': g_before, 'after': g_after, 'overlapping_pairs_after': len(overl)},
        'remaining_gaps': t['gaps']['remaining'], 'gap_log': t['gaps']['log'],
        'copper_voided_by_nudges': C.jload(run / 'P' / 'voided.json')['voided'],
        'drc_copper_items': {'note': 'voided routed copper, not results (DS-282 correction 6)',
                             'ds270': {k: d0['violations_by_type'].get(k, 0) for k in ('clearance', 'shorting_items')} | {'unconnected': d0['unconnected_items']},
                             'candidate': {k: d1['violations_by_type'].get(k, 0) for k in ('clearance', 'shorting_items')} | {'unconnected': d1['unconnected_items']}},
        'acceptance': items, 'misses': [k for k, v in items.items() if v.get('pass') is False]}
    lk = C.jload(run / 'link-check-all.json')
    passing = set(lk['summary']['links_passing'])
    failing = [x['id'] for x in lk['links'] if x['id'] not in passing]
    non_net = sorted({i for k in NON_NET for i in lk['summary'].get(k, [])})
    res['links_all_62'] = {'failing': len(failing), 'failing_ids': failing, 'non_net_failures': non_net,
                           'pass': len(failing) <= LINK_FAILS_MAX and not non_net}
    res['verdict'] = {b: ('tidied candidate' if not v['misses'] and res['links_all_62']['pass'] else
                          'miss, earlier candidate stays: ' + ', '.join(v['misses'] + ([] if res['links_all_62']['pass'] else ['links_all_62'])))
                      for b, v in res['boards'].items()}
    res['run_files'] = [{'path': str(q.relative_to(run)), 'sha256': hashlib.sha256(q.read_bytes()).hexdigest()}
                        for q in sorted(run.rglob('*')) if q.is_file()]
    C.write(out, res)
    print(res['verdict'], res['links_all_62']['failing'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
