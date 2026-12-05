"""Run 2e inputs (DS-256, DS-248 step 4, DS-249): hand re-sites of the JL links that meet the cut-out's new strip
(x 4 to 98, y 110.5 to 118.5), of any run 2d link site that meets PE-J67 at its DS-256 position, and of K-SUP-1, written to link-resite-run2e.json, then the fill per face after them.

Same rules and search as step_2d.py (FH12-N40, 50 mm C26618, a + b within the 2.0 mm loop budget, tails on one line,
JL connector off every JL through-hole pad and 1.0 mm clear of JL link sites, supports and fixings; on K the slot, tail
and connector with latch inside K, off the cut-out and 1.0 mm clear of every K reservation, kept locked part, fixing
and the power-entry reserve; the 10 mm K tail zone off the cut-out). Every other link keeps its run 2d site (the run 2d
re-sites of L03, L05, L06 and L08 included); PE-J67 is fixed by DS-256 at y 86 to 106 and SLV-U1 stays. The search
starts from each link's record JL connector, as in run 2d. K-SUP-1 goes to the nearest free spot from its run 2d site.
A link with no hand site is a STOP (DS-256). Usage (venv python with shapely, repository root): step_2e.py WORK_DIR"""
import json
import math
import os
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
os.environ['KR_RUN2E'] = '1'
os.environ['KR_RUN2D'] = '1'
import link_check_2c as lc  # noqa: E402
import step_2d as s2  # noqa: E402
import step_ab as sa  # noqa: E402

CUT = (4.0, 8.0, 98.0, 118.5)          # DS-256
OUTLINE = [(98, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292), (4, CUT[3]), (98, CUT[3])]
PD20 = [1.0, 6.5, 96.0, 116.5]         # DS-256: rotated B20 outline
STRIP_LINKS = ['JL-K-JL-L04', 'JL-K-JL-L07']  # run2e-step1.json: the links that meet the new strip
PE_RECT = None    # PE-J67 at y 86 to 106 (DS-256); set in main()
MOVED = list(STRIP_LINKS)   # main() adds every run 2d link whose K reservations meet PE-J67 plus the 1.0 mm spacing
s2.CUT, s2.OUTLINE, s2.PD20 = CUT, OUTLINE, PD20
s2.K_POLY = Polygon(OUTLINE)
s2.K_IN = s2.K_POLY.buffer(-s2.EDGE, join_style=2)
s2.CUT_POLY = box(*CUT)


def main(work):
    import k_rows as K
    rd = json.loads((HERE / 'link-resite-run2d.json').read_text())
    rd_links = {e['id']: e for e in rd['links']}
    fx = sa.fixings()
    pe0 = rd['power_entry'][0]['rect']
    per0 = box(pe0[0], pe0[1] + 8.0, pe0[2], pe0[3] + 8.0)
    pe_conflicts = []
    for l in sa.links():
        if l['id'] in MOVED:
            continue
        g = rd_links[l['id']]['geometry'] if l['id'] in rd_links else l['geometry']
        r = s2.k_res(g)
        hits = sorted({f for f in 'BF' for q in r[f] if q.buffer(s2.SPACING, join_style=2).intersects(per0)})
        if hits:
            pe_conflicts.append({'id': l['id'], 'faces': hits, 'reason': 'its run 2d K site meets PE-J67 at y 86 to 106 (DS-256) within the 1.0 mm spacing'})
            MOVED.append(l['id'])
    kb = {'B': [], 'F': []}
    jb = []
    for l in sa.links():
        if l['id'] in MOVED:
            continue
        g = rd_links[l['id']]['geometry'] if l['id'] in rd_links else l['geometry']
        r = s2.k_res(g)
        for face in 'BF':
            kb[face] += [p.buffer(s2.SPACING, join_style=2) for p in r[face]]
        if l['front_board'] == 'JL':
            jb += [box(*g[k]).buffer(s2.SPACING, join_style=2) for k in ('front_connector', 'front_tail')]
    slv = [e for e in rd['fixings'] if e['id'] == 'SLV-U1'][0]
    for f in fx.values():
        k = slv['new_K'] if f['id'] == 'SLV-U1' else f['K']
        fr = slv['new_K'] if f['id'] == 'SLV-U1' else f['front']
        if f['id'] == 'K-SUP-1':
            continue
        for face in 'BF':
            kb[face].append(Point(*k).buffer(f['r_K']))
        if f['front_board'] == 'JL':
            jb.append(Point(*fr).buffer(f['r_front']))
    for s in sa.PART['supports']:
        if s['board'] == 'JL':
            jb.append(Point(*s['position_mm']).buffer(s['collar_diameter_mm'] / 2 + s2.SPACING))
    for h in sa.CORE['keepouts']:
        if h['id'] in ('future-rail-and-octave-protection', 'COLLAR-K-SUP-1'):
            continue
        for lay in h['layers']:
            kb['F' if lay == 'F.Cu' else 'B'].append(Polygon(h['polygon']))
    before = {f['ref']: f for f in json.loads((ROOT / '.circuit-cache/mc04-k-replace/k-before.json').read_text())['footprints']}
    kept = json.loads((ROOT / '.circuit-cache/mc04-k-replace/run2c/fixed/poses.json').read_text())['fixed_locked']
    nlocked = 0
    for ref in kept:
        if ref in before and ref not in K.HAND_FIXED and ref != 'U6101':
            p = K.Part(before[ref])
            r = p.world_rect((p.xy0[0], p.xy0[1], p.a0, p.back), 0.0)
            kb['B' if p.back else 'F'].append(box(*r))
            nlocked += 1
    # PE-J67 fixed by DS-256 (run 2d site moved 8 mm down with B20)
    pe = json.loads(json.dumps(rd['power_entry'][0]))
    pe['rect'] = [pe['rect'][0], pe['rect'][1] + 8.0, pe['rect'][2], pe['rect'][3] + 8.0]
    # DS-264 (5): the only J6/J7 reading is their B20 position through the turn (J7 (81, -4) -> panel (90, 87.5); J6 candidate
    # (94, -4) -> panel (90, 100.5), OPEN under DS-263)
    pe['status'] = ('PROVISIONAL (DS-256, DS-264): at y 86 to 106 with B20; 10 x 20 mm ASSUMED; faces the J7 wire entry at panel '
                    '(90, 87.5) and the candidate J6 at panel (90, 100.5), which is OPEN (DS-263)')
    per = box(*pe['rect'])
    pe_ok = s2.K_IN.contains(per) and not per.intersects(s2.CUT_POLY)
    kbu = {f: unary_union(v) for f, v in kb.items()}
    pe['clear_of_other_reservations'] = not any(kbu[f].intersects(per) for f in 'BF')
    for face in 'BF':
        kbu[face] = unary_union([kbu[face], per.buffer(s2.SPACING, join_style=2)])
    jl_obs, _ = lc.obstacles(lc.FRONT['JL'], 'B.Cu')
    th_p = prep(unary_union([box(*o['rect']) for o in jl_obs if o['kind'] != 'courtyard']))
    jbu = unary_union(jb)

    def k_ok(g):
        polys = s2.k_res(g)
        if not all(s2.K_IN.contains(p) and not p.intersects(s2.CUT_POLY) for f in 'BF' for p in polys[f]):
            return False
        z = box(*g['K_tail_zone'])
        if z.intersects(s2.CUT_POLY) or not s2.K_POLY.contains(z):
            return False
        return not any(kbu[f].intersects(p) for f in 'BF' for p in polys[f])

    combos = sorted({(round(6.4 + 0.5 * i, 2), round(6.4 + 0.5 * j, 2)) for i in range(6) for j in range(6)
                     if 12.8 + 0.5 * (i + j) <= s2.AB_MAX + 1e-9}, key=lambda t: t[0] + t[1])
    new_links = {}
    for lid in MOVED:
        l = [x for x in sa.GATE['links'] if x['id'] == lid][0]
        g0 = l['geometry']
        c0 = ((g0['front_connector'][0] + g0['front_connector'][2]) / 2, (g0['front_connector'][1] + g0['front_connector'][3]) / 2)
        jbp = prep(jbu)
        found, first = [], None
        for rad10 in range(0, 801, 5):
            rad = rad10 / 10.0
            if first is not None and rad > first + 3.0:
                break
            n = max(1, int(round(2 * math.pi * rad / 0.5)))
            pts = [c0] if rad == 0 else [(c0[0] + rad * math.cos(2 * math.pi * k / n), c0[1] + rad * math.sin(2 * math.pi * k / n)) for k in range(n)]
            for cx, cy in pts:
                for d in ('+x', '-x', '+y', '-y'):
                    off = {'+x': (s2.FH_D / 2, 0), '-x': (-s2.FH_D / 2, 0), '+y': (0, s2.FH_D / 2), '-y': (0, -s2.FH_D / 2)}[d]
                    o = (round(cx + off[0], 2), round(cy + off[1], 2))
                    for a, b in combos:
                        g = s2.geom(d, o, a, b)
                        fc, ft = box(*g['front_connector']), box(*g['front_tail'])
                        if not (s2.JL_IN.contains(fc) and s2.JL_IN.contains(ft)) or jbp.intersects(fc) or jbp.intersects(ft) or th_p.intersects(fc):
                            continue
                        if not k_ok(g):
                            continue
                        fcc = ((g['front_connector'][0] + g['front_connector'][2]) / 2, (g['front_connector'][1] + g['front_connector'][3]) / 2)
                        mi = sa.member_info(l, fcc)
                        over = sum(1 for m in mi if not m['within'])
                        exc = sum(max(0.0, m['distance_to_front_connector_mm'] - m['tightest_class_limit_mm']) for m in mi)
                        found.append(((over, round(exc, 2), rad, a + b), d, g, a, b, mi))
                        if first is None:
                            first = rad
                        break
        if not found:
            new_links[lid] = {'id': lid, 'stop': 'STOP (DS-256): no hand site within 80 mm of the record JL connector'}
            continue
        key, d, g, a, b, mi = min(found, key=lambda t: t[0])
        nd = s2.need(a, b)
        fcen = ((g['front_connector'][0] + g['front_connector'][2]) / 2, (g['front_connector'][1] + g['front_connector'][3]) / 2)
        prev = rd_links.get(lid)
        pcen = None
        if prev:
            pf = prev['geometry']['front_connector']
            pcen = ((pf[0] + pf[2]) / 2, (pf[1] + pf[3]) / 2)
        new_links[lid] = {'id': lid, 'fallback': 'DS-248 step 4 hand re-site for the DS-256 cut-out', 'direction': d,
                          'geometry': {k: v for k, v in g.items() if k != 'K_tail_zone'}, 'K_tail_zone': g['K_tail_zone'],
                          'a_mm': a, 'b_mm': b, 'front_connector_moved_mm': round(math.dist(fcen, c0), 2),
                          'front_connector_moved_from_run2d_mm': round(math.dist(fcen, pcen), 2) if pcen else None,
                          'front_connector_shift_along_long_axis_only': (abs(fcen[0] - c0[0]) < 0.01 or abs(fcen[1] - c0[1]) < 0.01) and d == l['direction'],
                          'cable': s2.CABLE, 'cable_length_mm': s2.LENGTH, 'cable_needed_mm': round(nd, 4), 'loop_mm': round(s2.LENGTH - nd, 4),
                          'tail_offset_mm': 0.0, 'record_direction': l['direction'],
                          'record': {k: g0[k] for k in ('front_connector', 'front_tail', 'slot', 'K_tail', 'K_connector')},
                          'run2d': prev['geometry'] if prev else None, 'record_cable': l['cable'], 'size': l['size'], 'member_distances': mi,
                          'members_beyond_class_distance': key[0],
                          'over_pd20': lc.hit(g['front_connector'], PD20) or lc.hit(g['front_tail'], PD20),
                          'jl_change': 'PROPOSAL only: FH12 link connector on JL rear face; no JL file written; jacks, pots and toggles unmoved',
                          'candidates_considered': len(found)}
        r = s2.k_res(g)
        for face in 'BF':
            kbu[face] = unary_union([kbu[face]] + [p.buffer(s2.SPACING, join_style=2) for p in r[face]])
        jbu = unary_union([jbu] + [box(*g[k]).buffer(s2.SPACING, join_style=2) for k in ('front_connector', 'front_tail')])
    for face in 'BF':
        kbu[face] = unary_union([kbu[face], Point(*slv['new_K']).buffer(slv['r_K']).buffer(s2.SPACING)])
    ks = [e for e in rd['fixings'] if e['id'] == 'K-SUP-1'][0]

    def sup_ok(x, y):
        q = box(x - 1.6, y - 1.6, x + 1.6, y + 1.6)
        return s2.K_POLY.buffer(-0.9, join_style=2).contains(q) and not q.intersects(s2.CUT_POLY) and not any(kbu[f].intersects(q) for f in 'BF')
    n = 400
    best = None
    for _, i, j in sorted(((i * i + j * j), i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= n * n):
        x, y = ks['new'][0] + i * 0.5, ks['new'][1] + j * 0.5
        if sup_ok(x, y):
            best = (round(math.hypot(x - ks['new'][0], y - ks['new'][1]), 4), x, y)
            break
    dmv, x, y = best
    ksup = {'id': 'K-SUP-1', 'record': ks['record'], 'run2': ks['run2'], 'run2d': ks['new'], 'new': [x, y], 'moved_from_run2d_mm': dmv,
            'moved_from_record_mm': round(math.dist((x, y), ks['record']), 4), 'hole_mm': 2.2,
            'collar_mm': [x - 1.6, y - 1.6, x + 1.6, y + 1.6],
            'note': 'run 2d site (15.5, 113.0) lies in the strip the DS-256 cut-out takes (y 110.5 to 118.5); nearest spot with the 3.2 mm collar 0.9 mm inside the edge, off the cut-out and clear of every reservation'}
    out = json.loads(json.dumps(rd))
    names = ', '.join(m.replace('JL-K-JL-', '') for m in MOVED)
    out['status'] = (f'CANDIDATE run 2e inputs (DS-256, DS-248 step 4): run 2d re-site record with {names} and K-SUP-1 hand-sited again '
                     'for the DS-256 cut-out and power entry; links_gate.py not run; nothing adopted; unvalidated draft')
    out['order'] = f'PE-J67 fixed (DS-256), then {names} in order, then SLV-U1 (kept) and K-SUP-1; every other link at its run 2d site'
    out['cut_out'] = list(CUT)
    out['outline'] = [list(p) for p in OUTLINE]
    out['links'] = [new_links.get(e['id'], e) for e in rd['links']] + [v for k, v in new_links.items() if k not in rd_links]
    out['fixings'] = [ksup if e['id'] == 'K-SUP-1' else e for e in rd['fixings']]
    out['power_entry'] = [pe]
    out['run2e'] = {'decision': 'DS-256', 'resited': MOVED + ['K-SUP-1'], 'strip_links': STRIP_LINKS, 'power_entry_conflicts': pe_conflicts,
                    'pd20_outline_panel': PD20, 'locked_K_parts_kept_clear': nlocked,
                    'power_entry_inside_K_off_cut_out': pe_ok}
    (HERE / 'link-resite-run2e.json').write_text(json.dumps(out, indent=1) + '\n')
    stops = [v for v in new_links.values() if 'stop' in v]
    for v in new_links.values():
        print(v['id'], v.get('stop') or (v['direction'], v['front_connector_moved_mm'], v['front_connector_moved_from_run2d_mm'], v['cable_needed_mm'],
                                          v['loop_mm'], v['members_beyond_class_distance'], v['over_pd20'], v['geometry']['K_connector']))
    print(ksup, pe['rect'], pe['clear_of_other_reservations'], pe_ok)
    if stops:
        raise SystemExit('STOP: a link with no hand site')
    import step_2e_area as A
    A.measure(Path(work), 'after-resites')


if __name__ == '__main__':
    main(sys.argv[1])
