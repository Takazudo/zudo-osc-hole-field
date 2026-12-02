"""JR relief analysis (DS-314): replay JR pilot 4's class 6 fan-out on the board after class 5, name every obstacle of
each unsited pin (measure 1), search the smallest one-part shift (measure 4) and count the fan-out with trial Default
vias (measure 6). Host python with shapely; reads the oracle dump, never a board file; writes OUT.json only.

Usage: JR4_STACK=6l|8l fanout_trace.py PILOT_DIR DUMP5.json STAGE0.json ISLANDS5.json PROPS_DIR FOOTPRINTS.json
       BOARD_DEF.json LOCK.json OUT.json
PILOT_DIR is scripts/stack/studies/jr_pilot4 (its s2_fanout, s2_exact, s2_route, s2_local and stack modules are used as
they are); PROPS_DIR holds prop-1..6 and rec-6-fanout.json of the branch; FOOTPRINTS.json is relief_oracle.py's record
of the same board.

Replay: s2_fanout.main's loop, step for step, with relief_geom.LEx in place of Exact. With the Default via at
0.6/0.3 mm it must give the pilot's record (every pin's sited state, via, reach, reason and rejection counts) and the
pilot's proposal (every segment and via, with uuids) exactly, or the script stops.
Measure 1, for each pin with no site: the ring is every candidate site of the search (eight directions; via-centre
distances beyond the pad edge from the via radius + 0.05 mm to 3.0 mm in 0.05 mm steps). For every candidate, every
term that rejects it is listed: the FH12 land row (per FH12 part), the -12V target, each pad, hole, keep-out and copper
item that fails the via test or the stub test, the board edge, and inverting-node copper under a rail stub. Obstacles
are counted by identity: a pad by its part's reference (same or opposite face of the pin; its pads and nets listed),
copper by the class whose proposal placed it and its net (class 6 copper: an earlier pin of the same replay), a hole by
its pad, a keep-out by its id, an FH12 row by its connector, inverting-node copper by its node net. The share of an
obstacle is the candidates it rejects over the candidates in the ring; the main cause is the obstacle with the largest
share (ties: kind order, then identity). The largest obstacle that is not the pin's own part is recorded beside it.
Measure 4, for each pin whose main cause is a pad of another part (and, recorded apart as an extension of the brief,
each pin whose main cause is its own part and whose next cause is a pad of another part): one part moves (the pin's own part, then the blocking
part), by 0.25 mm steps to 2.0 mm in eight directions (0, 45, ..., 315 degrees from +x, y down; ASSUMED), smallest
distance first. Parts in the placement lock, locked footprints, FH12 connectors and mounting holes never move. The state
is the board after class 6 as replayed, with the moved part's pads moved and its class 6 copper taken up. A shift is
found when (a) the pin gets a legal site by the search, (b) the moved courtyard overlaps no other courtyard of its face
more than it did before, (c) every other pin of the moved part that the fan-out sited still gets a legal site (searched
in pad order, each site kept), and (d) the moved courtyard's area outside its region rectangle (board definition plus
the (100, 50) mm offset) does not grow. Also recorded, not required: whether the moved pads keep their class clearance
to the existing copper of other nets.
Measure 6: the same replay with the Default via at each trial size (Rails and Ground unchanged); sited and unsited
counts and the pins freed or lost against 0.6/0.3 mm. Unvalidated draft tooling.
"""
import importlib
import json
import math
import re
import sys
import time
from pathlib import Path

from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

SIZES = ((0.6, 0.3), (0.5, 0.25), (0.45, 0.20))
SHIFT_STEP, SHIFT_MAX = 0.25, 2.0
SHIFT_DIRS = (0, 45, 90, 135, 180, 225, 270, 315)
DEF_OFFSET = (100.0, 50.0)
CLASS_NAMES = {1: 'escapes', 2: 'm1', 3: 'm2', 4: 'm3', 5: 'local', 6: 'fanout'}


def load(pilot_dir):
    sys.path.insert(0, str(Path(pilot_dir).resolve()))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    F = importlib.import_module('s2_fanout')
    X = importlib.import_module('s2_exact')
    R = importlib.import_module('s2_route')
    L = importlib.import_module('s2_local')
    S = importlib.import_module('stack')
    G = importlib.import_module('relief_geom')
    return F, X, R, L, S, G


class Ctx:
    """The static terms of the class (s2_fanout.main up to its loop)."""

    def __init__(self, M, dump, st0, isl):
        F, X, R, L, S, G = M
        self.M = M
        self.dump, self.st0 = dump, st0
        self.cls = st0['item3_class_vias']['classes']
        self.by = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
                   **{v['uuid']: ('via', v) for v in dump['vias']}}
        ends = set()
        for net in sorted(dump['islands']):
            for d, n, ua, ub in L.mst_ends(dump, self.by, net):
                ends |= {u for u in (ua, ub) if self.by[u][0] == 'pad'}
        self.ends = ends
        ex0 = X.Exact(dump, margin=F.MARGIN)
        self.fh12_by = {r: MultiPoint([q['c'] for q in ex0.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15)
                        for r in sorted(ex0.by_ref) if X.is_fh12(r)}
        self.fh12_rows = unary_union([self.fh12_by[r] for r in sorted(self.fh12_by)])
        main_isl = isl['islands'][0] if isl['islands'] else None
        self.fill = Polygon(main_isl['rings']['outline'], main_isl['rings']['holes']).buffer(0) if main_isl else None
        self.nodes = R.node_copper(dump, st0)
        self.node_tree = STRtree([n['g'] for n in self.nodes]) if self.nodes else None
        self.zone = R.rail_pad_zone(dump, ('+12V', '-12V', '+5V', 'AGND'))
        inst = [r['instance'] for r in st0['item4_regions']['instances_in_file_order']]
        self.inst = inst
        rank = {b: k for k, b in enumerate(inst)}
        self.of = {}
        for ref, sf in st0['footprint_sheets'].items():
            m = [i for i in inst if re.search(rf'_{re.escape(i)}_JR(-p\d+)?\.kicad_sch$', Path(sf).name)]
            self.of[ref] = m[0] if len(m) == 1 else None
        self.island_of = {}
        for net, groups in dump['islands'].items():
            for i, g in enumerate(groups):
                for u in g:
                    self.island_of[u] = (net, i)
        self.served0 = set()
        for net, groups in dump['islands'].items():
            if net in F.RAIL:
                for i, g in enumerate(groups):
                    if any(self.by[u][0] == 'via' or (self.by[u][0] == 'pad' and self.by[u][1]['drill'] and not self.by[u][1]['npth']) for u in g):
                        self.served0.add((net, i))
        self.geo = {}
        for t in dump['tracks']:
            self.geo.setdefault(t['net'], []).append((LineString([(X.mm(t['a'][0]), X.mm(t['a'][1])), (X.mm(t['b'][0]), X.mm(t['b'][1]))]).buffer(X.mm(t['width']) / 2), {t['layer']}))
        for v in dump['vias']:
            self.geo.setdefault(v['net'], []).append((Point(X.mm(v['xy'][0]), X.mm(v['xy'][1])).buffer(X.mm(v['diameter']) / 2), set(X.CU)))
        pins = [p for p in ex0.pads if p['uuid'] in ends and p['g'] is not None and not p['d'] and len(X.face_layers(p)) == 1
                and not (X.is_fh12(p['ref']) and p['pad'].isdigit())]
        self.parts = sorted({p['ref'] for p in pins}, key=lambda r: (rank.get(self.of.get(r), len(inst)), F.natural(r)))
        self.by_part = {}
        for p in pins:
            self.by_part.setdefault(p['ref'], []).append(p['uuid'])
        self.n_pins = len(pins)

    def size(self, k, vd_default):
        c = self.cls[k]
        if k == 'Default' and vd_default is not None:
            return c['track_width_mm'], vd_default[0], vd_default[1]
        return c['track_width_mm'], c['via_diameter_mm'], c['via_drill_mm']


def rail_stub_bad(ctx, a, b, w):
    """s2_fanout.rail_stub_ok, returning the node items that fail it."""
    X = ctx.M[1]
    if ctx.node_tree is None:
        return []
    g = LineString([(X.nm(a[0]), X.nm(a[1])), (X.nm(b[0]), X.nm(b[1]))]).buffer(X.nm(w) / 2, quad_segs=4)
    out = []
    for k in ctx.node_tree.query(g):
        ov = g.intersection(ctx.nodes[k]['g'])
        if not ov.is_empty and ov.area >= 1e4 and ov.difference(ctx.zone).area >= 1e4:
            out.append(('inverting-node copper', f"{ctx.nodes[k]['kind']} {ctx.nodes[k]['name']}", ctx.nodes[k]['net']))
    return out


def dirs_of(ctx, ex, p, one_pad):
    F = ctx.M[0]
    return ([(F.rot((1.0, 0.0), a), a) for a in F.ONE_PAD_DIRS] if one_pad else [(F.rot(ex.out_axis(p), t), t) for t in F.TURNS])


def search(ctx, ex, p, c, g, net, k, w, vd, dr, layer, one_pad, why=None):
    """The site search of s2_fanout for pad p seen at centre c with outline g. Returns (vc, turn, d, reach) or None."""
    F, X, R, L, S, G = ctx.M
    rail = net in F.RAIL
    dirs = dirs_of(ctx, ex, p, one_pad)
    lo = 0.0
    for reach in F.REACHES:
        for u, turn in dirs:
            e0 = F.edge_dist(g, c, u)
            n = int(round((reach - (vd / 2 + 0.05)) / F.STEP))
            for i in range(n + 1):
                d = round(vd / 2 + 0.05 + i * F.STEP, 4)
                if d <= lo + 1e-9:
                    continue
                vc = (round(c[0] + u[0] * (e0 + d), 4), round(c[1] + u[1] * (e0 + d), 4))
                disk = Point(vc).buffer(vd / 2)
                if disk.intersects(ctx.fh12_rows):
                    if why is not None:
                        why['FH12 land row'] += 1
                    continue
                if net == '-12V' and (ctx.fill is None or not ctx.fill.contains(disk)):
                    if why is not None:
                        why[f'-12V via outside the {S.M12_TARGET}'] += 1
                    continue
                if ex.via_block(vc, net, vd, dr, layer):
                    if why is not None:
                        why['via keep-out, pad or clearance'] += 1
                    continue
                if ex.track_block([c, vc], layer, net, w, layer):
                    if why is not None:
                        why['stub at class width'] += 1
                    continue
                if rail and rail_stub_bad(ctx, c, vc, w):
                    if why is not None:
                        why['rail stub over inverting-node copper'] += 1
                    continue
                return (vc, turn, d, reach)
        lo = reach
    return None


def ring(ctx, ex, p, net, w, vd, dr, layer, one_pad):
    """Measure 1: every candidate of the 3.0 mm ring with every term that rejects it."""
    F, X, R, L, S, G = ctx.M
    rail = net in F.RAIL
    cands = []
    top = F.REACHES[-1]
    for u, turn in dirs_of(ctx, ex, p, one_pad):
        e0 = F.edge_dist(p['g'], p['c'], u)
        n = int(round((top - (vd / 2 + 0.05)) / F.STEP))
        for i in range(n + 1):
            d = round(vd / 2 + 0.05 + i * F.STEP, 4)
            vc = (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))
            disk = Point(vc).buffer(vd / 2)
            bl = []
            for r in sorted(ctx.fh12_by):
                if disk.intersects(ctx.fh12_by[r]):
                    bl.append(('FH12 land row', r, None))
            if net == '-12V' and (ctx.fill is None or not ctx.fill.contains(disk)):
                bl.append(('outside the -12V target', S.M12_TARGET, '-12V'))
            vb = ex.via_block(vc, net, vd, dr, layer, first=False)
            if bool(vb) != bool(ex.via_block(vc, net, vd, dr, layer, first=True)):
                raise SystemExit('STOP: via test differs between first and all modes')
            bl += vb
            bl += ex.track_block([p['c'], vc], layer, net, w, layer, first=False)
            if rail:
                bl += rail_stub_bad(ctx, p['c'], vc, w)
            cands.append({'turn': turn, 'd': d, 'blockers': sorted(set(bl), key=lambda b: (b[0], b[1]))})
    return cands


def labels_of(props_dir):
    lab = {}
    for k, name in CLASS_NAMES.items():
        if k == 6:
            continue
        for r in json.loads((Path(props_dir) / f'prop-{k}-{name}.json').read_text())['copper']:
            lab[r['uuid']] = f'class {k} {name}'
    return lab


def replay(ctx, labels, vd_default, trace=False):
    F, X, R, L, S, G = ctx.M
    ex = G.LEx(X, ctx.dump, F.MARGIN, labels)
    served = set(ctx.served0)
    rows, recs, unsited = [], [], {}
    owned = {}   # pin name -> class 6 items placed for it
    for ref in ctx.parts:
        one_pad = len(ex.by_ref[ref]) == 1
        pins = [p for p in ex.by_ref[ref] if p['uuid'] in ctx.by_part[ref]]
        for p in sorted(pins, key=lambda q: F.natural(q['pad'])):
            name = f"{ref}.{p['pad']}"
            net = p['net']
            rail = net in F.RAIL
            k = F.RAIL[net][0] if rail else 'Default'
            w, vd, dr = ctx.size(k, vd_default)
            layer = X.face_layers(p)[0]
            row = {'part': ref, 'pin': name, 'net': net, 'class': k, 'face': layer, 'region': ctx.of.get(ref) or 'no region', 'one_pad_part': one_pad}
            if rail:
                isl_key = ctx.island_of.get(p['uuid'], (net, None))
                if isl_key[1] is not None and isl_key in served:
                    row.update({'skipped': 'its island already holds a via or plated hole'})
                    recs.append(row)
                    continue
            elif any(ls & set(p['layers']) and g.intersects(p['g']) for g, ls in ctx.geo.get(net, [])):
                row.update({'skipped': 'the pad already touches a track or via of its net'})
                recs.append(row)
                continue
            why = dict.fromkeys(F.REASONS, 0)
            got = search(ctx, ex, p, p['c'], p['g'], net, k, w, vd, dr, layer, one_pad, why)
            how = 'stub' if got else None
            if got is None and ref in F.TP_VIA_IN_PAD:
                for vc in [p['c']] + X.via_sites(p['c'], 2.0):
                    if p['g'].contains(Point(vc).buffer(vd / 2)) and not ex.via_block(vc, net, vd, dr, layer, in_pad=p):
                        got, how = (vc, None, 0.0, None), 'via in the pad'
                        break
            if got is None:
                row.update({'sited': False, 'reach_mm': F.REACHES[-1], 'reason': max(why, key=lambda r: (why[r], r)), 'rejections': why})
                recs.append(row)
                if trace:
                    unsited[name] = {'ring': ring(ctx, ex, p, net, w, vd, dr, layer, one_pad), 'w': w, 'vd': vd, 'dr': dr}
                continue
            vc, turn, d, reach = got
            rr = []
            its = []
            lab = f'class 6 fanout of {name}'
            if how == 'stub':
                its.append(ex.place_track([p['c'], vc], layer, net, w, rr, lab))
            its.append(ex.place_via(vc, net, vd, dr, rr, lab))
            R.with_uuids(rr, f'jr-pilot3-s2-fanout:{name}')
            rows += rr
            owned[name] = its
            if rail and isl_key[1] is not None:
                served.add(isl_key)
            row.update({'sited': True, 'how': how, 'reach_mm': reach, 'turn_deg': turn, 'via_beyond_pad_edge_mm': d, 'via': list(vc),
                        'width_mm': w, 'via_mm': [vd, dr], 'target': F.RAIL[net][1] if rail else 'stub-end via'})
            recs.append(row)
    return ex, rows, recs, unsited, owned


def group(kind, ident, net):
    """The identity an obstacle is counted under: a pad by its part's reference, copper by its class and net, a hole by
    its pad, a keep-out by its id, an FH12 row by its connector, inverting-node copper by its node net."""
    if kind in ('same-face pad', 'opposite-face pad'):
        return ident.rsplit('.', 1)[0], ident.rsplit('.', 1)[1]
    if kind == 'earlier copper':
        cls = ident.split(' track ')[0].split(' via ')[0]
        if cls.startswith('class 6 fanout of '):
            cls = 'class 6 fanout'
        return f'{cls}, net {net}', ident
    if kind == 'inverting-node copper':
        return f'node net {net}', ident
    return ident, None


def cause_rows(name, part, u):
    """Measure 1 for one pin: shares of the ring per obstacle (grouped as group()), per kind, and the main cause."""
    G = sys.modules['relief_geom']
    order = {k: i for i, k in enumerate(G.KIND_ORDER)}
    cands = u['ring']
    n = len(cands)
    count, nets, members = {}, {}, {}
    by_kind = {}
    for c in cands:
        if not c['blockers']:
            raise SystemExit(f'STOP: {name} has a candidate no term rejects, yet the search found no site')
        keys = set()
        for kind, ident, net in c['blockers']:
            gid, mem = group(kind, ident, net)
            keys.add((kind, gid))
            nets.setdefault((kind, gid), set()).add(net if net is not None else '')
            if mem is not None and kind in ('same-face pad', 'opposite-face pad'):
                members.setdefault((kind, gid), set()).add(mem)
        for k in keys:
            count[k] = count.get(k, 0) + 1
        for kd in {k[0] for k in keys}:
            by_kind[kd] = by_kind.get(kd, 0) + 1
    obs = sorted(count, key=lambda k: (-count[k], order[k[0]], k[1]))

    def row(k):
        r = {'kind': k[0], 'identity': k[1], 'share': round(count[k] / n, 4), 'own_part': k[0] in ('same-face pad', 'opposite-face pad') and k[1] == part}
        ns = sorted(x for x in nets[k] if x)
        if ns:
            r['nets'] = ns
        if k in members:
            r['pads'] = sorted(members[k], key=lambda s: [int(x) if x.isdigit() else x for x in __import__('re').split(r'(\d+)', s)])
        return r
    ext = [k for k in obs if not row(k)['own_part']]
    return {'ring_candidates': n, 'main_cause': row(obs[0]), 'main_cause_apart_from_own_part': row(ext[0]) if ext else None,
            'by_kind': {k: round(by_kind[k] / n, 4) for k in sorted(by_kind, key=lambda k: (-by_kind[k], order[k]))},
            'obstacles': [row(k) for k in obs]}


def courtyard(fp):
    side = 'F.CrtYd' if fp['side'] == 'F.Cu' else 'B.CrtYd'
    gs = [Polygon([(x / 1e6, y / 1e6) for x, y in r['outline']], [[(x / 1e6, y / 1e6) for x, y in h] for h in r['holes']]).buffer(0)
          for r in fp['courtyards'].get(side, [])]
    return unary_union(gs) if gs else None


def shifts(ctx, ex, recs, causes, owned, fps, defn, lock):
    F, X, R, L, S, G = ctx.M
    fp_by = {f['ref']: f for f in fps['footprints']}
    lock_refs = {p['ref'] for p in lock['placements'] if p.get('ref')}
    fixed = {r: ('placement lock' if r in lock_refs else 'locked footprint' if f['locked'] else 'FH12 connector' if X.is_fh12(r)
                 else 'mounting hole' if r.startswith('MH') else None) for r, f in fp_by.items()}
    cy = {r: courtyard(f) for r, f in fp_by.items()}
    face_of = {r: f['side'] for r, f in fp_by.items()}
    refs_by_face = {}
    for r in sorted(cy):
        if cy[r] is not None:
            refs_by_face.setdefault(face_of[r], []).append(r)
    trees = {fc: (rs, STRtree([cy[r] for r in rs])) for fc, rs in refs_by_face.items()}
    regions = {}
    for r in defn.get('regions') or []:
        a, b, c, d = r['rect']
        regions.setdefault((r['instance'], r['side']), []).append(box(a + DEF_OFFSET[0], b + DEF_OFFSET[1], c + DEF_OFFSET[0], d + DEF_OFFSET[1]))
    region_g = {k: unary_union(v) for k, v in regions.items()}
    rec_by = {r['pin']: r for r in recs}
    sited_by_part = {}
    for r in recs:
        if r.get('sited'):
            sited_by_part.setdefault(r['part'], []).append(r['pin'])
    pad_of = {f"{p['ref']}.{p['pad']}": p for p in ex.pads}

    def overlap_ok(ref, g0, g1):
        rs, tree = trees[face_of[ref]]
        for i in tree.query(g1):
            o = rs[i]
            if o == ref:
                continue
            a1 = g1.intersection(cy[o]).area
            if a1 > 1e-4 and a1 > g0.intersection(cy[o]).area + 1e-4:
                return False, o
        return True, None

    def region_ok(ref, g0, g1):
        reg = region_g.get((ctx.of.get(ref), face_of[ref]))
        if reg is None:
            return None
        return g1.difference(reg).area <= g0.difference(reg).area + 1e-4

    def copper_clear(ref, dx, dy):
        for p in ex.by_ref[ref]:
            if p['g'] is None:
                continue
            g = affinity.translate(p['g'], dx, dy)
            for q, qnet, ql, qd, lab in ex.near(g):
                if qnet != p['net'] and set(p['layers']) & ql and g.distance(q) < X.cl(p['net'], qnet) + F.MARGIN:
                    return False
        return True

    def try_shift(pin, mover, dx, dy):
        g0 = cy[mover]
        g1 = affinity.translate(g0, dx, dy) if g0 is not None else None
        if g1 is not None:
            ok, who = overlap_ok(mover, g0, g1)
            if not ok:
                return None, f'courtyard overlaps {who}'
            reg = region_ok(mover, g0, g1)
            if reg is False:
                return None, 'courtyard leaves its region'
        moved_pins = sited_by_part.get(mover, [])
        skip = [id(it) for nm in moved_pins for it in owned.get(nm, [])]
        ex.set_view(mover, dx, dy, skip)
        placed = []
        try:
            order = [pin] + [q for q in moved_pins if q != pin]
            for nm in order:
                p = pad_of[nm]
                r = rec_by[nm]
                q = next(e for e in ex.extra_pads if e['orig'] is p) if p['ref'] == mover else p
                w, vd, dr = ctx.size(r['class'], None)
                got = search(ctx, ex, p, q['c'], q['g'], r['net'], r['class'], w, vd, dr, r['face'], len(ex.by_ref[p['ref']]) == 1)
                if got is None:
                    return None, ('pin gets no site' if nm == pin else f'{nm} loses its site')
                vc = got[0]
                placed.append(ex.add(LineString([q['c'], vc]).buffer(w / 2), r['net'], {r['face']}, None, 'trial'))
                placed.append(ex.add(Point(vc).buffer(vd / 2), r['net'], set(X.CU), Point(vc).buffer(dr / 2), 'trial'))
                if nm == pin:
                    site = {'via': [round(vc[0], 4), round(vc[1], 4)], 'turn_deg': got[1], 'via_beyond_pad_edge_mm': got[2], 'reach_mm': got[3]}
            return {'site': site, 'region_term': 'no region rectangle for this part' if g1 is not None and region_ok(mover, g0, g1) is None else 'kept',
                    'other_sited_pins_rechecked': len(order) - 1}, None
        finally:
            for it in placed:
                ex.remove(it)
            ex.set_view(None)

    out = []
    for name in sorted(causes, key=F.natural):
        c = causes[name]
        r = rec_by[name]
        pad_kinds = ('same-face pad', 'opposite-face pad')
        mc, mx = c['main_cause'], c['main_cause_apart_from_own_part']
        if mc['kind'] in pad_kinds and not mc['own_part']:
            scope, use = 'brief: main cause a pad of another part', mc
        elif mc['own_part'] and mx is not None and mx['kind'] in pad_kinds:
            scope, use = 'extension: main cause the own part, next cause a pad of another part', mx
        else:
            continue
        blocker = use['identity']
        row = {'pin': name, 'part': r['part'], 'scope': scope, 'blocking_part': blocker, 'blocking_kind': use['kind'], 'blocking_share': use['share']}
        movers = [m for m in (r['part'], blocker) if not fixed.get(m)]
        row['fixed'] = {m: fixed[m] for m in (r['part'], blocker) if fixed.get(m)}
        found, tried, fails = None, 0, {}
        k = 1
        while found is None and k * SHIFT_STEP <= SHIFT_MAX + 1e-9:
            dist = round(k * SHIFT_STEP, 2)
            for m in movers:
                for a in SHIFT_DIRS:
                    dx, dy = round(dist * math.cos(math.radians(a)), 6), round(dist * math.sin(math.radians(a)), 6)
                    tried += 1
                    res, why = try_shift(name, m, dx, dy)
                    if res is None:
                        fails[why] = fails.get(why, 0) + 1
                        continue
                    found = {'part': m, 'role': 'own part' if m == r['part'] else 'blocking part', 'direction_deg': a, 'distance_mm': dist,
                             **res, 'clears_existing_copper': copper_clear(m, dx, dy)}
                    break
                if found:
                    break
            k += 1
        row.update({'shift': found, 'trials': tried, 'trial_failures': dict(sorted(fails.items())) if not found else None})
        out.append(row)
    return out, {r: v for r, v in fixed.items() if v}


def main(pilot_dir, dump_p, st0_p, isl_p, props_dir, fps_p, defn_p, lock_p, out_p):
    t0 = time.process_time()
    M = load(pilot_dir)
    F, X, R, L, S, G = M
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    isl = json.loads(Path(isl_p).read_text())
    rec6 = json.loads((Path(props_dir) / 'rec-6-fanout.json').read_text())
    prop6 = json.loads((Path(props_dir) / 'prop-6-fanout.json').read_text())
    fps = json.loads(Path(fps_p).read_text())
    if fps['board_sha256'] != dump['board_sha256']:
        raise SystemExit('STOP: footprint record and dump are of different boards')
    labels = labels_of(props_dir)
    lab_cov = {'tracks_labelled': sum(t['uuid'] in labels for t in dump['tracks']), 'tracks': len(dump['tracks']),
               'vias_labelled': sum(v['uuid'] in labels for v in dump['vias']), 'vias': len(dump['vias'])}
    ctx = Ctx(M, dump, st0, isl)
    out = {'schema_version': 1, 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'branch': S.STACK, 'board_sha256': dump['board_sha256'], 'labels': lab_cov, 'sizes': {}}
    base = None
    for vd, dr in SIZES:
        trace = (vd, dr) == (0.6, 0.3)
        ex, rows, recs, unsited, owned = replay(ctx, labels, (vd, dr), trace=trace)
        handled = [r for r in recs if 'skipped' not in r]
        key = f'{vd}/{dr}'
        res = {'pins_at_open_edge_ends': ctx.n_pins, 'connections': len(handled), 'sited': sum(r['sited'] for r in handled),
               'unsited': sum(not r['sited'] for r in handled), 'unsited_pins': sorted((r['pin'] for r in handled if not r['sited']), key=F.natural)}
        if trace:
            mine = [{k: v for k, v in r.items()} for r in recs]
            if mine != rec6['pins']:
                diff = [a['pin'] for a, b in zip(mine, rec6['pins']) if a != b][:10]
                raise SystemExit(f'STOP: replay differs from the pilot record: {len(mine)} vs {len(rec6["pins"])}, first {diff}')
            if rows != prop6['copper']:
                raise SystemExit('STOP: replay proposal differs from the pilot proposal')
            res['equals_pilot_record_and_proposal'] = True
            part_of = {r['pin']: r['part'] for r in recs}
            causes = {nm: cause_rows(nm, part_of[nm], u) for nm, u in unsited.items()}
            sh, fixed = shifts(ctx, ex, recs, causes, owned, fps, json.loads(Path(defn_p).read_text()), json.loads(Path(lock_p).read_text()))
            base = res
            out['recs'] = recs
            out['causes'] = causes
            out['shifts'] = sh
            out['fixed_parts'] = dict(sorted(fixed.items()))
        else:
            s0 = set(base['unsited_pins'])
            s1 = set(res['unsited_pins'])
            res['freed_against_0.6/0.3'] = sorted(s0 - s1, key=F.natural)
            res['lost_against_0.6/0.3'] = sorted(s1 - s0, key=F.natural)
        out['sizes'][key] = res
        print(S.STACK, key, 'sited', res['sited'], 'unsited', res['unsited'], round(time.process_time() - t0, 1), 's', flush=True)
    Path(out_p).write_text(json.dumps(out, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:10])
