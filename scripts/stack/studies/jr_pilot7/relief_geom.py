"""JR relief analysis (DS-314): JR pilot 4's class 6 fan-out legality with every obstacle named. Host python, shapely.

The pilot's module s2_exact (class Exact: via_ok, track_ok, place_track, place_via, out_axis) and s2_fanout (the site
search) are passed in by the caller from the pilot folder given as an argument. LEx below repeats Exact's tests in the
same order, with the same query windows and shapely calls, and changes three things only:
  - each test can report every item that fails it (kind and identity) instead of stopping at the first;
  - the via drill is an argument (Exact reads its module constant VIA_DRILL, 0.3 mm), so the trial Default vias of
    measure 6 carry their own drill into the hole-to-hole terms; every distance term is unchanged;
  - a view can leave out the pads of one part and add the same pads moved (measure 4), and leave out copper items.
fanout_trace.py replays the class with LEx and the Default via at 0.6/0.3 mm and must reproduce the pilot's record and
proposal exactly before any other figure is used. Unvalidated draft tooling.
"""
import math
from collections import defaultdict

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

KIND_ORDER = ('same-face pad', 'opposite-face pad', 'hole', 'keep-out', 'FH12 land row', 'board edge', 'earlier copper',
              'outside the -12V target', 'inverting-node copper')


class LEx:
    def __init__(self, X, dump, margin, labels):
        self.X = X
        self.margin = margin
        mm = X.mm
        self.pads = []
        for p in dump['pads']:
            poly = Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0) if p['poly'] else None
            self.pads.append({**p, 'g': poly, 'c': (mm(p['xy'][0]), mm(p['xy'][1])), 'd': mm(p['drill'])})
        self.pad_by = {(p['ref'], p['pad']): p for p in self.pads}
        self.by_ref = defaultdict(list)
        for p in self.pads:
            self.by_ref[p['ref']].append(p)
        self.cu_pads = [p for p in self.pads if p['g'] is not None]
        self.pad_tree = STRtree([p['g'] for p in self.cu_pads])
        self.holes = [(Point(p['c']).buffer(p['d'] / 2), p['net'], p['npth'], p) for p in self.pads if p['d']]
        self.hole_tree = STRtree([h[0] for h in self.holes]) if self.holes else None
        self.kv, self.kt = [], defaultdict(list)
        for k in dump['keepouts']:
            if len(k['poly']) < 3:
                continue
            g = Polygon([(mm(x), mm(y)) for x, y in k['poly']]).buffer(0)
            if k['tracks']:
                for l in k['layers']:
                    self.kt[l].append((k['name'], g))
            if k['vias']:
                self.kv.append((k['name'], g))
        self.kv_tree = STRtree([g for _, g in self.kv]) if self.kv else None
        self.kt_tree = {l: STRtree([g for _, g in v]) for l, v in self.kt.items()}
        self.edge = [LineString([(mm(e[0]), mm(e[1])), (mm(e[2]), mm(e[3]))]) for e in dump['edges']]
        self.items = defaultdict(list)
        self.skip_ids = set()
        self.skip_ref = None
        self.extra_pads, self.extra_tree, self.extra_holes = [], None, []
        for t in dump['tracks']:
            self.add(LineString([(mm(t['a'][0]), mm(t['a'][1])), (mm(t['b'][0]), mm(t['b'][1]))]).buffer(mm(t['width']) / 2),
                     t['net'], {t['layer']}, None, labels.get(t['uuid'], 'before class 1') + f" track {t['uuid'][:8]}")
        for v in dump['vias']:
            c = (mm(v['xy'][0]), mm(v['xy'][1]))
            self.add(Point(c).buffer(mm(v['diameter']) / 2), v['net'], set(X.CU), Point(c).buffer(mm(v['drill']) / 2),
                     labels.get(v['uuid'], 'before class 1') + f" via {v['uuid'][:8]}")

    # ---- copper items -------------------------------------------------------------------------------------------
    def add(self, g, net, layers, drill, label):
        x0, y0, x1, y1 = g.bounds
        it = (g, net, frozenset(layers), drill, label)
        for i in range(int(math.floor(x0)), int(math.floor(x1)) + 1):
            for j in range(int(math.floor(y0)), int(math.floor(y1)) + 1):
                self.items[(i, j)].append(it)
        return it

    def remove(self, it):
        x0, y0, x1, y1 = it[0].bounds
        for i in range(int(math.floor(x0)), int(math.floor(x1)) + 1):
            for j in range(int(math.floor(y0)), int(math.floor(y1)) + 1):
                self.items[(i, j)] = [q for q in self.items[(i, j)] if q is not it]

    def near(self, g, pad=0.6):
        x0, y0, x1, y1 = g.bounds
        seen = set()
        for i in range(int(math.floor(x0 - pad)), int(math.floor(x1 + pad)) + 1):
            for j in range(int(math.floor(y0 - pad)), int(math.floor(y1 + pad)) + 1):
                for it in self.items.get((i, j), ()):
                    if id(it) not in seen and id(it) not in self.skip_ids:
                        seen.add(id(it))
                        yield it

    def place_track(self, pts, layer, net, w, rows, label):
        it = self.add(LineString(pts).buffer(w / 2), net, {layer}, None, label)
        for a, b in zip(pts, pts[1:]):
            rows.append({'kind': 'segment', 'net': net, 'start_nm': [self.X.nm(a[0]), self.X.nm(a[1])], 'end_nm': [self.X.nm(b[0]), self.X.nm(b[1])],
                         'width_nm': self.X.nm(w), 'layer': layer})
        return it

    def place_via(self, c, net, d, drill, rows, label):
        it = self.add(Point(c).buffer(d / 2), net, set(self.X.CU), Point(c).buffer(drill / 2), label)
        rows.append({'kind': 'via', 'net': net, 'at_nm': [self.X.nm(c[0]), self.X.nm(c[1])], 'diameter_nm': self.X.nm(d),
                     'drill_nm': self.X.nm(drill), 'layers': ['F.Cu', 'B.Cu'], 'locked': False})
        return it

    # ---- a moved part (measure 4) ---------------------------------------------------------------------------------
    def set_view(self, ref=None, dx=0.0, dy=0.0, skip_ids=()):
        self.skip_ref = ref
        self.skip_ids = set(skip_ids)
        self.extra_pads, self.extra_holes, self.extra_tree = [], [], None
        if ref is None:
            return
        for p in self.by_ref[ref]:
            q = {**p, 'c': (p['c'][0] + dx, p['c'][1] + dy), 'g': affinity.translate(p['g'], dx, dy) if p['g'] is not None else None,
                 'orig': p}
            if q['g'] is not None:
                self.extra_pads.append(q)
            if p['d']:
                self.extra_holes.append((Point(q['c']).buffer(p['d'] / 2), p['net'], p['npth'], q))
        self.extra_tree = STRtree([q['g'] for q in self.extra_pads]) if self.extra_pads else None

    def _pads(self, g):
        for i in self.pad_tree.query(g):
            p = self.cu_pads[i]
            if p['ref'] != self.skip_ref:
                yield p
        if self.extra_tree is not None:
            for i in self.extra_tree.query(g):
                yield self.extra_pads[i]

    def _holes(self, g):
        if self.hole_tree is not None:
            for i in self.hole_tree.query(g):
                h = self.holes[i]
                if h[3]['ref'] != self.skip_ref:
                    yield h
        for h in self.extra_holes:
            if h[0].intersects(g):
                yield h

    # ---- the tests --------------------------------------------------------------------------------------------------
    def _pad_kind(self, p, face):
        return 'same-face pad' if face in p['layers'] else 'opposite-face pad'

    def edge_block(self, g):
        X = self.X
        return [('board edge', 'outline', None) for e in self.edge if e.distance(g) < X.EDGE_CL + 1 and g.distance(e) < X.EDGE_CL + self.margin][:1]

    def via_block(self, c, net, d, drill_d, face, in_pad=None, first=True):
        """Exact.via_ok, every failing item listed (first=True: stop at the first). Empty list: legal."""
        X, m = self.X, self.margin
        out = []
        g = Point(c).buffer(d / 2)
        drill = Point(c).buffer(drill_d / 2)
        for p in self._pads(g.buffer(0.3)):
            if in_pad is not None and p is in_pad and not X.is_fh12(p['ref']) and p['g'].contains(g):
                continue
            if not p['d'] and g.intersects(p['g']):
                out.append((self._pad_kind(p, face), f"{p['ref']}.{p['pad']}", p['net']))
            elif p['net'] != net and g.distance(p['g']) < X.cl(net, p['net']) + m:
                out.append((self._pad_kind(p, face), f"{p['ref']}.{p['pad']}", p['net']))
            if first and out:
                return out
        for q, qnet, ql, qd, lab in self.near(g):
            if qnet != net and g.distance(q) < X.cl(net, qnet) + m:
                out.append(('earlier copper', lab, qnet))
            elif qd is not None and drill.distance(qd) < X.HOLE_CL + m:
                out.append(('earlier copper', lab, qnet))
            if first and out:
                return out
        for h, hnet, npth, p in self._holes(drill.buffer(X.HOLE_CL + 0.01)):
            if drill.distance(h) < X.HOLE_CL + m:
                out.append(('hole', f"{p['ref']}.{p['pad']}", hnet))
                if first:
                    return out
        for h, hnet, npth, p in self._holes(g.buffer(X.HOLE_CL + 0.01)):
            if (npth or hnet != net) and g.distance(h) < X.HOLE_CL + m:
                out.append(('hole', f"{p['ref']}.{p['pad']}", hnet))
                if first:
                    return out
        if self.kv_tree is not None:
            for i in sorted(self.kv_tree.query(g)):
                if self.kv[i][1].intersects(g):
                    out.append(('keep-out', self.kv[i][0], None))
                    if first:
                        return out
        out += self.edge_block(g)
        return out

    def track_block(self, pts, layer, net, w, face, first=True):
        """Exact.track_ok, every failing item listed."""
        X, m = self.X, self.margin
        out = []
        g = LineString(pts).buffer(w / 2) if len(pts) > 1 else Point(pts[0]).buffer(w / 2)
        for p in self._pads(g.buffer(0.3)):
            if p['net'] == net or layer not in p['layers']:
                continue
            need = 0.20 if X.is_fh12(p['ref']) else X.cl(net, p['net'])
            if g.distance(p['g']) < need + m:
                out.append((self._pad_kind(p, face), f"{p['ref']}.{p['pad']}", p['net']))
                if first:
                    return out
        for q, qnet, ql, _, lab in self.near(g):
            if qnet != net and layer in ql and g.distance(q) < X.cl(net, qnet) + m:
                out.append(('earlier copper', lab, qnet))
                if first:
                    return out
        for h, hnet, npth, p in self._holes(g.buffer(X.HOLE_CL + 0.01)):
            if (npth or hnet != net) and g.distance(h) < X.HOLE_CL + m:
                out.append(('hole', f"{p['ref']}.{p['pad']}", hnet))
                if first:
                    return out
        if layer in self.kt_tree:
            for i in sorted(self.kt_tree[layer].query(g)):
                if self.kt[layer][i][1].intersects(g):
                    out.append(('keep-out', self.kt[layer][i][0], None))
                    if first:
                        return out
        out += self.edge_block(g)
        return out

    def out_axis(self, pad):
        return self.X.Exact.out_axis(self, pad)
