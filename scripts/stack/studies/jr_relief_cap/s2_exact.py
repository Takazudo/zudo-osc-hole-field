"""JR pilot stage 2: exact-geometry checks and short pad-to-pad paths for the critical classes (brief Revision 3).

Host python with shapely. Used by s2_route.py. The grid router's raster margins (half a cell on the pad outline and on
the path, plus the net growth) are larger than the 0.3 mm and 0.45 mm wide supply pins of the fine-pitch ICs allow,
so the M1 links and plane vias are first tried here with exact clearances:
  net-class clearance, the larger of the two nets (Default 0.20 mm, Rails and Ground 0.25 mm, .kicad_pro);
  0.20 mm from a track to an FH12 land (rule 2); hole clearance 0.25 mm; hole to hole 0.25 mm; outline 0.5 mm;
  rule areas that forbid tracks (per layer) or vias; no via overlaps any SMD pad.
Candidate paths are few and fixed: optional straight stubs leaving each pad along its own axis away from its part,
joined straight, or with one orthogonal or 45 degree bend. The shortest legal candidate wins. Unvalidated draft tooling.
"""
import math
from collections import defaultdict

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import stack as S  # noqa: E402  JR pilot 4: layer roles of the branch (JR4_STACK)

CLASS_CL = {'+12V': 0.25, '-12V': 0.25, '+5V': 0.25, 'AGND': 0.25}
CU = list(S.CU)
HOLE_CL, EDGE_CL, VIA_DRILL = 0.25, 0.5, 0.3
NECK_CL, NECK_W = 0.15, 0.15   # rule file: neck-down clearance and track width inside the 44 areas (JR pilot 6)
NECK_NAME = 'pcbgen:osc-jack-right:neckdown'
TOL = 1e-6
DEFAULT_MARGIN = -TOL   # s2_route.py raises it to +0.01 mm for classes 3 and 5 (rail taps, distribution)


def cl(a, b):
    return max(CLASS_CL.get(a, 0.20), CLASS_CL.get(b, 0.20))


def mm(v):
    return v / 1e6


def nm(v):
    return int(round(v * 1e6))


def is_fh12(ref):
    return ref.startswith('J7') and len(ref) == 7


class Exact:
    def __init__(self, dump, margin=None):
        # margin is added to every required distance: -TOL reproduces pilot 1 (classes 2 and 5 are compared with it); the
        # pilot 2 M2 class uses +0.01 mm, since shapely's buffered circles sit up to 0.006 mm inside the true arcs and
        # native DRC measured 0.1967 mm against 0.20 mm on the first run
        self.margin = DEFAULT_MARGIN if margin is None else margin
        self.pads = []
        for p in dump['pads']:
            poly = Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0) if p['poly'] else None
            self.pads.append({**p, 'g': poly, 'c': (mm(p['xy'][0]), mm(p['xy'][1])), 'd': mm(p['drill'])})
        self.pad_by = {(p['ref'], p['pad']): p for p in self.pads}
        self.by_ref = defaultdict(list)
        for p in self.pads:
            self.by_ref[p['ref']].append(p)
        cu = [p for p in self.pads if p['g'] is not None]
        self.cu_pads = cu
        self.pad_tree = STRtree([p['g'] for p in cu])
        self.holes = [(Point(p['c']).buffer(p['d'] / 2), p['net'], p['npth']) for p in self.pads if p['d']]
        self.hole_tree = STRtree([h[0] for h in self.holes]) if self.holes else None
        self.smd = [p for p in cu if not p['d']]
        self.keep_track = defaultdict(list)
        self.keep_via = []
        for k in dump['keepouts']:
            if len(k['poly']) < 3:
                continue
            g = Polygon([(mm(x), mm(y)) for x, y in k['poly']]).buffer(0)
            if k['tracks']:
                for l in k['layers']:
                    self.keep_track[l].append(g)
            if k['vias']:
                self.keep_via.append(g)
        self.keep_track = {l: [prep(unary_union(gs))] for l, gs in self.keep_track.items()}
        self.keep_via = [prep(unary_union(self.keep_via))] if self.keep_via else []
        self.edge = [LineString([(mm(e[0]), mm(e[1])), (mm(e[2]), mm(e[3]))]) for e in dump['edges']]
        self.items = defaultdict(list)   # 1 mm bucket -> [(geom, net, layers, drill_geom|None)]
        for t in dump['tracks']:
            self.add(LineString([(mm(t['a'][0]), mm(t['a'][1])), (mm(t['b'][0]), mm(t['b'][1]))]).buffer(mm(t['width']) / 2),
                     t['net'], {t['layer']})
        for v in dump['vias']:
            c = (mm(v['xy'][0]), mm(v['xy'][1]))
            self.add(Point(c).buffer(mm(v['diameter']) / 2), v['net'], set(CU), Point(c).buffer(mm(v['drill']) / 2))

    def add(self, g, net, layers, drill=None):
        x0, y0, x1, y1 = g.bounds
        it = (g, net, frozenset(layers), drill)
        for i in range(int(math.floor(x0)), int(math.floor(x1)) + 1):
            for j in range(int(math.floor(y0)), int(math.floor(y1)) + 1):
                self.items[(i, j)].append(it)

    def near(self, g, pad=0.6):
        x0, y0, x1, y1 = g.bounds
        seen = set()
        for i in range(int(math.floor(x0 - pad)), int(math.floor(x1 + pad)) + 1):
            for j in range(int(math.floor(y0 - pad)), int(math.floor(y1 + pad)) + 1):
                for it in self.items.get((i, j), ()):
                    if id(it) not in seen:
                        seen.add(id(it))
                        yield it

    def edge_ok(self, g):
        return all(g.distance(e) >= EDGE_CL + self.margin for e in self.edge if e.distance(g) < EDGE_CL + 1)

    def track_ok(self, pts, layer, net, w, neck=False):
        """neck (JR pilot 6, DS-317): the track lies in a neck-down area, so the rule file's "neck-down clearance" (0.15 mm
        between two Default-class items when either intersects an area) applies to Default-class copper; the FH12 land
        rule (0.20 mm, later in the rule file) and every Rails or Ground clearance are kept."""
        g = LineString(pts).buffer(w / 2) if len(pts) > 1 else Point(pts[0]).buffer(w / 2)
        nk = lambda a, b: neck and a not in CLASS_CL and b not in CLASS_CL
        for i in self.pad_tree.query(g.buffer(0.3)):
            p = self.cu_pads[i]
            if p['net'] == net or layer not in p['layers']:
                continue
            need = 0.20 if is_fh12(p['ref']) else (NECK_CL if nk(net, p['net']) else cl(net, p['net']))
            if g.distance(p['g']) < need + self.margin:
                return False
        for q, qnet, ql, _ in self.near(g):
            if qnet != net and layer in ql and g.distance(q) < (NECK_CL if nk(net, qnet) else cl(net, qnet)) + self.margin:
                return False
        if self.hole_tree is not None:
            for i in self.hole_tree.query(g.buffer(HOLE_CL + 0.01)):
                h, hnet, npth = self.holes[i]
                if (npth or hnet != net) and g.distance(h) < HOLE_CL + self.margin:
                    return False
        if any(k.intersects(g) for k in self.keep_track.get(layer, ())):
            return False
        return self.edge_ok(g)

    def via_ok(self, c, net, d, in_pad=None):
        """in_pad: the one pad (dict) the via may sit wholly inside (a fenced test point); never an FH12 land."""
        g = Point(c).buffer(d / 2)
        drill = Point(c).buffer(VIA_DRILL / 2)
        for i in self.pad_tree.query(g.buffer(0.3)):
            p = self.cu_pads[i]
            if in_pad is not None and p is in_pad and not is_fh12(p['ref']) and p['g'].contains(g):
                continue
            if not p['d'] and g.intersects(p['g']):
                return False   # no via in or touching an SMD pad
            if p['net'] != net and g.distance(p['g']) < cl(net, p['net']) + self.margin:
                return False
        for q, qnet, ql, qd in self.near(g):
            if qnet != net and g.distance(q) < cl(net, qnet) + self.margin:
                return False
            if qd is not None and drill.distance(qd) < HOLE_CL + self.margin:
                return False
        if self.hole_tree is not None:
            for i in self.hole_tree.query(drill.buffer(HOLE_CL + 0.01)):
                if drill.distance(self.holes[i][0]) < HOLE_CL + self.margin:
                    return False
            for i in self.hole_tree.query(g.buffer(HOLE_CL + 0.01)):
                h, hnet, npth = self.holes[i]
                if (npth or hnet != net) and g.distance(h) < HOLE_CL + self.margin:
                    return False
        if any(k.intersects(g) for k in self.keep_via):
            return False
        return self.edge_ok(g)

    def place_track(self, pts, layer, net, w, rows):
        self.add(LineString(pts).buffer(w / 2), net, {layer})
        for a, b in zip(pts, pts[1:]):
            rows.append({'kind': 'segment', 'net': net, 'start_nm': [nm(a[0]), nm(a[1])], 'end_nm': [nm(b[0]), nm(b[1])],
                         'width_nm': nm(w), 'layer': layer})

    def place_via(self, c, net, d, rows):
        self.add(Point(c).buffer(d / 2), net, set(CU), Point(c).buffer(VIA_DRILL / 2))
        rows.append({'kind': 'via', 'net': net, 'at_nm': [nm(c[0]), nm(c[1])], 'diameter_nm': nm(d), 'drill_nm': nm(VIA_DRILL),
                     'layers': ['F.Cu', 'B.Cu'], 'locked': False})

    def out_axis(self, pad):
        """Unit vector along the pad's long axis pointing away from the centroid of its part's other pads."""
        others = [q['c'] for q in self.by_ref[pad['ref']] if q is not pad]
        cx, cy = (sum(o[0] for o in others) / len(others), sum(o[1] for o in others) / len(others)) if others else pad['c']
        r = pad['g'].minimum_rotated_rectangle
        xs = list(r.exterior.coords)
        e1 = (xs[1][0] - xs[0][0], xs[1][1] - xs[0][1])
        e2 = (xs[2][0] - xs[1][0], xs[2][1] - xs[1][1])
        e = e1 if math.hypot(*e1) >= math.hypot(*e2) else e2
        n = math.hypot(*e) or 1.0
        u = (e[0] / n, e[1] / n)
        away = (pad['c'][0] - cx, pad['c'][1] - cy)
        if u[0] * away[0] + u[1] * away[1] < 0:
            u = (-u[0], -u[1])
        if abs(u[0] * away[0] + u[1] * away[1]) < 0.3 * (math.hypot(*away) or 1):
            u = (away[0] / (math.hypot(*away) or 1), away[1] / (math.hypot(*away) or 1))   # square pad: straight away
        return u


def mids(a, b):
    """Middle templates from a to b: straight, two orthogonal L shapes, two 45 degree shapes."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    out = [[a, b], [a, (b[0], a[1]), b], [a, (a[0], b[1]), b]]
    m = min(abs(dx), abs(dy))
    sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    out.append([a, (a[0] + sx * m, a[1] + sy * m), b])
    out.append([a, (b[0] - sx * m, b[1] - sy * m), b])
    return out


def clean(pts):
    o = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, o[-1]) > 1e-6:
            o.append(p)
    # drop collinear middle points
    k = [o[0]]
    for i in range(1, len(o) - 1):
        a, b, c = k[-1], o[i], o[i + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-9:
            k.append(b)
    if len(o) > 1:
        k.append(o[-1])
    return [(round(x, 4), round(y, 4)) for x, y in k]


def candidates(a, ua, b, ub, stubs=tuple(round(0.1 * k, 1) for k in range(0, 21))):
    seen, out = set(), []
    for ka in stubs:
        sa = (a[0] + ua[0] * ka, a[1] + ua[1] * ka)
        for kb in stubs:
            sb = (b[0] + ub[0] * kb, b[1] + ub[1] * kb)
            for m in mids(sa, sb):
                pts = clean([a] + m + [b])
                key = tuple(pts)
                if key in seen:
                    continue
                seen.add(key)
                ln = sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
                out.append((round(ln, 4), len(pts), key))
    out.sort()
    return [list(k) for _, _, k in out]


def lane_candidates(a, ua, b, ub, reach=4.0, stubs=tuple(round(0.1 * k, 1) for k in range(0, 11))):
    """Two-bend detours: stubs, then out to a horizontal or vertical lane (0.1 mm steps within `reach` of the box
    spanned by the stub ends), along it, and back in."""
    seen, out = set(), []
    for ka in stubs:
        sa = (a[0] + ua[0] * ka, a[1] + ua[1] * ka)
        for kb in stubs:
            sb = (b[0] + ub[0] * kb, b[1] + ub[1] * kb)
            lo_y, hi_y = min(sa[1], sb[1]) - reach, max(sa[1], sb[1]) + reach
            lo_x, hi_x = min(sa[0], sb[0]) - reach, max(sa[0], sb[0]) + reach
            for k in range(int(round((hi_y - lo_y) / 0.1)) + 1):
                y = round(lo_y + 0.1 * k, 4)
                for m in ([sa, (sa[0], y), (sb[0], y), sb],):
                    pts = clean([a] + m + [b])
                    if tuple(pts) not in seen:
                        seen.add(tuple(pts))
                        out.append((round(sum(math.dist(p, q) for p, q in zip(pts, pts[1:])), 4), len(pts), tuple(pts)))
            for k in range(int(round((hi_x - lo_x) / 0.1)) + 1):
                x = round(lo_x + 0.1 * k, 4)
                pts = clean([a, sa, (x, sa[1]), (x, sb[1]), sb, b])
                if tuple(pts) not in seen:
                    seen.add(tuple(pts))
                    out.append((round(sum(math.dist(p, q) for p, q in zip(pts, pts[1:])), 4), len(pts), tuple(pts)))
    out.sort()
    return [list(k) for _, _, k in out]


def link(ex, pa, pb, layer, net, widths, rows):
    """Shortest legal candidate from pad pa to pad pb on one layer (single-bend shapes first, then two-bend detours);
    returns (width, points, shape) or (None, None, None)."""
    ua, ub = ex.out_axis(pa), ex.out_axis(pb)
    for shape, gen in (('one bend', candidates), ('detour', lane_candidates)):
        cands = gen(pa['c'], ua, pb['c'], ub)
        for w in widths:
            for pts in cands:
                if ex.track_ok(pts, layer, net, w):
                    ex.place_track(pts, layer, net, w, rows)
                    return w, pts, shape
    return None, None, None


def inpad_via_ok(ex, c, net, d, dr, pad):
    """DS-341 in-pad rung: a via (diameter d, drill dr) whose hole lies wholly inside pad, the pin's own SMD pad (not an
    FH12 land, not a through-hole pad, not a locked footprint), with every via_ok test against all other copper, holes,
    rule areas and the outline (own pad excepted; the drill dr in place of VIA_DRILL)."""
    g = Point(c).buffer(d / 2)
    drill = Point(c).buffer(dr / 2)
    if is_fh12(pad['ref']) or pad['d'] or pad.get('locked') or not pad['g'].contains(drill):
        return False
    for i in ex.pad_tree.query(g.buffer(0.3)):
        p = ex.cu_pads[i]
        if p is pad:
            continue
        if not p['d'] and g.intersects(p['g']):
            return False
        if p['net'] != net and g.distance(p['g']) < cl(net, p['net']) + ex.margin:
            return False
    for q, qnet, ql, qd in ex.near(g):
        if qnet != net and g.distance(q) < cl(net, qnet) + ex.margin:
            return False
        if qd is not None and drill.distance(qd) < HOLE_CL + ex.margin:
            return False
    if ex.hole_tree is not None:
        for i in ex.hole_tree.query(drill.buffer(HOLE_CL + 0.01)):
            if drill.distance(ex.holes[i][0]) < HOLE_CL + ex.margin:
                return False
        for i in ex.hole_tree.query(g.buffer(HOLE_CL + 0.01)):
            h, hnet, npth = ex.holes[i]
            if (npth or hnet != net) and g.distance(h) < HOLE_CL + ex.margin:
                return False
    if any(k.intersects(g) for k in ex.keep_via):
        return False
    return ex.edge_ok(g)


def via_sites(c, r_max, step=0.1):
    n = int(round(r_max / step))
    s = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if 0 < (i * i + j * j) * step * step <= r_max * r_max + 1e-9]
    s.sort(key=lambda t: (t[0] ** 2 + t[1] ** 2, t))
    return [(round(c[0] + dx, 4), round(c[1] + dy, 4)) for dx, dy in s]


def pad_via(ex, pad, layer, net, widths, vd, rows, r_max=3.0, own_path=None, in_pad_ok=False, site_filter=None, step=0.1):
    """Via near a pad with a straight track from the pad centre on its layer, nearest legal site first; failing that, a
    via sitting on the pair's own link track (own_path) within r_max of the pad. Returns (width, centre, how)."""
    for w in widths:
        for vc in via_sites(pad['c'], r_max, step):
            if site_filter is not None and not site_filter(vc):
                continue
            if not ex.via_ok(vc, net, vd):
                continue
            if ex.track_ok([pad['c'], vc], layer, net, w):
                ex.place_track([pad['c'], vc], layer, net, w, rows)
                ex.place_via(vc, net, vd, rows)
                return w, vc, 'track from pad'
    if in_pad_ok and not is_fh12(pad['ref']):
        # A pad fenced in by keep-outs (the power test points) can reach a plane only through a via in the pad itself.
        for vc in [pad['c']] + via_sites(pad['c'], 2.0):
            if pad['g'].contains(Point(vc).buffer(vd / 2)) and ex.via_ok(vc, net, vd, in_pad=pad):
                ex.place_via(vc, net, vd, rows)
                return None, vc, 'via in the pad (pad fenced by keep-outs)'
    if own_path:
        pts = []
        for a, b in zip(own_path, own_path[1:]):
            n = max(1, int(math.dist(a, b) / 0.05))
            pts += [(round(a[0] + (b[0] - a[0]) * t / n, 4), round(a[1] + (b[1] - a[1]) * t / n, 4)) for t in range(n + 1)]
        for vc in sorted(set(pts), key=lambda q: (math.dist(q, pad['c']), q)):
            if math.dist(vc, pad['c']) <= r_max and ex.via_ok(vc, net, vd):
                ex.place_via(vc, net, vd, rows)
                return None, vc, 'on own link track'
    return None, None, None


def face_layers(p):
    return [l for l in ('F.Cu', 'B.Cu') if l in p['layers']]


def join_exact(ex, dump, net, widths, vd, rows, max_dist=15.0, tries_per_pair=6, via_reach=2.0):
    """Join the islands of one net, Kruskal style over pad pairs by distance: a same-face link (link()), or for pads on
    opposite faces a through via within via_reach of the first pad and a link on each face. Islands are the dump's
    (native connectivity); copper placed here unites them. Returns (links, islands_left)."""
    groups = dump['islands'].get(net)
    if not groups:
        return [], 1
    by_uuid = {p['uuid']: p for p in ex.pads}
    isl = [[by_uuid[u] for u in g if u in by_uuid and by_uuid[u]['g'] is not None and face_layers(by_uuid[u])] for g in groups]
    parent = list(range(len(isl)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    edges = []
    for i in range(len(isl)):
        for j in range(i + 1, len(isl)):
            for a in isl[i]:
                for b in isl[j]:
                    dd = math.dist(a['c'], b['c'])
                    if dd <= max_dist:
                        edges.append((round(dd, 4), a['ref'], a['pad'], b['ref'], b['pad'], i, j, a, b))
    edges.sort(key=lambda e: e[:5])
    tried, links = defaultdict(int), []
    for dd, _, _, _, _, i, j, a, b in edges:
        ri, rj = find(i), find(j)
        if ri == rj or tried[(ri, rj)] >= tries_per_pair:
            continue
        tried[(ri, rj)] += 1
        common = [l for l in face_layers(a) if l in face_layers(b)]
        got = None
        for layer in common:
            rr = []
            w, pts, shape = link(ex, a, b, layer, net, widths, rr)
            if w:
                got = {'from': f"{a['ref']}.{a['pad']}", 'to': f"{b['ref']}.{b['pad']}", 'layer': layer, 'width_mm': w, 'shape': shape,
                       'length_mm': round(sum(math.dist(p, q) for p, q in zip(pts, pts[1:])), 3), 'vias': 0}
                rows += rr
                break
        if got is None and not common:
            la, lb = face_layers(a)[0], face_layers(b)[0]
            for w in widths:
                for vc in via_sites(a['c'], via_reach):
                    if not ex.via_ok(vc, net, vd):
                        continue
                    ca = next((c for c in candidates(a['c'], ex.out_axis(a), vc, (0.0, 0.0), stubs=(0.0, 0.3, 0.6)) if ex.track_ok(c, la, net, w)), None)
                    if ca is None:
                        continue
                    cb = next((c for c in candidates(b['c'], ex.out_axis(b), vc, (0.0, 0.0)) if ex.track_ok(c, lb, net, w)), None)
                    if cb is None:
                        continue
                    rr = []
                    ex.place_track(ca, la, net, w, rr)
                    ex.place_via(vc, net, vd, rr)
                    ex.place_track(cb, lb, net, w, rr)
                    rows += rr
                    got = {'from': f"{a['ref']}.{a['pad']}", 'to': f"{b['ref']}.{b['pad']}", 'layer': f'{la}+{lb}', 'width_mm': w, 'shape': 'via',
                           'length_mm': round(sum(math.dist(p, q) for c in (ca, cb) for p, q in zip(c, c[1:])), 3), 'vias': 1}
                    break
                if got:
                    break
        if got:
            parent[ri] = rj
            links.append(got)
    return links, len({find(i) for i in range(len(isl))})
