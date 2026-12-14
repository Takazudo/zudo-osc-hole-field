"""A11 T4 feasibility (DS-390): plan a group re-seat of the JL parts displaced by the L07 20.48 mm site.
Host python with shapely. Panel frame (KiCad = panel + (100, 50)). Scratch study only; unvalidated draft."""
import os
import json, math, sys, itertools
from pathlib import Path
from collections import defaultdict
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union
from shapely import affinity
from shapely.strtree import STRtree
import shapely, shapely.prepared
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/jr_ways_out')); sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import blocks, fe_common as F

# A11T4_EX / A11T4_ZONES select another base extract and zone dump (T4 SLV-R1 step, DS-395); defaults are the runs above.
EX = json.loads((ROOT / os.environ.get('A11T4_EX', '.circuit-cache/a11-t3/jl-extract.json')).read_text())
ZONES = json.loads((ROOT / os.environ.get('A11T4_ZONES', '.circuit-cache/a11-t4/jl-zones.json')).read_text())
DEFN = json.loads((ROOT / 'design/boards/osc-jack-left.json').read_text())
GATE = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
IO = F.load_io()
BB = blocks.board_blocks(str(ROOT / 'boards/osc-jack-left'), 'jl')
LOCK = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())
SEVEN = ['U109', 'U3201', 'U3202', 'C118', 'C3204', 'C3206', 'C3207']
FIELD = (70.82, 118.81, 76.92, 144.41)
TAIL = (65.17, 121.36, 70.82, 141.86)
L07 = 'JL-K-JL-L07'
CONN = 'J700701'
CONN_NEW = (174.17 - 100, 181.61 - 50)  # KiCad (174.17, 181.61) rot 90 on B.Cu: field centre + 0.3 mm in x, as J700401 (-x)
THT_CLR = 0.2
OWN_TAIL = 'L07 tail'
# Parts under a link's own tail are listed, not screened (links.py evaluate). DS-391 (3) rerun: A11T4_TAIL_KEEPOUT=1
# makes L07's own tail rectangle a keep-out (no part height or cable height is sourced for U3201 and D3201).
OWN_TAIL_SOFT = os.environ.get('A11T4_TAIL_KEEPOUT') != '1'
WORK = ROOT / os.environ.get('A11T4_WORK', '.circuit-cache/a11-t4')
SIDE = {'F': 'F.Cu', 'B': 'B.Cu'}

def lock_refs():
    refs = set()
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('ref', 'reference', 'refdes') and isinstance(v, str): refs.add(v)
                walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(LOCK); return refs
LOCKED = lock_refs()

def poly(rings):
    gs = [Polygon(r['outer'], r.get('holes') or []) for r in rings]
    g = unary_union([x.buffer(0) for x in gs]); return g

outline = box(*[min(p[0] for p in DEFN['outline']), min(p[1] for p in DEFN['outline']), max(p[0] for p in DEFN['outline']), max(p[1] for p in DEFN['outline'])])
parts = {}
for f in EX['footprints']:
    cy = {s: poly(r) for s, r in f['courtyard'].items() if r}
    pads = []
    for p in f['pads']:
        g = unary_union([Polygon(r['outer']) for r in p['poly']]) if p['poly'] else None
        pads.append({'pad': p['pad'], 'net': p['net'], 'xy': tuple(p['xy']), 'tht': p['drill_mm'] is not None, 'g': g, 'layers': p['layers']})
    info = BB['parts'].get(f['ref']) or {}
    parts[f['ref']] = {'ref': f['ref'], 'side': f['side'], 'xy': tuple(f['xy']), 'cy': cy, 'pads': pads, 'inst': info.get('instance')}

regions = defaultdict(dict)
for rg in DEFN['regions']:
    g = box(*rg['rect']).intersection(outline)
    s = rg['side'][0]
    regions[rg['instance']][s] = g if s not in regions[rg['instance']] else regions[rg['instance']][s].union(g)
unassigned = {s: outline.difference(unary_union([r[s] for r in regions.values() if s in r])) for s in 'FB'}

# keep-outs: rule areas forbidding footprints or pads, as the envelope of each named group
kg = defaultdict(list)
for z in ZONES:
    if z['rule'] and (z['no_fp'] or z['no_pads']):
        base = z['name'].rsplit('-', 1)[0]
        for l in z['layers']:
            if l in ('F.Cu', 'B.Cu'): kg[(base, l[0])].append(Polygon(z['pts']).buffer(0))
keepouts = {s: [unary_union(v).envelope for (b, ss), v in kg.items() if ss == s] for s in 'FB'}
holes = [Point(h['center']).buffer(h['diameter_mm'] / 2 + 0.5) for h in EX['mounting_holes']]

# link rectangles on JL (B face), L07 at its 20.48 mm site
link_rects = []
for l in GATE['links']:
    if l.get('front_board') != 'JL' or not l.get('placed'): continue
    g = l['geometry']
    if l['id'] == L07:
        link_rects += [('L07 field', box(*FIELD)), ('L07 tail', box(*TAIL))]
    else:
        link_rects += [(l['id'] + ' field', box(*g['front_connector'])), (l['id'] + ' tail', box(*g['front_tail']))]

def group_rows():
    """DS-339 rows for the seven: bypass (C1, 3.0 mm) and inverting-node (C2, 5.0 mm); same face."""
    rows = []
    for c, o in IO.items():
        u = o.get('decouples_ref')
        if u and c in parts and u in parts:
            rows.append(('C1', u, None, c, 3.0))
    for u in sorted(parts):
        mpn = (IO.get(u) or {}).get('mpn') or ''
        amp = {'2': '1', '6': '7', '9': '8', '13': '14'} if mpn.startswith(('OPA4196', 'OPA4197')) else ({'4': '5', '13': '12'} if mpn.startswith('LM13700') else None)
        if amp:
            pn = {p['pad']: p for p in parts[u]['pads']}
            for ip, op in amp.items():
                if ip not in pn: continue
                net = pn[ip]['net']
                if op in pn and pn[op]['net'] == net: continue
                for r, q in parts.items():
                    if r != u and any(p['net'] == net for p in q['pads']):
                        rows.append(('C2', u, ip, r, 5.0))
    return rows
ROWS = group_rows()
ROWS_BY = defaultdict(list)
for _r in ROWS:
    ROWS_BY[_r[1]].append(_r); ROWS_BY[_r[3]].append(_r)

def row_dist(st, row):
    cls, u, ip, r, cap = row
    U, R = st[u], st[r]
    if cls == 'C1':
        d = min(math.dist(a['xy'], b['xy']) for a in R['pads'] for b in U['pads'] if a['net'] == b['net'] and a['net'] not in ('', 'AGND'))
    else:
        ipad = next(p for p in U['pads'] if p['pad'] == ip)
        d = max(math.dist(p['xy'], ipad['xy']) for p in R['pads'] if p['net'] == ipad['net'])
    return d, U['side'] == R['side']

def moved(p, dx, dy, flip=None):
    """Copy of part p: optional left-right flip about x = flip (pivot), then translation."""
    q = dict(p)
    def tf(g):
        if g is None: return None
        if flip is not None: g = affinity.scale(g, xfact=-1, yfact=1, origin=(flip, 0))
        return affinity.translate(g, dx, dy)
    def tp(c):
        x, y = c
        if flip is not None: x = 2 * flip - x
        return (round(x + dx, 6), round(y + dy, 6))
    sw = {'F': 'B', 'B': 'F'}
    q['cy'] = {(sw[s] if flip is not None else s): tf(g) for s, g in p['cy'].items()}
    q['pads'] = [dict(pd, g=tf(pd['g']), xy=tp(pd['xy'])) for pd in p['pads']]
    q['side'] = sw[p['side']] if flip is not None else p['side']
    q['xy'] = tp(p['xy'])
    return q

def allowed(ref, s, strict):
    inst = parts[ref]['inst']
    a = regions.get(inst, {}).get(s)
    if strict: return a
    return unassigned[s] if a is None else a.union(unassigned[s])

EDGE = outline.buffer(-0.25)
TOUCH = 1e-4

_AC = {}
def allowed_c(ref, s, strict):
    k = (parts[ref]['inst'], s, strict)
    if k not in _AC:
        a = allowed(ref, s, strict)
        _AC[k] = None if a is None else shapely.prepared.prep(a.intersection(EDGE).buffer(1e-6))
    return _AC[k]

class Board:
    def __init__(self, st):
        self.st = st
        self.tht = [(r, pd['g'].buffer(THT_CLR)) for r, p in st.items() for pd in p['pads'] if pd['tht'] and pd['g'] is not None]
    def index(self, skip):
        self.skip = set(skip)
        self.cys = {s: [(r, g) for r, p in self.st.items() if r not in self.skip for ss, g in p['cy'].items() if ss == s and g is not None] for s in 'FB'}
        self.tree = {s: STRtree([g for _, g in self.cys[s]]) for s in 'FB'}
        th = [(r, g) for r, g in self.tht if r not in self.skip]
        self.thl = th; self.tht_tree = STRtree([g for _, g in th])
    def why_not(self, q, strict, tails=True):
        for s, g in q['cy'].items():
            if g is None: continue
            a = allowed_c(q['ref'], s, strict)
            if a is None or not a.contains(g): return 'region'
            gg = g.buffer(TOUCH)
            for i in self.tree[s].query(gg):
                if self.cys[s][i][1].intersects(gg): return 'courtyard ' + self.cys[s][i][0]
            for i in self.tht_tree.query(g):
                if self.thl[i][1].intersects(g): return 'tht ' + self.thl[i][0]
            for k in keepouts[s]:
                if k.intersects(g): return 'keepout'
            for h in holes:
                if h.intersects(g): return 'hole'
            if s == 'B':
                for name, rr in link_rects:
                    if name == OWN_TAIL and OWN_TAIL_SOFT: continue
                    if (tails or 'tail' not in name) and rr.intersects(gg): return name
        return None

def offsets(R, step=0.25):
    n = int(R / step)
    o = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if (i * i + j * j) * step * step <= R * R]
    return sorted(o, key=lambda t: (t[0] ** 2 + t[1] ** 2, t))

def place_group(B, refs, strict, R=20.0, flips=(False, True), tails=True, exclude=()):
    B.index(set(refs) | set(exclude))
    xs = [B.st[r]['xy'][0] for r in refs]; piv = round(sum(xs) / len(xs), 4)
    best = None
    for fl in flips:
        for dx, dy in offsets(R):
            qs = [moved(B.st[r], dx, dy, piv if fl else None) for r in refs]
            if all(B.why_not(q, strict, tails) is None for q in qs):
                cand = (math.hypot(dx, dy) + (0 if not fl else 0.0), fl, dx, dy, qs)
                if best is None or cand[0] < best[0]: best = cand
                break
    return best, piv

def pose(p, dx, dy, flip=False, rot=0):
    """Per-part pose as the oracle applies it: Flip at its own position, Rotate(rot, KiCad sense) at its position, Move."""
    x0, y0 = p['xy']
    q = moved(p, 0, 0, x0) if flip else dict(p)
    if rot:
        def tr(g): return None if g is None else affinity.rotate(g, -rot, origin=(x0, y0))
        def tp(c):
            a = math.radians(-rot); x, y = c[0] - x0, c[1] - y0
            return (round(x0 + x * math.cos(a) - y * math.sin(a), 6), round(y0 + x * math.sin(a) + y * math.cos(a), 6))
        q = dict(q, cy={s: tr(g) for s, g in q['cy'].items()}, pads=[dict(pd, g=tr(pd['g']), xy=tp(pd['xy'])) for pd in q['pads']])
    q = moved(q, dx, dy) if (dx or dy) else q
    q['pose'] = {'dx': dx, 'dy': dy, 'flip': flip, 'rot': rot}
    return q

def rows_ok(st, refs, base_st):
    for row in {r for x in refs for r in ROWS_BY.get(x, [])}:
            d, same = row_dist(st, row)
            b, _ = row_dist(base_st, row)
            bsame = row_dist(base_st, row)[1]
            if (not same and bsame) or d > max(row[4], b) + 1e-9: return False
    return True

def place_cluster(B, ic, members, strict, R_ic=12.0, R_m=6.0, flips=(False, True), tails=True, base_st=None, keep=()):
    """IC first (translation, optional flip), then each member near it under its rows; members already legal stay."""
    group = [ic] + members
    for fl in flips:
        for dx, dy in offsets(R_ic, 0.25):
            st0 = dict(B.st)
            B.index(group)
            q = pose(B.st[ic], dx, dy, fl, 0)
            if B.why_not(q, strict, tails): continue
            st = dict(B.st); st[ic] = q
            ok = True; placed = {ic: q}
            for m in members:
                B.st = st; B.index([x for x in group if x not in placed and x != m] + [m])
                cur = st[m]
                if cur['side'] == q['side'] and B.why_not(cur, strict, tails) is None and rows_ok(st, {m}, base_st):
                    placed[m] = cur; continue
                found = None
                # search around the member's position mirrored with the IC
                mx = (2 * B.st[ic]['xy'][0] - cur['xy'][0]) if fl else cur['xy'][0]
                cx, cy_ = mx + dx, cur['xy'][1] + dy
                for rot in (0, 90, 180, 270):
                    for ox, oy in offsets(R_m, 0.25):
                        t = pose(cur, 0, 0, fl, rot)
                        t = moved(t, round(cx + ox - t['xy'][0], 4), round(cy_ + oy - t['xy'][1], 4)); t['pose'] = None
                        if B.why_not(t, strict, tails): continue
                        st2 = dict(st); st2[m] = t
                        if rows_ok(st2, {m}, base_st):
                            found = (math.hypot(ox, oy), rot, t); break
                    if found and found[0] == 0: break
                if not found: ok = False; break
                st[m] = found[2]; placed[m] = found[2]
            B.st = st0
            if ok: return placed, (dx, dy, fl)
    return None, None
