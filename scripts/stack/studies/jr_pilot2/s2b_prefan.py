"""JR pilot 2 stage 2b: pre-fan (brief Revision 3, DS-309). Host python with shapely.

Usage: s2b_prefan.py DUMP.json EDGES.json ISLANDS.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json
DUMP: grid_dump.py of the stage 2 board. EDGES: s0_edges.py of that board refilled in memory (complete native
ratsnest edges with their ends). ISLANDS: s2_islands.py of it (the -12V In3.Cu fill after refill).

Set: every SMD pad that is an end of an open edge and touches no track or via (through-hole pads are not in it).
Order: by reference, then pad number. Each pin gets a stub on its face at its class width (Default 0.20, Rails 0.40,
Ground 0.50 mm) from the pad centre to a class via (Default 0.6/0.3, Rails and Ground 0.7/0.3 mm, stage 0 item 3)
whose centre is at most 1.0 mm (ASSUMED) beyond the pad edge along the stub direction. Directions, in this order: the
pad's own axis away from its part, then that axis turned by +90, -90, +45, -45, +135, -135 and 180 degrees; lengths
from the pad edge, nearest first: via radius + 0.05 mm up to 1.0 mm in 0.05 mm steps. The via is on the pin's net,
clear of every via keep-out (the remaining output-protection keep-outs among them), not touching any SMD pad, and not
over an FH12 land row. Targets: a +12V via meets the In4.Cu plane, an AGND via In1.Cu, a -12V via In3.Cu fill only
when its disk lies inside the main fill island (otherwise not placed); +5V and every other net get a stub-end via.
Every clearance carries the M2 margin (+0.01 mm). No force: a pin with no legal site is listed with the reason.
Unvalidated draft tooling.
"""
import json
import math
import re
import sys
from pathlib import Path

from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exact as X  # noqa: E402
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402

TAG = 'jr-pilot2-s2b-prefan'
MAX_MM, STEP = 1.0, 0.05
TURNS = [0, 90, -90, 45, -45, 135, -135, 180]


def klass(net):
    return 'Rails' if net in ('+12V', '-12V', '+5V') else ('Ground' if net == 'AGND' else 'Default')


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def rot(u, deg):
    a = math.radians(deg)
    return (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))


def edge_dist(poly, c, u):
    """Distance from the pad centre to its outline along u."""
    far = (c[0] + u[0] * 20, c[1] + u[1] * 20)
    hit = LineString([c, far]).intersection(poly.exterior)
    pts = [hit] if hit.geom_type == 'Point' else list(getattr(hit, 'geoms', []))
    return max((math.dist(c, (p.x, p.y)) for p in pts if p.geom_type == 'Point'), default=0.0)


def main(dump_p, edges_p, isl_p, st0_p, prop_p, rec_p):
    dump = json.loads(Path(dump_p).read_text())
    edges = json.loads(Path(edges_p).read_text())
    isl = json.loads(Path(isl_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    cls = st0['item3_class_vias']['classes']
    ex = X.Exact(dump, margin=0.01)   # buffered circles sit up to 0.006 mm inside the true arc (as M2)
    ends = set()
    for e in edges['edges']:
        for k in ('a', 'b'):
            if '.' in e[k]['item'] and e[k]['kind'] in ('F', 'B'):
                ends.add(e[k]['item'])
    geo = {}
    for t in dump['tracks']:
        geo.setdefault(t['net'], []).append((LineString([(X.mm(t['a'][0]), X.mm(t['a'][1])), (X.mm(t['b'][0]), X.mm(t['b'][1]))]).buffer(X.mm(t['width']) / 2), {t['layer']}))
    for v in dump['vias']:
        geo.setdefault(v['net'], []).append((Point(X.mm(v['xy'][0]), X.mm(v['xy'][1])).buffer(X.mm(v['diameter']) / 2), set(X.CU)))
    smd = [p for p in ex.pads if p['g'] is not None and not p['d'] and X.face_layers(p)]
    pins = []
    for p in smd:
        name = f"{p['ref']}.{p['pad']}"
        if name not in ends:
            continue
        touch = any(ls & set(p['layers']) and g.intersects(p['g']) for g, ls in geo.get(p['net'], []))
        if not touch:
            pins.append(p)
    pins.sort(key=lambda p: (natural(p['ref']), natural(p['pad'])))
    rows_land = [MultiPoint([q['c'] for q in ex.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15)
                 for r in sorted(ex.by_ref) if X.is_fh12(r)]
    fh12_rows = unary_union(rows_land)
    main_isl = isl['islands'][0] if isl['islands'] else None
    fill = Polygon(main_isl['rings']['outline'], main_isl['rings']['holes']).buffer(0) if main_isl else None
    rows, placed, missed = [], [], []
    for p in pins:
        net = p['net']
        k = klass(net)
        w, vd = cls[k]['track_width_mm'], cls[k]['via_diameter_mm']
        layer = X.face_layers(p)[0]
        u0 = ex.out_axis(p)
        why = {'via keep-out, pad or clearance': 0, 'FH12 land row': 0, '-12V via outside the In3.Cu fill': 0, 'stub at class width': 0}
        got = None
        for turn in TURNS:
            u = rot(u0, turn)
            e0 = edge_dist(p['g'], p['c'], u)
            n = int(round((MAX_MM - (vd / 2 + 0.05)) / STEP))
            for i in range(n + 1):
                d = round(vd / 2 + 0.05 + i * STEP, 4)
                vc = (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))
                disk = Point(vc).buffer(vd / 2)
                if disk.intersects(fh12_rows):
                    why['FH12 land row'] += 1
                    continue
                if net == '-12V' and (fill is None or not fill.contains(disk)):
                    why['-12V via outside the In3.Cu fill'] += 1
                    continue
                if not ex.via_ok(vc, net, vd):
                    why['via keep-out, pad or clearance'] += 1
                    continue
                if not ex.track_ok([p['c'], vc], layer, net, w):
                    why['stub at class width'] += 1
                    continue
                got = (vc, turn, d)
                break
            if got:
                break
        name = f"{p['ref']}.{p['pad']}"
        if got is None:
            missed.append({'pin': name, 'net': net, 'class': k, 'face': layer, 'reason': max(why, key=lambda r: (why[r], r)), 'rejections': why})
            continue
        vc, turn, d = got
        rr = []
        ex.place_track([p['c'], vc], layer, net, w, rr)
        ex.place_via(vc, net, vd, rr)
        for r in rr:
            r['uuid'] = stable_uuid('osc-jack-right', TAG, f'{name}:' + json.dumps(r, sort_keys=True, separators=(',', ':')))
        rows += rr
        target = {'+12V': 'In4.Cu plane', 'AGND': 'In1.Cu plane', '-12V': 'In3.Cu fill'}.get(net, 'stub-end via')
        placed.append({'pin': name, 'net': net, 'class': k, 'face': layer, 'turn_deg': turn, 'via_beyond_pad_edge_mm': d,
                       'via': list(vc), 'width_mm': w, 'via_mm': [vd, cls[k]['via_drill_mm']], 'target': target})
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    rec = {'rule': __doc__.split('\n\n', 2)[2].strip(), 'max_via_beyond_pad_edge_mm': MAX_MM, 'limit': 'ASSUMED', 'turn_order_deg': TURNS,
           'length_step_mm': STEP, 'ratsnest_ends': len(ends), 'set_size': len(pins), 'vias_placed': len(placed), 'pins_not_placed': len(missed),
           'by_target': {t: sum(x['target'] == t for x in placed) for t in sorted({x['target'] for x in placed})},
           'not_placed_by_reason': {r: sum(x['reason'] == r for x in missed) for r in sorted({x['reason'] for x in missed})},
           'placed': placed, 'not_placed': missed, 'segments': sum(r['kind'] == 'segment' for r in rows), 'vias': sum(r['kind'] == 'via' for r in rows)}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print('set', len(pins), 'placed', len(placed), 'not placed', len(missed), rec['not_placed_by_reason'])


if __name__ == '__main__':
    main(*sys.argv[1:7])
