"""JR block relief study (DS-327): the shared host model of one board. Host python with shapely (the study venv).

A board model is built from three oracle records of the same board: relief_oracle.py (footprints, poses, sheet files,
KiCad's own courtyard polygons), census_oracle.py (pads with their outline polygons, rule areas, Edge.Cuts, the native
ratsnest after an in-memory refill) and mc04_k_replace/extract_k.py (the pad records that front_replace/metrics.py reads).
Family, instance and role come from blocks.py (the relief analysis rule: the instance named in the schematic sheet file,
the role from the symbol placement in that sheet). A moved part is translated in the board frame by (dx, dy); a face
change mirrors the part about the vertical line through its position (KiCad's left-right flip at the footprint
position) and swaps F and B of its copper and courtyard. Nothing here reads or writes a board file.
Unvalidated draft tooling.
"""
import copy
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_replace'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import blocks  # noqa: E402

DEF_OFFSET = (100.0, 50.0)
FAMILIES = ('envelope', 'offset', 'mix4_vca', 'wavefolder', 'noise')
FINE_PITCH_MM = 0.65
EPS = 1e-6
TOUCH_MM = 1e-4  # touch() tolerance; courtyard STRtree queries are widened by it (DS-339 defect fix)
GUARD_SLACK_MM = float(os.environ.get('JRG_GUARD_SLACK_MM', '0'))  # DS-337 guard_slack_mm
RULE_P = os.environ.get('JRC_RULE')  # DS-339/DS-340 run C: placement-distance-rule.json; unset keeps the relief guard
UNASSIGNED_REACH_MM = float(os.environ.get('JRC_UNASSIGNED_REACH_MM', '5.0'))  # run C seat window beyond the region box
BOARD_KEY = {'osc-jack-right': ('jr', 'JR'), 'osc-core': ('k', 'K')}


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def jload(p):
    return json.loads(Path(p).read_text())


def poly_nm(pts):
    return Polygon([(x / 1e6, y / 1e6) for x, y in pts]).buffer(0)


def rings_poly(rs):
    gs = [Polygon([(x / 1e6, y / 1e6) for x, y in r['outline']], [[(x / 1e6, y / 1e6) for x, y in h] for h in r['holes']]).buffer(0) for r in rs]
    return unary_union(gs) if gs else None


def touch(a, b):
    """Courtyards that touch or overlap: KiCad's courtyard test counts a shared edge as an overlap."""
    return a.distance(b) <= TOUCH_MM


def other_face(side):
    return 'B.Cu' if side == 'F.Cu' else 'F.Cu'


class Board:
    def __init__(self, board_id, copy_dir, fp_p, oracle_p, extract_p, lock_p):
        self.board_id = board_id
        self.key, self.suffix = BOARD_KEY[board_id]
        self.blocks = blocks.board_blocks(copy_dir, self.key)
        self.defn = jload(ROOT / f'design/boards/{board_id}.json')
        fp = jload(fp_p)
        orc = jload(oracle_p)
        self.extract = jload(extract_p)
        self.oracle = orc
        self.lock_refs = self._lock_refs(lock_p)
        edges = orc['edges']
        self.outline = unary_union(list(polygonize([LineString([(e[0] / 1e6, e[1] / 1e6), (e[2] / 1e6, e[3] / 1e6)]) for e in edges])))
        self.parts = {}
        pads_by = defaultdict(list)
        for p in orc['pads']:
            pads_by[p['ref']].append(p)
        for f in fp['footprints']:
            r = f['ref']
            info = self.blocks['parts'].get(r) or {}
            cy = {}
            for lname, side in (('F.CrtYd', 'F.Cu'), ('B.CrtYd', 'B.Cu')):
                g = rings_poly(f['courtyards'].get(lname, []))
                if g is not None and not g.is_empty:
                    cy[side] = g
            pads = []
            for p in sorted(pads_by.get(r, []), key=lambda q: (natural(q['pad']), q['uuid'])):
                pads.append({'pad': p['pad'], 'net': p['net'], 'layers': list(p['layers']), 'smd': bool(p['smd_attr']),
                             'drill': p['drill'], 'npth': p['npth'], 'c': (p['xy'][0] / 1e6, p['xy'][1] / 1e6),
                             'hole': Point(p['xy'][0] / 1e6, p['xy'][1] / 1e6).buffer(p['drill'] / 2e6) if p['drill'] else None,
                             'g': poly_nm(p['poly']) if p['poly'] else None, 'uuid': p['uuid']})
            self.parts[r] = {'ref': r, 'side': f['side'], 'xy': (f['xy'][0] / 1e6, f['xy'][1] / 1e6), 'rot': f['rot_deg'],
                             'locked': f['locked'], 'fpid': f['fpid'], 'sheet': f['sheetfile'], 'cy': cy, 'pads': pads,
                             'block_type': info.get('block_type'), 'instance': info.get('instance'), 'role': info.get('role'),
                             'role_key': info.get('role_key')}
        self.regions = defaultdict(dict)
        for rg in self.defn.get('regions') or []:
            r = rg['rect']
            g = box(r[0] + DEF_OFFSET[0], r[1] + DEF_OFFSET[1], r[2] + DEF_OFFSET[0], r[3] + DEF_OFFSET[1])
            prev = self.regions[rg['instance']].get(rg['side'])
            self.regions[rg['instance']][rg['side']] = g if prev is None else prev.union(g)
        for inst in self.regions:
            for side in list(self.regions[inst]):
                self.regions[inst][side] = self.regions[inst][side].intersection(self.outline)
        # DS-339: unassigned board area per face (outline less every instance region of that face)
        self.unassigned = {s: self.outline.difference(unary_union([rg[s] for rg in self.regions.values() if rg.get(s) is not None]))
                           for s in ('F.Cu', 'B.Cu')}
        self.pad_keepouts = defaultdict(list)
        for k in orc['keepouts']:
            if k.get('pads') and len(k['poly']) >= 3:
                g = poly_nm(k['poly'])
                for l in k['layers']:
                    self.pad_keepouts[l].append((k['name'], g))

    def _lock_refs(self, lock_p):
        lk = jload(lock_p)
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
        walk(lk)
        return refs

    # -- what may move -------------------------------------------------------------------------------------------
    def movable(self, ref):
        p = self.parts[ref]
        if p['locked'] or ref in self.lock_refs:
            return False, 'locked or in the placement lock'
        if ref.startswith('J7') and len(ref) == 7:
            return False, 'FH12 connector'
        if p['block_type'] not in FAMILIES or not p['instance'] or p['instance'] == 'no region':
            return False, 'outside the five block families'
        if p['instance'] not in self.regions:
            return False, 'instance has no region'
        if ref.startswith(('J', 'H', 'MH', 'TP')):
            return False, 'connector, hole or test terminal'
        return True, None

    def is_fine_pitch(self, ref):
        cs = [q['c'] for q in self.parts[ref]['pads'] if q['smd'] and q['g'] is not None]
        if len(cs) < 6:
            return False
        dmin = min(math.dist(a, b) for i, a in enumerate(cs) for b in cs[i + 1:])
        return dmin <= FINE_PITCH_MM + 1e-6

    def pitch(self, ref):
        cs = [q['c'] for q in self.parts[ref]['pads'] if q['smd'] and q['g'] is not None]
        if len(cs) < 2:
            return None
        return round(min(math.dist(a, b) for i, a in enumerate(cs) for b in cs[i + 1:]), 4)


def moved_part(p, dx, dy, flip=False):
    """A copy of part p translated by (dx, dy) after an optional left-right flip at its position."""
    q = copy.copy(p)
    x0, y0 = p['xy']

    def tf(g):
        if g is None:
            return None
        if flip:
            g = affinity.scale(g, xfact=-1.0, yfact=1.0, origin=(x0, y0))
        return affinity.translate(g, dx, dy)

    def tp(c):
        x, y = c
        if flip:
            x = 2 * x0 - x
        return (round(x + dx, 6), round(y + dy, 6))
    sw = {'F.Cu': 'B.Cu', 'B.Cu': 'F.Cu'}
    q['cy'] = {(sw[s] if flip else s): tf(g) for s, g in p['cy'].items()}
    q['pads'] = [{**pd, 'g': tf(pd['g']), 'hole': tf(pd.get('hole')), 'c': tp(pd['c']), 'layers': [sw.get(l, l) for l in pd['layers']] if flip and len(pd['layers']) == 1 else pd['layers']}
                 for pd in p['pads']]
    q['side'] = sw[p['side']] if flip else p['side']
    q['xy'] = (round(x0 + dx, 6), round(y0 + dy, 6))
    q['flipped'] = bool(p.get('flipped')) ^ flip
    return q


class State:
    """Mutable placement state over a Board: the current geometry of every part, and the legality tests."""

    def __init__(self, B, rules=None):
        self.B = B
        self.rules = rules   # via_legality.Rules: with it, legal() also keeps pad-to-pad, pad-to-hole and edge clearances
        self.outline_edge = B.outline.boundary
        self.cur = {r: p for r, p in B.parts.items()}
        self.moves = {}
        self.base_overlap = {}
        self.base_outside = {}
        self._allowed = {}
        self._index()
        for r, p in B.parts.items():
            self.base_outside[r] = self.outside_area(p)
        for side in ('F.Cu', 'B.Cu'):
            for r, p in B.parts.items():
                g = p['cy'].get(side)
                if g is None:
                    continue
                for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):
                    rr = self.cy_refs[side][o]
                    if rr != r and touch(g, B.parts[rr]['cy'][side]):
                        self.base_overlap[(side, r, rr)] = g.intersection(B.parts[rr]['cy'][side]).area

    def _pad_items(self, ref, p):
        out = []
        for i, pd in enumerate(p['pads']):
            if pd['g'] is not None:
                cu = frozenset(l for l in pd['layers'] if l.endswith('.Cu'))
                out.append((ref, i, pd['g'], cu, pd['net'], False))
            if pd.get('hole') is not None:
                out.append((ref, i, pd['hole'], None, pd['net'], True))
        return out

    def clear_need(self, a, b):
        """Required distance between two pad items (copper or hole), or None when they cannot conflict."""
        R = self.rules
        if a[5] or b[5]:
            if a[5] and b[5]:
                return R.hole_hole
            other = b if a[5] else a
            return R.hole_cl if other[3] else None
        if not (a[3] & b[3]):
            return None
        if a[4] and a[4] == b[4]:
            return 0.0
        return R.cl(a[4] or 'Default', b[4] or 'Default')

    def _index(self):
        self.hole_list = [(r, pd['hole']) for r in sorted(self.cur) for pd in self.cur[r]['pads'] if pd.get('hole') is not None]
        self.hole_tree = STRtree([h for _, h in self.hole_list])
        if self.rules is not None:
            self.pad_list = [it for r in sorted(self.cur) for it in self._pad_items(r, self.cur[r])]
            self.pad_tree = STRtree([it[2] for it in self.pad_list])
        self.cy_refs, self.cy_tree = {}, {}
        for side in ('F.Cu', 'B.Cu'):
            refs = sorted(r for r, p in self.cur.items() if side in p['cy'])
            self.cy_refs[side] = refs
            self.cy_tree[side] = STRtree([self.cur[r]['cy'][side] for r in refs])

    def B_hole(self, rr, hg):
        """The base geometry of a hole of part rr (the same hole as hg, by centre order) for the base comparison."""
        cur = [pd['hole'] for pd in self.cur[rr]['pads'] if pd.get('hole') is not None]
        base = [pd['hole'] for pd in self.B.parts[rr]['pads'] if pd.get('hole') is not None]
        for c, b in zip(cur, base):
            if c is hg:
                return b
        return hg

    def outside_area(self, p):
        inst = p['instance']
        reg = self.B.regions.get(inst, {})
        tot = 0.0
        for side, g in p['cy'].items():
            r = reg.get(side)
            if RULE_P:
                r = self.allowed(inst, side)
            tot += g.area if r is None else g.difference(r).area
        return tot

    def allowed(self, inst, side):
        """DS-339 run C: where a part of instance inst may lie on a face: its own regions and the unassigned area."""
        k = (inst, side)
        if k not in self._allowed:
            r = self.B.regions.get(inst, {}).get(side)
            u = self.B.unassigned[side]
            self._allowed[k] = u if r is None else r.union(u)
        return self._allowed[k]

    def legal(self, ref, q, zones=(), ignore=()):
        """(ok, reason) for part ref at geometry q: no courtyard overlap beyond the base, region term not worse than the
        base, no pad in a pad keep-out of its layer, no pad inside a reserve zone (zones: [(owner, polygon)])."""
        for side, g in q['cy'].items():
            for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):
                rr = self.cy_refs[side][o]
                if rr == ref or rr in ignore:
                    continue
                h = self.cur[rr]['cy'][side]
                if touch(g, h) and ((side, ref, rr) not in self.base_overlap or g.intersection(h).area > self.base_overlap[(side, ref, rr)] + EPS):
                    return False, f'courtyard overlaps {rr}'
            g0 = self.B.parts[ref]['cy'].get(side)
            for o in self.hole_tree.query(g):
                rr, hg = self.hole_list[o]
                if rr != ref and rr not in ignore and g.intersects(hg) and not (g0 is not None and g0.intersects(self.B_hole(rr, hg))):
                    return False, f'courtyard holds a plated or plain hole of {rr}'
            for name, kg in self.B.pad_keepouts.get(side, []):
                if g.intersects(kg) and not (g0 is not None and g0.intersects(kg)):
                    return False, f'courtyard in keep-out {name}'
        for pd in q['pads']:
            hg = pd.get('hole')
            if hg is None:
                continue
            for side in ('F.Cu', 'B.Cu'):
                for o in self.cy_tree[side].query(hg.buffer(TOUCH_MM)):
                    rr = self.cy_refs[side][o]
                    if rr != ref and rr not in ignore and self.cur[rr]['cy'][side].intersects(hg):
                        return False, f'hole inside the courtyard of {rr}'
        if self.outside_area(q) > self.base_outside[ref] + EPS:
            return False, 'courtyard leaves its region'
        for pd in q['pads']:
            if pd['g'] is None:
                continue
            for l in pd['layers']:
                for name, kg in self.B.pad_keepouts.get(l, []):
                    if pd['g'].intersects(kg) and not any(pd0['g'] is not None and pd0['g'].intersects(kg) for pd0 in self.B.parts[ref]['pads']):
                        return False, f'pad in keep-out {name}'
            for owner, zg in zones:
                if owner != ref and pd['g'].intersects(zg):
                    return False, f'pad in the reserve of {owner}'
        if self.rules is not None:
            base_items = self._pad_items(ref, self.B.parts[ref])
            for it in self._pad_items(ref, q):
                for j in self.pad_tree.query(it[2].buffer(0.6)):
                    ot = self.pad_list[j]
                    if ot[0] == ref:
                        continue
                    need = self.clear_need(it, ot)
                    if need is None:
                        continue
                    d = it[2].distance(ot[2])
                    if d < need + 0.01 - 1e-9:
                        b0 = [x for x in base_items if x[1] == it[1] and x[5] == it[5]]
                        o0 = [x for x in self._pad_items(ot[0], self.B.parts[ot[0]]) if x[1] == ot[1] and x[5] == ot[5]]
                        db = b0[0][2].distance(o0[0][2]) if b0 and o0 else None
                        if db is None or d < db - 1e-9:
                            return False, f'pad clearance to {ot[0]} {d:.3f} < {need + 0.01:.3f} mm'
                if not it[5]:
                    de = it[2].distance(self.outline_edge)
                    if de < self.rules.edge_cl + 0.01 - 1e-9:
                        b0 = [x for x in base_items if x[1] == it[1] and not x[5]]
                        if not b0 or de < b0[0][2].distance(self.outline_edge) - 1e-9:
                            return False, f'pad to board edge {de:.3f} mm'
        return True, None

    def apply(self, ref, q, dx, dy, flip=False):
        self.cur[ref] = q
        m = self.moves.get(ref, {'dx': 0.0, 'dy': 0.0, 'flip': False})
        if flip:
            # a flip after a translation: mirror about the current position, then translate
            m = {'dx': round(m['dx'] + dx, 6), 'dy': round(m['dy'] + dy, 6), 'flip': not m['flip']}
        else:
            m = {'dx': round(m['dx'] + dx, 6), 'dy': round(m['dy'] + dy, 6), 'flip': m['flip']}
        self.moves[ref] = m
        self._index()

    def extract_view(self):
        """The extract_k record with every moved part's pads and face as in the current state (for metrics.py)."""
        ex = copy.deepcopy(self.B.extract)
        for f in ex['footprints']:
            r = f['ref']
            if r not in self.moves:
                continue
            q = self.cur[r]
            byp = defaultdict(list)
            for pd in q['pads']:
                byp[pd['pad']].append(pd['c'])
            seen = defaultdict(int)
            for p in f['pads']:
                k = seen[p['num']]
                seen[p['num']] += 1
                if byp.get(p['num']):
                    c = byp[p['num']][min(k, len(byp[p['num']]) - 1)]
                    p['wxy'] = [round(c[0], 4), round(c[1], 4)]
            f['back'] = q['side'] == 'B.Cu'
            f['xy'] = [round(q['xy'][0], 4), round(q['xy'][1], 4)]
        return ex


def load_rule():
    """DS-340 rows of the rule file: C1 by capacitor, C2 by (amplifier, pin, part, pad); C3 carries no limit."""
    rows = jload(Path(RULE_P))['rows']
    r1 = {r['part']: r for r in rows if r['class'] == 'C1'}
    r2 = {(*r['anchor'].split('.', 1), r['part'], r['pad']): r for r in rows if r['class'] == 'C2'}
    return r1, r2


def rule_row_ok(row, dist, same):
    if row is None or row['limit_mm'] is None or dist is None:
        return True
    if dist > row['limit_mm'] + 1e-9:
        return False
    return row['face'] == 'either' or (same if row['face'] == 'same face' else same == row['base_same_face'])


def rule_fails(m1, m2, back, rule):
    """Rows of measure() output outside their DS-340 limit; back: ref -> on the back face."""
    r1, r2 = rule
    out = []
    for x in m1:
        row = r1.get(x['cap'])
        if not rule_row_ok(row, x['distance_mm'], back.get(x['cap']) == back.get(x['ic'])):
            out.append({'guard': row['group'], 'cap': x['cap'], 'ic': x['ic'], 'limit_mm': row['limit_mm'], 'now_mm': x['distance_mm']})
    for x in m2:
        row = r2.get((x['amp'], x['pin'], x['part'], x['pad']))
        if not rule_row_ok(row, x['distance_mm'], back.get(x['part']) == back.get(x['amp'])):
            out.append({'guard': row['group'], 'amp': x['amp'], 'pin': x['pin'], 'pad': f"{x['part']}.{x['pad']}",
                        'limit_mm': row['limit_mm'], 'now_mm': x['distance_mm']})
    return out


def guards(base_ex, view_ex, io, measure, m3fn):
    """The circuit guards of stage 3 item 2 between the base and a view: M1 and M2 rows not farther, node pads over
    10 mm not more, M3 met flags unchanged. Returns (ok, failures, figures)."""
    fb = [f for f in base_ex['footprints'] if f['ref']]
    fv = [f for f in view_ex['footprints'] if f['ref']]
    m1a, m2a, _, _ = measure(fb, io)
    m1b, m2b, _, _ = measure(fv, io)
    a1 = {x['cap']: x for x in m1a}
    a2 = {(x['amp'], x['pin'], x['part'], x['pad']): x for x in m2a}
    fails = []
    for x in m1b:
        y = a1.get(x['cap'])
        if y and x['distance_mm'] is not None and y['distance_mm'] is not None and x['distance_mm'] > y['distance_mm'] + GUARD_SLACK_MM + 1e-9:
            fails.append({'guard': 'M1', 'cap': x['cap'], 'ic': x['ic'], 'base_mm': y['distance_mm'], 'now_mm': x['distance_mm']})
        if y and y['met'] and not x['met']:
            fails.append({'guard': 'M1 met', 'cap': x['cap'], 'ic': x['ic']})
    for x in m2b:
        k = (x['amp'], x['pin'], x['part'], x['pad'])
        y = a2.get(k)
        if y and x['distance_mm'] > y['distance_mm'] + GUARD_SLACK_MM + 1e-9:
            fails.append({'guard': 'M2', 'amp': x['amp'], 'pin': x['pin'], 'pad': f"{x['part']}.{x['pad']}", 'base_mm': y['distance_mm'],
                          'now_mm': x['distance_mm']})
        if y and y['met'] and not x['met']:
            fails.append({'guard': 'M2 met', 'amp': x['amp'], 'pin': x['pin'], 'pad': f"{x['part']}.{x['pad']}"})
    over_a = sum(1 for x in m2a if x['distance_mm'] > 10.0)
    over_b = sum(1 for x in m2b if x['distance_mm'] > 10.0)
    if over_b > over_a:
        fails.append({'guard': 'M2 over 10 mm', 'base': over_a, 'now': over_b})
    m3a, m3b = m3fn(fb), m3fn(fv)
    ma = {x['ref']: x['met'] for x in m3a['parts']}
    for x in m3b['parts']:
        if ma.get(x['ref']) is not None and ma[x['ref']] != x['met']:
            fails.append({'guard': 'M3', 'part': x['ref'], 'base_met': ma[x['ref']], 'now_met': x['met']})
    fig = {'M1_met': sum(x['met'] for x in m1b), 'M1_pairs': len(m1b), 'M2_met': sum(x['met'] for x in m2b), 'M2_pads': len(m2b),
           'M2_over_10mm': over_b, 'M3_met_movable': m3b['met_movable'], 'M3_counted_movable': m3b['counted_movable']}
    if RULE_P:
        # DS-339/DS-340: the rule rows replace the M1/M2 not-farther, over-10 mm and M3 guards (M3 is reported only)
        fails = rule_fails(m1b, m2b, {f['ref']: f['back'] for f in fv}, load_rule())
    return not fails, fails, fig
