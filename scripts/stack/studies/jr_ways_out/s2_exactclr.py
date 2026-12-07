"""JR pilot 5 (pilot 6 adds the neck-down term): exact clearance check of grid-router copper before it is accepted
(classes 7 to 9 and the swap pass only). Host python.

Fix authorised by the manager after the 6L class 9 STOP (pilot 5): the router's 0.1 mm raster of a pad's 0.05 mm corner
radius undercut its 0.26 mm grid clearance to 0.2495 mm (U8402 pad 15, Ground 0.25 mm). install() wraps
scripts/pcbgen/grid_router.route (unchanged) so that every result path is turned into its copper rows (grid_router's own
copper_rows) and tested exactly before the caller sees it; a path whose copper fails is returned as no path, with
reason "exact clearance". No rule, net class or margin term changes; the grid search is untouched.

The test, per new segment and via, against every pad, track and via of another net on a shared copper layer (a via is on
every copper layer; a pad on each layer of its own list; copper of a pseudo net "NET#job" counts as NET):
  required = the larger net-class clearance of the two nets in the project file (no added margin);
  pad: the true shape on that layer from s2_padshapes.py (the KiCad oracle): a rectangle or roundrect is its core
       rectangle (size less twice the corner radius) grown by the radius, a circle its centre grown by the radius, so the
       distance is exact; each true shape is checked against the pad polygon of grid_dump.py (Hausdorff distance at
       most the 0.005 mm arc error). A pad with no shape record, another shape or a failed match falls back to the
       polygon less 0.005 mm (KiCad's GetEffectivePolygon with ERROR_INSIDE chords arcs inside the true outline by at
       most the board's maximum arc error, 0.005 mm by default and not overridden in this board file);
  track: the exact segment-to-segment distance less both half widths (round ends);
  via: the exact point-to-segment (or point-to-point) distance less the half width and radius.
JR pilot 6 (DS-317), the rule file's neck-down rules: where both nets are Default class and either item (its copper
shape) intersects a neck-down area on a shared layer, the required clearance is 0.15 mm ("neck-down clearance"), except
0.20 mm between a track and an FH12 land ("fh12 land to track", later in the rule file). A new segment under 0.20 mm wide
must be 0.15 mm or wider, Default class, and lie wholly inside a neck-down area on its layer (the brief: a track changes
width only at an area's edge or inside it); otherwise the path is refused.
A result is accepted only if every item clears; accepted copper of the same call is then an obstacle for the next result.
Holes, board edge, keep-outs and zone fills are left to the router and to native DRC (fills are refilled by KiCad).
Unvalidated draft tooling.
"""
import json
from pathlib import Path

import math

from shapely.geometry import LineString, Point, Polygon

MAX_ARC_ERROR_NM = 5000
NECK_NM, FH12_LAND_NM = 150000, 200000   # rule file: neck-down clearance; fh12 land to track
NECK_NAME = 'pcbgen:osc-jack-right:neckdown'
REASON = 'exact clearance'
LOG = []   # one entry per rejected result: net, island, items that failed
SHAPES = {}   # pad uuid -> s2_padshapes.py record; set by load_shapes()
FALLBACK = {}   # pad uuid -> why the polygon fallback was used (filled as pads are first met)
_CORE = {}


def load_shapes(path):
    SHAPES.clear()
    SHAPES.update(json.loads(Path(path).read_text())['pads'])


def core_of(uuid, layer, poly):
    """(core geometry, radius nm) of the pad's true shape on that layer, or None for the polygon fallback."""
    k = (uuid, layer)
    if k in _CORE:
        return _CORE[k]
    rec = SHAPES.get(uuid, {}).get('layers', {}).get(layer)
    res = None
    if rec is None:
        FALLBACK[uuid] = 'no shape record'
    elif rec['shape'] == 'circle':
        res = (Point(rec['centre_nm']), rec['size_nm'][0] / 2)
    elif rec['shape'] in ('rectangle', 'roundrect'):
        r = rec['radius_nm']
        hx, hy = rec['size_nm'][0] / 2 - r, rec['size_nm'][1] / 2 - r
        a = math.radians(rec['orientation_deg'])
        c, s_ = math.cos(a), math.sin(a)
        cx, cy = rec['centre_nm']
        pts = [(cx + x * c + y * s_, cy - x * s_ + y * c) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        g = Polygon(pts) if hx > 0 and hy > 0 else LineString([pts[0], pts[2]]) if hx > 0 or hy > 0 else Point(cx, cy)
        res = (g, r)
    else:
        FALLBACK[uuid] = rec['shape']
    if res is not None:
        true = res[0].buffer(res[1], quad_segs=64) if res[1] > 0 else res[0]
        hd = true.hausdorff_distance(Polygon(poly))
        if hd > MAX_ARC_ERROR_NM + 1000:
            FALLBACK[uuid] = f'true shape differs from the dump polygon by {hd / 1e6:.4f} mm'
            res = None
    _CORE[k] = res
    return res


def net_clearance_nm(pro_path):
    pro = json.loads(Path(pro_path).read_text())['net_settings']
    cl = {c['name']: c['clearance'] for c in pro['classes']}
    pat = {x['pattern']: x['netclass'] for x in pro.get('netclass_patterns') or []}
    return lambda net: int(round(cl[pat.get(net, 'Default')] * 1e6))


def real(net):
    return net.split('#')[0] if net and '#' in net else net


_PADG = {}


def pad_items(p):
    """[(layer, geometry, grown by nm, bbox)] of a pad, cached by uuid (parts do not move)."""
    k = p['uuid']
    if k not in _PADG:
        out = []
        for l in p['layers']:
            core = core_of(k, l, p['poly'])
            g, hw = core if core else (Polygon(p['poly']), MAX_ARC_ERROR_NM)
            out.append((l, g, hw, g.bounds))
        _PADG[k] = out
    return _PADG[k]


class Checker:
    """Obstacles of a dump; geometry of tracks and vias is made only for candidates near the copper tested."""

    def __init__(self, dump, clr_nm, removed=()):
        self.clr = clr_nm
        self.default_nm = clr_nm('')
        nk = {}
        for k in dump.get('keepouts', []):
            if k.get('name') == NECK_NAME and len(k['poly']) >= 3:
                for l in k['layers']:
                    nk.setdefault(l, []).append(Polygon(k['poly']).buffer(0))
        from shapely.ops import unary_union
        from shapely.prepared import prep
        self.neck = {l: prep(unary_union(v)) for l, v in nk.items()}
        self.layers = list(dump['layers'])
        self.all = set(self.layers)
        self.items = []   # (real net, layers, bbox, geometry or raw, half width or grown nm, label)
        for p in dump['pads']:
            if not p['poly'] or not p['layers']:
                continue
            n = real(p['net'])
            for l, g, hw, bb in pad_items(p):
                self.items.append((n, {l}, bb, g, hw, f"pad {p['ref']}.{p['pad']}"))
        for t in dump['tracks']:
            if t['uuid'] in removed:
                continue
            (ax, ay), (bx, by) = t['a'], t['b']
            self.items.append((real(t['net']), {t['layer']}, (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)), ('seg', t['a'], t['b']),
                               t['width'] / 2, f"track {t['uuid']}"))
        for v in dump['vias']:
            if v['uuid'] in removed:
                continue
            x, y = v['xy']
            self.items.append((real(v['net']), self.all, (x, y, x, y), ('pt', v['xy']), v['diameter'] / 2, f"via {v['uuid']}"))

    @staticmethod
    def geom(g):
        if isinstance(g, tuple):
            return (LineString([g[1], g[2]]) if g[1] != g[2] else Point(g[1])) if g[0] == 'seg' else Point(g[1])
        return g

    def rows_geoms(self, rows):
        out = []
        for r in rows:
            if r['kind'] == 'segment':
                a, b = r['start_nm'], r['end_nm']
                out.append((real(r['net']), {r['layer']}, LineString([a, b]) if a != b else Point(a), r['width_nm'] / 2))
            else:
                out.append((real(r['net']), self.all, Point(r['at_nm']), r['diameter_nm'] / 2))
        return out

    def neck_hit(self, g, hw, lys):
        return any(l in self.neck and self.neck[l].intersects(g.buffer(hw) if hw > 0 else g) for l in lys)

    def failures(self, rows):
        bad = []
        for net, lys, g, hw in self.rows_geoms(rows):
            if hw * 2 < 200000 and not (hw * 2 >= 150000 and self.clr(net) == self.default_nm
                                        and any(l in self.neck and self.neck[l].contains(g) for l in lys)):
                bad.append({'item': 'track width', 'net': net, 'required_mm': 0.2, 'exact_mm': round(hw * 2 / 1e6, 6),
                            'new': g.wkt[:80], 'layers': sorted(lys), 'note': 'under 0.20 mm outside a neck-down area or not Default class'})
            x0, y0, x1, y1 = g.bounds
            reach = hw + 1_000_000
            x0, y0, x1, y1 = x0 - reach, y0 - reach, x1 + reach, y1 + reach
            for onet, olys, (a0, b0, a1, b1), og, ohw, label in self.items:
                if a0 > x1 or a1 < x0 or b0 > y1 or b1 < y0 or onet == net or not (lys & olys):
                    continue
                need = max(self.clr(net), self.clr(onet))
                gap = g.distance(self.geom(og)) - hw - ohw
                if gap < need and self.neck and self.clr(net) == self.default_nm and self.clr(onet) == self.default_nm:
                    shared = lys & olys
                    if self.neck_hit(g, hw, shared) or self.neck_hit(self.geom(og), ohw, shared):
                        need = FH12_LAND_NM if (label.startswith('pad J7') and len(label.split('.')[0]) == 11) else NECK_NM
                if gap < need:
                    bad.append({'item': label, 'net': onet, 'required_mm': need / 1e6, 'exact_mm': round(gap / 1e6, 6),
                                'new': g.wkt[:80], 'layers': sorted(lys & olys)})
        return bad

    def add(self, rows):
        for net, lys, g, hw in self.rows_geoms(rows):
            self.items.append((net, lys, g.bounds, g, hw, 'new copper'))


def install(GR, clr_nm, tag, shapes_path):
    """Wrap GR.route in place; returns the original. tag names the class in LOG entries."""
    load_shapes(shapes_path)
    orig = GR.route

    def route(dump, *a, **kw):
        res, removed = orig(dump, *a, **kw)
        chk = None
        vd = kw.get('via_diameter', 0.7)
        drill = kw.get('via_drill', 0.3)
        for r in res:
            if not r.get('path'):
                continue
            rows, _ = GR.copper_rows([r], 'exact-check', 'exact-check', via_diameter=vd, via_drill=drill)
            if chk is None:
                chk = Checker(dump, clr_nm, set(removed or ()))
            bad = chk.failures(rows)
            if bad:
                LOG.append({'class': tag, 'net': real(r['net']), 'island': r.get('island'), 'failures': bad[:6], 'failure_count': len(bad)})
                r['path'] = None
                r['exact_clearance_rejected'] = True
                if isinstance(kw.get('diagnostics'), list):
                    kw['diagnostics'].append({'reason': REASON, 'net': r['net']})
            else:
                chk.add(rows)
        return res, removed
    GR.route = route
    return orig


def check_rows(dump, clr_nm, rows):
    """Exact check of a list of copper rows added in order (each row is checked against the dump and the rows before it
    of other nets). Used for the test on recorded proposals."""
    chk = Checker(dump, clr_nm)
    bad = []
    for r in rows:
        f = chk.failures([r])
        if f:
            bad.append({'uuid': r['uuid'], 'net': r['net'], 'kind': r['kind'], 'failures': f[:4]})
        chk.add([r])
    return bad
