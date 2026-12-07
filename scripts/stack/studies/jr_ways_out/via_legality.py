"""Via-site census (DS-311): the via-site legality of JR pilot 2 stage 2b, copied with the board's rules by argument.

Copied from scripts/stack/studies/jr_pilot2/s2_exact.py (class Exact: track_ok, via_ok, out_axis, face_layers) and
s2b_prefan.py (the site search). The only change is where the numbers come from: the pilot fixed them for JR in code,
here they are read from the board's own .kicad_pro and .kicad_dru (Rules.load):
  net-class clearance, the larger of the two nets' classes (.kicad_pro net classes and netclass patterns);
  track to an FH12 land: the "fh12 land to track" rule of the .kicad_dru (0.20 mm on JR);
  copper to a hole (min_hole_clearance), hole to hole (min_hole_to_hole), copper to the outline
  (min_copper_edge_clearance); the class via and track width of the pin's net class.
Every required distance carries the pilot's M2 margin, +0.01 mm. Rule areas that forbid tracks (per layer) or vias
are obstacles; no via may touch any SMD pad. The site search is the pilot's: directions in the order of TURNS from
the pad's own axis away from its part; via-centre distances beyond the pad edge from via radius + 0.05 mm in 0.05 mm
steps; the via disk must miss every FH12 land row (the convex hull of an FH12 part's numbered lands grown by 0.15 mm);
a -12V via must lie inside the main island of the -12V fill when the board has one; the via must pass via_ok and the
stub from the pad centre to the via, on the pad's face at class width, must pass track_ok.
Unvalidated draft tooling.
"""
import fnmatch
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

MARGIN = 0.01
STEP = 0.05
TURNS = [0, 90, -90, 45, -45, 135, -135, 180]
REASONS = ('via keep-out, pad or clearance', 'FH12 land row', '-12V via outside the -12V fill', 'stub at class width')


def mm(v):
    return v / 1e6


def nm(v):
    return int(round(v * 1e6))


def is_fh12(ref):
    return ref.startswith('J7') and len(ref) == 7


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def rot(u, deg):
    a = math.radians(deg)
    return (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))


def face_layers(p):
    return [l for l in ('F.Cu', 'B.Cu') if l in p['layers']]


class Rules:
    def __init__(self, classes, patterns, hole_cl, hole_hole, edge_cl, fh12_track):
        self.classes, self.patterns = classes, patterns
        self.hole_cl, self.hole_hole, self.edge_cl, self.fh12_track = hole_cl, hole_hole, edge_cl, fh12_track
        self._cache = {}

    @classmethod
    def load(cls, pro_p, dru_p):
        pro = json.loads(Path(pro_p).read_text())
        ns = pro['net_settings']
        classes = {c['name']: {'clearance_mm': c['clearance'], 'track_width_mm': c['track_width'],
                               'via_diameter_mm': c['via_diameter'], 'via_drill_mm': c['via_drill']} for c in ns['classes']}
        patterns = [(p['pattern'], p['netclass']) for p in ns.get('netclass_patterns') or []]
        r = pro['board']['design_settings']['rules']
        fh12 = None
        if dru_p and Path(dru_p).exists():
            m = re.search(r'\(rule "fh12 land to track".*?\(constraint clearance \(min ([0-9.]+)mm\)\)', Path(dru_p).read_text())
            fh12 = float(m.group(1)) if m else None
        return cls(classes, patterns, r['min_hole_clearance'], r['min_hole_to_hole'], r['min_copper_edge_clearance'], fh12)

    def klass(self, net):
        if net not in self._cache:
            self._cache[net] = next((c for pat, c in self.patterns if fnmatch.fnmatchcase(net, pat)), 'Default')
        return self._cache[net]

    def cl(self, a, b):
        return max(self.classes[self.klass(a)]['clearance_mm'], self.classes[self.klass(b)]['clearance_mm'])

    def record(self):
        return {'classes': self.classes, 'netclass_patterns': [{'pattern': p, 'netclass': c} for p, c in self.patterns],
                'hole_clearance_mm': self.hole_cl, 'hole_to_hole_mm': self.hole_hole, 'copper_edge_clearance_mm': self.edge_cl,
                'fh12_land_to_track_mm': self.fh12_track, 'margin_mm': MARGIN}


class Exact:
    """s2_exact.Exact with the board's rules in place of the JR constants."""

    def __init__(self, dump, rules, margin=MARGIN):
        self.R = rules
        self.margin = margin
        self.pads = []
        for p in dump['pads']:
            poly = Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0) if p['poly'] else None
            self.pads.append({**p, 'g': poly, 'c': (mm(p['xy'][0]), mm(p['xy'][1])), 'd': mm(p['drill'])})
        self.by_ref = defaultdict(list)
        for p in self.pads:
            self.by_ref[p['ref']].append(p)
        cu = [p for p in self.pads if p['g'] is not None]
        self.cu_pads = cu
        self.pad_tree = STRtree([p['g'] for p in cu])
        self.holes = [(Point(p['c']).buffer(p['d'] / 2), p['net'], p['npth']) for p in self.pads if p['d']]
        self.hole_tree = STRtree([h[0] for h in self.holes]) if self.holes else None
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
        self.edge_tree = STRtree(self.edge)
        self.cu_layers = list(dump['layers'])
        self.items = defaultdict(list)
        for t in dump['tracks']:
            self.add(LineString([(mm(t['a'][0]), mm(t['a'][1])), (mm(t['b'][0]), mm(t['b'][1]))]).buffer(mm(t['width']) / 2),
                     t['net'], {t['layer']})
        for v in dump['vias']:
            c = (mm(v['xy'][0]), mm(v['xy'][1]))
            self.add(Point(c).buffer(mm(v['diameter']) / 2), v['net'], set(self.cu_layers), Point(c).buffer(mm(v['drill']) / 2))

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
        need = self.R.edge_cl + self.margin
        return all(g.distance(self.edge[i]) >= need for i in self.edge_tree.query(g.buffer(need + 0.01)))

    def track_ok(self, pts, layer, net, w):
        g = LineString(pts).buffer(w / 2) if len(pts) > 1 else Point(pts[0]).buffer(w / 2)
        for i in self.pad_tree.query(g.buffer(0.3)):
            p = self.cu_pads[i]
            if p['net'] == net or layer not in p['layers']:
                continue
            need = self.R.fh12_track if is_fh12(p['ref']) else self.R.cl(net, p['net'])
            if g.distance(p['g']) < need + self.margin:
                return False
        for q, qnet, ql, _ in self.near(g):
            if qnet != net and layer in ql and g.distance(q) < self.R.cl(net, qnet) + self.margin:
                return False
        if self.hole_tree is not None:
            for i in self.hole_tree.query(g.buffer(self.R.hole_cl + 0.01)):
                h, hnet, npth = self.holes[i]
                if (npth or hnet != net) and g.distance(h) < self.R.hole_cl + self.margin:
                    return False
        if any(k.intersects(g) for k in self.keep_track.get(layer, ())):
            return False
        return self.edge_ok(g)

    def via_ok(self, c, net, d, drill_d):
        g = Point(c).buffer(d / 2)
        drill = Point(c).buffer(drill_d / 2)
        for i in self.pad_tree.query(g.buffer(0.3)):
            p = self.cu_pads[i]
            if not p['d'] and g.intersects(p['g']):
                return False   # no via in or touching an SMD pad
            if p['net'] != net and g.distance(p['g']) < self.R.cl(net, p['net']) + self.margin:
                return False
        for q, qnet, ql, qd in self.near(g):
            if qnet != net and g.distance(q) < self.R.cl(net, qnet) + self.margin:
                return False
            if qd is not None and drill.distance(qd) < self.R.hole_hole + self.margin:
                return False
        if self.hole_tree is not None:
            for i in self.hole_tree.query(drill.buffer(self.R.hole_hole + 0.01)):
                if drill.distance(self.holes[i][0]) < self.R.hole_hole + self.margin:
                    return False
            for i in self.hole_tree.query(g.buffer(self.R.hole_cl + 0.01)):
                h, hnet, npth = self.holes[i]
                if (npth or hnet != net) and g.distance(h) < self.R.hole_cl + self.margin:
                    return False
        if any(k.intersects(g) for k in self.keep_via):
            return False
        return self.edge_ok(g)

    def place(self, pad_c, vc, layer, net, w, vd, drill_d):
        self.add(LineString([pad_c, vc]).buffer(w / 2), net, {layer})
        self.add(Point(vc).buffer(vd / 2), net, set(self.cu_layers), Point(vc).buffer(drill_d / 2))

    def out_axis(self, pad):
        """Unit vector along the pad's long axis pointing away from the centroid of its part's other pads (as the pilot)."""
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


def edge_dist(poly, c, u):
    """Distance from the pad centre to its outline along u (s2b_prefan.edge_dist)."""
    far = (c[0] + u[0] * 20, c[1] + u[1] * 20)
    hit = LineString([c, far]).intersection(poly.exterior)
    pts = [hit] if hit.geom_type == 'Point' else list(getattr(hit, 'geoms', []))
    return max((math.dist(c, (p.x, p.y)) for p in pts if p.geom_type == 'Point'), default=0.0)


class Site:
    """The stage 2b search for one board: the set, the FH12 land rows, the -12V fill term."""

    def __init__(self, dump, rules):
        self.dump, self.R = dump, rules
        self.ex = Exact(dump, rules)
        rows = [MultiPoint([q['c'] for q in self.ex.by_ref[r] if q['pad'].isdigit()]).convex_hull.buffer(0.15)
                for r in sorted(self.ex.by_ref) if is_fh12(r)]
        self.fh12_refs = sorted(r for r in self.ex.by_ref if is_fh12(r))
        self.fh12_rows = unary_union(rows) if rows else None
        minus = [f for f in dump['fills'] if f['net'] == '-12V' and f['islands']]
        self.fill_term = None
        self.fill = None
        if minus:
            best = max(((f, f['islands'][0]) for f in minus), key=lambda t: (t[1]['area_mm2'], t[0]['layer']))
            isl = best[1]
            self.fill = prep(Polygon([(mm(x), mm(y)) for x, y in isl['outline']], [[(mm(x), mm(y)) for x, y in h] for h in isl['holes']]).buffer(0))
            self.fill_term = {'applies': True, 'zone': best[0]['zone'], 'layer': best[0]['layer'], 'main_island_area_mm2': isl['area_mm2'],
                              'islands': len(best[0]['islands'])}
        else:
            self.fill_term = {'applies': False, 'reason': 'the board has no -12V copper fill; as in the pilot for +5V and every other '
                                                       'net without a fill, a -12V pin takes a stub-end via'}

    def set_pins(self):
        ends = set()
        for e in self.dump['ratsnest']['edges']:
            for k in ('a', 'b'):
                if '.' in e[k]['item'] and e[k]['kind'] in ('F', 'B'):
                    ends.add(e[k]['item'])
        smd = [p for p in self.ex.pads if p['g'] is not None and not p['d'] and face_layers(p)]
        pins = [p for p in smd if f"{p['ref']}.{p['pad']}" in ends]
        pins.sort(key=lambda p: (natural(p['ref']), natural(p['pad'])))
        return ends, pins

    def cls(self, net):
        c = self.R.classes[self.R.klass(net)]
        return self.R.klass(net), c['track_width_mm'], c['via_diameter_mm'], c['via_drill_mm']

    def check(self, p, vc, vd, drill_d, w, layer, ex):
        disk = Point(vc).buffer(vd / 2)
        if self.fh12_rows is not None and disk.intersects(self.fh12_rows):
            return 'FH12 land row'
        if p['net'] == '-12V' and self.fill is not None and not self.fill.contains(disk):
            return '-12V via outside the -12V fill'
        if not ex.via_ok(vc, p['net'], vd, drill_d):
            return 'via keep-out, pad or clearance'
        if not ex.track_ok([p['c'], vc], layer, p['net'], w):
            return 'stub at class width'
        return None

    def steps(self, vd, reach):
        n = int(round((reach - (vd / 2 + 0.05)) / STEP))
        return [round(vd / 2 + 0.05 + i * STEP, 4) for i in range(n + 1)]

    def geometry(self, p, turn, d):
        u = rot(self.ex.out_axis(p), turn)
        e0 = edge_dist(p['g'], p['c'], u)
        return (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))

    def free(self, p, reaches):
        """Each pin alone on the board as read: per turn the nearest legal distance up to the largest reach.
        Returns (min distance or None, its turn, its via centre, {reach: rejection counts within that reach})."""
        k, w, vd, dr = self.cls(p['net'])
        layer = face_layers(p)[0]
        top = max(reaches)
        why = {r: dict.fromkeys(REASONS, 0) for r in reaches}
        best = None
        u0 = self.ex.out_axis(p)
        for turn in TURNS:
            u = rot(u0, turn)
            e0 = edge_dist(p['g'], p['c'], u)
            for d in self.steps(vd, top):
                if best is not None and d >= best[0]:
                    break
                vc = (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))
                bad = self.check(p, vc, vd, dr, w, layer, self.ex)
                if bad is None:
                    best = (d, turn, vc)
                    break
                for r in reaches:
                    if d <= r + 1e-9:
                        why[r][bad] += 1
        return best, why

    def greedy(self, pins, reach):
        ex = Exact(self.dump, self.R)
        out = []
        for p in pins:
            k, w, vd, dr = self.cls(p['net'])
            layer = face_layers(p)[0]
            u0 = ex.out_axis(p)
            why = dict.fromkeys(REASONS, 0)
            got = None
            for turn in TURNS:
                u = rot(u0, turn)
                e0 = edge_dist(p['g'], p['c'], u)
                for d in self.steps(vd, reach):
                    vc = (round(p['c'][0] + u[0] * (e0 + d), 4), round(p['c'][1] + u[1] * (e0 + d), 4))
                    bad = self.check(p, vc, vd, dr, w, layer, ex)
                    if bad is None:
                        got = (vc, turn, d)
                        break
                    why[bad] += 1
                if got:
                    break
            if got is None:
                out.append({'placed': False, 'reason': max(why, key=lambda r: (why[r], r)), 'rejections': why})
                continue
            vc, turn, d = got
            ex.place(p['c'], vc, layer, p['net'], w, vd, dr)
            out.append({'placed': True, 'turn_deg': turn, 'via_beyond_pad_edge_mm': d, 'via': list(vc)})
        return out
