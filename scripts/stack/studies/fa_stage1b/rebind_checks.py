#!/usr/bin/env python3
"""FA stage 1b step 6 (DS-367 (2), DS-368): the gate rules rerun on the 13 rebound links, old and new.

Reads records/c6-rebind.json (old and new rectangles), the gate record of the base commit and of the worktree, the K
outline with the DS-256 cut-out (x 4..98, y 8..118.5) and K-SUP-1 at (15.5, 121), and the real JL and P outlines.
Rules: slot web 2.0 mm (link-options slot web_mm) to the K outline and to the support holes; field margin 0.3 mm
(link-options board_edge_margin_mm) for the K and front fields; tails on their boards; the K-SUP-1 collar (d 3.2) at
(15.5, 121); the P outline (DS-366, with fields under 0.5 mm listed); overlap with the other placed links; allocation
(DS-77, DS-120, T1 to T5: links_gate.allocation_errors, tie_term_errors and links_gate_c6.order_errors); gate check 4
(link_ratios.link_row). The DS-345 notch exception is tested on JL-K-JL-L05 against its own definition. Nothing is
moved. Writes records/rebind-checks.json; --check verifies it.
  python3 scripts/stack/studies/fa_stage1b/rebind_checks.py [--check]
"""
from __future__ import annotations
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT / 'scripts/stack/link_electrical'))
import stackgeom as sg  # noqa: E402
import links_gate as lg  # noqa: E402
import links_gate_c6 as c6  # noqa: E402

HERE = Path(__file__).resolve().parent
REBIND = HERE / 'records/c6-rebind.json'
OUT = HERE / 'records/rebind-checks.json'
BASE = '2f9a79a9'
CUT_OUT = [4.0, 8.0, 98.0, 118.5]                 # DS-256; records/step6-source-wip.patch
K_SUP_1 = (15.5, 121.0)                           # DS-364
HOLE_D = 3.2
NOTCH = 'JL-K-JL-L05'
L03 = 'JL-K-JL-L03'


def gate_at(rev):
    if rev is None:
        return json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    return json.loads(subprocess.run(['git', '-C', str(ROOT), 'show', f'{rev}:design/stack/geometry/links/link-gate.json'],
                                     capture_output=True, check=True, text=True).stdout)


def outlines():
    part = json.loads(subprocess.run(['git', '-C', str(ROOT), 'show', f'{BASE}:design/partition/partition-input.json'],
                                     capture_output=True, check=True, text=True).stdout)
    boards = {b['board_key']: b for b in part['boards']} if isinstance(part['boards'], list) else part['boards']
    k = boards['K']
    k_out = [list(map(float, p)) for p in k['outline']]
    x0, y0, x1, y1 = CUT_OUT
    i = k_out.index([x0, y0])
    cut = k_out[:i] + [[x0, y1], [x1, y1], [x1, y0]] + k_out[i + 1:]
    sup = [list(map(float, s)) for s in k['supports_mm']]
    sup_cut = [list(K_SUP_1) if s == [6.5, 10.5] else s for s in sup]
    pj = json.loads((ROOT / 'design/partition/partition.json').read_text())
    real = {b['board_key']: b['outline'] for b in pj['boards']}
    assert [x0, y0] in k_out, 'the base K outline is the uncut body'
    return {'K_uncut': k_out, 'K_cut': cut, 'JL': real['JL'], 'P': real['P'],
            'supports_uncut': sup, 'supports_cut': sup_cut}


def seg_dist(r, a, b):
    (xa, ya), (xb, yb) = a, b
    if xa == xb:
        lo, hi = sorted((ya, yb))
        dx = 0.0 if r[0] <= xa <= r[2] else min(abs(xa - r[0]), abs(xa - r[2]))
        dy = max(0.0, lo - r[3], r[1] - hi)
    else:
        lo, hi = sorted((xa, xb))
        dy = 0.0 if r[1] <= ya <= r[3] else min(abs(ya - r[1]), abs(ya - r[3]))
        dx = max(0.0, lo - r[2], r[0] - hi)
    return math.hypot(dx, dy)


def edge(r, poly):
    """(inside, distance to the nearest outline segment, that segment)."""
    inside = sg.rect_inside_poly(r, poly, 0.0)
    segs = [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
    d, s = min((seg_dist(r, a, b), [a, b]) for a, b in segs)
    return inside, round(d, 4), s


def hole_web(r, holes):
    best = None
    for h in holes:
        dx = max(r[0] - h[0], 0, h[0] - r[2])
        dy = max(r[1] - h[1], 0, h[1] - r[3])
        w = math.hypot(dx, dy) - HOLE_D / 2
        if best is None or w < best[0]:
            best = (round(w, 4), h)
    return best


def rules(g, front, ol, cut, web, margin):
    k_poly = ol['K_cut'] if cut else ol['K_uncut']
    holes = ol['supports_cut'] if cut else ol['supports_uncut']
    f_poly = ol[front]
    s_in, s_d, s_seg = edge(g['slot'], k_poly)
    kc_in, kc_d, _ = edge(g['K_connector'], k_poly)
    kt_in, _, _ = edge(g['K_tail'], k_poly)
    fc_in, fc_d, _ = edge(g['front_connector'], f_poly)
    ft_in = sg.rect_inside_poly(g['front_tail'], f_poly, 0.0)
    sw = hole_web(g['slot'], holes)
    collar = {k: round(max(0.0, math.hypot(max(g[k][0] - K_SUP_1[0], 0, K_SUP_1[0] - g[k][2]),
                                           max(g[k][1] - K_SUP_1[1], 0, K_SUP_1[1] - g[k][3]))) - HOLE_D / 2, 4)
              for k in ('slot', 'K_connector', 'K_tail')}
    out = {'slot_inside_K': s_in, 'slot_edge_mm': s_d, 'slot_edge_segment': s_seg, 'slot_web_ok': s_in and s_d >= web - 1e-9,
           'slot_hole_web_mm': sw[0], 'slot_hole': sw[1], 'slot_hole_web_ok': sw[0] >= web - 1e-9,
           'K_field_inside': kc_in, 'K_field_edge_mm': kc_d, 'K_field_margin_ok': kc_in and kc_d >= margin - 1e-9,
           'K_tail_on_K': kt_in, 'front_field_inside': fc_in, 'front_field_edge_mm': fc_d,
           'front_field_margin_ok': fc_in and fc_d >= margin - 1e-9, 'front_field_under_0p5': fc_in and fc_d < 0.5,
           'front_tail_on_front': ft_in,
           'slot_under_front': sg.rect_inside_poly(g['slot'], f_poly, 0.0)}
    if cut:
        out['K_SUP_1_collar_clear_mm'] = collar
        out['K_SUP_1_collar_ok'] = all(v > 0 for v in collar.values())
        out['cut_out_overlap'] = {k: sg.inter(g[k], CUT_OUT) for k in ('slot', 'K_connector', 'K_tail')}
    return out


def overlaps(lid, g, front, gate):
    """Rectangles of the other placed links on the same board that this link's rectangles enter."""
    hits = []
    mine = [('K', g['slot']), ('K', g['K_connector']), ('K', g['K_tail']), (front, g['front_connector']),
            (front, g['front_tail'])]
    for x in gate['links']:
        if x['id'] == lid or not x.get('placed') or x.get('gone'):
            continue
        G = x['geometry']
        theirs = [('K', G['slot']), ('K', G['K_connector']), ('K', G['K_tail']), (x['front_board'], G['front_connector']),
                  (x['front_board'], G['front_tail'])]
        for (b1, r1) in mine:
            for (b2, r2) in theirs:
                if b1 == b2 and sg.inter(r1, r2):
                    hits.append({'link': x['id'], 'board': b1, 'depth_mm': round(sg.overlap_depth(r1, r2), 4)})
    return hits


def allocation(link):
    pos = link['positions']
    return {'ds77_ds120': lg.allocation_errors(pos, 'a8', ['OSC_OCT0', 'OSC_OCT1', 'OSC_OCT2', 'OSC_OCT3', 'OSC_OCT4',
                                                           'OSC_OCT5', 'AGND', 'OCT_SELECTED']),
            't1_t5': lg.tie_term_errors(pos), 'c6_order': c6.order_errors(link)}


def check4(links):
    import link_electrical as le
    import ds62_table
    import link_ratios
    inp = le.load_inputs()
    base = ds62_table.build(inp)['baseline']
    return {l['id']: link_ratios.link_row(inp, l, base)['ratio'] for l in links}


def notch_test(new, ol, web):
    """DS-345 as limited by DS-367: a slot that opens into the cut-out edge, with its connector and tail on board
    material."""
    x0, y0, x1, y1 = CUT_OUT
    s = new['slot']
    k_cut = ol['K_cut']
    segs = [(k_cut[i], k_cut[(i + 1) % len(k_cut)]) for i in range(len(k_cut))]
    short = [[a, b] for a, b in segs if seg_dist(s, a, b) < web - 1e-9]
    open_edge = [[x1, y0], [x1, y1]]
    opens = (len(short) == 1 and sorted(short[0]) == sorted(open_edge) and s[0] >= x1 and y0 <= s[1] and s[3] <= y1)
    return {'slot': s, 'gap_to_cut_out_edge_mm': round(s[0] - x1, 4),
            'segments_within_web': short, 'opens_into_cut_out_edge_x98': opens,
            'slot_on_board_material': sg.rect_inside_poly(s, k_cut, 0.0) and not sg.inter(s, CUT_OUT),
            'K_connector_on_board_material': sg.rect_inside_poly(new['K_connector'], k_cut, 0.0) and not sg.inter(new['K_connector'], CUT_OUT),
            'K_tail_on_board_material': sg.rect_inside_poly(new['K_tail'], k_cut, 0.0) and not sg.inter(new['K_tail'], CUT_OUT),
            'covered': None}


def build():
    rb = json.loads(REBIND.read_text())
    opts = json.loads((ROOT / 'design/stack/geometry/links/link-options.json').read_text())
    web = lg.val(opts['slot']['web_mm'])
    margin = lg.val(opts['board_edge_margin_mm'])
    ol = outlines()
    old_gate = gate_at(BASE)
    # the rebound gate: the base record with the 13 new rectangle sets (every other link is byte-equal, c6-rebind.json)
    new_gate = json.loads(json.dumps(old_gate))
    for x in new_gate['links']:
        if x['id'] in rb['rebound_links']:
            x['geometry'] = dict(x['geometry'], **{k: rb['rebound_links'][x['id']]['new'][k]
                                                   for k in ('slot', 'front_connector', 'front_tail', 'K_tail', 'K_connector')})
    og = {x['id']: x for x in old_gate['links']}
    ng = {x['id']: x for x in new_gate['links']}
    ids = sorted(rb['rebound_links'])
    r_old, r_new = check4([og[i] for i in ids]), check4([ng[i] for i in ids])
    rows, stops = {}, []
    for lid in ids:
        row = rb['rebound_links'][lid]
        front = row['front_board']
        old, new = row['old'], row['new']
        res = {'old_on_uncut_K': rules(old, front, ol, False, web, margin) if ol['K_uncut'] else None,
               'old_on_cut_K': rules(old, front, ol, True, web, margin),
               'new_on_cut_K': rules(new, front, ol, True, web, margin),
               'overlap_with_other_links_new': overlaps(lid, new, front, new_gate),
               'allocation_old': allocation(og[lid]), 'allocation_new': allocation(ng[lid]),
               'gate_check_4_ratio': {'old': r_old[lid], 'new': r_new[lid]}}
        n = res['new_on_cut_K']
        fails = [k for k in ('slot_web_ok', 'slot_hole_web_ok', 'K_field_margin_ok', 'K_tail_on_K', 'front_field_margin_ok',
                             'front_tail_on_front', 'slot_under_front', 'K_SUP_1_collar_ok') if not n[k]]
        if any(n['cut_out_overlap'].values()):
            fails.append('cut_out_overlap')
        if res['overlap_with_other_links_new']:
            fails.append('overlap_with_other_links')
        if any(res['allocation_new'].values()):
            fails.append('allocation')
        if res['gate_check_4_ratio']['new'] is not None and res['gate_check_4_ratio']['new'] > 1.0:
            fails.append('gate_check_4')
        if lid == NOTCH:
            nt = notch_test(new, ol, web)
            nt['covered'] = (nt['opens_into_cut_out_edge_x98'] and nt['slot_on_board_material'] and
                             nt['K_connector_on_board_material'] and nt['K_tail_on_board_material'])
            res['ds345_notch'] = nt
            if nt['covered']:
                fails = [f for f in fails if f != 'slot_web_ok']
            res['notch_reading'] = ('the slot web to the x 98 cut-out edge is the notch\'s open edge; every other '
                                    'segment keeps the 2.0 mm web' if nt['covered'] else 'not covered by the notch exception')
        if lid == L03:
            res['L03_slot_edge_to_x98_mm'] = n['slot_edge_mm']
            res['L03_reading'] = ('target slot %.2f mm from the x 98 edge, not about 0.75 mm' % n['slot_edge_mm'])
        res['rule_failures_new'] = fails
        if fails:
            stops.append({'link': lid, 'failures': fails})
        rows[lid] = res
    return {'record': 'FA stage 1b step 6: gate rules on the 13 rebound links, old and new (DS-367 (2), DS-368)',
            'status': 'unvalidated draft; courtyard level; nothing adopted; #318 HOLD',
            'base': BASE, 'rules': {'slot_web_mm': web, 'field_margin_mm (board_edge_margin_mm)': margin,
                                     'cut_out': CUT_OUT, 'K_SUP_1': list(K_SUP_1), 'hole_d_mm': HOLE_D,
                                     'p_outline': 'partition.json boards.P (DS-366), fields under 0.5 mm listed'},
            'outlines': {'K_cut': ol['K_cut'], 'supports_cut': ol['supports_cut']},
            'links': rows, 'stops': stops,
            'summary': {'links': len(rows), 'with_rule_failure': len(stops)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text = json.dumps(build(), indent=1, ensure_ascii=False) + '\n'
    if args.check:
        ok = OUT.read_text() == text
        print('rebind-checks.json current' if ok else 'rebind-checks.json is stale')
        return 0 if ok else 1
    OUT.write_text(text)
    rec = json.loads(text)
    print(json.dumps(rec['summary']), json.dumps(rec['stops']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
