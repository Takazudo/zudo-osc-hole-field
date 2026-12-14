"""Addendum 11 T5 (DS-381, DS-385, DS-395, DS-397): host model of the K board for the step 5d re-seat.

Host python with shapely; panel frame (KiCad = panel + (100, 50)). Reads an oracle extract and zone dump of K
(k_link_slots_prep/k_extract.py, a11_t4_feasibility/dump_zones.py). Obstacles:
- the board area: outline less 0.25 mm, each Edge.Cuts inner loop (slot or hole) grown by 0.5 mm (gate G3);
- rule areas forbidding footprints or pads, per face; every mounting hole (drill radius + 0.25 mm);
- per placed link (link-gate.json): the K connector field on the rear face; the latch band (the field grown by the
  latch margin, DS-88) for a non-exempt rear part; the actuator-side strip of connector length by 2.0 mm (ASSUMED,
  Addendum 11 T5) on the tail side of the field;
- every other footprint's courtyard on the same face, and each through-hole pad grown by 0.2 mm on both faces.
DS-339 rows: bypass C1 3.0 mm (pad to pad on the shared net) and inverting node C2 5.0 mm, same face.
Scratch study; unvalidated draft; nothing adopted."""
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import shapely
import shapely.prepared
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/jr_ways_out'))
import blocks  # noqa: E402
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import metrics_front as MF  # noqa: E402

WORK = ROOT / os.environ.get('A11T5_WORK', '.circuit-cache/t5b')
EX = json.loads((WORK / 'k-extract.json').read_text())
ZONES = json.loads((WORK / 'k-zones.json').read_text())
DEFN = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
GATE = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
IO = {p['ref']: p for p in json.loads((ROOT / 'design/reports/io-partition.json').read_text())['physical_packages']}
LOCK = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())
RELOC = json.loads((ROOT / 'design/partition/k-block-relocation.json').read_text())
BB = blocks.board_blocks(str(ROOT / 'boards/osc-core'), 'k')

EDGE_MARGIN = 0.25
SLOT_GROW = 0.5          # G3: each slot is a placer keep-out grown by 0.5 mm
HOLE_CLR = 0.25
THT_CLR = 0.2
LATCH = 1.0              # latch_access_margin_mm (link-options.json, ASSUMED)
STRIP = 2.0              # actuator-side strip depth (ASSUMED, Addendum 11 T5)
TOUCH = 1e-4
CHIP = re.compile(r'^[RCL](\d{4,5})$')


def lib(ref):
    return (IO.get(ref) or {}).get('footprint', '').split(':')[-1]


def latch_exempt(ref):
    m = CHIP.match(lib(ref))
    return bool(m and m.group(1) in ('01005', '0201', '0402', '0603')) or lib(ref) in ('SOD-123', 'SOT-23')


def lock_refs():
    refs = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('ref', 'reference', 'refdes') and isinstance(v, str):
                    refs.add(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(LOCK)
    return refs


LOCKED = lock_refs()


def staged():
    return sorted({m for b in RELOC['blocks'] for m in b['members'] if b.get('panel_tie')}
                  | {m for b in RELOC['blocks'] for m in b.get('staged_members', ())})


def poly(rings):
    return unary_union([Polygon(r['outer'], r.get('holes') or []).buffer(0) for r in rings])


# ---------------------------------------------------------------- parts
parts = {}
for f in EX['footprints']:
    cy = {s: poly(r) for s, r in f['courtyard'].items() if r}
    pads = []
    for p in f['pads']:
        g = unary_union([Polygon(r['outer']) for r in p['poly']]) if p['poly'] else None
        pads.append({'pad': p['pad'], 'net': p['net'], 'xy': tuple(p['xy']), 'tht': p['drill_mm'] is not None, 'g': g})
    info = BB['parts'].get(f['ref']) or {}
    parts[f['ref']] = {'ref': f['ref'], 'side': f['side'], 'xy': tuple(f['xy']), 'cy': cy, 'pads': pads,
                       'inst': info.get('instance')}

# ---------------------------------------------------------------- static obstacles
outer = unary_union([Polygon(o['outer']) for o in EX['outline']])
inner = unary_union([Polygon(h) for o in EX['outline'] for h in o['holes']])
AREA = outer.buffer(-EDGE_MARGIN).difference(inner.buffer(SLOT_GROW))
AREA_P = shapely.prepared.prep(AREA.buffer(1e-6))

keep = defaultdict(list)
for z in ZONES:
    if z['rule'] and (z['no_fp'] or z['no_pads']):
        for layer in z['layers']:
            if layer in ('F.Cu', 'B.Cu'):
                keep[layer[0]].append(Polygon(z['pts']).buffer(0))
KEEP = {s: unary_union(keep[s]) if keep[s] else Polygon() for s in 'FB'}
HOLES = unary_union([Point(h['center']).buffer(h['diameter_mm'] / 2 + HOLE_CLR) for h in EX['mounting_holes']])


def strip(conn, tail, depth):
    """The rectangle of `depth` along the tail side of the connector field, over the connector's length."""
    x0, y0, x1, y1 = conn
    tx, ty = (tail[0] + tail[2]) / 2, (tail[1] + tail[3]) / 2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if abs(tx - cx) * (y1 - y0 + 1e-9) >= abs(ty - cy) * (x1 - x0 + 1e-9):
        return box(x1, y0, x1 + depth, y1) if tx > cx else box(x0 - depth, y0, x0, y1)
    return box(x0, y1, x1, y1 + depth) if ty > cy else box(x0, y0 - depth, x1, y0)


FIELDS, LATCHES, STRIPS = [], [], []
for l in GATE['links']:
    if not l.get('placed') or l.get('gone'):
        continue
    g = l['geometry']
    FIELDS.append((l['id'], box(*g['K_connector'])))
    LATCHES.append((l['id'], box(*g['K_connector']).buffer(LATCH, join_style=2)))
    STRIPS.append((l['id'], strip(g['K_connector'], g['K_tail'], STRIP)))
FIELD_U = unary_union([g for _, g in FIELDS])
LATCH_U = unary_union([g for _, g in LATCHES])
STRIP_U = unary_union([g for _, g in STRIPS])
# fixed in T5: the FH12 link connectors and the power post lands (TP99*, T4 step 1 terminals); no connector moves
CONNECTORS = {r for r in parts if r.startswith('J70') or r.startswith('TP99')}

# ---------------------------------------------------------------- the link gate's own obstacle test (links.Model)
# A part meets a link where its courtyard bounding box grown by own_face_courtyard_growth_mm (own face), or a
# through-hole pad box grown by opposite_face_through_hole_pad_growth_mm (other face), strictly overlaps the link's
# slot (either face), its K field (rear) or the field grown by the latch margin (rear, non-exempt package)
_OM = json.loads((ROOT / 'design/stack/geometry/parameters.json').read_text())['obstacle_model']
G_CY = _OM['own_face_courtyard_growth_mm']
G_PAD = _OM['opposite_face_through_hole_pad_growth_mm']
GATE_RECTS = []   # (face or None for both, rect, kind, link)
TAIL_HARD = 4.0   # fa_stage1c/list_split.py: the first 4.0 mm of the K tail next to its connector


def tail_first(tail, c, hard=TAIL_HARD):
    x0, y0, x1, y1 = tail
    if abs(y1 - c[1]) < 1e-6:
        return [x0, max(y0, y1 - hard), x1, y1]
    if abs(y0 - c[3]) < 1e-6:
        return [x0, y0, x1, min(y1, y0 + hard)]
    if abs(x1 - c[0]) < 1e-6:
        return [max(x0, x1 - hard), y0, x1, y1]
    return [x0, y0, min(x1, x0 + hard), y1]

for l in GATE['links']:
    if not l.get('placed') or l.get('gone'):
        continue
    g = l['geometry']
    c = g['K_connector']
    GATE_RECTS.append((None, tuple(g['slot']), 'slot', l['id']))
    GATE_RECTS.append(('B', tuple(c), 'K field', l['id']))
    GATE_RECTS.append(('B', (c[0] - LATCH, c[1] - LATCH, c[2] + LATCH, c[3] + LATCH), 'K latch band', l['id']))
    GATE_RECTS.append(('B', tuple(tail_first(g['K_tail'], c)), 'K tail first 4 mm', l['id']))
# the O2 and O4 SUB pair sites on K F (stack-candidate.json): kept free so generate.py finds its windows
_CAND = json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']
for _p in _CAND['pairs']:
    if _p['id'].startswith('P-K-SUB-'):
        GATE_RECTS.append(('F', tuple(_p['sites']['back']['envelope']), 'SUB site', _p['id']))


def gate_boxes(p):
    """[(face, box)] of a posed part in the gate's model."""
    out = []
    for s, g in p['cy'].items():
        if g is not None:
            b = g.bounds
            out.append((s, (b[0] - G_CY, b[1] - G_CY, b[2] + G_CY, b[3] + G_CY)))
    other = {'F': 'B', 'B': 'F'}[p['side']]
    for pd in p['pads']:
        if pd['tht'] and pd['g'] is not None:
            b = pd['g'].bounds
            out.append((other, (b[0] - G_PAD, b[1] - G_PAD, b[2] + G_PAD, b[3] + G_PAD)))
    return out


# DS-403 (1): the sleeve keep-outs on K as fixings.py screens them (keepout_hits): a courtyard box closer than the K
# keep-out radius to an active sleeve, or a ceramic of 0805 or larger within 5.0 mm of it (DS-42)
_FIX = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
SLEEVES = [(f['id'], f['xy'][0], f['xy'][1], f['keepout_radius_mm']['K']) for f in _FIX['fixings']
           if f.get('active') and f['id'].startswith('SLV') and 'K' in f['boards']]
CERAMIC_MM = 5.0
# fixings.py reads courtyard boxes rounded to 0.01 mm (kicad_extract ROUND), so a site must clear each limit by this
SLEEVE_MARGIN_MM = 0.02
_CASES = (('0805', '2012'), ('1206', '3216'), ('1210', '3225'), ('1812', '4532'), ('2220', '5750'))


def ceramic_0805(ref):
    lb = lib(ref)
    return ref.startswith('C') and not ref.startswith('CN') and any(c in lb or m + 'Metric' in lb for c, m in _CASES)


def sleeve_limits(ref):
    return [(sid, x, y, max(r, CERAMIC_MM) if ceramic_0805(ref) else r) for sid, x, y, r in SLEEVES]


def cy_box(p):
    bs = [g.bounds for g in p['cy'].values() if g is not None]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)) if bs else None


def sleeve_why(ref, p):
    b = cy_box(p)
    if b is None:
        return None
    for sid, x, y, lim in sleeve_limits(ref):
        d = math.hypot(max(b[0] - x, 0.0, x - b[2]), max(b[1] - y, 0.0, y - b[3]))
        if d < lim + SLEEVE_MARGIN_MM or (lim == CERAMIC_MM and d <= lim + SLEEVE_MARGIN_MM):
            return 'sleeve keep-out ' + sid
    return None


def gate_why(ref, p, sub=True):
    if ref in CONNECTORS or ref.startswith('MH_'):
        return None
    w = sleeve_why(ref, p)
    if w:
        return w
    ex = latch_exempt(ref)
    for s, b in gate_boxes(p):
        for face, r, kind, lid in GATE_RECTS:
            if face is not None and face != s:
                continue
            if kind == 'K latch band' and ex or kind in ('SUB site', 'K tail first 4 mm') and not sub:
                continue
            if b[0] < r[2] and r[0] < b[2] and b[1] < r[3] and r[1] < b[3]:
                return kind + ' ' + lid
    return None


def is_trimmer(ref):
    return lib(ref).startswith('Potentiometer_Bourns_TC33X')


# ---------------------------------------------------------------- regions
regions = defaultdict(dict)
for rg in DEFN['regions']:
    g = box(*rg['rect']).intersection(AREA)
    s = rg['side'][0]
    regions[rg['instance']][s] = g if s not in regions[rg['instance']] else regions[rg['instance']][s].union(g)
UNASSIGNED = {s: AREA.difference(unary_union([r[s] for r in regions.values() if s in r])) for s in 'FB'}
_AC = {}


def allowed(ref, s, strict):
    k = (parts[ref]['inst'], s, strict)
    if k not in _AC:
        a = regions.get(parts[ref]['inst'], {}).get(s)
        if not strict:
            a = UNASSIGNED[s] if a is None else a.union(UNASSIGNED[s])
        _AC[k] = None if a is None or a.is_empty else shapely.prepared.prep(a.buffer(1e-6))
    return _AC[k]


def static_why(ref, s, g):
    """Reason a courtyard g of part ref on face s meets a static obstacle, or None."""
    if not AREA_P.contains(g):
        return 'edge or slot'
    if KEEP[s].intersects(g):
        return 'keepout'
    if HOLES.intersects(g):
        return 'hole'
    if s == 'B' and ref not in CONNECTORS:
        gg = g.buffer(-TOUCH)
        if FIELD_U.intersects(gg):
            return 'K field'
        if STRIP_U.intersects(gg):
            return 'actuator strip'
        if not latch_exempt(ref) and LATCH_U.intersects(gg):
            return 'latch band'
    return None


# ---------------------------------------------------------------- DS-339 rows
RAILS = ('+12V', '-12V', '+5V', '+3V3', '+3.3V', '+5VA', '+10V')   # front_evict/fe_common.py
GROUND = ('AGND', 'GND', 'DGND')


def sig(net):
    return bool(net) and net not in RAILS and net not in GROUND and not net.startswith('unconnected')


def group_rows(refs):
    rows = set()
    for c in refs:
        u = (IO.get(c) or {}).get('decouples_ref')
        if u and u in parts:
            rows.add(('C1', u, None, c, 3.0))
    for u in refs:
        mpn = (IO.get(u) or {}).get('mpn') or ''
        if (IO.get(u) or {}).get('decouples_ref') is None:
            pass
        for c, o in IO.items():
            if o.get('decouples_ref') == u and c in parts:
                rows.add(('C1', u, None, c, 3.0))
        k = MF.amp_key(mpn)   # the canonical M2 measure (DS-401: LM13700M/NOPB matched)
        amp = MF.AMP_PINS[k]['pairs'] if k else None
        if amp and u in parts:
            pn = {p['pad']: p for p in parts[u]['pads']}
            for ip, op in amp.items():
                if ip not in pn:
                    continue
                net = pn[ip]['net']
                if not sig(net) or (op in pn and pn[op]['net'] == net):
                    continue
                for r in NET_PARTS.get(net, ()):
                    if r != u:
                        rows.add(('C2', u, ip, r, 5.0))
    return rows


NET_PARTS = defaultdict(set)
for _r, _p in parts.items():
    for _pd in _p['pads']:
        if _pd['net']:
            NET_PARTS[_pd['net']].add(_r)


def row_dist(st, row):
    cls, u, ip, r, cap = row
    U, R = st[u], st[r]
    if cls == 'C1':
        ds = [math.dist(a['xy'], b['xy']) for a in R['pads'] for b in U['pads']
              if a['net'] == b['net'] and a['net'] and a['net'] not in GROUND]
        d = min(ds) if ds else float('inf')
    else:
        ipad = next(p for p in U['pads'] if p['pad'] == ip)
        d = max(math.dist(p['xy'], ipad['xy']) for p in R['pads'] if p['net'] == ipad['net'])
    return d, U['side'] == R['side']


# ---------------------------------------------------------------- poses
def pose(p, dx, dy, flip=False, rot=0):
    """As the oracle applies it: Flip left-right at the part position, Rotate (KiCad sense) at it, then Move."""
    x0, y0 = p['xy']
    sw = {'F': 'B', 'B': 'F'}

    def tf(g):
        if g is None:
            return None
        if flip:
            g = affinity.scale(g, xfact=-1, yfact=1, origin=(x0, y0))
        if rot:
            g = affinity.rotate(g, -rot, origin=(x0, y0))
        return affinity.translate(g, dx, dy) if (dx or dy) else g

    def tp(c):
        x, y = c
        if flip:
            x = 2 * x0 - x
        if rot:
            a = math.radians(-rot)
            xx, yy = x - x0, y - y0
            x, y = x0 + xx * math.cos(a) - yy * math.sin(a), y0 + xx * math.sin(a) + yy * math.cos(a)
        return (round(x + dx, 6), round(y + dy, 6))
    q = dict(p)
    q['cy'] = {(sw[s] if flip else s): tf(g) for s, g in p['cy'].items()}
    q['pads'] = [dict(pd, g=tf(pd['g']), xy=tp(pd['xy'])) for pd in p['pads']]
    q['side'] = sw[p['side']] if flip else p['side']
    q['xy'] = (round(x0 + dx, 6), round(y0 + dy, 6))
    q['pose'] = {'dx': dx, 'dy': dy, 'flip': flip, 'rot': rot}
    return q


class Board:
    """Courtyards and through-hole pads of the placed parts; `skip` are the parts being placed."""

    def __init__(self, st):
        self.st = dict(st)
        self.rebuild(())

    def rebuild(self, skip):
        self.skip = set(skip)
        self.cys = {s: [(r, g) for r, p in self.st.items() if r not in self.skip for ss, g in p['cy'].items()
                        if ss == s and g is not None] for s in 'FB'}
        self.tree = {s: STRtree([g for _, g in self.cys[s]]) for s in 'FB'}
        self.thl = [(r, pd['g'].buffer(THT_CLR)) for r, p in self.st.items() if r not in self.skip
                    for pd in p['pads'] if pd['tht'] and pd['g'] is not None]
        self.tht_tree = STRtree([g for _, g in self.thl])

    def add(self, q):
        self.st[q['ref']] = q
        for s, g in q['cy'].items():
            if g is not None:
                self.cys[s].append((q['ref'], g))
        self.tree = {s: STRtree([g for _, g in self.cys[s]]) for s in 'FB'}
        for pd in q['pads']:
            if pd['tht'] and pd['g'] is not None:
                self.thl.append((q['ref'], pd['g'].buffer(THT_CLR)))
        self.tht_tree = STRtree([g for _, g in self.thl])

    def why_not(self, q, strict=True, extra=()):
        for s, g in q['cy'].items():
            if g is None:
                continue
            a = allowed(q['ref'], s, strict)
            if a is None or not a.contains(g):
                return 'region'
            w = static_why(q['ref'], s, g)
            if w:
                return w
            gg = g.buffer(TOUCH)
            for i in self.tree[s].query(gg):
                if self.cys[s][i][1].intersects(gg):
                    return 'courtyard ' + self.cys[s][i][0]
            for i in self.tht_tree.query(g):
                if self.thl[i][1].intersects(g):
                    return 'tht ' + self.thl[i][0]
            for e in extra:
                for ss, eg in e['cy'].items():
                    if ss == s and eg is not None and eg.intersects(gg):
                        return 'courtyard ' + e['ref']
        return None


def offsets(R, step=0.25):
    n = int(R / step)
    o = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if (i * i + j * j) * step * step <= R * R]
    return sorted(o, key=lambda t: (t[0] ** 2 + t[1] ** 2, t))
