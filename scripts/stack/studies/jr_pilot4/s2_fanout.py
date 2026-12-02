"""JR pilot 3 stage 2 class 6: fan-out part by part (brief Revision 1, DS-312). Host python with shapely.

Usage: s2_fanout.py DUMP.json STAGE0.json ISLANDS.json OUT_PROPOSAL.json OUT_RECORD.json
ISLANDS: s2_islands.py of the current board (the -12V In3.Cu fill after a refill; its largest island is the main fill).

Parts in the board definition's regions file order (a footprint belongs to the instance named in its schematic sheet
file, pilot 2 stage 0 item 4), then by reference; parts in no region last. For each part, every SMD pin that still ends
an open edge is handled, by pad number, before the next part. Open edges: a minimum spanning tree over each net's
islands (s2_local.mst_ends), computed once at the start of the class. A pin still ends one when its pad touches no
track or via of its net (a +12V, -12V or AGND pin: when its island holds no via and no plated hole yet).
  +12V, -12V, AGND pin: a stub at class width (Rails 0.40, Ground 0.50 mm) and a class via (0.7/0.3 mm) to In4.Cu, the
    In3.Cu fill or In1.Cu; a -12V via whose disk is not inside the main fill island is not placed. One per island.
  any other pin: a stub at class width (Default 0.20 mm) and a stub-end via (0.6/0.3 mm).
Search (the stage 2b legality of jr_pilot2/s2b_prefan.py): directions in the order 0, +90, -90, +45, -45, +135, -135
and 180 degrees from the pad's own axis away from its part; a one-pad part has no such axis and tries eight absolute
directions at 45 degree steps from +x (0, 45, ..., 315 degrees, y down). Via-centre distance beyond the pad edge from
the via radius + 0.05 mm in 0.05 mm steps; the reach is tried at 1.0, then 2.0, then 3.0 mm (ASSUMED), each reach only
beyond the last. The via is clear of every via keep-out (the remaining output-protection keep-outs among them), pad,
hole and the outline, touches no SMD pad and misses every FH12 land row; the stub passes the track check on the pad's
face. Every clearance adds 0.01 mm. A rail stub keeps clear of inverting-node copper in plan view outside the rail pads'
own area grown by 0.25 mm. A via in the pad only for TP990013, TP990015 and TP990017 (load_terminal_transfer, #38; NOT
RUN #65), when no site is found within 3.0 mm. A pin with no site is listed with the reason and its reach; it is not
forced. Unvalidated draft tooling.
"""
import json
import math
import re
import sys
import time
from pathlib import Path

from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402
import s2_exact as X  # noqa: E402
import s2_route as R  # noqa: E402
from s2_local import mst_ends  # noqa: E402

MARGIN = 0.01
STEP = 0.05
REACHES = (1.0, 2.0, 3.0)
TURNS = [0, 90, -90, 45, -45, 135, -135, 180]
ONE_PAD_DIRS = [0, 45, 90, 135, 180, 225, 270, 315]
RAIL = {'+12V': ('Rails', S.P12_TARGET), '-12V': ('Rails', S.M12_TARGET), 'AGND': ('Ground', 'In1.Cu plane')}
TP_VIA_IN_PAD = ('TP990013', 'TP990015', 'TP990017')
REASONS = ('via keep-out, pad or clearance', 'FH12 land row', f'-12V via outside the {S.M12_TARGET}', 'stub at class width',
           'rail stub over inverting-node copper')


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def rot(u, deg):
    a = math.radians(deg)
    return (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))


def edge_dist(poly, c, u):
    far = (c[0] + u[0] * 20, c[1] + u[1] * 20)
    hit = LineString([c, far]).intersection(poly.exterior)
    pts = [hit] if hit.geom_type == 'Point' else list(getattr(hit, 'geoms', []))
    return max((math.dist(c, (p.x, p.y)) for p in pts if p.geom_type == 'Point'), default=0.0)


def main(dump_p, st0_p, isl_p, prop_p, rec_p):
    t0 = time.process_time()
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    isl = json.loads(Path(isl_p).read_text())
    cls = st0['item3_class_vias']['classes']
    ex = X.Exact(dump, margin=MARGIN)
    by = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
          **{v['uuid']: ('via', v) for v in dump['vias']}}
    ends = set()
    for net in sorted(dump['islands']):
        for d, n, ua, ub in mst_ends(dump, by, net):
            ends |= {u for u in (ua, ub) if by[u][0] == 'pad'}
    rows_land = [MultiPoint([q['c'] for q in ex.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15) for r in sorted(ex.by_ref) if X.is_fh12(r)]
    fh12_rows = unary_union(rows_land)
    main_isl = isl['islands'][0] if isl['islands'] else None
    fill = Polygon(main_isl['rings']['outline'], main_isl['rings']['holes']).buffer(0) if main_isl else None
    nodes = R.node_copper(dump, st0)
    node_tree = STRtree([n['g'] for n in nodes]) if nodes else None
    zone = R.rail_pad_zone(dump, ('+12V', '-12V', '+5V', 'AGND'))
    inst = [r['instance'] for r in st0['item4_regions']['instances_in_file_order']]
    rank = {b: k for k, b in enumerate(inst)}
    sheets = st0['footprint_sheets']
    of = {}
    for ref, sf in sheets.items():
        m = [i for i in inst if re.search(rf'_{re.escape(i)}_JR(-p\d+)?\.kicad_sch$', Path(sf).name)]
        of[ref] = m[0] if len(m) == 1 else None
    island_of = {}
    for net, groups in dump['islands'].items():
        for i, g in enumerate(groups):
            for u in g:
                island_of[u] = (net, i)
    served = set()
    for net, groups in dump['islands'].items():
        if net in RAIL:
            for i, g in enumerate(groups):
                if any(by[u][0] == 'via' or (by[u][0] == 'pad' and by[u][1]['drill'] and not by[u][1]['npth']) for u in g):
                    served.add((net, i))
    geo = {}
    for t in dump['tracks']:
        geo.setdefault(t['net'], []).append((LineString([(X.mm(t['a'][0]), X.mm(t['a'][1])), (X.mm(t['b'][0]), X.mm(t['b'][1]))]).buffer(X.mm(t['width']) / 2), {t['layer']}))
    for v in dump['vias']:
        geo.setdefault(v['net'], []).append((Point(X.mm(v['xy'][0]), X.mm(v['xy'][1])).buffer(X.mm(v['diameter']) / 2), set(X.CU)))
    pins = [p for p in ex.pads if p['uuid'] in ends and p['g'] is not None and not p['d'] and len(X.face_layers(p)) == 1
            and not (X.is_fh12(p['ref']) and p['pad'].isdigit())]
    parts = sorted({p['ref'] for p in pins}, key=lambda r: (rank.get(of.get(r), len(inst)), natural(r)))
    by_part = {}
    for p in pins:
        by_part.setdefault(p['ref'], []).append(p)
    rows, recs = [], []

    def rail_stub_ok(a, b, w):
        if node_tree is None:
            return True
        g = LineString([(X.nm(a[0]), X.nm(a[1])), (X.nm(b[0]), X.nm(b[1]))]).buffer(X.nm(w) / 2, quad_segs=4)
        for k in node_tree.query(g):
            ov = g.intersection(nodes[k]['g'])
            if not ov.is_empty and ov.area >= 1e4 and ov.difference(zone).area >= 1e4:
                return False
        return True

    for ref in parts:
        one_pad = len(ex.by_ref[ref]) == 1
        for p in sorted(by_part[ref], key=lambda q: natural(q['pad'])):
            name = f"{ref}.{p['pad']}"
            net = p['net']
            rail = net in RAIL
            k = RAIL[net][0] if rail else 'Default'
            w, vd, dr = cls[k]['track_width_mm'], cls[k]['via_diameter_mm'], cls[k]['via_drill_mm']
            layer = X.face_layers(p)[0]
            row = {'part': ref, 'pin': name, 'net': net, 'class': k, 'face': layer, 'region': of.get(ref) or 'no region', 'one_pad_part': one_pad}
            if rail:
                isl_key = island_of.get(p['uuid'], (net, None))
                if isl_key[1] is not None and isl_key in served:
                    row.update({'skipped': 'its island already holds a via or plated hole'})
                    recs.append(row)
                    continue
            elif any(ls & set(p['layers']) and g.intersects(p['g']) for g, ls in geo.get(net, [])):
                row.update({'skipped': 'the pad already touches a track or via of its net'})
                recs.append(row)
                continue
            dirs = ([(rot((1.0, 0.0), a), a) for a in ONE_PAD_DIRS] if one_pad else
                    [(rot(ex.out_axis(p), t), t) for t in TURNS])
            why = dict.fromkeys(REASONS, 0)
            got, lo = None, 0.0
            for reach in REACHES:
                for u, turn in dirs:
                    e0 = edge_dist(p['g'], p['c'], u)
                    n = int(round((reach - (vd / 2 + 0.05)) / STEP))
                    for i in range(n + 1):
                        d = round(vd / 2 + 0.05 + i * STEP, 4)
                        if d <= lo + 1e-9:
                            continue
                        vc = (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))
                        disk = Point(vc).buffer(vd / 2)
                        if disk.intersects(fh12_rows):
                            why['FH12 land row'] += 1
                            continue
                        if net == '-12V' and (fill is None or not fill.contains(disk)):
                            why[f'-12V via outside the {S.M12_TARGET}'] += 1
                            continue
                        if not ex.via_ok(vc, net, vd):
                            why['via keep-out, pad or clearance'] += 1
                            continue
                        if not ex.track_ok([p['c'], vc], layer, net, w):
                            why['stub at class width'] += 1
                            continue
                        if rail and not rail_stub_ok(p['c'], vc, w):
                            why['rail stub over inverting-node copper'] += 1
                            continue
                        got = (vc, turn, d, reach, 'stub')
                        break
                    if got:
                        break
                if got:
                    break
                lo = reach
            if got is None and ref in TP_VIA_IN_PAD:
                for vc in [p['c']] + X.via_sites(p['c'], 2.0):
                    if p['g'].contains(Point(vc).buffer(vd / 2)) and ex.via_ok(vc, net, vd, in_pad=p):
                        got = (vc, None, 0.0, None, 'via in the pad')
                        break
            if got is None:
                row.update({'sited': False, 'reach_mm': REACHES[-1], 'reason': max(why, key=lambda r: (why[r], r)), 'rejections': why})
                recs.append(row)
                continue
            vc, turn, d, reach, how = got
            rr = []
            if how == 'stub':
                ex.place_track([p['c'], vc], layer, net, w, rr)
            ex.place_via(vc, net, vd, rr)
            for r_ in rr:
                if r_['kind'] == 'via':
                    r_['diameter_nm'], r_['drill_nm'] = X.nm(vd), X.nm(dr)
            R.with_uuids(rr, f'jr-pilot3-s2-fanout:{name}')
            rows += rr
            if rail and isl_key[1] is not None:
                served.add(isl_key)
            row.update({'sited': True, 'how': how, 'reach_mm': reach, 'turn_deg': turn, 'via_beyond_pad_edge_mm': d, 'via': list(vc),
                        'width_mm': w, 'via_mm': [vd, dr], 'target': RAIL[net][1] if rail else 'stub-end via'})
            recs.append(row)
    seen = set()
    for x in rows:
        assert x['uuid'] not in seen
        seen.add(x['uuid'])
        if x['kind'] == 'segment':
            assert x['layer'] in ('F.Cu', 'B.Cu') and x['width_nm'] >= 200000, x
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    handled = [x for x in recs if 'skipped' not in x]
    sited = [x for x in handled if x['sited']]
    miss = [x for x in handled if not x['sited']]
    sec = round(time.process_time() - t0, 3)
    rec = {'class': 'fanout', 'order': 6, 'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip(),
           'reaches_mm': list(REACHES), 'limit': 'ASSUMED', 'pins_at_open_edge_ends': len(pins), 'parts': len(parts),
           'connections': len(handled), 'completed': len(sited), 'open_by_cause': {'no via site': len(miss)},
           'skipped': {s: sum(x.get('skipped') == s for x in recs) for s in sorted({x['skipped'] for x in recs if 'skipped' in x})},
           'sited_by_reach': {str(r): sum(x['reach_mm'] == r for x in sited) for r in REACHES},
           'sited_cumulative': {str(r): sum(1 for x in sited if x['reach_mm'] is not None and x['reach_mm'] <= r) for r in REACHES},
           'via_in_pad': [x['pin'] for x in sited if x['how'] == 'via in the pad'],
           'one_pad_parts': {'pins': sum(x['one_pad_part'] for x in handled), 'sited': sum(x['one_pad_part'] for x in sited)},
           'by_target': {t: sum(x['target'] == t for x in sited) for t in sorted({x['target'] for x in sited})},
           'not_sited_by_reason': {r: sum(x['reason'] == r for x in miss) for r in sorted({x['reason'] for x in miss})},
           'rail_pins_no_site': [x['pin'] for x in miss if x['net'] in RAIL],
           'process_sec': sec, 'segments': sum(x['kind'] == 'segment' for x in rows), 'vias': sum(x['kind'] == 'via' for x in rows),
           'pins': recs}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('class', 'connections', 'completed', 'sited_cumulative', 'not_sited_by_reason', 'skipped', 'process_sec')}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
