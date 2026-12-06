"""JR fixed-cap relief trial (DS-339) step A0: placement-distance-rule.json, the over-cap list on the base and the
unassigned area of JR.

Usage: a0_rule.py OUT_RULE.json OUT_A0.json   (repository root; study venv python)
Rule classes (DS-339 row 1):
  C1  bypass capacitor to IC supply pad: every M1 pair of front_evict/metrics_front.py measure (io-partition decouples_ref),
      cap 3.0 mm, same face. Distance = nearest same-net pad pair, as M1.
  C2  pads on an op-amp inverting-input net: every M2 row of the same measure, cap 5.0 mm, same face. Distance = pad centre
      to the amplifier's inverting pin, as M2.
  C3  other sensitive nodes, built from the specification: every net of design/reports/master-audit.json sensitive_nets
      (the families' sensitive_nets of design/spec/modules, carried by scripts/schgen) whose members sit on JR, mapped to the
      board net by its member pads. Rows: every other pad of the board net to the nearest IC pad on that net (an IC pad to
      the nearest other IC pad), cap 5.0 mm ASSUMED (no JR owner bundle gives a figure), same face. A C3 row already
      measured as a C2 row (same anchor pin and pad) is listed under C2 only.
Each row: class, anchor, pad, cap, source, base distance, base same face, base within cap. Over-cap on the base: rows not
within the cap (distance over the cap or on the other face); DS-339: they may not grow.
Unassigned area: per face, the board outline minus the union of every instance region of that face (design/boards
definition via rb_lib.Board), and that area less the courtyards of that face.
Unvalidated draft tooling.
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import levels as LV  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

G = LV.ROOT / '.circuit-cache/jr-relief-cap'
CLASS_TEXT = {'C1': 'bypass capacitor to IC supply pad (project metric M1)', 'C2': 'pads on an op-amp inverting-input net (project metric M2)',
              'C3': 'other sensitive nodes from the specification (master-audit sensitive_nets with members on JR)'}
OWNER_BUNDLES = ['component-ti-opa4196idr', 'component-ti-opa4197ipwr', 'component-ti-lm393bidr', 'component-ti-tmux7412frrpr',
                 'component-kemet-c0603c100j5gactu', 'component-passives-family', 'component-samsung-cl10a105kb8nnnc']


def main(out_rule, out_a0):
    w = G / 'work/base'
    B = L.Board('osc-jack-right', LV.C / 'jr-relief-cap/jr', w / 'fp-jr.json', w / 'oracle-jr.json', w / 'extract-jr.json',
                LV.ROOT / 'design/grid/placements.lock.json')
    io = LV.FE.load_io()
    fps = [f for f in B.extract['footprints'] if f['ref']]
    by = {f['ref']: f for f in fps}
    m1, m2, _, _ = LV.MF.measure(fps, io)
    rows = []
    for x in m1:
        rows.append({'class': 'C1', 'anchor': x['ic'], 'part': x['cap'], 'pad': None, 'cap_mm': 3.0, 'source': 'DS-339 C1; front_evict/metrics_front.py M1',
                     'base_mm': x['distance_mm'], 'base_same_face': by[x['cap']]['back'] == by[x['ic']]['back'], 'base_within': x['met']})
    seen = set()
    for x in m2:
        rows.append({'class': 'C2', 'anchor': f"{x['amp']}.{x['pin']}", 'part': x['part'], 'pad': x['pad'], 'cap_mm': 5.0,
                     'source': 'DS-339 C2; front_evict/metrics_front.py M2', 'base_mm': x['distance_mm'],
                     'base_same_face': by[x['part']]['back'] == by[x['amp']]['back'], 'base_within': x['met']})
        seen.add((f"{x['amp']}.{x['pin']}", x['part'], x['pad']))
    # C3 from the specification
    audit = json.loads((LV.ROOT / 'design/reports/master-audit.json').read_text())
    padnet = {(f['ref'], p['num']): p['net'] for f in fps for p in f['pads']}
    padxy = {(f['ref'], p['num']): tuple(p['wxy']) for f in fps for p in f['pads']}
    netpads = {}
    for (r, n), net in padnet.items():
        if net:
            netpads.setdefault(net, []).append((r, n))
    c3_nets, c3_dup = [], 0
    for sn in audit['sensitive_nets']:
        on = [(m['ref'], m['pin']) for m in sn['members'] if (m['ref'], m['pin']) in padnet]
        if not on:
            continue
        nets = sorted({padnet[k] for k in on})
        c3_nets.append({'spec_net': sn['net'], 'members_on_jr': [f'{r}.{p}' for r, p in on], 'board_nets': nets,
                        'members_elsewhere': len(sn['members']) - len(on)})
        for net in nets:
            pads = netpads[net]
            ics = [k for k in pads if k[0].startswith('U')]
            for k in pads:
                cands = [i for i in ics if i != k and i[0] != k[0]] or [i for i in ics if i != k]
                if not cands:
                    continue
                a = min(cands, key=lambda i: math.dist(padxy[i], padxy[k]))
                if k[0].startswith('U') and (f'{k[0]}.{k[1]}', a[0], a[1]) in {(r['anchor'], r['part'], r['pad']) for r in rows if r['class'] == 'C3'}:
                    continue
                key = (f'{a[0]}.{a[1]}', k[0], k[1])
                if key in seen:
                    c3_dup += 1
                    continue
                d = round(math.dist(padxy[a], padxy[k]), 3)
                same = by[a[0]]['back'] == by[k[0]]['back']
                rows.append({'class': 'C3', 'anchor': key[0], 'part': k[0], 'pad': k[1], 'cap_mm': 5.0,
                             'source': f'DS-339 C3 (value ASSUMED); design/reports/master-audit.json sensitive net {sn["net"]}',
                             'base_mm': d, 'base_same_face': same, 'base_within': d <= 5.0 and same})
                seen.add(key)
    # what the C3 list holds against the classes DS-339 assumed (timing, hold, OTA bias, reference capacitors)
    c3_parts = sorted({r['part'] for r in rows if r['class'] == 'C3'}, key=L.natural)
    c3_caps = [p for p in c3_parts if p.startswith('C')]
    over = [r for r in rows if not r['base_within']]
    # unassigned area
    ua = {}
    for side in ('F.Cu', 'B.Cu'):
        regs = unary_union([g for inst, rg in B.regions.items() for s, g in rg.items() if s == side and g is not None and not g.is_empty])
        free = B.outline.difference(regs)
        cy = unary_union([p['cy'][side] for p in B.parts.values() if p['cy'].get(side) is not None])
        ua[side] = {'board_mm2': round(B.outline.area, 1), 'regions_mm2': round(regs.intersection(B.outline).area, 1),
                    'unassigned_mm2': round(free.area, 1), 'unassigned_free_of_courtyards_mm2': round(free.difference(cy).area, 1),
                    'unassigned_pieces': len(getattr(free, 'geoms', [free]))}
    rule = {'schema': 'jr-placement-distance-rule-1', 'status': 'UNVALIDATED DRAFT; DS-339 trial rule on JR scratch, not adopted',
            'decision': 'DS-339', 'board': 'osc-jack-right', 'basis': 'pilot 6b JR board extract (.circuit-cache/jr-relief-cap/work/base/extract-jr.json)',
            'classes': {k: {'text': v, 'cap_mm': c, 'face': 'same face', 'value_status': 'ASSUMED' if k == 'C3' else 'project metric'}
                        for (k, v), c in zip(CLASS_TEXT.items(), (3.0, 5.0, 5.0))},
            'over_cap_rule': 'a pair over its cap on the base may not grow (distance not larger than base; face not changed to other)',
            'other_parts': 'all other parts may seat anywhere in their own instance regions or in unassigned board area; M3 reported, not guarded',
            'owner_bundles_read': OWNER_BUNDLES, 'owner_bundle_distance_figures': 'none found (searched for layout distance guidance)',
            'rows': rows}
    a0 = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
          'counts': {c: sum(1 for r in rows if r['class'] == c) for c in ('C1', 'C2', 'C3')},
          'over_cap_on_base': {c: sum(1 for r in over if r['class'] == c) for c in ('C1', 'C2', 'C3')},
          'over_cap_rows': over,
          'c3': {'spec_nets_on_jr': c3_nets, 'rows_already_c2': c3_dup, 'parts': c3_parts, 'capacitors': c3_caps,
                 'spec_net_names': sorted({re.sub(r'^/[^/]+/', '', n['spec_net']) for n in c3_nets}),
                 'assumed_classes': 'timing, hold, OTA bias and reference capacitors',
                 'finding': (f"The specification's sensitive nets on JR are {sorted({re.sub(r'^/[^/]+/', '', n['spec_net']) for n in c3_nets})} "
                             f"({len(c3_nets)} nets, offset blocks A01 to A06); they hold {len(c3_caps)} capacitors. JR carries no timing, hold, "
                             'OTA bias or reference capacitor: those parts and nets (for example ENV_STORAGE, EOC_C, HOLD_CAP) sit on K.')},
          'unassigned_area': ua}
    Path(out_rule).write_text(json.dumps(rule, indent=1) + '\n')
    Path(out_a0).write_text(json.dumps(a0, indent=1) + '\n')
    print(json.dumps({'counts': a0['counts'], 'over': a0['over_cap_on_base'], 'c3_nets': len(c3_nets), 'c3_dup_c2': c3_dup,
                      'c3_caps': c3_caps, 'unassigned': {s: v['unassigned_mm2'] for s, v in ua.items()}}))


if __name__ == '__main__':
    main(*sys.argv[1:3])
