"""JR pilot 6 stage 2 class 6: pilot 5's fan-out with the rail and ground ladder (DS-315), plus the neck-down term for signal
pins (brief Revision 1, DS-317). Host python with shapely.

Usage: s2_fanout.py DUMP.json STAGE0.json ISLANDS.json OUT_PROPOSAL.json OUT_RECORD.json
ISLANDS: s2_islands.py of the current board (the -12V In3.Cu fill after a refill, its largest island the main fill; the
AGND surface fill islands on F.Cu and B.Cu). The proposals of classes 1 to 5 are read from OUT_PROPOSAL's folder, only
to name the copper in the cause record.

As pilot 4 (scripts/stack/studies/jr_pilot4/s2_fanout.py at ac4c326b) except class 6 for a +12V, -12V or AGND pin.
Parts in the board definition's regions file order, then by reference; parts in no region last. For each part, every SMD
pin that still ends an open edge is handled, by pad number, before the next part. Open edges: a minimum spanning tree
over each net's islands (s2_local.mst_ends), computed once at the start of the class.
A signal pin: pilot 4's stub at class width (Default 0.20 mm) and a stub-end via (0.6/0.3 mm), unchanged; skipped when
its pad already touches a track or via of its net.
A +12V, -12V or AGND pin is skipped when its island already holds a via or plated hole; islands are the dump's, united
by every rung c join of this class. Otherwise the rungs are tried in order and the first legal one is kept:
  a  class stub: pilot 4's stub at class width (Rails 0.40, Ground 0.50 mm) to a class via (0.7/0.3 mm), reach 1.0,
     then 2.0, then 3.0 mm; a -12V via whose disk is not inside the main In3.Cu fill island (6L) is not placed; the
     via in the pad of TP990013, TP990015 and TP990017 as pilot 4.
  b  necked stub: as wide as the pad measured across the stub's direction, capped at class width and never under
     0.20 mm; it leaves the pad centre along the pad's long axis away from the part's centre (a one-pad part: both ends
     of its long axis), straight, at most 1.5 mm long from the pad centre (ASSUMED), and ends in the class via or in a
     second segment at class width to a class via (directions as rung a around the neck, without 180 degrees); the via
     centre lies within the reach of rung a (1.0, 2.0, 3.0 mm from where the neck leaves the pad). Per reach: a via at
     the neck end, necks from the pad edge + 0.05 mm in 0.05 mm steps; then a second segment from the first legal neck
     end and every 0.25 mm beyond it, its via in 0.05 mm steps. A pad at its part's centre has no away direction and no
     neck.
  c  same-face join: a track at the rung a width, then the rung b width, from the pad centre, at most 1.5 mm long, to
     copper of the same net on the pin's face not yet in the pin's island: a track, a via, another pad of the net, or
     (AGND) the surface fill on that face as filled after the previous class. No via is added. Targets already
     connected come first, then by length. On 6L the In3.Cu -12V fill is not on a face and does not count.
  d  exposed pad (stage 0 list: TMUX7412FRRPR pad 17): one class via inside the pad, its disk at least 0.25 mm inside
     the pad edge, nearest the pad centre first. No other pad gets a via in the pad.
A rung c pin counts as sited only when, at the end of the class, the island it joined holds a via or plated hole (or is
an AGND surface fill island holding an AGND via or plated hole); otherwise it is listed as joined, not connected.
Clearance: every test adds 0.01 mm (pilot 4), except the sides of a straight stub collinear with its pad and no wider
than it (rung b neck, rung c join), tested with no added margin; their end cap keeps the 0.01 mm margin. A rail stub,
neck, second segment or join keeps clear of inverting-node copper in plan view outside the rail pads' own area grown by
0.25 mm, as pilot 4. A pin with no legal rung is listed with its rung failure counts and its cause: the obstacles of
pilot 4's 3.0 mm ring at the time the pin is handled, by the relief analysis's cause script (fanout_trace.ring and
cause_rows, with relief_geom.LEx kept in step with every item placed here).
JR pilot 6 neck-down term (DS-317): a signal pin whose pad intersects one of the board's 44 neck-down areas on its face and
that rung a left without a site is searched again with the same reaches, directions and via tests, the stub 0.15 mm wide
and lying wholly inside the area, held 0.15 mm (+0.01 mm) from other Default-class copper, 0.20 mm from an FH12 land and at
the net-class clearance from Rails and Ground copper (the rule file's "neck-down clearance" and "neck-down track width");
the via keeps every pilot 5 test. Unvalidated draft tooling.
"""
import json
import math
import re
import sys
import time
from pathlib import Path

from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402
import s2_exact as X  # noqa: E402
import s2_route as R  # noqa: E402
import s2_local as L  # noqa: E402
from s2_local import mst_ends  # noqa: E402
import relief_geom as G  # noqa: E402
import fanout_trace as FT  # noqa: E402

MARGIN = 0.01
STEP = 0.05
REACHES = (1.0, 2.0, 3.0)
TURNS = [0, 90, -90, 45, -45, 135, -135, 180]
ONE_PAD_DIRS = [0, 45, 90, 135, 180, 225, 270, 315]
RAIL = {'+12V': ('Rails', S.P12_TARGET), '-12V': ('Rails', S.M12_TARGET), 'AGND': ('Ground', 'In1.Cu plane')}
TP_VIA_IN_PAD = ('TP990013', 'TP990015', 'TP990017')
INPAD = __import__('os').environ.get('JRD_INPAD') == '1'  # DS-341: in-pad rung last for a Default signal pin
INPAD_VIA = (0.6, 0.3)   # DS-341: one standard via, hole wholly inside the pin's own pad (ASSUMED term)
REASONS = ('via keep-out, pad or clearance', 'FH12 land row', f'-12V via outside the {S.M12_TARGET}', 'stub at class width',
           'rail stub over inverting-node copper')
NECK_MIN, NECK_MAX, JOIN_MAX, EP_INSET = 0.20, 1.5, 1.5, 0.25   # brief Revision 1; NECK_MAX and JOIN_MAX ASSUMED
SECOND_EVERY = 0.25   # second-segment starts along the neck (this study's search step)
FILL_TILE = 5.0   # the surface fill is cut into 5 mm tiles for the rung c search (no change to its shape)
B_REASONS = ('no neck: the pad reaches past 1.5 mm', "no neck: the pad sits at its part's centre (no away direction)", 'neck sides', 'neck end cap', 'neck over inverting-node copper',
             'via at the neck end', 'second segment', 'via after the second segment')
C_REASONS = ('no same-net copper within 1.5 mm', 'join track', 'join over inverting-node copper')


def _lock_refs():
    out = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('ref', 'reference', 'refdes') and isinstance(v, str):
                    out.add(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads((Path(__file__).resolve().parents[4] / 'design/grid/placements.lock.json').read_text()))
    return out


LOCK_REFS = _lock_refs()   # DS-341: no in-pad via on locked hardware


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


def long_axis(g):
    r = g.minimum_rotated_rectangle
    xs = list(r.exterior.coords)
    e1 = (xs[1][0] - xs[0][0], xs[1][1] - xs[0][1])
    e2 = (xs[2][0] - xs[1][0], xs[2][1] - xs[1][1])
    e = e1 if math.hypot(*e1) >= math.hypot(*e2) else e2
    n = math.hypot(*e) or 1.0
    return (e[0] / n, e[1] / n)


def width_across(g, u):
    n = (-u[1], u[0])
    pr = [x * n[0] + y * n[1] for x, y in g.exterior.coords]
    return max(pr) - min(pr)


def collinear(u, v):
    return abs(u[0] * v[1] - u[1] * v[0]) < 1e-9 and u[0] * v[0] + u[1] * v[1] > 0


def along_edge(g, u):
    """u parallel to an edge of the pad's minimum rotated rectangle (its long axis or the other)."""
    a = long_axis(g)
    return abs(a[0] * u[1] - a[1] * u[0]) < 1e-6 or abs(a[0] * u[0] + a[1] * u[1]) < 1e-6


class UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            lo, hi = sorted((ra, rb), key=repr)
            self.p[hi] = lo
        return self.find(a)


def main(dump_p, st0_p, isl_p, prop_p, rec_p):
    t0 = time.process_time()
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    isl = json.loads(Path(isl_p).read_text())
    cls = st0['item3_class_vias']['classes']
    exposed = {e['pad'] for e in st0['exposed_pads']['pads']}
    ex = X.Exact(dump, margin=MARGIN)
    labels = FT.labels_of(Path(prop_p).parent)
    lex = G.LEx(X, dump, MARGIN, labels)
    by = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
          **{v['uuid']: ('via', v) for v in dump['vias']}}
    ends = set()
    for net in sorted(dump['islands']):
        for d, n, ua, ub in mst_ends(dump, by, net):
            ends |= {u for u in (ua, ub) if by[u][0] == 'pad'}
    fh12_by = {r: MultiPoint([q['c'] for q in ex.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15)
               for r in sorted(ex.by_ref) if X.is_fh12(r)}
    fh12_rows = unary_union([fh12_by[r] for r in sorted(fh12_by)])
    main_isl = isl['islands'][0] if isl['islands'] else None
    fill = Polygon(main_isl['rings']['outline'], main_isl['rings']['holes']).buffer(0) if main_isl else None
    neck_on = {}
    for k in dump['keepouts']:
        if k.get('name') == X.NECK_NAME and len(k['poly']) >= 3:
            for ly in k['layers']:
                neck_on.setdefault(ly, []).append(Polygon([(X.mm(x), X.mm(y)) for x, y in k['poly']]).buffer(0))
    neck_on = {ly: unary_union(gs) for ly, gs in neck_on.items()}
    nodes = R.node_copper(dump, st0)
    node_tree = STRtree([n['g'] for n in nodes]) if nodes else None
    zone = R.rail_pad_zone(dump, ('+12V', '-12V', '+5V', 'AGND'))
    me = sys.modules[__name__]
    cctx = type('CauseCtx', (), {})()
    cctx.M, cctx.fh12_by, cctx.fh12_rows, cctx.fill = (me, X, R, L, S, G), fh12_by, fh12_rows, fill
    cctx.nodes, cctx.node_tree, cctx.zone = nodes, node_tree, zone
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
    uf = UF()
    served = set()
    for net, groups in dump['islands'].items():
        if net in RAIL:
            for i, g in enumerate(groups):
                if any(by[u][0] == 'via' or (by[u][0] == 'pad' and by[u][1]['drill'] and not by[u][1]['npth']) for u in g):
                    served.add(uf.find(('island', net, i)))

    def node_of(u, net):
        k = island_of.get(u)
        return ('island',) + k if k else ('item', net, u)

    def is_served(n):
        return uf.find(n) in served

    def serve(n):
        served.add(uf.find(n))

    def join(a, b):
        sa, sb = is_served(a), is_served(b)
        r = uf.union(a, b)
        if sa or sb:
            served.add(r)

    # rung c targets: same-net copper per (net, face layer)
    targets = {}

    def add_target(net, layer, kind, ident, g, node):
        targets.setdefault((net, layer), []).append({'kind': kind, 'id': ident, 'g': g, 'node': node, 'b': g.bounds})

    for p in ex.pads:
        if p['net'] in RAIL and p['g'] is not None:
            for ly in X.face_layers(p):
                gi = p['g'].buffer(-0.02)
                add_target(p['net'], ly, 'pad', f"{p['ref']}.{p['pad']}", gi if not gi.is_empty else Point(p['c']), node_of(p['uuid'], p['net']))
    for t in dump['tracks']:
        if t['net'] in RAIL and t['layer'] in ('F.Cu', 'B.Cu'):
            add_target(t['net'], t['layer'], 'track', t['uuid'], LineString([(X.mm(t['a'][0]), X.mm(t['a'][1])), (X.mm(t['b'][0]), X.mm(t['b'][1]))]),
                       node_of(t['uuid'], t['net']))
    for v in dump['vias']:
        if v['net'] in RAIL:
            for ly in ('F.Cu', 'B.Cu'):
                add_target(v['net'], ly, 'via', v['uuid'], Point(X.mm(v['xy'][0]), X.mm(v['xy'][1])).buffer(max(X.mm(v['diameter']) / 2 - 0.05, 0.05)),
                           node_of(v['uuid'], v['net']))
    for k, s in enumerate(isl.get('surface', [])):
        g = Polygon(s['rings']['outline'], s['rings']['holes']).buffer(0)
        if g.is_empty:
            continue
        n = ('fill', s['layer'], k)
        if s['agnd_vias_or_plated_holes_inside']:
            serve(n)
        x0, y0, x1, y1 = g.bounds
        for i in range(int(math.floor(x0 / FILL_TILE)), int(math.floor(x1 / FILL_TILE)) + 1):
            for j in range(int(math.floor(y0 / FILL_TILE)), int(math.floor(y1 / FILL_TILE)) + 1):
                # tiles overlap by 0.1 mm so the 0.05 mm inset of the fill is never cut at a tile seam
                tb = box(i * FILL_TILE - 0.1, j * FILL_TILE - 0.1, (i + 1) * FILL_TILE + 0.1, (j + 1) * FILL_TILE + 0.1)
                piece = g.intersection(tb).buffer(-0.05).intersection(box(i * FILL_TILE, j * FILL_TILE, (i + 1) * FILL_TILE, (j + 1) * FILL_TILE))
                if not piece.is_empty:
                    add_target('AGND', s['layer'], 'surface fill', f"{s['zone']} island {k} ({s['area_mm2']} mm2)", piece, n)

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
    lex_by_ref = lex.by_ref
    cause_sec = 0.0

    def rail_stub_ok(a, b, w):
        if node_tree is None:
            return True
        g = LineString([(X.nm(a[0]), X.nm(a[1])), (X.nm(b[0]), X.nm(b[1]))]).buffer(X.nm(w) / 2, quad_segs=4)
        for k in node_tree.query(g):
            ov = g.intersection(nodes[k]['g'])
            if not ov.is_empty and ov.area >= 1e4 and ov.difference(zone).area >= 1e4:
                return False
        return True

    def track_exact(pts, layer, net, w):
        """Sides with no added margin (straight, collinear with the pad, no wider), end cap with the 0.01 mm margin."""
        ex.margin = X.DEFAULT_MARGIN
        try:
            ok = ex.track_ok(pts, layer, net, w)
        finally:
            ex.margin = MARGIN
        return ok and ex.track_ok([pts[-1]], layer, net, w)

    def via_site_ok(vc, net, vd):
        disk = Point(vc).buffer(vd / 2)
        if disk.intersects(fh12_rows):
            return 'FH12 land row'
        if net == '-12V' and (fill is None or not fill.contains(disk)):
            return f'-12V via outside the {S.M12_TARGET}'
        if not ex.via_ok(vc, net, vd):
            return 'via keep-out, pad or clearance'
        return None

    def place(name, net, layer, segs, via, vd, dr, node):
        """segs: [(pts, width)], via: centre or None. Placed in Exact and in the cause view LEx; rail copper becomes a
        rung c target of its pin's island."""
        if net in RAIL:
            for pts, w in segs:
                add_target(net, layer, 'track', f'class 6 {name}', LineString(pts), node)
            if via is not None:
                for ly in ('F.Cu', 'B.Cu'):
                    add_target(net, ly, 'via', f'class 6 {name}', Point(via).buffer(vd / 2 - 0.05), node)
        rr = []
        lab = f'class 6 fanout of {name}'
        for pts, w in segs:
            ex.place_track(pts, layer, net, w, rr)
            lex.place_track(pts, layer, net, w, [], lab)
        if via is not None:
            ex.place_via(via, net, vd, rr)
            lex.place_via(via, net, vd, dr, [], lab)
        for r_ in rr:
            if r_['kind'] == 'via':
                r_['diameter_nm'], r_['drill_nm'] = X.nm(vd), X.nm(dr)
        R.with_uuids(rr, f'jr-pilot3-s2-fanout:{name}')
        rows.extend(rr)
        return rr

    def rung_a(p, net, rail, w, vd, layer, one_pad, why, neck=None):
        dirs = ([(rot((1.0, 0.0), a), a) for a in ONE_PAD_DIRS] if one_pad else [(rot(ex.out_axis(p), t), t) for t in TURNS])
        lo = 0.0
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
                    if neck is not None and not neck.contains(LineString([p['c'], vc])):
                        why['stub at class width'] += 1
                        continue
                    if not ex.track_ok([p['c'], vc], layer, net, w, neck=neck is not None):
                        why['stub at class width'] += 1
                        continue
                    if rail and not rail_stub_ok(p['c'], vc, w):
                        why['rail stub over inverting-node copper'] += 1
                        continue
                    return (vc, turn, d, reach)
            lo = reach
        return None

    def away_axis(p):
        """pilot 4's out_axis, or None for a pad within 0.01 mm of the centre of its part's other pads (an exposed pad):
        away from the part's centre has no direction there (out_axis would normalise rounding noise)."""
        others = [q['c'] for q in ex.by_ref[p['ref']] if q is not p]
        cx, cy = sum(o[0] for o in others) / len(others), sum(o[1] for o in others) / len(others)
        return None if math.hypot(p['c'][0] - cx, p['c'][1] - cy) < 0.01 else ex.out_axis(p)

    def rung_b(p, net, w, vd, layer, one_pad, whyb):
        c = p['c']
        axes = [away_axis(p) or (0.0, 0.0)] if not one_pad else [long_axis(p['g']), tuple(-x for x in long_axis(p['g']))]
        plans = []
        for u in axes:
            if math.hypot(*u) < 1e-9:
                whyb['no neck: the pad sits at its part\'s centre (no away direction)'] += 1
                continue
            wn = round(max(NECK_MIN, min(w, width_across(p['g'], u))), 4)
            exact = wn <= width_across(p['g'], u) + 1e-9 and along_edge(p['g'], u)
            e0 = edge_dist(p['g'], c, u)
            E = (c[0] + u[0] * e0, c[1] + u[1] * e0)
            necks = []
            k = 1
            while True:
                ln = round(e0 + k * STEP, 4)
                if ln > NECK_MAX + 1e-9:
                    break
                necks.append(ln)
                k += 1
            if not necks:
                whyb['no neck: the pad reaches past 1.5 mm'] += 1
            plans.append((u, wn, exact, e0, E, necks))
        side_bad = {}
        neck_memo, via_memo, seg_memo = {}, {}, {}

        def neck_state(ai, ln, N, wn, exact):
            if (ai, ln) not in neck_memo:
                ex.margin = X.DEFAULT_MARGIN if exact else MARGIN
                try:
                    sides = ex.track_ok([c, N], layer, net, wn)
                finally:
                    ex.margin = MARGIN
                st = ('neck sides' if not sides else 'neck end cap' if not ex.track_ok([N], layer, net, wn)
                      else 'neck over inverting-node copper' if not rail_stub_ok(c, N, wn) else None)
                if st:
                    whyb[st] += 1
                neck_memo[(ai, ln)] = st
            return neck_memo[(ai, ln)]

        def via_state(V, label):
            if V not in via_memo:
                via_memo[V] = via_site_ok(V, net, vd)
                if via_memo[V] is not None:
                    whyb[label] += 1
            return via_memo[V]

        def seg_state(N, V):
            if (N, V) not in seg_memo:
                seg_memo[(N, V)] = ex.track_ok([N, V], layer, net, w) and rail_stub_ok(N, V, w)
                if not seg_memo[(N, V)]:
                    whyb['second segment'] += 1
            return seg_memo[(N, V)]

        def legal_necks(ai, u, wn, exact, e0, reach):
            out = []
            for ln in plans[ai][5]:
                if side_bad.get(ai, 1e9) <= ln or ln - e0 > reach + 1e-9:
                    break
                N = (round(c[0] + u[0] * ln, 4), round(c[1] + u[1] * ln, 4))
                st = neck_state(ai, ln, N, wn, exact)
                if st == 'neck sides':
                    side_bad[ai] = ln
                    break
                if st is None:
                    out.append((ln, N))
            return out

        lo = 0.0
        for reach in REACHES:
            # first a via at the neck end, every neck length; then a second segment after the neck
            for ai, (u, wn, exact, e0, E, necks) in enumerate(plans):
                for ln, N in legal_necks(ai, u, wn, exact, e0, reach):
                    dn = round(ln - e0, 4)
                    if lo + 1e-9 < dn <= reach + 1e-9 and via_state(N, 'via at the neck end') is None:
                        return {'u': u, 'neck': (N, wn, ln, exact), 'second': None, 'via': N, 'reach': reach, 'turn': None,
                                'via_from_pad_edge_mm': dn}
            for ai, (u, wn, exact, e0, E, necks) in enumerate(plans):
                first_ok = None
                for ln, N in legal_necks(ai, u, wn, exact, e0, reach):
                    if first_ok is None:
                        first_ok = ln
                    if round((ln - first_ok) / SECOND_EVERY, 6) % 1:
                        continue   # a second segment starts from the first legal neck end and every 0.25 mm beyond it
                    for t in TURNS[:-1]:
                        v = rot(u, t)
                        kk = 1
                        while True:
                            s_ = round(kk * STEP, 4)
                            V = (round(N[0] + v[0] * s_, 4), round(N[1] + v[1] * s_, 4))
                            dv = round(math.dist(V, E), 4)
                            if dv > reach + 1e-9:
                                break
                            kk += 1
                            if dv <= lo + 1e-9 or via_state(V, 'via after the second segment') is not None:
                                continue
                            if not seg_state(N, V):
                                break   # a longer straight segment contains this one
                            return {'u': u, 'neck': (N, wn, ln, exact), 'second': (V, w, s_, t), 'via': V, 'reach': reach, 'turn': t,
                                    'via_from_pad_edge_mm': dv}
            lo = reach
        return None

    def rung_c(p, net, w, layer, whyc, own):
        c = p['c']
        cp = Point(c)
        u0 = away_axis(p) if len(ex.by_ref[p['ref']]) > 1 else None   # None: one-pad part or a pad at its part's centre
        cands = []
        for t in targets.get((net, layer), ()):
            bx = t['b']
            if max(bx[0] - c[0], 0.0, c[0] - bx[2]) > JOIN_MAX + 1e-9 or max(bx[1] - c[1], 0.0, c[1] - bx[3]) > JOIN_MAX + 1e-9:
                continue
            if t['kind'] == 'pad' and t['id'] == f"{p['ref']}.{p['pad']}":
                continue
            if uf.find(t['node']) == uf.find(own):
                continue
            if t['g'].distance(cp) > JOIN_MAX + 1e-9:
                continue
            e = nearest_points(t['g'], cp)[0]
            e = (round(e.x, 4), round(e.y, 4))
            ln = round(math.dist(c, e), 4)
            if ln > JOIN_MAX + 1e-9 or ln < 1e-4:
                continue
            cands.append((0 if is_served(t['node']) else 1, ln, t['kind'], t['id'], e, t))
        if not cands:
            whyc['no same-net copper within 1.5 mm'] += 1
            return None
        cands.sort(key=lambda x: x[:4])
        widths = [w]
        for u in ([u0] if u0 else []):
            wn = round(max(NECK_MIN, min(w, width_across(p['g'], u))), 4)
            if wn < w:
                widths.append(wn)
        if u0 is None:
            wn = round(max(NECK_MIN, min(w, width_across(p['g'], long_axis(p['g'])))), 4)
            if wn < w:
                widths.append(wn)
        for sv, ln, kind, ident, e, t in cands:
            d = ((e[0] - c[0]) / ln, (e[1] - c[1]) / ln)
            for wj in widths:
                exact = u0 is not None and collinear(u0, d) and along_edge(p['g'], u0) and wj <= width_across(p['g'], u0) + 1e-9
                ok = track_exact([c, e], layer, net, wj) if exact else ex.track_ok([c, e], layer, net, wj)
                if not ok:
                    whyc['join track'] += 1
                    continue
                if not rail_stub_ok(c, e, wj):
                    whyc['join over inverting-node copper'] += 1
                    continue
                return {'end': e, 'width': wj, 'length': ln, 'kind': kind, 'target': ident, 'node': t['node'],
                        'target_connected_now': bool(sv == 0), 'exact_sides': exact}
        return None

    def rung_d(p, net, vd):
        inner = p['g'].buffer(-EP_INSET)
        if inner.is_empty:
            return None
        for vc in [p['c']] + X.via_sites(p['c'], 2.0):
            disk = Point(vc).buffer(vd / 2)
            if inner.contains(disk) and not disk.intersects(fh12_rows) and ex.via_ok(vc, net, vd, in_pad=p):
                return vc
        return None

    def cause(p, ref, name, net, w, vd, dr, layer, one_pad):
        nonlocal cause_sec
        t1 = time.process_time()
        lp = next(q for q in lex_by_ref[ref] if q['uuid'] == p['uuid'])
        cr = FT.cause_rows(name, ref, {'ring': FT.ring(cctx, lex, lp, net, w, vd, dr, layer, one_pad)})
        cause_sec += time.process_time() - t1
        return {'ring_candidates': cr['ring_candidates'], 'main_cause': cr['main_cause'],
                'main_cause_apart_from_own_part': cr['main_cause_apart_from_own_part'], 'by_kind': cr['by_kind'],
                'top_obstacles': [[o['kind'], o['identity'], o['share']] for o in cr['obstacles'][:6]]}

    c_pins = []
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
            own = node_of(p['uuid'], net)
            if rail:
                if island_of.get(p['uuid']) is not None and is_served(own):
                    row.update({'skipped': 'its island already holds a via or plated hole'})
                    recs.append(row)
                    continue
            elif any(ls & set(p['layers']) and g.intersects(p['g']) for g, ls in geo.get(net, [])):
                row.update({'skipped': 'the pad already touches a track or via of its net'})
                recs.append(row)
                continue
            why = dict.fromkeys(REASONS, 0)
            got = rung_a(p, net, rail, w, vd, layer, one_pad, why)
            if got is not None:
                vc, turn, d, reach = got
                place(name, net, layer, [([p['c'], vc], w)], vc, vd, dr, own)
                if rail:
                    serve(own)
                row.update({'sited': True, 'rung': 'a', 'how': 'stub', 'reach_mm': reach, 'turn_deg': turn, 'via_beyond_pad_edge_mm': d,
                            'via': list(vc), 'width_mm': w, 'length_mm': round(math.dist(p['c'], vc), 4), 'via_mm': [vd, dr],
                            'target': RAIL[net][1] if rail else 'stub-end via'})
                recs.append(row)
                continue
            if not rail and neck_on.get(layer) is not None and neck_on[layer].intersects(p['g']):
                # JR pilot 6 (DS-317): a signal pin in a neck-down area may take a 0.15 mm stub under the rule file's neck-down
                # term, same reaches, after the class-width stub failed; the whole stub lies inside the area
                row['in_neck_area_tried'] = True
                got = rung_a(p, net, rail, X.NECK_W, vd, layer, one_pad, dict.fromkeys(REASONS, 0), neck=neck_on[layer])
                if got is not None:
                    vc, turn, d, reach = got
                    place(name, net, layer, [([p['c'], vc], X.NECK_W)], vc, vd, dr, own)
                    row.update({'sited': True, 'rung': 'a', 'how': 'neck-down stub', 'neck_down': True, 'reach_mm': reach, 'turn_deg': turn,
                                'via_beyond_pad_edge_mm': d, 'via': list(vc), 'width_mm': X.NECK_W, 'length_mm': round(math.dist(p['c'], vc), 4),
                                'via_mm': [vd, dr], 'target': 'stub-end via', 'rung_a_rejections': why})
                    recs.append(row)
                    continue
            if ref in TP_VIA_IN_PAD:
                tp = None
                for vc in [p['c']] + X.via_sites(p['c'], 2.0):
                    if p['g'].contains(Point(vc).buffer(vd / 2)) and ex.via_ok(vc, net, vd, in_pad=p):
                        tp = vc
                        break
                if tp is not None:
                    place(name, net, layer, [], tp, vd, dr, own)
                    if rail:
                        serve(own)
                    row.update({'sited': True, 'rung': 'a', 'how': 'via in the pad', 'reach_mm': None, 'turn_deg': None,
                                'via_beyond_pad_edge_mm': 0.0, 'via': list(tp), 'width_mm': None, 'length_mm': 0.0, 'via_mm': [vd, dr],
                                'target': RAIL[net][1] if rail else 'stub-end via'})
                    recs.append(row)
                    continue
            if INPAD and not rail and k == 'Default' and ref not in LOCK_REFS:
                assert (vd, dr) == INPAD_VIA, (vd, dr)
                ip = None
                for vc in [p['c']] + X.via_sites(p['c'], 1.0, step=0.05):
                    if not p['g'].contains(Point(vc).buffer(dr / 2)):
                        continue
                    if not Point(vc).buffer(vd / 2).intersects(fh12_rows) and X.inpad_via_ok(ex, vc, net, vd, dr, p):
                        ip = vc
                        break
                if ip is not None:
                    place(name, net, layer, [], ip, vd, dr, own)
                    row.update({'sited': True, 'rung': 'in-pad', 'how': 'via in the own pad (DS-341)', 'reach_mm': None, 'turn_deg': None,
                                'via': list(ip), 'width_mm': None, 'length_mm': 0.0, 'via_mm': [vd, dr],
                                'via_offset_from_pad_centre_mm': round(math.dist(ip, p['c']), 4),
                                'pad_size_mm': [round(p['g'].bounds[2] - p['g'].bounds[0], 4), round(p['g'].bounds[3] - p['g'].bounds[1], 4)],
                                'target': 'via in pad', 'rung_a_rejections': why})
                    recs.append(row)
                    continue
                row['in_pad'] = 'no legal site'
            row['rung_a_rejections'] = why
            if rail:
                whyb = dict.fromkeys(B_REASONS, 0)
                gb = rung_b(p, net, w, vd, layer, one_pad, whyb)
                row['rung_b_rejections'] = whyb
                if gb is not None:
                    N, wn, ln, exact = gb['neck']
                    segs = [([p['c'], N], wn)]
                    if gb['second']:
                        segs.append(([N, gb['second'][0]], w))
                    place(name, net, layer, segs, gb['via'], vd, dr, own)
                    serve(own)
                    row.update({'sited': True, 'rung': 'b', 'how': 'necked stub', 'reach_mm': gb['reach'], 'via': list(gb['via']),
                                'width_mm': wn, 'neck_length_mm': ln, 'neck_beyond_pad_edge_mm': round(ln - edge_dist(p['g'], p['c'], gb['u']), 4),
                                'neck_sides_exact': exact, 'second_segment': {'width_mm': w, 'length_mm': gb['second'][2], 'turn_deg': gb['second'][3]}
                                if gb['second'] else None, 'via_from_pad_edge_mm': gb['via_from_pad_edge_mm'],
                                'length_mm': round(ln + (gb['second'][2] if gb['second'] else 0.0), 4), 'via_mm': [vd, dr],
                                'target': RAIL[net][1]})
                    recs.append(row)
                    continue
                whyc = dict.fromkeys(C_REASONS, 0)
                gc = rung_c(p, net, w, layer, whyc, own)
                row['rung_c_rejections'] = whyc
                if gc is not None:
                    row['cause'] = cause(p, ref, name, net, w, vd, dr, layer, one_pad)   # kept in case the join ends unconnected
                    place(name, net, layer, [([p['c'], gc['end']], gc['width'])], None, vd, dr, own)
                    join(own, gc['node'])
                    row.update({'sited': None, 'rung': 'c', 'how': 'same-face join', 'width_mm': gc['width'], 'length_mm': gc['length'],
                                'via': None, 'join': {'kind': gc['kind'], 'target': gc['target'], 'end': list(gc['end']),
                                                      'target_connected_when_joined': gc['target_connected_now'],
                                                      'sides_exact': gc['exact_sides']}})
                    recs.append(row)
                    c_pins.append((row, own))
                    continue
                if name in exposed:
                    vc = rung_d(p, net, vd)
                    if vc is not None:
                        place(name, net, layer, [], vc, vd, dr, own)
                        serve(own)
                        row.update({'sited': True, 'rung': 'd', 'how': 'via in the exposed pad', 'via': list(vc), 'width_mm': None,
                                    'length_mm': 0.0, 'via_mm': [vd, dr], 'via_offset_from_pad_centre_mm': round(math.dist(vc, p['c']), 4),
                                    'via_disk_inside_pad_edge_mm': round(p['g'].exterior.distance(Point(vc)) - vd / 2, 4), 'target': RAIL[net][1]})
                        recs.append(row)
                        continue
                    row['rung_d'] = 'no via site 0.25 mm inside the pad'
                else:
                    row['rung_d'] = 'not an exposed pad'
            if 'cause' not in row:
                row['cause'] = cause(p, ref, name, net, w, vd, dr, layer, one_pad)
            row.update({'sited': False, 'rung': None, 'reach_mm': REACHES[-1], 'reason': max(why, key=lambda r: (why[r], r)), 'rejections': why})
            recs.append(row)
    for row, own in c_pins:
        ok = is_served(own)
        row['sited'] = ok
        row['join']['connected_at_end_of_class'] = ok
        if not ok:
            row['reason'] = 'rung c join: the joined copper holds no via or plated hole at the end of the class'
    seen = set()
    for x in rows:
        assert x['uuid'] not in seen
        seen.add(x['uuid'])
        if x['kind'] == 'segment':
            assert x['layer'] in ('F.Cu', 'B.Cu') and (x['width_nm'] >= 200000 or (x['width_nm'] == 150000 and x['net'] not in RAIL)), x
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    handled = [x for x in recs if 'skipped' not in x]
    sited = [x for x in handled if x['sited']]
    miss = [x for x in handled if not x['sited']]
    sec = round(time.process_time() - t0 - cause_sec, 3)
    rails = [x for x in handled if x['net'] in RAIL]
    rec = {'class': 'fanout', 'order': 6, 'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip(),
           'reaches_mm': list(REACHES), 'limit': 'ASSUMED', 'neck_mm': {'min_width': NECK_MIN, 'max_length': NECK_MAX},
           'join_max_mm': JOIN_MAX, 'exposed_pad_inset_mm': EP_INSET, 'exposed_pads_listed': len(exposed),
           'pins_at_open_edge_ends': len(pins), 'parts': len(parts),
           'connections': len(handled), 'completed': len(sited), 'open_by_cause': {'no via site': len(miss)},
           'skipped': {s: sum(x.get('skipped') == s for x in recs) for s in sorted({x['skipped'] for x in recs if 'skipped' in x})},
           'rail_and_ground': {'pins': len(rails), 'by_rung': {r: sum(1 for x in rails if x['sited'] and x['rung'] == r) for r in 'abcd'},
                               'rung_c_joined_not_connected': sum(1 for x in rails if x['rung'] == 'c' and not x['sited']),
                               'no_legal_rung': sum(1 for x in rails if x['rung'] is None)},
           'signal': {'pins': len(handled) - len(rails), 'sited': sum(1 for x in handled if x['net'] not in RAIL and x['sited'])},
           'neck_down': {'areas_by_layer': {ly: len(getattr(g, 'geoms', [g])) for ly, g in neck_on.items()},
                         'signal_pins_in_an_area_without_a_class_width_site': sum(1 for x in handled if x['net'] not in RAIL and x.get('in_neck_area_tried')),
                         'pins_sited_by_a_neck_down_stub': [x['pin'] for x in sited if x.get('neck_down')],
                         'length_at_0_15_mm': round(sum(x['length_mm'] for x in sited if x.get('neck_down')), 4)},
           'sited_by_reach': {str(r): sum(x.get('reach_mm') == r for x in sited if x['rung'] == 'a') for r in REACHES},
           'sited_cumulative': {str(r): sum(1 for x in sited if x['rung'] == 'a' and x.get('reach_mm') is not None and x['reach_mm'] <= r) for r in REACHES},
           'via_in_pad': [x['pin'] for x in sited if x.get('how') == 'via in the pad'],
           'in_pad_rung': {'on': INPAD, 'via_mm': list(INPAD_VIA), 'pins': [x['pin'] for x in sited if x.get('rung') == 'in-pad']},
           'one_pad_parts': {'pins': sum(x['one_pad_part'] for x in handled), 'sited': sum(x['one_pad_part'] for x in sited)},
           'by_target': {t: sum(x.get('target') == t for x in sited) for t in sorted({x.get('target') for x in sited if x.get('target')})},
           'not_sited_by_reason': {r: sum(x['reason'] == r for x in miss) for r in sorted({x['reason'] for x in miss})},
           'rail_pins_no_site': [x['pin'] for x in miss if x['net'] in RAIL],
           'process_sec': sec, 'cause_record_process_sec': round(cause_sec, 3),
           'process_sec_note': 'process_sec is the fan-out alone; the cause record of the pins with no legal rung (the relief analysis\'s '
                               'ring, every obstacle named) is timed apart in cause_record_process_sec',
           'segments': sum(x['kind'] == 'segment' for x in rows), 'vias': sum(x['kind'] == 'via' for x in rows),
           'pins': recs}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('class', 'connections', 'completed', 'rail_and_ground', 'signal', 'not_sited_by_reason', 'skipped',
                                          'process_sec', 'cause_record_process_sec')}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
