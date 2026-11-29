"""K-only placement mode of the K re-placement brief (step C): functional areas in rows, IC by IC.

No radial nearest-to-centre placement: a block is laid out locally around its IC (bypass at the supply pins,
feedback and gain parts at the inverting pins), and blocks are packed as rectangles in rows inside the area of
their function, top-left first. Run outside the oracle; the poses are applied by apply_k.py under the oracle.

Usage: k_rows.py EXTRACT.json OUTDIR
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TX, TY = 100.0, 50.0
RES = 0.1
W, H = 3200, 3000
GROW = 0.175            # half of the 0.35 mm courtyard clearance (H5)
ALLOW = 1.6             # routing allowance (ASSUMED, brief method step 2)
ROW_CH = 2.0            # channel between rows (ASSUMED)
FUNC_CH = float(__import__('os').environ.get('KR_FUNC_CH', '2.0'))  # channel between functions (ASSUMED; brief 5 mm)
KC_STRIP = 10.0         # part-free strip in front of each K connector (ASSUMED)
M1_MM = 3.0              # M1: bypass rail pad to IC supply pad
M2_MM = 5.0              # M2: inverting-net pad to amplifier pin
PD_GOAL = 15.0          # goal distance from the cut-out to DS-97 packages and protected nets (ASSUMED)
EDGE = 0.30
NEAR_EDGE = 5.0          # second search pass: just past the area edge, before anywhere on the face (ASSUMED)
TH_GROW = 0.30           # a through-hole pad grown by 0.30 mm is an obstacle on the opposite face (H6)
CUT = (4.0, 8.0, 116.0, 98.0)
OUTLINE = [(116, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292), (4, 98), (116, 98)]
RAILS = ('+12V', '-12V', '+5V')
GROUND = ('AGND',)
OPA = ('OPA4196IDR', 'OPA4197IDR', 'OPA4197IPWR')
AMP_PINS = {m: {'inv': ['2', '6', '9', '13'], 'noninv': ['3', '5', '10', '12'], 'out': ['1', '7', '8', '14'],
                'pairs': {'2': '1', '6': '7', '9': '8', '13': '14'}} for m in OPA}
AMP_PINS['LM13700M_NOPB'] = {'inv': ['4', '13'], 'noninv': ['3', '14'], 'out': ['5', '12', '8', '9'],
                             'pairs': {'4': '5', '13': '12'}}
AMP_PINS['LF398M_NOPB'] = {'inv': [], 'noninv': ['1'], 'out': ['7', '8'], 'pairs': {}}
DS97 = ('AS3340D', 'LF398M_NOPB', 'REF5050AIDR')


def rot(x, y, a):
    t = math.radians(a)
    c, s = math.cos(t), math.sin(t)
    return x * c + y * s, -x * s + y * c


def rbbox(bb, a):
    pts = [rot(bb[0], bb[1], a), rot(bb[2], bb[1], a), rot(bb[2], bb[3], a), rot(bb[0], bb[3], a)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def cells(r):
    """Conservative cell range of a panel-mm rectangle."""
    return (max(0, int(math.floor(r[0] / RES))), max(0, int(math.floor(r[1] / RES))),
            min(W, int(math.ceil(r[2] / RES))), min(H, int(math.ceil(r[3] / RES))))


def mark(a, r, v=True):
    x0, y0, x1, y1 = cells(r)
    if x1 > x0 and y1 > y0:
        a[y0:y1, x0:x1] = v


def hit(a, r):
    if r[0] < 0 or r[1] < 0 or r[2] > W * RES or r[3] > H * RES:
        return True
    x0, y0, x1, y1 = cells(r)
    return bool(a[y0:y1, x0:x1].any())


def mark_circle(a, cx, cy, r):
    x0, y0, x1, y1 = cells([cx - r, cy - r, cx + r, cy + r])
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.hypot((xx + 0.5) * RES - cx, (yy + 0.5) * RES - cy)
    a[y0:y1, x0:x1] |= d <= r + RES


def mark_poly(a, poly):
    b = poly.bounds
    x0, y0, x1, y1 = cells(b)
    if poly.equals(box(*b)):
        a[y0:y1, x0:x1] = True
        return
    from shapely import contains_xy
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = contains_xy(poly.buffer(RES), (xx + 0.5) * RES, (yy + 0.5) * RES)
    a[y0:y1, x0:x1] |= m


class Part:
    def __init__(self, f):
        self.ref = f['ref']
        self.f = f
        self.back = f['back']
        self.fp = f['fpid'].split(':')[-1]
        self.xy0 = (f['xy'][0] - TX, f['xy'][1] - TY)
        self.a0 = f['angle']
        self.locked = f['locked']
        cy = f['courtyard']
        if cy is None:
            xs = [p['bbox'][0] for p in f['pads']] + [p['bbox'][2] for p in f['pads']]
            ys = [p['bbox'][1] for p in f['pads']] + [p['bbox'][3] for p in f['pads']]
            cy = [min(xs) - 0.25, min(ys) - 0.25, max(xs) + 0.25, max(ys) + 0.25] if xs else [-0.5, -0.5, 0.5, 0.5]
        self.cy = cy
        self.pads = [(p['num'], p['net'], tuple(p['xy'])) for p in f['pads']]
        self.th = any(p['th'] and not p['npth'] for p in f['pads'])
        self.th_pads = [p for p in f['pads'] if p['th']]
        self.fields = f['fields']
        self.mpn = f['fields'].get('MPN', '')
        self.symbol = f['value']
        self.flip = False       # True when the part changes face (mirrors local x)
        self.pose = None        # (x, y, angle, back)

    def local_cy(self):
        c = self.cy
        return [-c[2], c[1], -c[0], c[3]] if self.flip else list(c)

    def local_pads(self):
        return [(n, net, ((-xy[0], xy[1]) if self.flip else xy)) for n, net, xy in self.pads]

    def area_grown(self):
        c = self.cy
        return (c[2] - c[0] + 2 * GROW) * (c[3] - c[1] + 2 * GROW)

    def world_pads(self, pose=None):
        x, y, a, _ = pose or self.pose
        out = []
        for n, net, (px, py) in self.local_pads():
            dx, dy = rot(px, py, a)
            out.append((n, net, (x + dx, y + dy)))
        return out

    def th_rects(self, pose=None):
        """Through-hole pad boxes grown by TH_GROW: obstacles on the opposite face (parameters.json obstacle_model)."""
        x, y, a, _ = pose or self.pose
        out = []
        for q in self.th_pads:
            b = q['bbox']
            b = [-b[2], b[1], -b[0], b[3]] if self.flip else b
            r = rbbox(b, a)
            out.append([x + r[0] - TH_GROW, y + r[1] - TH_GROW, x + r[2] + TH_GROW, y + r[3] + TH_GROW])
        return out

    def world_rect(self, pose=None, grow=0.0):
        x, y, a, _ = pose or self.pose
        b = rbbox(self.local_cy(), a)
        return [x + b[0] - grow, y + b[1] - grow, x + b[2] + grow, y + b[3] + grow]


def is_ic(p):
    return p.ref.startswith('U')


def amp_kind(p):
    for k in AMP_PINS:
        if p.mpn.startswith(k) or p.symbol.startswith(k):
            return k
    return None


class Model:
    def __init__(self, extract, resite):
        D = json.loads(Path(extract).read_text())
        self.extract = D
        self.resite = resite
        self.gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
        self.part = json.loads((ROOT / 'design/partition/partition.json').read_text())
        self.core = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
        self.io = json.loads((ROOT / 'design/reports/io-partition.json').read_text())
        allp = [Part(f) for f in D['footprints']]
        self.dropped_headers = sorted(p.ref for p in allp if p.fp.startswith('JST_GH'))
        self.dropped_service = sorted(p.ref for p in allp if p.ref.startswith('MH_K-SERVICE'))
        self.holes = {p.ref: p for p in allp if p.ref.startswith('MH_K-SUP')}
        self.parts = {p.ref: p for p in allp if not (p.fp.startswith('JST_GH') or p.ref.startswith('MH_'))}
        self.net_pads = defaultdict(list)
        for p in self.parts.values():
            for n, net, _ in p.pads:
                if net:
                    self.net_pads[net].append((p.ref, n))
        self.cut = box(*CUT)
        self.kpoly = Polygon(OUTLINE)

    # ------------------------------------------------------------------ reservations
    def reservations(self):
        """Return {face: [(kind, id, shapely geometry)]} for H1 to H3 and H7, plus the K-connector strips."""
        res = {'F': [], 'B': []}
        latch = self.gate['parameters']['latch_margin_mm']
        moved = {e['id']: e for e in self.resite['links']}
        self.link_geom = {}
        for l in self.gate['links']:
            if not l.get('placed'):
                continue
            g = moved[l['id']]['geometry'] if l['id'] in moved else l['geometry']
            d = moved[l['id']]['direction'] if l['id'] in moved else l['direction']
            self.link_geom[l['id']] = (g, d)
            kc = g['K_connector']
            res['B'].append(('link K_connector+latch', l['id'], box(kc[0] - latch, kc[1] - latch, kc[2] + latch, kc[3] + latch)))
            res['B'].append(('link K_tail', l['id'], box(*g['K_tail'])))
            res['B'].append(('link slot', l['id'], box(*g['slot'])))
            res['F'].append(('link slot', l['id'], box(*g['slot'])))
            # 10 mm part-free strip in front of the connector opening (toward the tail), across its full width
            if d == '+x':
                s = box(kc[0] - KC_STRIP, kc[1], kc[0], kc[3])
            elif d == '-x':
                s = box(kc[2], kc[1], kc[2] + KC_STRIP, kc[3])
            elif d == '+y':
                s = box(kc[0], kc[1] - KC_STRIP, kc[2], kc[1])
            else:
                s = box(kc[0], kc[3], kc[2], kc[3] + KC_STRIP)
            res['B'].append(('K_connector strip (channel)', l['id'], s))
        fx = {f['id']: f for f in self.gate['fixings']['keepouts']}
        for e in self.resite['fixings']:
            if e['id'] == 'SLV-U1':
                fx['SLV-U1'] = dict(fx['SLV-U1'], K=e['new_K'])
        for f in fx.values():
            for face in 'FB':
                res[face].append(('fixing keep-out', f['id'], Point(*f['K']).buffer(f['r_K'])))
        ksup1 = [e for e in self.resite['fixings'] if e['id'] == 'K-SUP-1'][0]
        for k in self.core['keepouts']:
            poly = Polygon(k['polygon'])
            if k['id'] == 'COLLAR-K-SUP-1':
                poly = box(*ksup1['collar_mm'])
            if k['id'] == 'future-rail-and-octave-protection':
                continue
            for lay in k['layers']:
                res['F' if lay == 'F.Cu' else 'B'].append(('support collar' if 'COLLAR' in k['id'] else 'bulk reserve', k['id'], poly))
        for e in self.resite['power_entry']:
            for face in 'FB':
                res[face].append(('power entry (H7)', e['id'], box(*e['rect'])))
        return res

    def site_reserve(self, res, occ):
        """Ruling 8 and the PD20 goal: the rail-protection reserve keeps 76 x 70 mm on the rear face and goes
        beside the cut-out where a free site exists."""
        best = None
        cut_d = self.cut
        free = ~occ['B']
        for (w, h) in ((76.0, 70.0), (70.0, 76.0)):
            for ix in range(0, 330, 2):
                for iy in range(0, 300, 2):
                    r = box(ix, iy, ix + w, iy + h)
                    if not self.kpoly.buffer(-EDGE, join_style=2).contains(r) or r.intersects(cut_d):
                        continue
                    d = r.distance(cut_d)
                    if best is not None and d >= best[0]:
                        continue
                    if hit(occ['B'], r.bounds):
                        continue
                    best = (d, [ix, iy, ix + w, iy + h])
        rec = [180, 220, 256, 290]
        if best is None:
            return {'id': 'future-rail-and-octave-protection', 'rect': rec, 'moved': False,
                    'note': 'no free 76 x 70 site beside the cut-out; kept on record'}
        return {'id': 'future-rail-and-octave-protection', 'record_rect': rec, 'rect': best[1], 'area_mm2': 5320.0,
                'distance_to_cut_out_mm': round(best[0], 2), 'moved': True, 'face': 'B.Cu'}

    # ------------------------------------------------------------------ ownership
    def ownership(self):
        parts = self.parts
        ics = [p for p in parts.values() if is_ic(p)]
        icset = {p.ref for p in ics}
        dec = {}
        for pk in self.io['physical_packages']:
            if pk.get('decouples_ref') and pk['ref'] in parts and pk['decouples_ref'] in icset:
                dec[pk['ref']] = pk['decouples_ref']
        sig = lambda net: net and net not in RAILS and net not in GROUND
        owner, rule = {}, {}
        for r, u in dec.items():
            owner[r], rule[r] = u, 1
        inv_net, nin_net, out_net = defaultdict(set), defaultdict(set), defaultdict(set)
        self.inv_pins = {}
        for u in ics:
            k = amp_kind(u)
            if not k:
                continue
            pins = {n: net for n, net, _ in u.pads}
            spec = AMP_PINS[k]
            for ip in spec['inv']:
                net = pins.get(ip)
                op = spec['pairs'].get(ip)
                follower = net is not None and op is not None and pins.get(op) == net
                if net and sig(net) and not follower:
                    inv_net[net].add(u.ref)
                    self.inv_pins.setdefault(u.ref, []).append(ip)
            for ip in spec['noninv']:
                if sig(pins.get(ip)):
                    nin_net[pins[ip]].add(u.ref)
            for ip in spec['out']:
                if sig(pins.get(ip)):
                    out_net[pins[ip]].add(u.ref)
        self.followers = sum(1 for u in ics if amp_kind(u) in OPA for ip in AMP_PINS[amp_kind(u)]['inv']
                             if {n: net for n, net, _ in u.pads}.get(ip) == {n: net for n, net, _ in u.pads}.get(AMP_PINS[amp_kind(u)]['pairs'][ip]))
        ic_nets = {u.ref: {net for _, net, _ in u.pads if sig(net)} for u in ics}
        net_ics = defaultdict(set)
        for u, ns in ic_nets.items():
            for n in ns:
                net_ics[n].add(u)

        def best_ic(cands, p):
            pn = {net for _, net, _ in p.pads if sig(net)}
            isl = p.fields.get('Island')
            return sorted(cands, key=lambda u: (-len(pn & ic_nets[u]), parts[u].fields.get('Island') != isl, u))[0]
        for p in parts.values():
            if p.ref in owner or is_ic(p):
                continue
            pn = [net for _, net, _ in p.pads if sig(net)]
            c2 = set().union(*[inv_net[n] for n in pn]) if pn else set()
            if c2:
                owner[p.ref], rule[p.ref] = best_ic(c2, p), 2
                continue
            c3 = set().union(*[nin_net[n] | out_net[n] for n in pn]) if pn else set()
            if c3:
                owner[p.ref], rule[p.ref] = best_ic(c3, p), 3
                continue
            c4 = set().union(*[net_ics[n] for n in pn]) if pn else set()
            if c4:
                owner[p.ref], rule[p.ref] = best_ic(c4, p), 4
        changed = True
        while changed:
            changed = False
            for p in parts.values():
                if p.ref in owner or is_ic(p):
                    continue
                pn = {net for _, net, _ in p.pads if sig(net)}
                cand = sorted({owner[q] for n in pn for q, _ in self.net_pads[n] if q in owner})
                if cand:
                    owner[p.ref], rule[p.ref] = cand[0], 5
                    changed = True
        for p in parts.values():
            if not is_ic(p) and p.ref not in owner:
                rule[p.ref] = 6
        self.owner, self.rule, self.dec = owner, rule, dec
        self.inv_net = inv_net
        return Counter(rule.values())

    def function_of(self, p):
        return p.fields.get('Block') or 'UNASSIGNED'


# ---------------------------------------------------------------------- local block layout
class Local:
    """A block laid out around its IC on a local 0.1 mm raster, IC at the origin."""
    N = 900

    def __init__(self):
        self.occ = np.zeros((self.N, self.N), dtype=bool)
        self.o = self.N // 2

    def to_c(self, r):
        return (int(math.floor(r[0] / RES)) + self.o, int(math.floor(r[1] / RES)) + self.o,
                int(math.ceil(r[2] / RES)) + self.o, int(math.ceil(r[3] / RES)) + self.o)

    def hit(self, r):
        x0, y0, x1, y1 = self.to_c(r)
        if x0 < 0 or y0 < 0 or x1 > self.N or y1 > self.N:
            return True
        return bool(self.occ[y0:y1, x0:x1].any())

    def mark(self, r):
        x0, y0, x1, y1 = self.to_c(r)
        self.occ[y0:y1, x0:x1] = True


DELTAS = sorted(((i * i + j * j), i * 0.25, j * 0.25) for i in range(-80, 81) for j in range(-80, 81))


def place_satellite(loc, p, anchor_pad, target, second=None):
    """Nearest free local pose with p's anchor pad nearest the target; rotations ordered by the second target."""
    lp = {n: xy for n, _, xy in p.local_pads()}
    ax, ay = lp[anchor_pad]
    rots = [0, 90, 180, 270]
    if second:
        sp, (sx, sy) = second
        def sc(a):
            dx, dy = rot(lp[sp][0] - ax, lp[sp][1] - ay, a)
            ox, oy = rot(ax, ay, a)
            return math.hypot(target[0] + dx - sx, target[1] + dy - sy)
        rots.sort(key=sc)
    for _, dx, dy in DELTAS:
        for a in rots:
            ox, oy = rot(ax, ay, a)
            x, y = target[0] + dx - ox, target[1] + dy - oy
            pose = (x, y, a, p.back ^ p.flip)
            r = p.world_rect(pose, GROW)
            if not loc.hit(r):
                return pose
    return None


def layout_block(model, ic, members):
    """Return {ref: local pose} and the local bbox (grown) of the block."""
    loc = Local()
    poses = {}
    ic_pose = (0.0, 0.0, 0.0, ic.back ^ ic.flip)
    poses[ic.ref] = ic_pose
    loc.mark(ic.world_rect(ic_pose, GROW))
    ic_pads = {n: (net, xy) for n, net, xy in ic.world_pads(ic_pose)}
    placed_pads = defaultdict(list)
    for n, (net, xy) in ic_pads.items():
        placed_pads[net].append(xy)
    order = []
    for m in members:
        r = model.rule.get(m.ref, 6)
        order.append(({1: 0, 2: 1, 3: 2}.get(r, 3), m.ref, m))
    order.sort()
    fails = []
    for _, _, m in order:
        r = model.rule.get(m.ref, 6)
        mp = {n: net for n, net, _ in m.pads}
        anchor, target, second = None, None, None
        if r == 1:
            for n, net in mp.items():
                if net in RAILS or (net not in GROUND and net in {v[0] for v in ic_pads.values()}):
                    sup = [xy for pn, (nn, xy) in ic_pads.items() if nn == net]
                    if sup:
                        anchor, target = n, sup[0]
                        break
        elif r == 2:
            for n, net in mp.items():
                if net in model.inv_net and ic.ref in model.inv_net[net]:
                    tgt = [xy for pn, (nn, xy) in ic_pads.items() if nn == net]
                    if tgt:
                        anchor, target = n, tgt[0]
                        break
        if anchor is None:
            # not a must-keep part: the pad that joins the block goes as near the block centre as is free,
            # so chains of parts fold into the block instead of running out of it
            for n, net in mp.items():
                if net and net not in GROUND and net not in RAILS and placed_pads.get(net):
                    anchor, target = n, (0.0, 0.0)
                    break
        if anchor is None:
            anchor = m.pads[0][0] if m.pads else None
            target = (0.0, 0.0)
        others = [(n, net) for n, net in mp.items() if n != anchor and net and net not in GROUND and net not in RAILS and placed_pads.get(net)]
        if others:
            second = (others[0][0], placed_pads[others[0][1]][0])
        pose = place_satellite(loc, m, anchor, target, second) if anchor is not None else None
        if pose is None:
            fails.append(m.ref)
            continue
        poses[m.ref] = pose
        loc.mark(m.world_rect(pose, GROW))
        for n, net, xy in m.world_pads(pose):
            placed_pads[net].append(xy)
    rects = [model.parts[r].world_rect(p, GROW) for r, p in poses.items()]
    bb = [min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)]
    return poses, bb, fails


# ---------------------------------------------------------------------- area plan and packing
def integral(a):
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.int32)
    s[1:, 1:] = np.cumsum(np.cumsum(a, axis=0, dtype=np.int32), axis=1)
    return s


def plan_rect(need_mm2, target, free_ii, taken_ii, face_ok, step=20):
    """Smallest-waste rectangle near target whose free area >= need, not meeting other function areas."""
    need = need_mm2 / (RES * RES)
    best = None
    for g in (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0):
        for r in (1.0, 0.67, 1.5, 0.5, 2.0, 0.33, 3.0):
            w = int(math.sqrt(need * g * r))
            h = int(need * g / max(w, 1))
            if w < 60 or h < 60 or w >= W or h >= H:
                continue
            ys = np.arange(0, H - h, step)
            xs = np.arange(0, W - w, step)
            Y, X = np.meshgrid(ys, xs, indexing='ij')
            fa = free_ii[Y + h, X + w] - free_ii[Y, X + w] - free_ii[Y + h, X] + free_ii[Y, X]
            tk = taken_ii[Y + h, X + w] - taken_ii[Y, X + w] - taken_ii[Y + h, X] + taken_ii[Y, X]
            ok = (fa >= need) & (tk == 0)
            ok &= face_ok[Y, X] & face_ok[Y + h - 1, X + w - 1] & face_ok[Y, X + w - 1] & face_ok[Y + h - 1, X]
            if not ok.any():
                continue
            cx, cy = (X + w / 2) * RES, (Y + h / 2) * RES
            d = np.hypot(cx - target[0], cy - target[1]) + 25.0 * (g - 1.0)
            d = np.where(ok, d, np.inf)
            i = np.unravel_index(np.argmin(d), d.shape)
            cand = (float(d[i]), [int(X[i]) * RES, int(Y[i]) * RES, (int(X[i]) + w) * RES, (int(Y[i]) + h) * RES], g, r)
            if best is None or cand[0] < best[0]:
                best = cand
        if best is not None and best[2] == g:
            break
    return best


def first_run(prof, w):
    if len(prof) < w:
        return None
    c = np.concatenate([[0], np.cumsum(prof, dtype=np.int32)])
    win = c[w:] - c[:-w]
    idx = np.flatnonzero(win == 0)
    return int(idx[0]) if len(idx) else None


def pack(blocks, rect, occ, columns, zone=None):
    """Shelf packing of block rectangles in rows (or columns) inside rect, first fit from the top-left.
    blocks: list of (key, w_mm, h_mm, sensitive). Returns {key: (x_mm, y_mm)} and overflow keys."""
    A = occ.T if columns else occ
    Z = (zone.T if columns else zone) if zone is not None else None
    x0, y0, x1, y1 = cells(rect)
    if columns:
        x0, y0, x1, y1 = y0, x0, y1, x1
    rows = []
    out, over = {}, []
    ch = int(round(ROW_CH / RES))
    for key, wmm, hmm, sens in blocks:
        w, h = int(math.ceil((hmm if columns else wmm) / RES)), int(math.ceil((wmm if columns else hmm) / RES))
        B = (A | Z) if (sens and Z is not None) else A
        done = None
        for row in rows:
            if h <= row[1] or row is rows[-1]:
                if row[0] + h > y1:
                    continue
                xi = first_run(B[row[0]:row[0] + h, x0:x1].any(axis=0), w)
                if xi is not None:
                    done = (x0 + xi, row[0])
                    if h > row[1] and row is rows[-1]:
                        row[1] = h
                    break
        if done is None:
            yn = rows[-1][0] + rows[-1][1] + ch if rows else y0
            while yn + h <= y1:
                xi = first_run(B[yn:yn + h, x0:x1].any(axis=0), w)
                if xi is not None:
                    done = (x0 + xi, yn)
                    rows.append([yn, h])
                    break
                yn += 5
        if done is None:
            over.append(key)
            continue
        xi, yi = done
        A[yi:yi + h, xi:xi + w] = True
        out[key] = ((yi * RES, xi * RES) if columns else (xi * RES, yi * RES))
    return out, over


def spill(blocks, near, occ, zone=None):
    """Last round only: a block that still does not fit goes to the free spot nearest its function area
    (an L-shaped extension of that area)."""
    out = {}
    for key, wmm, hmm, sens in blocks:
        w, h = int(math.ceil(wmm / RES)), int(math.ceil(hmm / RES))
        B = (occ | zone) if (sens and zone is not None) else occ
        ii = integral(B)
        ys = np.arange(0, H - h, 5)
        xs = np.arange(0, W - w, 5)
        Y, X = np.meshgrid(ys, xs, indexing='ij')
        s = ii[Y + h, X + w] - ii[Y, X + w] - ii[Y + h, X] + ii[Y, X]
        cx, cy = (X + w / 2) * RES, (Y + h / 2) * RES
        d = np.where(s == 0, np.hypot(cx - near[0], cy - near[1]), np.inf)
        i = np.unravel_index(np.argmin(d), d.shape)
        if not np.isfinite(d[i]):
            continue
        xi, yi = int(X[i]), int(Y[i])
        occ[yi:yi + h, xi:xi + w] = True
        out[key] = (xi * RES, yi * RES)
    return out


def trim_to_free(occ_f, r):
    """Shrink an area rectangle to the bounding box of its free cells (drops dead strips outside the outline,
    over reservations or in the cut-out)."""
    x0, y0, x1, y1 = cells(r)
    sub = ~occ_f[y0:y1, x0:x1]
    if not sub.any():
        return r
    ys = np.where(sub.any(axis=1))[0]
    xs = np.where(sub.any(axis=0))[0]
    return [max(r[0], (x0 + xs[0]) * RES), max(r[1], (y0 + ys[0]) * RES),
            min(r[2], (x0 + xs[-1] + 1) * RES), min(r[3], (y0 + ys[-1] + 1) * RES)]


def treemap(free, rect, items):
    """Slice the face's bounding rectangle into one rectangle per function, each holding free area in proportion
    to its need: split across the longer side, functions ordered by where they stand today (their target)."""
    ii = integral(free)

    def fa(r):
        x0, y0, x1, y1 = cells(r)
        return int(ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0])
    out = {}

    def rec(r, its):
        if len(its) == 1:
            out[its[0][0]] = [round(v, 2) for v in r]
            return
        ax = 0 if (r[2] - r[0]) >= (r[3] - r[1]) else 1
        its = sorted(its, key=lambda t: t[2][ax])
        tot = sum(t[1] for t in its)
        acc, k, best = 0.0, 1, None
        for i in range(1, len(its)):
            acc += its[i - 1][1]
            d = abs(acc / tot - 0.5)
            if best is None or d < best:
                best, k = d, i
        frac = sum(t[1] for t in its[:k]) / tot
        total = fa(r)
        lo, hi = r[ax], r[ax + 2]
        for _ in range(40):
            mid = (lo + hi) / 2
            left = list(r)
            left[ax + 2] = mid
            if fa(left) < frac * total:
                lo = mid
            else:
                hi = mid
        cut = round((lo + hi) / 2, 1)
        a, b = list(r), list(r)
        a[ax + 2] = cut
        b[ax] = cut
        rec(a, its[:k])
        rec(b, its[k:])
    rec(list(rect), items)
    return out


# ---------------------------------------------------------------------- driver
def protected_nets(footprints):
    """S13 budget row net -> board net. The board carries hashed net names, so each row's
    net is found through its parts_on_net (ref, pad) pairs."""
    rows = json.loads((ROOT / 'scripts/stack/studies/mc04_s13_node_cap_budget/budget.json').read_text())['rows']
    pad_net = {(f['ref'], p['num']): p['net'] for f in footprints for p in f['pads']}
    out = {}
    for r in rows:
        hits = Counter(pad_net[(q['ref'], q['pin'])] for q in r['parts_on_net'] if (q['ref'], q['pin']) in pad_net)
        if hits:
            out[r['net']] = hits.most_common(1)[0][0]
    return out


def run(extract, outdir, resite_path, rounds_max=3, edits_path=None):
    outdir = Path(outdir)
    resite = json.loads(Path(resite_path).read_text())
    m = Model(extract, resite)
    rule_counts = m.ownership()
    prot = set(protected_nets(m.extract['footprints']).values())
    res = m.reservations()

    base = {}
    allowed = np.zeros((H, W), dtype=bool)
    k_in = m.kpoly.buffer(-EDGE, join_style=2)
    mark_poly(allowed, k_in)
    cutm = np.zeros((H, W), dtype=bool)
    mark(cutm, [CUT[0] - EDGE, CUT[1] - EDGE, CUT[2] + EDGE, CUT[3] + EDGE])
    allowed &= ~cutm
    res_area = {}
    for face in 'FB':
        a = ~allowed.copy()
        rm = np.zeros((H, W), dtype=bool)
        for kind, rid, g in res[face]:
            if g.geom_type == 'Polygon' and g.equals(box(*g.bounds)):
                mark(rm, g.bounds)
            else:
                mark_poly(rm, g)
        base[face] = a | rm
        res_area[face] = {'outline_mm2': round(float(allowed.sum()) * RES * RES, 1),
                          'reserved_inside_mm2': round(float((rm & allowed).sum()) * RES * RES, 1)}
    # rail-protection reserve, re-sited beside the cut-out (Ruling 8)
    fixed, unlocked = {}, []
    for p in m.parts.values():
        if not p.locked:
            continue
        pose = (p.xy0[0], p.xy0[1], p.a0, p.back)
        r = p.world_rect(pose, 0.0)
        face = 'B' if p.back else 'F'
        inside_cut = box(*r).intersects(m.cut)
        on_res = any(box(*r).intersects(g) for kind, rid, g in res[face] if kind != 'K_connector strip (channel)'
                     and not (kind == 'fixing keep-out' and rid.startswith('POWER-') and p.fp.startswith('LoadWireTerminal')))
        if inside_cut or on_res or not k_in.contains(box(*r)):
            unlocked.append({'ref': p.ref, 'reason': 'in the cut-out' if inside_cut else ('on a reservation' if on_res else 'outside the outline')})
            continue
        p.pose = pose
        fixed[p.ref] = pose
    for ref, pose in fixed.items():
        p = m.parts[ref]
        mark(base['B' if pose[3] else 'F'], p.world_rect(pose, GROW))
        for t in p.th_rects(pose):
            mark(base['F' if pose[3] else 'B'], t)
    reserve = m.site_reserve(res, base)
    rr = reserve['rect']
    mark(base['B'], rr)
    res['B'].append(('rail-protection reserve', reserve['id'], box(*rr)))
    for face in 'FB':
        res_area[face]['free_mm2'] = round(float((~base[face]).sum()) * RES * RES, 1)

    # blocks
    ics = sorted([p for p in m.parts.values() if is_ic(p)], key=lambda p: p.ref)
    members = defaultdict(list)
    for r, u in m.owner.items():
        members[u].append(m.parts[r])
    blocks = []      # dict(key, ic, parts, face, function, sensitive)
    singles = []
    # Ruling 7: whole blocks change face when a face is over-full. Functions move B -> F (or F -> B) as a whole,
    # those already most on the other face first, until the two faces are about equally full.
    fneed = defaultdict(float)
    for u in ics:
        if u.ref in fixed:
            continue
        for q in [u] + [q for q in members[u.ref] if q.ref not in fixed]:
            fneed[(m.function_of(u), 'B' if u.back else 'F')] += q.area_grown() * ALLOW
    for q in m.parts.values():
        if not is_ic(q) and q.ref not in m.owner and q.ref not in fixed:
            fneed[(m.function_of(q), 'B' if q.back else 'F')] += q.area_grown() * ALLOW
    tot = {f: sum(v for (fn, fc), v in fneed.items() if fc == f) for f in 'FB'}
    fill = {f: tot[f] / res_area[f]['free_mm2'] for f in 'FB'}
    src = 'B' if fill['B'] > fill['F'] else 'F'
    dst = 'F' if src == 'B' else 'B'
    moved_functions = []
    cands = sorted({fn for (fn, fc) in fneed if fc == src},
                   key=lambda fn: (-fneed.get((fn, dst), 0.0) / (fneed.get((fn, dst), 0.0) + fneed[(fn, src)]), fn))
    for fn in cands:
        if tot[src] / res_area[src]['free_mm2'] <= tot[dst] / res_area[dst]['free_mm2']:
            break
        v = fneed[(fn, src)]
        if (tot[dst] + v) / res_area[dst]['free_mm2'] > (tot[src] - v) / res_area[src]['free_mm2'] + 0.05 and moved_functions:
            continue
        moved_functions.append(fn)
        tot[src] -= v
        tot[dst] += v
    for u in ics:
        orig = 'B' if u.back else 'F'
        face = dst if (orig == src and m.function_of(u) in moved_functions and u.ref not in fixed and not u.th) else orig
        bback = face == 'B'
        u.flip = u.back != bback
        keep = []
        for q in members[u.ref]:
            if q.ref in fixed:
                continue
            if q.back != bback and (q.th or q.fp.startswith('Potentiometer')):
                singles.append(q)
                continue
            q.flip = q.back != bback
            keep.append(q)
        blocks.append({'key': u.ref, 'ic': u, 'parts': keep, 'face': face, 'function': m.function_of(u),
                       'fixed_ic': u.ref in fixed, 'changed_face': u.flip})
    for q in m.parts.values():
        if not is_ic(q) and q.ref not in m.owner and q.ref not in fixed:
            orig = 'B' if q.back else 'F'
            if orig == src and m.function_of(q) in moved_functions and not q.th and not q.fp.startswith('Potentiometer'):
                q.flip = True
    for q in singles:
        q.flip = False
    for p in m.parts.values():
        if not is_ic(p) and p.ref not in m.owner and p.ref not in fixed:
            singles.append(p)
    for q in singles:
        blocks.append({'key': q.ref, 'ic': q, 'parts': [], 'face': 'B' if (q.back ^ q.flip) else 'F', 'function': m.function_of(q),
                       'fixed_ic': False, 'single': True, 'changed_face': q.flip})
    for b in blocks:
        allp = [b['ic']] + b['parts']
        b['sensitive'] = any(p.symbol in DS97 or any(net in prot for _, net, _ in p.pads) for p in allp)
        b['island'] = b['ic'].fields.get('Island', '')
    # sizing
    need = defaultdict(float)
    tgt = defaultdict(list)
    for b in blocks:
        if b['fixed_ic']:
            continue
        for p in [b['ic']] + b['parts']:
            need[(b['function'], b['face'])] += p.area_grown() * ALLOW
            tgt[(b['function'], b['face'])].append(p.xy0)
    sizing = {'moved_functions': {'from': src, 'to': dst, 'functions': moved_functions}}
    for face in 'FB':
        tot = sum(v for (f, fc), v in need.items() if fc == face)
        sizing[face] = {'need_mm2': round(tot, 1), 'free_mm2': res_area[face]['free_mm2'],
                        'fill': round(tot / res_area[face]['free_mm2'], 3)}
    if any(sizing[f]['need_mm2'] > sizing[f]['free_mm2'] for f in 'FB'):
        return {'stop': 'courtyard area needed exceeds free area', 'sizing': sizing}
    zone = np.zeros((H, W), dtype=bool)
    mark(zone, [CUT[0] - PD_GOAL, CUT[1] - PD_GOAL, CUT[2] + PD_GOAL, CUT[3] + PD_GOAL])
    slots = [(g['slot'], d) for g, d in m.link_geom.values()]
    factor = defaultdict(lambda: 1.0)
    factor_changed = {}
    edited = json.loads(Path(edits_path).read_text())['functions'] if edits_path else []
    log = []

    def ok(occ_f, r, R, sens):
        if R is not None and not (r[0] >= R[0] and r[1] >= R[1] and r[2] <= R[2] and r[3] <= R[3]):
            return False
        if hit(occ_f, r):
            return False
        return not (sens and hit(zone, r))

    def th_free(p, pose):
        if not p.th_pads:
            return True
        other = occ['F' if pose[3] else 'B']
        return not any(hit(other, t) for t in p.th_rects(pose))

    def near_free(p, anchor, target, R, occ_f, sens, back, second=None, limit=None, angles=(0, 90, 180, 270)):
        first_in_R = None
        lp = {n: xy for n, _, xy in p.local_pads()}
        ax, ay = lp[anchor] if anchor in lp else (0.0, 0.0)
        rots = list(angles)
        if second and second[0] in lp:
            sp, (sx, sy) = second
            def sc(a):
                dx, dy = rot(lp[sp][0] - ax, lp[sp][1] - ay, a)
                return math.hypot(target[0] + dx - sx, target[1] + dy - sy)
            rots.sort(key=sc)
        passes = [R, [R[0] - NEAR_EDGE, R[1] - NEAR_EDGE, R[2] + NEAR_EDGE, R[3] + NEAR_EDGE], None] if R is not None else [None]
        for Rr in passes:
            for dd, dx, dy in DELTAS:
                if Rr is not R and limit is not None and R is not None and math.sqrt(dd) * 0.25 > limit and first_in_R is not None:
                    break
                for a in rots:
                    ox, oy = rot(ax, ay, a)
                    pose = (target[0] + dx - ox, target[1] + dy - oy, a, back)
                    if ok(occ_f, p.world_rect(pose, GROW), Rr, sens) and th_free(p, pose):
                        if Rr is R and limit is not None and math.sqrt(dd) * 0.25 > limit:
                            # must-keep distance beats staying inside the area: look past the edge first
                            first_in_R = pose
                            break
                        return pose, Rr is R
                else:
                    continue
                break
        if first_in_R is not None:
            return first_in_R, True
        # wide fallback: the free spot nearest the target anywhere on the face
        r0 = p.world_rect((0.0, 0.0, 0, back), GROW)
        # a through-hole part also needs its whole footprint clear on the other face here (conservative)
        blocked = (occ_f | occ['F' if back else 'B']) if p.th_pads else occ_f.copy()
        got = spill([(p.ref, r0[2] - r0[0], r0[3] - r0[1], sens)], target, blocked, zone)
        if p.ref in got:
            gx, gy = got[p.ref]
            return (gx - r0[0], gy - r0[1], 0, back), False
        return None, False

    def ic_rect_ok(occ_f, p, cx, cy, R, sens, back):
        c = p.local_cy()
        pose = (cx - (c[0] + c[2]) / 2, cy - (c[1] + c[3]) / 2, 0, back)
        return pose if ok(occ_f, p.world_rect(pose, GROW), R, sens) and th_free(p, pose) else None

    best_round = None
    for rnd in range(1, rounds_max + 1):
        occ = {f: base[f].copy() for f in 'FB'}
        poses, how = {}, {}
        for ref, pose in fixed.items():
            poses[ref] = pose
            how[ref] = 'fixed (locked)'
        rects = {}
        for face in 'FB':
            funcs = sorted({f for (f, fc) in need if fc == face})
            items = [(f, need[(f, face)] * factor[(f, face)], tuple(np.mean(tgt[(f, face)], axis=0))) for f in funcs]
            tmap = treemap(~occ[face], [4.0, 8.0, 314.0, 292.0], items)
            hc = FUNC_CH / 2
            for f in funcs:
                r0 = tmap[f]
                rect = trim_to_free(occ[face], [r0[0] + hc, r0[1] + hc, r0[2] - hc, r0[3] - hc])
                t = np.mean(tgt[(f, face)], axis=0)
                rects[(f, face)] = {'rect': [round(v, 2) for v in rect], 'need_mm2': round(need[(f, face)] * factor[(f, face)], 1),
                                    'target': [round(t[0], 1), round(t[1], 1)],
                                    'free_mm2': round(float((~occ[face][cells(rect)[1]:cells(rect)[3], cells(rect)[0]:cells(rect)[2]]).sum()) * RES * RES, 1)}
            for e in edited:
                if e['face'] == face and e.get('rect') and (e['function'], face) in rects:
                    rr = e['rect']
                    rects[(e['function'], face)]['rect'] = rr
                    rects[(e['function'], face)]['source'] = 'area-plan.json'
                    rects[(e['function'], face)]['free_mm2'] = round(float((~occ[face][cells(rr)[1]:cells(rr)[3], cells(rr)[0]:cells(rr)[2]]).sum()) * RES * RES, 1)
                    if e.get('edit'):
                        rects[(e['function'], face)]['edited'] = e['edit']
        # fixed-IC blocks: satellites around the locked IC
        order_fn = sorted({(b['function'], b['face']) for b in blocks}, key=lambda k: -need.get(k, 0.0))
        def place_block(b, ic_pose, R):
            face = b['face']
            ic = b['ic']
            sens = b['sensitive']
            if b['key'] not in poses:
                poses[ic.ref] = ic_pose
            mark(occ['B' if ic_pose[3] else 'F'], ic.world_rect(ic_pose, GROW))
            for t in ic.th_rects(ic_pose):
                mark(occ['F' if ic_pose[3] else 'B'], t)
            icp = {n: (net, xy) for n, net, xy in ic.world_pads(ic_pose)}
            placed_pads = defaultdict(list)
            for n, (net, xy) in icp.items():
                placed_pads[net].append(xy)
            order = sorted(b['parts'], key=lambda q: ({1: 0, 2: 1, 3: 2}.get(m.rule.get(q.ref, 6), 3), q.ref))
            back = face == 'B'
            for q in order:
                r = m.rule.get(q.ref, 6)
                mp = {n: net for n, net, _ in q.pads}
                anchor = target = second = None
                anchor_is_mk = False
                if r == 1:
                    for n, net in mp.items():
                        sup = [xy for pn, (nn, xy) in icp.items() if nn == net and net not in GROUND]
                        if sup:
                            anchor, target, anchor_is_mk = n, sup[0], True
                            break
                elif r == 2:
                    for n, net in mp.items():
                        if net in m.inv_net and ic.ref in m.inv_net[net]:
                            tg = [xy for pn, (nn, xy) in icp.items() if nn == net]
                            if tg:
                                anchor, target, anchor_is_mk = n, tg[0], True
                                break
                elif r == 3:
                    for n, net in mp.items():
                        tg = [xy for pn, (nn, xy) in icp.items() if nn == net and net not in GROUND and net not in RAILS]
                        if tg:
                            anchor, target = n, tg[0]
                            break
                if anchor is None:
                    for n, net in mp.items():
                        if net and net not in GROUND and net not in RAILS and placed_pads.get(net):
                            anchor, target = n, placed_pads[net][0]
                            break
                if anchor is None:
                    anchor, target = (q.pads[0][0] if q.pads else None), (ic_pose[0], ic_pose[1])
                oth = [(n, net) for n, net in mp.items() if n != anchor and net and net not in GROUND and net not in RAILS and placed_pads.get(net)]
                if oth:
                    second = (oth[0][0], placed_pads[oth[0][1]][0])
                lim = {1: M1_MM, 2: M2_MM}.get(r) if anchor_is_mk else None
                pose, inside = near_free(q, anchor, target, R, occ[face], sens, back, second, lim)
                if pose is None:
                    continue
                poses[q.ref] = pose
                how[q.ref] = 'in its area' if inside else 'outside its area (nearest free spot)'
                mark(occ[face], q.world_rect(pose, GROW))
                for t in q.th_rects(pose):
                    mark(occ['F' if face == 'B' else 'B'], t)
                for n, net, xy in q.world_pads(pose):
                    placed_pads[net].append(xy)
        for b in blocks:
            if b['fixed_ic']:
                place_block(b, fixed[b['ic'].ref], None)
        for (f, face) in order_fn:
            keys = [k for k in rects if k[1] == face and (k[0] == f or k[0].startswith(f + '#')) and rects[k]['rect']]
            keys.sort(key=lambda k: (k[0] != f, k[0]))
            fb = [b for b in blocks if b['function'] == f and b['face'] == face and not b['fixed_ic'] and not b.get('single')]
            fb.sort(key=lambda b: (b['island'], b['key']))
            shelves = {}
            for key in keys:
                R = rects[key]['rect']
                cx, cy = (R[0] + R[2]) / 2, (R[1] + R[3]) / 2
                ns = min(slots, key=lambda s_: math.hypot((s_[0][0] + s_[0][2]) / 2 - cx, (s_[0][1] + s_[0][3]) / 2 - cy))
                cols = (ns[0][3] - ns[0][1]) > (ns[0][2] - ns[0][0])
                rects[key]['rows'] = 'columns (nearest slot long side along y)' if cols else 'rows (nearest slot long side along x)'
                shelves[key] = {'cols': cols, 'u': None, 'v': None, 'h': 0.0, 'done': False}
            back = face == 'B'
            for b in fb:
                ic = b['ic']
                s_ = math.sqrt(sum(p.area_grown() for p in [ic] + b['parts']) * 1.35)
                c = ic.local_cy()
                s_ = max(s_, c[2] - c[0] + 1.0, c[3] - c[1] + 1.0)
                pose, R_used = None, None
                for key in keys:
                    sh = shelves[key]
                    if sh['done']:
                        continue
                    R = rects[key]['rect']
                    # u runs along the row, v across rows
                    U0, V0, U1, V1 = (R[1], R[0], R[3], R[2]) if sh['cols'] else (R[0], R[1], R[2], R[3])
                    if sh['u'] is None:
                        sh['u'], sh['v'], sh['h'] = U0, V0, 0.0
                    while pose is None:
                        if sh['v'] + min(s_, V1 - V0) > V1 + 1e-9:
                            sh['done'] = True
                            break
                        u = sh['u']
                        while u + s_ <= U1 + 1e-9:
                            cu, cv = u + s_ / 2, sh['v'] + s_ / 2
                            cx_, cy_ = (cv, cu) if sh['cols'] else (cu, cv)
                            pp = ic_rect_ok(occ[face], ic, cx_, cy_, R, b['sensitive'], back)
                            if pp:
                                pose = pp
                                sh['u'] = u + s_
                                sh['h'] = max(sh['h'], s_)
                                break
                            u += 1.0
                        if pose is None:
                            sh['v'] += max(sh['h'], s_) + ROW_CH
                            sh['u'], sh['h'] = U0, 0.0
                    if pose is not None:
                        R_used = R
                        break
                if pose is None:
                    tg = rects[(f, face)]['target'] if (f, face) in rects else list(np.mean(tgt[(f, face)], axis=0))
                    pose, _ = near_free(ic, ic.pads[0][0], tuple(tg), None, occ[face], b['sensitive'], back, angles=(0,))
                    how[ic.ref] = 'outside its area (nearest free spot)'
                else:
                    how[ic.ref] = 'in its area (row)'
                if pose is None:
                    continue
                poses[ic.ref] = pose
                place_block(b, pose, R_used)
            # single-part blocks of this function: trimmers kept on their face, loose parts
            for b in [b for b in blocks if b['function'] == f and b['face'] == face and b.get('single')]:
                q = b['ic']
                o = m.owner.get(q.ref)
                tg = poses[o][:2] if o in poses else ((rects[keys[0]]['rect'][0], rects[keys[0]]['rect'][1]) if keys else tuple(np.mean(tgt[(f, face)], axis=0)))
                R = rects[keys[0]]['rect'] if keys else None
                pose, inside = near_free(q, q.pads[0][0] if q.pads else None, tuple(tg), R, occ[face], b['sensitive'], face == 'B')
                if pose is None:
                    continue
                poses[q.ref] = pose
                how[q.ref] = ('loose parts row' if m.rule.get(q.ref) == 6 else 'kept face, next to its block') + ('' if inside else ', outside its area')
                mark(occ[face], q.world_rect(pose, GROW))
                for t in q.th_rects(pose):
                    mark(occ['F' if face == 'B' else 'B'], t)
        outside = Counter()
        for b in blocks:
            for p in [b['ic']] + b['parts']:
                if 'outside' in how.get(p.ref, ''):
                    outside[(b['function'], b['face'])] += 1
        allp = {p.ref for b in blocks for p in [b['ic']] + b['parts']}
        missing = sorted(allp - set(poses))
        log.append({'round': rnd, 'parts_outside_their_area': sum(outside.values()),
                    'functions_with_parts_outside': [{'function': f, 'face': fc, 'parts': n} for (f, fc), n in sorted(outside.items())],
                    'unplaced': len(missing)})
        score = (len(missing), sum(outside.values()))
        if best_round is None or score < best_round[0]:
            best_round = (score, rnd, dict(poses), dict(how), {k: dict(v) for k, v in rects.items()}, list(missing))
        if (not outside and not missing) or rnd == rounds_max:
            break
        for (f, fc), n in outside.items():
            factor[(f, fc)] *= 1.25
            factor_changed[(f, fc)] = True
    _, kept_round, poses, how, rects, missing = best_round
    log.append({'kept_round': kept_round, 'rule': 'the round with the fewest unplaced parts, then the fewest parts outside their area'})
    unplaced = missing
    spilled = [{'ref': r, 'how': h} for r, h in sorted(how.items()) if 'outside' in h]
    fixed_moved = []
    blocks_world = []
    for b in blocks:
        rs = [m.parts[p.ref].world_rect(poses[p.ref], 0.0) for p in [b['ic']] + b['parts'] if p.ref in poses]
        if rs:
            blocks_world.append({'block': b['key'], 'face': b['face'], 'function': b['function'],
                                 'rect': [round(min(r[0] for r in rs), 2), round(min(r[1] for r in rs), 2),
                                          round(max(r[2] for r in rs), 2), round(max(r[3] for r in rs), 2)],
                                 'how': how.get(b['ic'].ref, '')})
    flipped = sorted(p.ref for b in blocks for p in [b['ic']] + b['parts'] if p.flip and p.ref in poses)
    out = {
        'poses': {r: [round(v[0] + TX, 4), round(v[1] + TY, 4), round(v[2] % 360, 4), bool(v[3])] for r, v in sorted(poses.items())},
        'flipped': flipped,
        'changed_face_blocks': sorted(b['key'] for b in blocks if b.get('changed_face')),
        'unplaced': sorted(set(unplaced)),
        'dropped_headers': m.dropped_headers, 'dropped_service_holes': m.dropped_service,
        'holes_kept': sorted(m.holes), 'k_sup_1': [e for e in resite['fixings'] if e['id'] == 'K-SUP-1'][0],
        'fixed_locked': sorted(fixed), 'unlocked': unlocked, 'fixed_block_satellites_moved': fixed_moved,
    }
    plan = {
        'status': 'CANDIDATE area plan, drafted by k_rows.py; executor edits recorded in "edits"; unvalidated draft',
        'frame': 'panel mm (board = panel + (100, 50))',
        'b20_to_panel': {'transform': 'X = x_B20 + 1, Y = 93 - y_B20 (B20 seen from its back, mirrored in y; USB edge at the left wall)',
                         'B20_outline_panel': [1, 8, 111, 93], 'envelope_with_leg_bases_panel': [-2, 5, 114, 96],
                         'usb_opening_panel': [0.5, 67.49], 'J6_origin_panel': [8.0, 45.0], 'J7_origin_panel': [8.0, 32.0],
                         'note': 'J6/J7 wire entries face the left wall today (conflict 2, requirement P1)'},
        'cut_out': list(CUT), 'outline': OUTLINE,
        'parameters': {'clearance_mm': 0.35, 'edge_margin_mm': EDGE, 'routing_allowance': ALLOW, 'row_channel_mm': ROW_CH,
                       'function_channel_mm': FUNC_CH, 'k_connector_strip_mm': KC_STRIP, 'pd20_goal_mm': PD_GOAL},
        'reservation_area': res_area, 'sizing': sizing,
        'rail_protection_reserve': reserve,
        'functions': [{'function': f, 'face': face, **v} for (f, face), v in sorted(rects.items())],
        'rounds': log, 'outside_their_area': spilled,
        'ownership_rule_counts': {str(k): v for k, v in sorted(rule_counts.items())},
        'blocks': len(blocks), 'single_part_blocks': sum(1 for b in blocks if b.get('single')),
        'opa_follower_sections': m.followers,
        'edits': [{'function': e['function'], 'face': e['face'], 'rect': e['rect'], 'edit': e['edit']} for e in edited if e.get('edit')],
        'area_plan_file': str(edits_path) if edits_path else None,
        'reservations': {f: [[k, i, [round(v, 3) for v in g.bounds]] for k, i, g in res[f]] for f in 'FB'},
        'block_rects': blocks_world,
        'placement_how': dict(Counter(how.values())),
    }
    owner = {r: m.owner.get(r) for r in m.parts}
    meta = {'owner': owner, 'rule': {r: m.rule.get(r) for r in m.parts}, 'dec': m.dec,
            'inv_pins': m.inv_pins, 'reservations': {f: [[k, i, list(g.bounds)] for k, i, g in res[f]] for f in 'FB'},
            'block_of': {p.ref: b['key'] for b in blocks for p in [b['ic']] + b['parts']},
            'block_function': {b['key']: [b['function'], b['face']] for b in blocks}}
    return {'out': out, 'plan': plan, 'meta': meta}


if __name__ == '__main__':
    r = run(sys.argv[1], sys.argv[2], HERE / 'link-resite.json', edits_path=(sys.argv[3] if len(sys.argv) > 3 else None))
    od = Path(sys.argv[2])
    od.mkdir(parents=True, exist_ok=True)
    if 'stop' in r:
        print(json.dumps(r, indent=1))
        sys.exit(3)
    (od / 'poses.json').write_text(json.dumps(r['out'], indent=1) + '\n')
    (od / 'plan-draft.json').write_text(json.dumps(r['plan'], indent=1) + '\n')
    (od / 'meta.json').write_text(json.dumps(r['meta']) + '\n')
    print(json.dumps({k: r['plan'][k] for k in ('sizing', 'rounds', 'ownership_rule_counts', 'blocks', 'single_part_blocks', 'rail_protection_reserve')}, indent=1))
    print('unplaced', len(r['out']['unplaced']), 'flipped', len(r['out']['flipped']), 'unlocked', r['out']['unlocked'][:10], 'outside', len(r['plan']['outside_their_area']), r['plan']['placement_how'])
