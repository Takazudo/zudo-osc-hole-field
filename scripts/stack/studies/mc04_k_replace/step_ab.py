"""Steps A and B of the K re-placement brief: the PD20 cut-out, pd20-requirements.json, and the hand
re-siting of the four JL links, SLV-U1, K-SUP-1 and the two H7 power-entry sites (link-resite.json).

Panel frame throughout (board frame minus (100, 50)). Writes into this study directory only.
"""
import json
import math
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
PART = json.loads((ROOT / 'design/partition/partition.json').read_text())
CORE = json.loads((ROOT / 'design/boards/osc-core.json').read_text())

import os
# Run 2 input change (coordinator, 2026-11-30): B20 is 110 x 95 mm (y -10 to 85) at zudo-pd b74a6292 and the
# flush-base support of zudo-pd 3c08a805 keeps the envelope at the board in y, so the upper edge (panel y = 93 - (-10)
# = 103) plus the 2 mm margin puts the cut-out's far edge at y = 105. KR_RUN2 selects it; run 1 is unchanged.
RUN2 = bool(os.environ.get('KR_RUN2'))
CUT = (4.0, 8.0, 116.0, 105.0 if RUN2 else 98.0)
SUFFIX = '-run2' if RUN2 else ''
OUTLINE = [(116, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292), (4, CUT[3]), (116, CUT[3])]
EDGE = 0.30
LATCH = GATE['parameters']['latch_margin_mm']
MOVED = ['JL-K-JL-L05', 'JL-K-JL-L06', 'JL-K-JL-L07', 'JL-K-JL-L08']
if RUN2:
    # the grown cut-out also takes the K end of L03 (slot and connector at y 98.2 to 125.8)
    MOVED = ['JL-K-JL-L03'] + MOVED
JL_OUTLINE = box(4, 20, 176.5, 164)
K_POLY = Polygon(OUTLINE)
K_INNER = K_POLY.buffer(-EDGE, join_style=2)
CUT_POLY = box(*CUT)
SPACING = 1.0  # ASSUMED gap kept between a re-sited link and any other reservation


def links():
    return [l for l in GATE['links'] if l.get('placed')]


def k_res(g):
    """K-side reservations of a link: rear face slot, tail, connector grown by the latch margin; front slot."""
    kc = g['K_connector']
    return {'B': [box(*g['slot']), box(*g['K_tail']),
                  box(kc[0] - LATCH, kc[1] - LATCH, kc[2] + LATCH, kc[3] + LATCH)],
            'F': [box(*g['slot'])]}


def template(lid='JL-K-JL-L05'):
    g = [l for l in GATE['links'] if l['id'] == lid][0]['geometry']
    cx, cy = (g['slot'][0] + g['slot'][2]) / 2, (g['slot'][1] + g['slot'][3]) / 2
    keys = ('front_connector', 'front_tail', 'front_tail_first', 'slot', 'K_tail', 'K_connector')
    return {k: [g[k][0] - cx, g[k][1] - cy, g[k][2] - cx, g[k][3] - cy] for k in keys}


def place_template(t, d, cx, cy):
    def tp(u, v):
        return {'+x': (u, v), '-x': (-u, v), '+y': (v, u), '-y': (v, -u)}[d]
    out = {}
    for k, r in t.items():
        pts = [tp(r[0], r[1]), tp(r[2], r[3])]
        xs, ys = [p[0] + cx for p in pts], [p[1] + cy for p in pts]
        out[k] = [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)]
    return out


def fixings():
    return {f['id']: f for f in GATE['fixings']['keepouts']}


def member_info(l, fcc):
    msites = {c['id'].rsplit('-', 1)[0]: c['center_mm'] for c in PART['connectors'] if c['board'] == l['front_board']}
    classes = {}
    for s in GATE['signals']['classes']:
        if s['site'] in l['members']:
            classes.setdefault(s['site'], set()).add(s['class'])
    out = []
    for m in l['members']:
        if m in msites:
            dd = math.hypot(msites[m][0] - fcc[0], msites[m][1] - fcc[1])
            lim = min(GATE['ways_out']['limits_mm'][c] for c in classes.get(m, {'LOGIC'}))
            out.append({'member': m, 'site_xy': msites[m], 'distance_to_front_connector_mm': round(dd, 2),
                        'tightest_class_limit_mm': lim, 'classes': sorted(classes.get(m, [])), 'within': dd <= lim})
    return out


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def main():
    fx = fixings()
    others = [l for l in links() if l['id'] not in MOVED]
    k_block = {'B': [], 'F': []}
    jl_block = []
    for l in others:
        r = k_res(l['geometry'])
        for face in 'BF':
            k_block[face] += [p.buffer(SPACING, join_style=2) for p in r[face]]
        if l['front_board'] == 'JL':
            jl_block += [box(*l['geometry'][k]).buffer(SPACING, join_style=2) for k in ('front_connector', 'front_tail')]
    for f in fx.values():
        if f['id'] == 'SLV-U1':
            continue
        for face in 'BF':
            k_block[face].append(Point(*f['K']).buffer(f['r_K']))
        if f['front_board'] == 'JL':
            jl_block.append(Point(*f['front']).buffer(f['r_front']))
    for s in PART['supports']:
        if s['board'] == 'JL':
            jl_block.append(Point(*s['position_mm']).buffer(s['collar_diameter_mm'] / 2))
    for h in CORE['keepouts']:
        if h['id'].startswith('COLLAR-K-SUP') and h['id'] != 'COLLAR-K-SUP-1':
            for face in 'BF':
                k_block[face].append(Polygon(h['polygon']))
    kb = {face: unary_union(v) for face, v in k_block.items()}
    jb = unary_union(jl_block)
    jl_in = JL_OUTLINE.buffer(-EDGE, join_style=2)
    resite = {'order': 'H7 sites first (hard constraint H7), then the four links ((a) then (b)), then SLV-U1 and K-SUP-1',
              'links': [], 'fixings': [], 'power_entry': []}

    def k_free(rects_by_face):
        return (all(K_INNER.contains(p) and not p.intersects(CUT_POLY) for f in 'BF' for p in rects_by_face[f])
                and not any(p.intersects(kb[f]) for f in 'BF' for p in rects_by_face[f]))

    # H7 first: 20 x 10 mm on both faces, touching the 0.3 mm band of each inner edge, long side along the edge
    # run 2: J6/J7 are proposed on B20's upper edge (zudo-pd 3c08a805, J7 and J6 courtyards B20 x 76.97 to 101.43, so
    # panel x 77.97 to 102.43): one H7 site on the inner y edge, centred on them; the x-edge site is released
    sites = ((('H7-Y', (20.0, 10.0), 90.2),) if RUN2 else (('H7-Y', (20.0, 10.0), 57.0), ('H7-X', (10.0, 20.0), 50.5)))
    for name, (w, h), target in sites:
        best = None
        for i in range(0, 400):
            for t in (target + i * 0.5, target - i * 0.5):
                if name == 'H7-Y':
                    x, y = t, CUT[3] + EDGE + h / 2
                    ok_edge = CUT[0] + EDGE <= x - w / 2 and x + w / 2 <= CUT[2] - EDGE
                else:
                    x, y = CUT[2] + EDGE + w / 2, t
                    ok_edge = CUT[1] + EDGE <= y - h / 2 and y + h / 2 <= CUT[3] - EDGE
                r = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                if ok_edge and k_free({'B': [r], 'F': [r]}):
                    best = (abs(t - target), x, y)
                    break
            if best:
                break
        _, x, y = best
        rect = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]
        resite['power_entry'].append({'id': name, 'rect': rect, 'faces': ['F.Cu', 'B.Cu'], 'size_mm': [w, h],
                                      'edge': f'inner y edge (y = {CUT[3]:g})' if name == 'H7-Y' else 'inner x edge (x = 116)',
                                      'status': 'ASSUMED 20 x 10 mm; reserved until zudo-pd chooses P1; the unused one is released at adoption'})
        for face in 'BF':
            kb[face] = unary_union([kb[face], box(*rect).buffer(SPACING)])

    tpl = template()
    cands = sorted(((ix * ix + iy * iy), ix, iy) for ix in range(-90, 91) for iy in range(-90, 91) if ix * ix + iy * iy <= 8100)
    for lid in MOVED:
        l = [x for x in GATE['links'] if x['id'] == lid][0]
        g = l['geometry']
        # (a): JL connector fixed; the K end slides along d (front tail lengthened) until it is free, within 50 or 60 mm
        a = {'tried': True, 'cable_needed_on_record_mm': l['cable_needed_mm']}
        found = None
        for k in range(0, 2 * 61):
            shift = k * 0.5
            need = l['cable_needed_mm'] + shift
            if need > 60.0:
                break
            gg = {key: list(g[key]) for key in ('front_connector', 'slot', 'K_tail', 'K_connector')}
            for key in ('slot', 'K_tail', 'K_connector'):
                gg[key] = [gg[key][0] + shift, gg[key][1], gg[key][2] + shift, gg[key][3]]
            gg['front_tail'] = [g['front_tail'][0], g['front_tail'][1], g['front_tail'][2] + shift, g['front_tail'][3]]
            if k_free(k_res(gg)) and not box(*gg['front_tail']).intersects(jb):
                found = (shift, need, gg)
                break
        min_shift = CUT[2] + EDGE - g['slot'][0]
        a['shift_to_leave_cut_out_mm'] = round(min_shift, 2)
        a['cable_needed_at_that_shift_mm'] = round(l['cable_needed_mm'] + min_shift, 2)
        if found:
            shift, need, gg = found
            cable, length = ('C26618', 50.0) if need <= 50.0 else ('C32128', 60.0)
            a['verdict'] = 'reaches'
            entry = {'id': lid, 'fallback': '(a) K site within the cable, JL connector fixed', 'direction': l['direction'],
                     'geometry': gg, 'front_connector_moved_mm': 0.0, 'cable': cable, 'cable_length_mm': length,
                     'cable_needed_mm': round(need, 4), 'loop_mm': round(length - need, 4)}
        else:
            reach60 = l['cable_needed_mm'] + min_shift <= 60.0
            a['verdict'] = ('the cable would reach (60 mm) but the K end collides with a reservation placed before it (H7 or another link)'
                            if reach60 else 'does not reach within 60 mm')
            old = g['front_connector']
            ocx, ocy = centre(old)
            best = None
            for _, ix, iy in cands:
                disp = math.hypot(ix, iy)
                if best is not None and best[0][0] == 0 and disp > best[0][2]:
                    break
                for d in ('+x', '+y', '-x', '-y'):
                    g0 = place_template(tpl, d, 0.0, 0.0)['front_connector']
                    cx, cy = ocx + ix - (g0[0] + g0[2]) / 2, ocy + iy - (g0[1] + g0[3]) / 2
                    gg = place_template(tpl, d, cx, cy)
                    if not k_free(k_res(gg)):
                        continue
                    jl = [box(*gg[k]) for k in ('front_connector', 'front_tail')]
                    if not all(jl_in.contains(p) for p in jl) or any(p.intersects(jb) for p in jl):
                        continue
                    mi = member_info(l, centre(gg['front_connector']))
                    over = sum(1 for m in mi if not m['within'])
                    excess = sum(max(0.0, m['distance_to_front_connector_mm'] - m['tightest_class_limit_mm']) for m in mi)
                    key = (over, round(excess, 2), disp)
                    if best is None or key < best[0]:
                        best = (key, d, gg)
            key, d, gg = best
            entry = {'id': lid, 'fallback': '(b) proposed JL connector site beside the cut-out inner edge, K site opposite',
                     'direction': d, 'geometry': gg, 'front_connector_moved_mm': round(key[2], 2),
                     'cable': 'C26618', 'cable_length_mm': 50.0, 'cable_needed_mm': 39.3398, 'loop_mm': 10.6602,
                     'site_choice': 'fewest member sites beyond their class distance, then least excess, then least JL connector move (1 mm grid, 90 mm radius)',
                     'jl_change': 'PROPOSAL only: FH12 link connector on JL rear face; no JL file written; no lock hardware moves',
                     'jl_rear_parts_under_new_front_connector_and_tail': 'NOT RUN (JL rear-face displacement belongs to the JL change, out of scope)'}
        entry['record_direction'] = l['direction']
        entry['record'] = {k: g[k] for k in ('front_connector', 'front_tail', 'slot', 'K_tail', 'K_connector')}
        entry['size'] = l['size']
        entry['step_a'] = a
        entry['member_distances'] = member_info(l, centre(entry['geometry']['front_connector']))
        resite['links'].append(entry)
        gg = entry['geometry']
        r = k_res(gg)
        for face in 'BF':
            kb[face] = unary_union([kb[face]] + [p.buffer(SPACING, join_style=2) for p in r[face]])
        jb = unary_union([jb] + [box(*gg[k]).buffer(SPACING, join_style=2) for k in ('front_connector', 'front_tail') if k in gg])

    def nearest_free(x0, y0, test, step=0.5, rmax=200):
        n = int(rmax / step)
        pts = sorted(((i * i + j * j), i, j) for i in range(-n, n + 1) for j in range(-n, n + 1))
        for _, i, j in pts:
            x, y = x0 + i * step, y0 + j * step
            if test(x, y):
                return (round(math.hypot(x - x0, y - y0), 4), x, y)
        return None

    slv = fx['SLV-U1']

    def slv_ok(x, y):
        c = Point(x, y).buffer(slv['r_K'])
        cf = Point(x, y).buffer(slv['r_front'])
        return (K_INNER.contains(c) and not c.intersects(CUT_POLY) and not any(c.intersects(kb[f]) for f in 'BF')
                and jl_in.contains(cf) and not cf.intersects(jb))
    d, x, y = nearest_free(74.0, 28.0, slv_ok)
    resite['fixings'].append({'id': 'SLV-U1', 'record_K': slv['K'], 'new_K': [x, y], 'moved_mm': d,
                              'r_K': slv['r_K'], 'r_front': slv['r_front'], 'boards': slv['boards'],
                              'note': 'sleeve between K and JL: the site must lie under JL as well'})
    for face in 'BF':
        kb[face] = unary_union([kb[face], Point(x, y).buffer(slv['r_K'] + SPACING)])

    def sup_ok(x, y):
        c = box(x - 1.6, y - 1.6, x + 1.6, y + 1.6)
        return K_POLY.buffer(-0.9, join_style=2).contains(c) and not c.intersects(CUT_POLY) and not any(c.intersects(kb[f]) for f in 'BF')
    d, x, y = nearest_free(6.5, 10.5, sup_ok)
    resite['fixings'].append({'id': 'K-SUP-1', 'record': [6.5, 10.5], 'new': [x, y], 'moved_mm': d,
                              'hole_mm': 2.2, 'collar_mm': [x - 1.6, y - 1.6, x + 1.6, y + 1.6],
                              'note': 'collar 3.2 mm square as COLLAR-K-SUP-1, 0.9 mm from the edge as on record'})
    a_check = {e['id']: e['step_a'] for e in resite['links']}
    resite['step_a_check'] = a_check
    resite['spacing_mm'] = SPACING
    resite['status'] = 'CANDIDATE, hand-sited in the study; links_gate.py not run; nothing adopted; unvalidated draft'
    if RUN2:
        resite['power_entry_released'] = [{'id': 'H7-X', 'reason': 'J6/J7 proposed on the B20 upper edge (zudo-pd 3c08a805); coordinator input 2026-11-30'}]
        resite['cut_out'] = list(CUT)
        resite['zudo_pd_pin'] = {'main': 'b74a62922326c434ec29b13ada5c5dcde293e55a', 'proposal': '3c08a805bee2990d8d0c7c4df8843e093a17e521'}
    (HERE / f'link-resite{SUFFIX}.json').write_text(json.dumps(resite, indent=1) + '\n')

    req = {
        'status': 'REQUIREMENTS handed to zudo-pd under DS-240 and DS-241; NOT ESTABLISHED until zudo-pd records them at a new pinned commit; no PD20 file is changed by this task',
        'zudo_pd_commit': '3a55b4c551e111c0c2e73751cf2c2cce0603164d',
        'requirements': [
            {'id': 'P1', 'requirement': 'J6 and J7 leave the USB edge (B20 x = 0). They go to one of the two B20 edges that face K in this mounting, zudo-pd\'s choice: the y = 0 edge (pogo row and L1, L3, L7 are there today) or the x = 110 edge. Wire entries face outward.',
             'resolves': 'conflict 2; H7 follows the choice',
             'general_supply': 'the screw terminals stay, with the same four rails and labels on both faces; a bench user wires them from a long edge, away from the USB cable',
             'panel_frame_today': {'J6_origin': [8.0, 45.0], 'J7_origin': [8.0, 32.0], 'B20_y0_edge_panel_y': 93.0, 'B20_x110_edge_panel_x': 111.0}},
            {'id': 'P2', 'requirement': 'No leg base or board edge stands further out than the receptacle\'s opening; the two wall-side leg holes move inboard or P\'s overhang grows by at least 2.5 mm.',
             'resolves': 'conflict 3', 'general_supply': 'a receptacle that is the outermost point also suits any other case wall, and changes nothing on a bench. Preferred: one leg or bracket set with a standalone mount and a wall mount, as an added printed part, so the board need not differ',
             'figures': {'leg_base_overhang_mm': 3.0, 'P_overhang_mm': 0.5, 'opening_behind_wall_mm': 2.5}},
            {'id': 'P3', 'requirement': 'Envelope with leg bases no larger than 118 x 93 mm, and inside x <= 118.7, y <= 96.2 when set at the wall.',
             'resolves': 'finding 1; L02, L03', 'general_supply': 'today\'s 116 x 91 mm already meets it; it is an upper bound, so the standalone board need not shrink or change shape'},
            {'id': 'P4', 'requirement': 'Stated maximum height on B20\'s back face (screw heads, through-hole tails).',
             'resolves': 'finding 6', 'general_supply': 'a figure in PD20\'s mechanical record, useful to any enclosure; no part changes for it',
             'today': 'NOT ON RECORD at the pinned commit'},
            {'id': 'P5', 'requirement': 'J10 and J11 (Eurorack headers) are not used by this project; whether they stay is zudo-pd\'s choice.',
             'resolves': 'outline room', 'general_supply': 'they stay for the general product unless zudo-pd decides otherwise; this project asks only that they be left unused'},
        ],
        'k_is_placed_against': 'the P3 envelope (cut-out x 4 to 116, y 8 to 98 in the panel frame)',
    }
    if RUN2:
        req['zudo_pd_commit'] = 'b74a62922326c434ec29b13ada5c5dcde293e55a'
        req['zudo_pd_proposal_commit'] = '3c08a805bee2990d8d0c7c4df8843e093a17e521 (branch claude/project-thread-gmj204; proposal, not adopted)'
        req['status'] = ('REQUIREMENTS as in run 1; zudo-pd answered with a proposal at 3c08a805 that is not adopted there, so all '
                         'items stay NOT ESTABLISHED; K is placed against that proposal')
        req['zudo_pd_state'] = {
            'B20_outline': '110 x 95 mm, B20 y -10 to 85 (Edge.Cuts of boards/board-b20-draft/board-b20-draft.kicad_pcb at b74a6292)',
            'panel_frame': 'panel x = B20 x + 1, panel y = 93 - B20 y; the upper edge (y = -10) is at panel y 103',
            'P1': 'proposed: J6/J7 on the upper edge (y = -10), centres (96.0, -3.5) and (83.0, -3.5), wire entries toward -y, i.e. toward K',
            'P2': 'proposed: flush-base corner support; envelope 110.5 x 95 mm, receptacle 0.5 mm proud',
            'P3': 'NOT MET by the 110 x 95 mm board (2 mm over in y); owner decision between the projects',
            'P4': '6.35 mm nominal rear height with the PD20 cooler, proposed recorded maximum 6.6 mm',
            'P5': 'J10/J11 stay'}
        req['k_is_placed_against'] = ('the flush-base envelope of 3c08a805: cut-out x 4 to 116, y 8 to 105 in the panel frame '
                                      '(upper edge 103 plus the 2 mm margin); x kept at 116 although 111 + 2 = 113 would do')
        req['compromise_depth_under_JL'] = ('about 2.45 mm under JL with the PD20 cooler plate fitted (coordinator figure from '
                                            '3c08a805), against the 8.8 mm of the brief; K placement unchanged by it')
    (HERE / f'pd20-requirements{SUFFIX}.json').write_text(json.dumps(req, indent=1) + '\n')
    print(json.dumps({'links': [(r['id'], r['fallback'][:3], r['direction'], r['geometry']['slot'], r['front_connector_moved_mm'], r['cable'], r['loop_mm'],
                                 [m['within'] for m in r['member_distances']]) for r in resite['links']],
                      'fixings': resite['fixings'], 'power': resite['power_entry'], 'a': a_check}, indent=0))


if __name__ == '__main__':
    main()
