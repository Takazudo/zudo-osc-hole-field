"""JR fixed-cap relief trial (DS-339 A2 with DS-340): stop checks and reports of run C's level search.

Usage: a2_check.py RUN OUT.json   (repository root; study venv python)
From run/RUN/levels.json and moves-jr/moves-L2.json against the base (rb_lib.Board):
  STOP 1  a fixed part moves: a moved part that rb_lib.Board.movable refuses (lock, FH12, joint, hole, terminal);
  STOP 2  a part enters another instance's region: a moved part whose courtyard area inside the regions of other
          instances less its own instance's regions (same face) is larger than on the base. Instance regions of the
          definition overlap (their sum is two to three times their union per face), so area that is both its own and
          another instance's region is its own region; entries into that shared area are listed apart, not a STOP;
  reports seats rejected per row group (the 'rule' and 'rule (pad centres)' rejections of every searched part, and
          per part the group that last stopped it), parts without a seat with their courtyard area and count, other-
          instance moves, face changes, and the unassigned area the moved courtyards use per face (against A0's free
          area: 770.1 mm2 F, 1,142.0 mm2 B).
Exit 1 on a STOP. Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import levels as LV  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

FREE = {'F.Cu': 770.1, 'B.Cu': 1142.0}


def main(run, out):
    G = LV.C / 'jr-relief-cap'
    w = G / 'work/base'
    R = G / 'run' / run
    B = L.Board('osc-jack-right', G / 'jr', w / 'fp-jr.json', w / 'oracle-jr.json', w / 'extract-jr.json', LV.ROOT / 'design/grid/placements.lock.json')
    lv = json.loads((R / 'levels.json').read_text())
    mv = json.loads((R / 'moves-jr/moves-L2.json').read_text())['moves']
    fixed = sorted((r, B.movable(r)[1]) for r in mv if not B.movable(r)[0])
    other_reg, shared_reg = {}, {}
    for side in ('F.Cu', 'B.Cu'):
        for inst in B.regions:
            oth = unary_union([rg[side] for i, rg in B.regions.items() if i != inst and rg.get(side) is not None])
            own = B.regions[inst].get(side)
            other_reg[(inst, side)] = oth if own is None else oth.difference(own)
            shared_reg[(inst, side)] = oth if own is None else oth.intersection(own)
    entered, shared, una = [], [], {'F.Cu': 0.0, 'B.Cu': 0.0}
    una_base = {'F.Cu': 0.0, 'B.Cu': 0.0}
    for r, m in sorted(mv.items()):
        p = B.parts[r]
        q = L.moved_part(p, 0.0, 0.0, flip=True) if m['flip'] else p
        q = L.moved_part(q, m['dx'], m['dy'])
        inst = p['instance']
        a0 = sum(g.intersection(other_reg[(inst, s)]).area for s, g in p['cy'].items())
        a1 = sum(g.intersection(other_reg[(inst, s)]).area for s, g in q['cy'].items())
        if a1 > a0 + L.EPS:
            entered.append({'part': r, 'instance': inst, 'base_mm2': round(a0, 4), 'now_mm2': round(a1, 4)})
        s0 = sum(g.intersection(shared_reg[(inst, s)]).area for s, g in p['cy'].items())
        s1 = sum(g.intersection(shared_reg[(inst, s)]).area for s, g in q['cy'].items())
        if s1 > s0 + L.EPS:
            shared.append({'part': r, 'instance': inst, 'move': m, 'base_mm2': round(s0, 4), 'now_mm2': round(s1, 4)})
        for s, g in q['cy'].items():
            una[s] += g.intersection(B.unassigned[s]).area
        for s, g in p['cy'].items():
            una_base[s] += g.intersection(B.unassigned[s]).area
    rej, last, unseat = Counter(), Counter(), {}
    seated = flips = others = 0
    for fam, fr in lv['levels']['2']['detail'].items():
        for inst, ir in fr['instances'].items():
            seated += len(ir['seated'])
            flips += len(ir['face_changes'])
            others += sum(1 for v in list(ir['seated'].values()) + list(ir['face_changes'].values()) if v.get('other_instance'))
            for r, u in ir['unseated'].items():
                unseat[r] = {'family': fam, 'instance': inst, **{k: u.get(k) for k in ('reason', 'courtyard_mm2', 'other_instance', 'owner')}}
                for t in (u.get('rejections_own_face') or {}, u.get('rejections_other_face') or {}):
                    for k, v in t.items():
                        if k.startswith('rule'):
                            rej[k] += v
                            last[k] += 1
            for v in ir['face_changes'].values():
                for k, n in (v.get('rejections_on_own_face') or {}).items():
                    if k.startswith('rule'):
                        rej[k] += n
    res = {'status': 'UNVALIDATED DRAFT', 'run': run, 'rule': __doc__.split('\n\n', 1)[1].split('Exit 1')[0].strip(),
           'stop': bool(fixed or entered), 'fixed_parts_moved': fixed, 'entered_other_instance_region': entered,
           'entered_area_shared_with_own_region': shared,
           'region_overlap_mm2': {s: round(sum(rg[s].area for rg in B.regions.values() if rg.get(s) is not None)
                                           - unary_union([rg[s] for rg in B.regions.values() if rg.get(s) is not None]).area, 1) for s in ('F.Cu', 'B.Cu')},
           'moves': len(mv), 'face_changes': sum(1 for m in mv.values() if m['flip']), 'seated_entries': seated, 'flip_entries': flips,
           'other_instance_moves': others,
           'moves_over_10mm': sorted(({'part': r, 'instance': m.get('instance'), 'move_mm': round((m['dx'] ** 2 + m['dy'] ** 2) ** 0.5, 3), 'flip': m['flip']}
                                      for r, m in mv.items() if (m['dx'] ** 2 + m['dy'] ** 2) ** 0.5 > 10.0), key=lambda x: -x['move_mm']),
           'seats_rejected_by_row_group': dict(sorted(rej.items())),
           'unseated_parts_with_a_rejection_of_group': dict(sorted(last.items())),
           'unseated': {'parts': len(unseat), 'courtyard_mm2': round(sum(u['courtyard_mm2'] or 0.0 for u in unseat.values()), 3),
                        'reasons': dict(Counter(u['reason'] for u in unseat.values())), 'rows': unseat},
           'unassigned_area_used_mm2': {s: {'moved_parts_now': round(una[s], 3), 'moved_parts_on_base': round(una_base[s], 3),
                                            'added': round(una[s] - una_base[s], 3), 'free_on_base': FREE[s]} for s in una},
           'families': {f: {k: v for k, v in r.items() if k != 'guard_breaches'} | {'guard_breaches': r.get('guard_breaches')}
                        for f, r in lv['levels']['2']['families'].items()},
           'guards_written': lv['levels']['2']['guards_written']}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('stop', 'moves', 'face_changes', 'other_instance_moves', 'seats_rejected_by_row_group')}
                     | {'fixed': len(fixed), 'entered': len(entered), 'entered_shared': len(shared), 'over_10mm': len(res['moves_over_10mm']), 'unseated': res['unseated']['parts'], 'unseated_mm2': res['unseated']['courtyard_mm2'],
                        'unassigned_added': {s: v['added'] for s, v in res['unassigned_area_used_mm2'].items()}}))
    sys.exit(1 if res['stop'] else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
