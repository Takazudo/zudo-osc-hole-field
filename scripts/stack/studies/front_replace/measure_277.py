"""DS-277 acceptance table for one board (brief Revision 3, M1 limit 4 pairs per board), from oracle extracts of today's
board and the candidate, the plan, the placer record, the native DRC summaries and the link check.

  Placement   unplaced parts 0; courtyard overlaps 0 by the box test (bare outlines, same face) and by native DRC;
              pad-net parity 0 differences (and native schematic-parity items not above today's); footprint count unchanged
  Fixed       input hashes unchanged (inputs.json before and after the run); no fixed footprint moved (position, angle,
              face); no movable courtyard on a reserve, keep-out rule area, link body, hard tail zone or latch margin
  Links       no body, latch-margin, tail or loop failure on this board's links (link_check_front.py)
  M1          pairs missed at most 4, each named; a pair on opposite faces with the rail pad centre within 2.0 mm in
              plan of the IC pad counts as met, in its own column "M1 by via"
  M2          not below today; goal 60 %; under 40 % named as a compromise
  M3          reported (metrics.py)
  Fill        per face, courtyard area x 1.05 over usable area (plan), at most 0.95
  Spills      same-face spills (placed courtyard centre outside its own patch) at most 10
  Ratsnest    signals, reported; over +10 % against today named
Host python. Usage: measure_277.py BOARD BEFORE.json AFTER.json PLAN.json PLACEMENT.json DRC_BEFORE.json DRC_AFTER.json
       LINK_CHECK.json INPUTS_BEFORE.json INPUTS_AFTER.json RULE_AREAS.json OUT.json"""
import importlib.util
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import metrics_front as MF  # noqa: E402
import plan_277 as P  # noqa: E402

_spec = importlib.util.spec_from_file_location('fr_metrics', Path(__file__).resolve().parent / 'metrics.py')
MT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MT)

F = C.F
VIA_MM = 2.0
M1_LIMIT = 4
M2_GOAL, M2_FLOOR = 0.60, 0.40
FILL_MAX = 0.95
SPILL_MAX = 10
RATS_NAMED = 0.10


def board_metrics(fps, io):
    m1, m2, sig, rail = MF.measure(fps, io)
    by = {f['ref']: f for f in fps}
    rows = []
    for x in m1:
        cap, u = by[x['cap']], by[x['ic']]
        best = None
        for p in cap['pads']:
            if not p['net'] or p['net'] in F.GROUND:
                continue
            for q in u['pads']:
                if q['net'] == p['net']:
                    d = math.dist(p['wxy'], q['wxy'])
                    best = d if best is None or d < best else best
        same = cap['back'] == u['back']
        kind = 'same face' if x['met'] else ('by via' if not same and best is not None and best <= VIA_MM + 1e-9 else 'missed')
        rows.append(dict(x, same_face=same, kind=kind))
    return rows, m2, sig, rail


def main(board, before_p, after_p, plan_p, placement_p, drc_b, drc_a, link_p, in_b, in_a, rule_areas_p, out):
    io = F.load_io()
    A = [f for f in C.jload(before_p)['footprints'] if f['ref']]
    B = [f for f in C.jload(after_p)['footprints'] if f['ref']]
    plan, pl = C.jload(plan_p), C.jload(placement_p)
    db, da = C.jload(drc_b), C.jload(drc_a)
    lk = C.jload(link_p)
    byA, byB = {f['ref']: f for f in A}, {f['ref']: f for f in B}
    pa = {(f['ref'], i): p['net'] for f in A for i, p in enumerate(f['pads'])}
    pb = {(f['ref'], i): p['net'] for f in B for i, p in enumerate(f['pads'])}
    parity = sorted([k[0], k[1], pa.get(k), pb.get(k)] for k in set(pa) | set(pb) if pa.get(k) != pb.get(k))
    box = MF.court_overlaps(B)
    fixed_moved = sorted(r for r, f in byA.items() if not C.movable(f) and
                         (byB[r]['xy'] != f['xy'] or byB[r]['angle'] != f['angle'] or byB[r]['back'] != f['back']))
    d, parts, outline = F.load_board(before_p)
    FA = P.Faces(board, d, A, C.jload(rule_areas_p)['rule_areas'], outline)
    L = FA.lists
    hits = []
    for r, f in sorted(byB.items()):
        if not C.movable(f):
            continue
        q = C.rect_panel(f)
        fc = 'B' if f['back'] else 'F'
        exempt = bool(F.EXEMPT.search(C.pkg(f)))
        for kind, rs in (('reserve', L['reserves'][fc]), ('keep-out rule area', L['rules'][fc]),
                         ('link body or hard tail zone', L['keep_all'] if fc == 'B' else []),
                         ('latch margin', L['keep_nonex'] if fc == 'B' and not exempt else []),
                         ('fixed courtyard', L['fixed'][fc]), ('through-hole pad', L['th'])):
            for o in rs:
                if q[0] < o[2] and q[2] > o[0] and q[1] < o[3] and q[3] > o[1]:
                    hits.append({'ref': r, 'face': 'rear' if fc == 'B' else 'front', 'on': kind})
                    break
    ins_b = {x['path']: x['sha256'] for x in C.jload(in_b)['files']}
    ins_a = {x['path']: x['sha256'] for x in C.jload(in_a)['files']}
    m1a, m2a, siga, _ = board_metrics(A, io)
    m1b, m2b, sigb, railb = board_metrics(B, io)
    m3 = MT.m3(B)
    m3a = MT.m3(A)
    m2_met_a = sum(x['met'] for x in m2a)
    m2_met = sum(x['met'] for x in m2b)
    usable = {'rear': plan['fills']['rear']['usable_mm2'], 'front': plan['fills']['front']['usable_mm2']}
    court = {'rear': 0.0, 'front': 0.0}
    for f in B:
        if C.movable(f):
            q = C.rect_panel(f)
            court['rear' if f['back'] else 'front'] += (q[2] - q[0]) * (q[3] - q[1])
    fill = {k: round(court[k] * C.NEED_FACTOR / usable[k], 4) for k in court}
    links = [x for x in lk['links'] if x['front'] == board]
    link_fail = []
    for x in links:
        fe = x['front_end']
        why = []
        if fe['body_hits']:
            why.append('body')
        if fe['latch_margin_fails']:
            why.append('latch margin')
        if fe['tail_zone_fails']:
            why.append('tail')
        if not x['cable']['loop_ok'] or not x['cable'].get('tails_ok', True) or not x['cable'].get('offset_ok', True):
            why.append('loop')
        if why:
            link_fail.append({'id': x['id'], 'fails': why, 'detail': x.get('fails', [])})
    rat = round(100.0 * (sigb - siga) / siga, 2) if siga else 0.0
    m1_missed = [f"{x['ic']}/{x['cap']}" for x in m1b if x['kind'] == 'missed']
    table = {
        'placement': {'unplaced': pl['unplaced'], 'courtyard_overlaps_box_test': box,
                      'courtyard_violations_drc': da['courtyard_violations'],
                      'pad_net_parity_differences': len(parity), 'parity_first': parity[:10],
                      'schematic_parity_items_drc': {'today': db['schematic_parity_items'], 'candidate': da['schematic_parity_items']},
                      'footprints': {'today': len(A), 'candidate': len(B)},
                      'pass': not pl['unplaced'] and not box and not da['courtyard_violations'] and not parity
                      and da['schematic_parity_items'] <= db['schematic_parity_items'] and len(A) == len(B)},
        'fixed_inputs': {'input_hashes_unchanged': ins_a == ins_b, 'fixed_parts_moved': fixed_moved, 'obstacle_hits': hits,
                         'pass': ins_a == ins_b and not fixed_moved and not hits},
        'links': {'board_links': len(links), 'failing': link_fail, 'pass': not link_fail},
        'M1': {'pairs': len(m1b), 'same_face': sum(x['kind'] == 'same face' for x in m1b),
               'M1_by_via': [f"{x['ic']}/{x['cap']} ({x['distance_mm']} mm)" for x in m1b if x['kind'] == 'by via'],
               'missed': m1_missed, 'limit': M1_LIMIT, 'pass': len(m1_missed) <= M1_LIMIT,
               'today': {'same_face': sum(x['kind'] == 'same face' for x in m1a), 'missed': [f"{x['ic']}/{x['cap']}" for x in m1a if x['kind'] == 'missed']}},
        'M2': {'pads': len(m2b), 'met': m2_met, 'fraction': round(m2_met / len(m2b), 4) if m2b else None,
               'today': {'pads': len(m2a), 'met': m2_met_a}, 'goal': M2_GOAL,
               'named_compromise': bool(m2b) and m2_met / len(m2b) < M2_FLOOR, 'pass': m2_met >= m2_met_a},
        'M3': {'met_movable': m3['met_movable'], 'counted_movable': m3['counted_movable'], 'fraction_movable': m3['fraction_movable'],
               'today': {'met_movable': m3a['met_movable'], 'counted_movable': m3a['counted_movable'], 'fraction_movable': m3a['fraction_movable']},
               'goal': m3['goal'], 'reported': True},
        'fill': {'per_face': fill, 'limit': FILL_MAX, 'pass': all(v <= FILL_MAX for v in fill.values())},
        'spills': {'count': pl['spill_count'], 'per_face': pl['spills_per_face'], 'limit': SPILL_MAX, 'pass': pl['spill_count'] <= SPILL_MAX},
        'ratsnest': {'signals_today_mm': siga, 'signals_mm': sigb, 'change_pct': rat, 'rails_and_ground_mm': railb,
                     'named_over_10pct': rat > 100 * RATS_NAMED},
    }
    stop = {'unplaced_after_three_rounds': pl['unplaced'], 'courtyard_overlap_or_reservation_hit': bool(box or da['courtyard_violations'] or hits),
            'face_above_1_00': [k for k, v in fill.items() if v > 1.0], 'parity_or_count_changed': bool(parity) or len(A) != len(B),
            'fixed_part_moved': fixed_moved}
    stop['any'] = bool(stop['unplaced_after_three_rounds'] or stop['courtyard_overlap_or_reservation_hit'] or stop['face_above_1_00']
                       or stop['parity_or_count_changed'] or stop['fixed_part_moved'])
    res = {'board': board, 'decision': 'DS-277', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'unvalidated draft placement on a copy; routing NOT RUN; physical fit NOT RUN',
           'acceptance': table, 'misses': [k for k, v in table.items() if v.get('pass') is False], 'stop_list': stop,
           'drc_violations_by_type': {'today': db['violations_by_type'], 'candidate': da['violations_by_type']},
           'unconnected_items': {'today': db['unconnected_items'], 'candidate': da['unconnected_items']},
           'M1_rows': m1b, 'M3_parts': m3['parts']}
    C.write(out, res)
    print(board, 'misses', res['misses'], 'stop', stop['any'], 'M1 via', len(table['M1']['M1_by_via']), 'missed', m1_missed,
          'M2', m2_met, '/', len(m2b), 'M3', m3['met_movable'], '/', m3['counted_movable'], 'fill', fill, 'spills', pl['spill_count'],
          'rats', rat, '%')


if __name__ == '__main__':
    main(*sys.argv[1:13])
