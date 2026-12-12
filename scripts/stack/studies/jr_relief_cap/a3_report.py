"""JR fixed-cap relief trial (DS-339 A3 with DS-340): geometry report of a run's scratch board against the base.

Usage: a3_report.py RUN OUT.json   (repository root; study venv python)
Reads the base and scratch proof reads (proof_oracle.sh: extract.json, metrics.json, drc/drc-summary.json), the AGND
surface and plane fills of both boards after a refill (s2_islands.py, islands-base.json and islands.json beside the
scratch proof), the rule file and a2-check.json of the run. Reports:
  DRC     new errors against the base (type, description, items), parity; a new error is a STOP (exit 1)
  rows    every C1/C2 row's distance before and after against its limit and face term (measure of
          front_evict/metrics_front.py on both extracts), every C3 row's distance before and after (anchor pad to part
          pad as in A0), rows outside their limit (a STOP: the search kept them inside)
  pour    AGND fill area and island count per outer face (and the plane fills) before and after; area lost
  vias    stitching (AGND) vias before and after (apply_moves.py leaves tracks and vias unchanged)
  M3      met / counted movable before and after (reported, not guarded)
  area    unassigned area used by moved parts (a2-check.json) against 770.1 mm2 F and 1,142.0 mm2 B.
Unvalidated draft tooling.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import levels as LV  # noqa: E402


def ld(p):
    return json.loads(Path(p).read_text())


def drc_new(a, b):
    k = lambda s: Counter(json.dumps([e['type'], e['description'], sorted(e['items'])]) for e in s['errors'])
    n = k(b) - k(a)
    return [json.loads(x) | {'count': c} for x, c in sorted(n.items())]


def fills(isl):
    out = {}
    for s in isl['surface']:
        r = out.setdefault(f"AGND {s['layer']}", {'islands': 0, 'area_mm2': 0.0, 'agnd_vias_or_plated_holes': 0})
        r['islands'] += 1
        r['area_mm2'] += s['area_mm2']
        r['agnd_vias_or_plated_holes'] += s['agnd_vias_or_plated_holes_inside']
    for p in isl['planes']:
        r = out.setdefault(f"{p['net']} {p['layer']}", {'islands': 0, 'area_mm2': 0.0})
        r['islands'] += p['islands']
        r['area_mm2'] += p['area_mm2']
    return {k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in sorted(out.items())}


def main(run, out):
    G = LV.C / 'jr-relief-cap'
    BP, SP = G / 'base/proof', G / 'proof' / run / 'jr-L2'
    rule = ld(HERE / 'placement-distance-rule.json')
    io = LV.FE.load_io()
    fa = [f for f in ld(BP / 'extract.json')['footprints'] if f['ref']]
    fb = [f for f in ld(SP / 'extract.json')['footprints'] if f['ref']]
    ma, mb = LV.MF.measure(fa, io), LV.MF.measure(fb, io)
    back_a = {f['ref']: f['back'] for f in fa}
    back_b = {f['ref']: f['back'] for f in fb}
    r1, r2 = {}, {}
    for r in rule['rows']:
        if r['class'] == 'C1':
            r1[r['part']] = r
        elif r['class'] == 'C2':
            r2[(*r['anchor'].split('.', 1), r['part'], r['pad'])] = r
    rows = []
    for which, m, bk in (('base', ma, back_a), ('now', mb, back_b)):
        for x in m[0]:
            rows.append((which, 'C1', x['cap'], r1.get(x['cap']), x['distance_mm'], bk.get(x['cap']) == bk.get(x['ic'])))
        for x in m[1]:
            k = (x['amp'], x['pin'], x['part'], x['pad'])
            rows.append((which, 'C2', '{}.{} {}.{}'.format(*k), r2.get(k), x['distance_mm'], bk.get(x['part']) == bk.get(x['amp'])))
    capped = {}
    for which, cls, key, row, d, same in rows:
        if row is None:
            continue
        c = capped.setdefault(key, {'class': cls, 'group': row['group'], 'limit_mm': row['limit_mm'], 'face': row['face']})
        c[f'{which}_mm'] = d
        c[f'{which}_same_face'] = same
    outside = []
    for k, c in capped.items():
        row = {'limit_mm': c['limit_mm'], 'face': c['face'], 'base_same_face': c.get('base_same_face')}
        c['within'] = L.rule_row_ok(row, c.get('now_mm'), c.get('now_same_face'))
        if not c['within']:
            outside.append(k)
    # C3: anchor pad to part pad, as A0
    xy_a = {(f['ref'], p['num']): p['wxy'] for f in fa for p in f['pads']}
    xy_b = {(f['ref'], p['num']): p['wxy'] for f in fb for p in f['pads']}
    c3 = []
    for r in rule['rows']:
        if r['class'] != 'C3':
            continue
        a = tuple(r['anchor'].split('.', 1))
        k = (r['part'], r['pad'])
        d0 = round(math.dist(xy_a[a], xy_a[k]), 3)
        d1 = round(math.dist(xy_b[a], xy_b[k]), 3)
        c3.append({'anchor': r['anchor'], 'pad': f"{r['part']}.{r['pad']}", 'base_mm': d0, 'now_mm': d1, 'change_mm': round(d1 - d0, 3),
                   'base_same_face': back_a[a[0]] == back_a[k[0]], 'now_same_face': back_b[a[0]] == back_b[k[0]]})
    da, db = ld(BP / 'drc/drc-summary.json'), ld(SP / 'drc/drc-summary.json')
    new = drc_new(da, db)
    ia, ib = ld(SP / 'islands-base.json'), ld(SP / 'islands.json')
    fa_, fb_ = fills(ia), fills(ib)
    pour = {k: {'base': fa_.get(k), 'now': fb_.get(k),
                'area_lost_mm2': round((fa_.get(k) or {}).get('area_mm2', 0.0) - (fb_.get(k) or {}).get('area_mm2', 0.0), 3),
                'islands_added': (fb_.get(k) or {}).get('islands', 0) - (fa_.get(k) or {}).get('islands', 0)} for k in sorted(set(fa_) | set(fb_))}
    m3a, m3b = ld(BP / 'metrics.json')['M3'], ld(SP / 'metrics.json')['M3']
    a2 = ld(G / 'run' / run / 'a2-check.json')
    grp = Counter()
    for c in capped.values():
        grp[(c['group'], c['within'])] += 1
    res = {'status': 'UNVALIDATED DRAFT', 'run': run, 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'stop': bool(new or db['schematic_parity_issues'] or outside),
           'drc': {'base': {k: da[k] for k in ('errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues')},
                   'now': {k: db[k] for k in ('errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues')},
                   'new_errors': new, 'per_type_now': db['per_type']},
           'capped_rows': {'by_group': {f'{g} | within' if w else f'{g} | OUTSIDE': n for (g, w), n in sorted(grp.items())},
                           'outside': outside,
                           'changed': {k: v for k, v in sorted(capped.items()) if v.get('base_mm') != v.get('now_mm') or v.get('base_same_face') != v.get('now_same_face')},
                           'all': capped},
           'c3_rows': {'rows': c3, 'grew': sum(1 for r in c3 if r['change_mm'] > 1e-9), 'shrank': sum(1 for r in c3 if r['change_mm'] < -1e-9),
                       'largest_growth_mm': max((r['change_mm'] for r in c3), default=0.0),
                       'face_changed': sum(1 for r in c3 if r['base_same_face'] != r['now_same_face'])},
           'pour': pour,
           'stitching_vias': {'base_vias': (G / 'jr/osc-jack-right.kicad_pcb').read_text().count('\n\t(via\n'),
                              'now_vias': (G / 'scratch' / run / 'jr-L2/osc-jack-right.kicad_pcb').read_text().count('\n\t(via\n'),
                              'note': 'apply_moves.py keeps tracks and vias identical (checked by it)'},
           'M3': {'base': {k: m3a.get(k) for k in ('met_movable', 'counted_movable', 'met_fixed', 'counted_fixed')},
                  'now': {k: m3b.get(k) for k in ('met_movable', 'counted_movable', 'met_fixed', 'counted_fixed')}},
           'unassigned_area_used_mm2': a2['unassigned_area_used_mm2']}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'stop': res['stop'], 'new_errors': len(new), 'parity': db['schematic_parity_issues'], 'outside': len(outside),
                      'pour_lost': {k: v['area_lost_mm2'] for k, v in pour.items()}, 'islands_added': {k: v['islands_added'] for k, v in pour.items()},
                      'c3_grew': res['c3_rows']['grew'], 'M3': res['M3']}))
    sys.exit(1 if res['stop'] else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
