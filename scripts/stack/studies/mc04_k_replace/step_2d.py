"""Run 2d inputs (DS-250, DS-248 step 4): the rotated PD20 cut-out, the hand re-sites of the JL links whose K ends fall in
it (and the L03 cable fix), the moved K-SUP-1 and the provisional power-entry reserve, written to link-resite-run2d.json.

Panel frame throughout. Each re-sited link uses the FH12-N40 geometry of the gate (6.1 x 25.6 mm connector, 20.5 mm
tail, 21.5 x 1.5 mm slot) with its tails on one line (offset 0), the stock 50 mm C26618 cable (the record cable for
40 circuits) and at least the 2.0 mm loop (DS-248 (a)). The search moves the JL connector as little as possible
(member-site class distances first, then displacement, then cable need). Hard rules on JL: inside JL, the connector
body off every through-hole pad (DS-248 (a)), clear of the other JL link sites, supports and fixings by 1.0 mm. On K:
slot, tail and connector plus latch inside K, off the cut-out, clear of the other K reservations, kept locked parts,
collars, fixings and the power-entry reserve by 1.0 mm; the DS-249 10 mm tail zone of the K connector off the cut-out.
Usage (venv python with shapely, repository root): step_2d.py"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import link_check_2c as lc  # noqa: E402
import step_ab as sa  # noqa: E402

GATE = sa.GATE
CUT = (4.0, 8.0, 98.0, 110.5)          # pd20-rotate-study.json a_envelope_and_cut_out.cut_out_panel
OUTLINE = [(98, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292), (4, CUT[3]), (98, CUT[3])]
EDGE, SPACING, LATCH = 0.30, 1.0, GATE['parameters']['latch_margin_mm']
TAIL_ZONE = 10.0                       # DS-249
INS, R, V = 4.0, 2.4, 20.6             # insertion, bend radius, JL rear (-11.6) to K rear (-32.2)
CABLE, LENGTH, MIN_LOOP = 'C26618', 50.0, 2.0
AB_MAX = LENGTH - MIN_LOOP - (2 * INS + V + (math.pi - 4) * R)   # a + b budget
MOVED = ['JL-K-JL-L03', 'JL-K-JL-L04', 'JL-K-JL-L05', 'JL-K-JL-L06', 'JL-K-JL-L07', 'JL-K-JL-L08']
PD20 = [1.0, -1.5, 96.0, 108.5]        # rotated B20 outline (pd20-rotate-study.json)
# provisional power-entry reserve facing the P1 terminal entries (zudo-pd proposal, J6/J7 at panel (89.5, 94.5) and
# (89.5, 81.5), entries toward +x): 10 x 20 mm on both faces along the inner x edge, centred on y 88 (ASSUMED size as H7-Y)
PE = {'id': 'PE-J67', 'size': (10.0, 20.0), 'target_y': 88.0}
K_POLY = Polygon(OUTLINE)
K_IN = K_POLY.buffer(-EDGE, join_style=2)
CUT_POLY = box(*CUT)
JL_IN = box(4, 20, 176.5, 164).buffer(-EDGE, join_style=2)
FH_L, FH_D, TAIL_W, SLOT_W, SLOT_T = 25.6, 6.1, 20.5, 21.5, 1.5


def geom(d, o, a, b):
    """Link rectangles for direction d with the front connector's opening-edge centre at o."""
    parts = {'front_connector': (-FH_D, -FH_L / 2, 0.0, FH_L / 2), 'front_tail': (0.0, -TAIL_W / 2, a - SLOT_T / 2, TAIL_W / 2),
             'front_tail_first': (0.0, -TAIL_W / 2, 4.0, TAIL_W / 2), 'slot': (a - SLOT_T / 2, -SLOT_W / 2, a + SLOT_T / 2, SLOT_W / 2),
             'K_tail': (a + SLOT_T / 2, -TAIL_W / 2, a + b, TAIL_W / 2), 'K_connector': (a + b, -FH_L / 2, a + b + FH_D, FH_L / 2),
             'K_tail_zone': (a + b - TAIL_ZONE, -FH_L / 2, a + b, FH_L / 2)}
    tp = {'+x': lambda u, v: (o[0] + u, o[1] + v), '-x': lambda u, v: (o[0] - u, o[1] + v),
          '+y': lambda u, v: (o[0] + v, o[1] + u), '-y': lambda u, v: (o[0] + v, o[1] - u)}[d]
    out = {}
    for k, (u0, v0, u1, v1) in parts.items():
        p, q = tp(u0, v0), tp(u1, v1)
        out[k] = [round(min(p[0], q[0]), 4), round(min(p[1], q[1]), 4), round(max(p[0], q[0]), 4), round(max(p[1], q[1]), 4)]
    return out


def opening(rect, d):
    c = ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
    return {'+x': (rect[2], c[1]), '-x': (rect[0], c[1]), '+y': (c[0], rect[3]), '-y': (c[0], rect[1])}[d]


def k_res(g):
    kc = g['K_connector']
    return {'B': [box(*g['slot']), box(*g['K_tail']), box(kc[0] - LATCH, kc[1] - LATCH, kc[2] + LATCH, kc[3] + LATCH)], 'F': [box(*g['slot'])]}


def need(a, b):
    return 2 * INS + a + b + V + (math.pi - 4) * R


def main():
    rs2 = json.loads((HERE / 'link-resite-run2.json').read_text())
    fx = sa.fixings()
    others = [l for l in sa.links() if l['id'] not in MOVED]
    kb = {'B': [], 'F': []}
    jb = []
    for l in others:
        r = k_res(l['geometry'])
        for face in 'BF':
            kb[face] += [p.buffer(SPACING, join_style=2) for p in r[face]]
        if l['front_board'] == 'JL':
            jb += [box(*l['geometry'][k]).buffer(SPACING, join_style=2) for k in ('front_connector', 'front_tail')]
    slv = [e for e in rs2['fixings'] if e['id'] == 'SLV-U1'][0]
    for f in fx.values():
        k = slv['new_K'] if f['id'] == 'SLV-U1' else f['K']
        fr = slv['new_K'] if f['id'] == 'SLV-U1' else f['front']
        for face in 'BF':
            kb[face].append(Point(*k).buffer(f['r_K']))
        if f['front_board'] == 'JL':
            jb.append(Point(*fr).buffer(f['r_front']))
    for s in sa.PART['supports']:
        if s['board'] == 'JL':
            jb.append(Point(*s['position_mm']).buffer(s['collar_diameter_mm'] / 2 + SPACING))
    for h in sa.CORE['keepouts']:
        if h['id'] == 'future-rail-and-octave-protection' or h['id'] == 'COLLAR-K-SUP-1':
            continue
        for lay in h['layers']:
            kb['F' if lay == 'F.Cu' else 'B'].append(Polygon(h['polygon']))
    # locked K parts the run 2c candidate kept as fixed hardware
    import k_rows as K
    before = {f['ref']: f for f in json.loads((ROOT / '.circuit-cache/mc04-k-replace/k-before.json').read_text())['footprints']}
    kept = json.loads((ROOT / '.circuit-cache/mc04-k-replace/run2c/fixed/poses.json').read_text())['fixed_locked']
    locked_rects = []
    for ref in kept:
        if ref in before and ref not in K.HAND_FIXED and ref != 'U6101':
            p = K.Part(before[ref])
            r = p.world_rect((p.xy0[0], p.xy0[1], p.a0, p.back), 0.0)
            kb['B' if p.back else 'F'].append(box(*r))
            locked_rects.append(ref)
    # JL through-hole pads (DS-248 (a): the connector body never sits on one)
    jl_obs, _ = lc.obstacles(lc.FRONT['JL'], 'B.Cu')
    th = unary_union([box(*o['rect']) for o in jl_obs if o['kind'] != 'courtyard'])
    th_p = prep(th)

    def k_ok(g, kbu):
        polys = k_res(g)
        if not all(K_IN.contains(p) and not p.intersects(CUT_POLY) for f in 'BF' for p in polys[f]):
            return False
        z = box(*g['K_tail_zone'])
        if z.intersects(CUT_POLY) or not K_POLY.contains(z):
            return False
        return not any(kbu[f].intersects(p) for f in 'BF' for p in polys[f])

    resite = {'status': 'CANDIDATE run 2d inputs (DS-250, DS-248 step 4): hand-sited in the study; links_gate.py not run; nothing adopted; unvalidated draft',
              'order': 'power-entry reserve, then L03 to L08 in order, then SLV-U1 (kept if free) and K-SUP-1',
              'cut_out': list(CUT), 'outline': [list(p) for p in OUTLINE], 'links': [], 'fixings': [], 'power_entry': [],
              'zudo_pd_pin': {'main': 'b74a62922326c434ec29b13ada5c5dcde293e55a', 'branch_claude/project-thread-gmj204': '2920bb1f3a74dc8bb184c5e460e368699b2299d7'},
              'rules': {'cable': f'{CABLE} {LENGTH:g} mm for FH12-N40 (link-gate-options sizes, SOURCED st01h); a + b <= {AB_MAX:.3f} mm for a {MIN_LOOP:g} mm loop',
                        'spacing_mm': SPACING, 'tail_zone_mm': TAIL_ZONE, 'locked_K_parts_kept_clear': len(locked_rects),
                        'jl_body_off_through_hole_pads': True, 'tails_aligned': 'offset 0 by construction (DS-248 (c))'}}
    kbu = {f: unary_union(v) for f, v in kb.items()}
    # power-entry reserve first
    w, h = PE['size']
    for i in range(0, 200):
        hit_ = None
        for t in (PE['target_y'] + i * 0.5, PE['target_y'] - i * 0.5):
            r = box(CUT[2] + EDGE, t - h / 2, CUT[2] + EDGE + w, t + h / 2)
            if K_IN.contains(r) and not r.intersects(CUT_POLY) and not any(kbu[f].intersects(r) for f in 'BF'):
                hit_ = (t, r)
                break
        if hit_:
            break
    t, r = hit_
    rect = [round(v, 3) for v in r.bounds]
    resite['power_entry'].append({'id': PE['id'], 'rect': rect, 'faces': ['F.Cu', 'B.Cu'], 'size_mm': [w, h],
                                  'edge': f'inner x edge of the cut-out (x = {CUT[2]:g})', 'moved_from_target_mm': round(abs(t - PE['target_y']), 2),
                                  'status': 'PROVISIONAL: faces the J6/J7 wire entries of the zudo-pd P1 proposal at panel (89.5, 81.5) and (89.5, 94.5) (pd20-rotate-study.json); zudo-pd is finalising the positions; 10 x 20 mm ASSUMED as H7-Y'})
    resite['power_entry_released'] = [{'id': 'H7-Y', 'rect': rs2['power_entry'][0]['rect'], 'reason': 'J6/J7 turned with PD20 (DS-250); no longer faces either terminal'}]
    for face in 'BF':
        kbu[face] = unary_union([kbu[face], r.buffer(SPACING, join_style=2)])
    jbu = unary_union(jb)

    combos = sorted({(round(6.4 + 0.5 * i, 2), round(6.4 + 0.5 * j, 2)) for i in range(6) for j in range(6)
                     if 12.8 + 0.5 * (i + j) <= AB_MAX + 1e-9}, key=lambda t: t[0] + t[1])
    for lid in MOVED:
        l = [x for x in GATE['links'] if x['id'] == lid][0]
        g0 = l['geometry']
        o0 = opening(g0['front_connector'], l['direction'])
        c0 = ((g0['front_connector'][0] + g0['front_connector'][2]) / 2, (g0['front_connector'][1] + g0['front_connector'][3]) / 2)
        jbp = prep(jbu)
        found, first = [], None
        for rad10 in range(0, 801, 5):
            rad = rad10 / 10.0
            if first is not None and rad > first + 3.0:
                break
            n = max(1, int(round(2 * math.pi * rad / 0.5)))
            pts = [(c0[0], c0[1])] if rad == 0 else [(c0[0] + rad * math.cos(2 * math.pi * k / n), c0[1] + rad * math.sin(2 * math.pi * k / n)) for k in range(n)]
            for cx, cy in pts:
                for d in ('+x', '-x', '+y', '-y'):
                    off = {'+x': (FH_D / 2, 0), '-x': (-FH_D / 2, 0), '+y': (0, FH_D / 2), '-y': (0, -FH_D / 2)}[d]
                    o = (round(cx + off[0], 2), round(cy + off[1], 2))
                    for a, b in combos:
                        g = geom(d, o, a, b)
                        fc, ft = box(*g['front_connector']), box(*g['front_tail'])
                        if not (JL_IN.contains(fc) and JL_IN.contains(ft)) or jbp.intersects(fc) or jbp.intersects(ft) or th_p.intersects(fc):
                            continue
                        if not k_ok(g, kbu):
                            continue
                        mi = sa.member_info(l, ((g['front_connector'][0] + g['front_connector'][2]) / 2, (g['front_connector'][1] + g['front_connector'][3]) / 2))
                        over = sum(1 for m in mi if not m['within'])
                        exc = sum(max(0.0, m['distance_to_front_connector_mm'] - m['tightest_class_limit_mm']) for m in mi)
                        found.append(((over, round(exc, 2), rad, a + b), d, g, a, b, mi))
                        if first is None:
                            first = rad
                        break
        if not found:
            resite['links'].append({'id': lid, 'stop': 'no hand site within 80 mm of the record JL connector'})
            continue
        key, d, g, a, b, mi = min(found, key=lambda t: t[0])
        nd = need(a, b)
        fcen = ((g['front_connector'][0] + g['front_connector'][2]) / 2, (g['front_connector'][1] + g['front_connector'][3]) / 2)
        entry = {'id': lid, 'fallback': 'DS-248 step 4 hand re-site for the DS-250 cut-out', 'direction': d,
                 'geometry': {k: v for k, v in g.items() if k != 'K_tail_zone'}, 'K_tail_zone': g['K_tail_zone'],
                 'a_mm': a, 'b_mm': b, 'front_connector_moved_mm': round(math.dist(fcen, c0), 2),
                 'front_connector_shift_along_long_axis_only': (abs(fcen[0] - c0[0]) < 0.01 or abs(fcen[1] - c0[1]) < 0.01) and d == l['direction'],
                 'cable': CABLE, 'cable_length_mm': LENGTH, 'cable_needed_mm': round(nd, 4), 'loop_mm': round(LENGTH - nd, 4),
                 'tail_offset_mm': 0.0, 'record_direction': l['direction'],
                 'record': {k: g0[k] for k in ('front_connector', 'front_tail', 'slot', 'K_tail', 'K_connector')},
                 'record_cable': l['cable'], 'size': l['size'], 'member_distances': mi,
                 'members_beyond_class_distance': key[0],
                 'over_pd20': lc.hit(g['front_connector'], PD20) or lc.hit(g['front_tail'], PD20),
                 'jl_change': 'PROPOSAL only: FH12 link connector on JL rear face; no JL file written; jacks, pots and toggles unmoved',
                 'candidates_considered': len(found)}
        if lid == 'JL-K-JL-L03':
            entry['ds248_c'] = ('31 circuits needed (16 signals) do not fit a 26-circuit connector, so L03 keeps FH12-N40 with the '
                                '50 mm C26618 (the run 2 site paired it with the 26-circuit C32128, a cable mismatch)')
        if lid in ('JL-K-JL-L07', 'JL-K-JL-L08'):
            entry['ds248_c'] = 'tails on one line (offset 0) and cable need under 48 mm, no fold'
        resite['links'].append(entry)
        r = k_res(g)
        for face in 'BF':
            kbu[face] = unary_union([kbu[face]] + [p.buffer(SPACING, join_style=2) for p in r[face]])
        jbu = unary_union([jbu] + [box(*g[k]).buffer(SPACING, join_style=2) for k in ('front_connector', 'front_tail')])

    # SLV-U1: run 2 site kept if still free
    c = Point(*slv['new_K']).buffer(slv['r_K'])
    slv_free = K_IN.contains(c) and not c.intersects(CUT_POLY) and not any(kbu[f].intersects(c) for f in 'BF') and not jbu.intersects(Point(*slv['new_K']).buffer(slv['r_front']))
    resite['fixings'].append(dict(slv, run2_site_kept=slv_free))
    for face in 'BF':
        kbu[face] = unary_union([kbu[face], c.buffer(SPACING)])
    ks2 = [e for e in rs2['fixings'] if e['id'] == 'K-SUP-1'][0]

    def sup_ok(x, y):
        q = box(x - 1.6, y - 1.6, x + 1.6, y + 1.6)
        return K_POLY.buffer(-0.9, join_style=2).contains(q) and not q.intersects(CUT_POLY) and not any(kbu[f].intersects(q) for f in 'BF')
    n = 400
    best = None
    for _, i, j in sorted(((i * i + j * j), i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= n * n):
        x, y = ks2['new'][0] + i * 0.5, ks2['new'][1] + j * 0.5
        if sup_ok(x, y):
            best = (round(math.hypot(x - ks2['new'][0], y - ks2['new'][1]), 4), x, y)
            break
    dmv, x, y = best
    resite['fixings'].append({'id': 'K-SUP-1', 'record': ks2['record'], 'run2': ks2['new'], 'new': [x, y], 'moved_from_run2_mm': dmv,
                              'moved_from_record_mm': round(math.dist((x, y), ks2['record']), 4), 'hole_mm': 2.2,
                              'collar_mm': [x - 1.6, y - 1.6, x + 1.6, y + 1.6],
                              'note': 'run 2 site (25.5, 107.5) lies in the strip K loses (y 105 to 110.5); nearest spot with the 3.2 mm collar 0.9 mm inside the edge, off the cut-out and clear of every reservation'})
    resite['pd20_fixing'] = 'none reserved on K (owner choice pending; case floor recommended)'
    (HERE / 'link-resite-run2d.json').write_text(json.dumps(resite, indent=1) + '\n')
    for e in resite['links']:
        print(e['id'], e.get('stop') or (e['direction'], e['front_connector_moved_mm'], e['cable_needed_mm'], e['loop_mm'], e['members_beyond_class_distance'], e['over_pd20'], e['geometry']['K_connector']))
    print(resite['power_entry'], resite['fixings'][1])


if __name__ == '__main__':
    main()
