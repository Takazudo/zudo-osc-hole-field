"""Addendum 11 T1: re-site search for the four links with open screen findings (DS-369 to DS-371), under rule R5.

The link geometry, every screen and the obstacle model are the link gate's own (links_gate.GeoMaker, evaluate,
all_screens, k_outline_legality, displaced; links.Model / stackgeom.Obstacles over the synced tracked boards: own-face
courtyards grown 0.35 mm, opposite-face through-hole pads and holes grown 0.3 mm). This module only enumerates
candidate sites, orders them by distance and adds the R5 checks the gate does not hold (copper to the slot edge, the
slot fillet, the displaced parts' free positions, the coupling ratio and the allocation digest).

Search space (ASSUMED, stated in the record): (T) a rigid translation of the link on a grid of `GRID_MM` in each of
the four cable directions, the turned links rotated about the midpoint of their two connector centres; (E) a change
of the front or of the K tail extension alone, on the same grid, the slot and the other connector fixed. Distance of
a site: the larger of the front-connector and the K-connector centre moves. The nearest passing site is taken; ties
go to the earlier family, direction and offset in a fixed order. Courtyard level; unvalidated drafts; #318 HOLD.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'scripts/stack/geometry'), str(ROOT)]
import stackgeom as sg  # noqa: E402
import links  # noqa: E402
import links_gate as lg  # noqa: E402

LINKS = ('JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01')
GRID_MM = 0.1
LIMIT_MM = 20.0                 # R5: at most 20 mm from the current position (ASSUMED, DS-381)
LIMIT_BY_LINK = {'JL-K-JL-L07': 30.0}  # DS-383 (1): the L07 search is rerun to 30 mm (ASSUMED)
FILLET_R_MM = 0.5               # R5: slot fillet radius (ASSUMED, DS-381)
COPPER_TO_EDGE_MM = 0.5         # R5: copper to the slot edge
FIELD_MARGIN_MM = 0.3           # R5: field margin (the gate's board_edge_margin_mm)
SLOT_WEB_MM = 2.0               # R5: slot web (the gate's slot web_mm)
RATIO_LIMIT = 1.0               # R5: gate check 4 at or under 1.0 for the link
MOVE_FILE = 'design/stack/fixings/fixing-sites.json'   # parameters.move_search: ST-04's free-position method
RATIOS_FILE = 'design/stack/link-electrical/link-ratios.json'
DS88_OWN_MM = 12.0              # DS-88: within 12 mm on its own face (K: also on K's other face)
DS88_EITHER_MM = 25.0           # DS-88: within 25 mm on either face (ASSUMED radius in DS-88)
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def r4(v):
    return round(float(v) + 0.0, 4)


def centre(r):
    return ((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)


def rect_dist(a, b):
    dx = max(b[0] - a[2], 0.0, a[0] - b[2])
    dy = max(b[1] - a[3], 0.0, a[1] - b[3])
    return math.hypot(dx, dy)


LINK_ITEMS = (('front_connector', 'front'), ('front_tail', 'front'), ('K_connector', 'K'), ('K_tail', 'K'),
              ('slot', 'K'))


def link_items(rec, geo=None):
    """(board, item, rect) of one link's connector fields, tails and slot (the slot is cut through K)."""
    g = geo if geo is not None else rec['geometry']
    return [(rec['front_board'] if side == 'front' else 'K', name, g[name]) for name, side in LINK_ITEMS]


def rects_meet(a, b):
    """Closed rectangles: touching edges count as meeting (DS-390: a link may not meet another link's items)."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def link_contacts(links_, lid, geo):
    """DS-390 all-links disqualifier, contact half: every pair where an item of link lid (at geo) meets an item of
    another placed link on the same board."""
    rec = next(r for r in links_ if r['id'] == lid)
    mine = link_items(rec, geo)
    out = []
    for r in links_:
        if r['id'] == lid or not r.get('placed') or r.get('gone'):
            continue
        for b2, n2, q in link_items(r):
            for b1, n1, p in mine:
                if b1 == b2 and rects_meet(p, q):
                    out.append({'board': b1, 'item': n1, 'other_link': r['id'], 'other_item': n2})
    return out


def positions_digest(rec):
    return hashlib.sha256(json.dumps(rec['positions'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class Gate:
    """The link gate's context on the tracked inputs, built once."""

    def __init__(self, root=ROOT):
        self.root = Path(root)
        self._static = {}
        self.doc = json.loads((self.root / 'design/stack/geometry/links/link-gate.json').read_text())
        self.inp = lg.load_inputs(self.root)
        self.flags = dict(lg.RECORD, **self.doc.get('flags', {}))
        self.sites = lg.gate_sites(self.inp, self.flags['allocation'])
        self.model = lg.cached_model(self.inp, self.sites, self.flags)
        self.ctx = lg.Ctx(self.inp, self.model, self.flags)
        self.out = self.doc['links']
        self.by = {r['id']: r for r in self.out}
        params = self.inp['ci']['parameters']
        self.k_real = self.model.real_outline['K']
        self.cut = params['k_body_outline']['cutout_rect']
        k_part = [b for b in self.inp['ci']['partition']['boards'] if b['board_key'] == 'K'][0]
        self.supports = [(xy, lg.K_SUPPORT_COLLAR_MM) for xy in k_part['supports_mm']]
        self.lock = {r['ref']: r for r in self.inp['raw']['lock']['placements']}
        self.ratios = {r['id']: r for r in json.loads((self.root / RATIOS_FILE).read_text())['links']}
        mv = json.loads((self.root / MOVE_FILE).read_text())['parameters']['move_search']['value']
        self.move = mv
        self.fps = {k: {f['ref']: f for f in self.inp['ci']['boards'][k]} for k in ('K', 'JL', 'JR', 'P')}

    def apply(self, lid, geo):
        """Put a chosen site into the gate's placed set (the record in memory only)."""
        rec = self.by[lid]
        self._static = {}
        self.by[lid] = dict(rec, geometry=geo)
        self.out = [self.by[r['id']] for r in self.out]

    def placed_items(self, key, face):
        """(rect, label) of every placed link item on one board face ('S': the slot as cut through the board)."""
        idx = lg.placed_index(self.out).idx.get((key, face))
        return list(idx.items) if idx else []

    # ------------------------------------------------------------ geometry of a candidate
    def maker(self, rec):
        return lg.GeoMaker(lg.rec_size(self.ctx, rec), self.ctx.opts, self.ctx.hard)

    def geometry(self, rec, slot, d, ef, ek):
        return self.maker(rec).full(r4(slot[0]), r4(slot[1]), d, r4(ef), r4(ek))

    # ------------------------------------------------------------ screens of the gate
    def gate_screens(self, rec, geo):
        """(passed, details): cable, the search screens, every failing screen and the real-K-outline legality."""
        ctx, front = self.ctx, rec['front_board']
        placed = lg.placed_index(self.out, skip=(rec['id'],))
        need = ctx.need(front, geo['a_mm'], geo['b_mm'])
        if need > rec['cable_length_mm'] + 1e-9:
            return False, {'cable': 'needs %.4f mm of %.1f mm' % (need, rec['cable_length_mm'])}
        self.model.memo_for(None)
        first = ctx.evaluate(placed, front, geo, lg.rec_own(rec))
        if first:
            return False, {'search_screen': [first[0], first[1]]}
        screens = lg.all_screens(ctx, placed, front, geo, lg.rec_own(rec))
        if screens:
            return False, {'all_screens': [list(s) for s in screens]}
        try:
            lg.k_outline_legality(ctx, [{'id': rec['id'], 'placed': True, 'geometry': geo}], self.k_real, self.cut,
                                  self.supports, lg.K_NOTCH_LINKS)
        except ValueError as e:
            return False, {'k_outline_legality': str(e)}
        return True, {'cable_needed_mm': r4(need), 'loop_mm': r4(rec['cable_length_mm'] - need)}

    # ------------------------------------------------------------ R5 checks beyond the gate
    def field_margins(self, rec, geo):
        """Clearance of each connector field to its board outline (gate: inside the outline less 0.3 mm)."""
        front = rec['front_board']
        out = {}
        for key, rect, poly in ((front, geo['front_connector'], self.model.real_outline[front]),
                                ('K', geo['K_connector'], self.k_real)):
            d = min(sg.distance_to_outline(x, y, poly) for x, y in ((rect[0], rect[1]), (rect[2], rect[1]),
                                                                       (rect[2], rect[3]), (rect[0], rect[3])))
            out['front field' if key == front else 'K field'] = r4(d)
        return out

    def slot_web(self, geo):
        """Smallest distance from the slot to the real K outline (gate: 2.0 mm web)."""
        s = geo['slot']
        segs = [(self.k_real[i], self.k_real[(i + 1) % len(self.k_real)]) for i in range(len(self.k_real))]
        return r4(min(lg._seg_dist(s, a, b) for a, b in segs))

    def fillet(self, rec, geo):
        """A router radius FILLET_R_MM in each slot corner: the slot must be at least 2 r wide, and its straight run
        (length less 2 r) must still pass the tail width."""
        s = geo['slot']
        w, l = sorted((s[2] - s[0], s[3] - s[1]))
        tail = 0.5 * (rec['circuits'] + 1)
        return {'slot_width_mm': r4(w), 'slot_length_mm': r4(l), 'straight_run_mm': r4(l - 2 * FILLET_R_MM),
                'tail_width_mm': r4(tail), 'passed': w >= 2 * FILLET_R_MM - 1e-9 and l - 2 * FILLET_R_MM >= tail - 1e-9}

    def own_parts(self, rec, geo_now):
        """The link's own FH12 parts on K and the front board: link parts whose courtyard meets the current fields."""
        out = set()
        for key, rect in (('K', geo_now['K_connector']), (rec['front_board'], geo_now['front_connector'])):
            for ref in self.model.link_parts.get(key, ()):
                f = self.fps[key].get(ref)
                if f and f['courtyard'] and sg.inter(f['courtyard'], rect):
                    out.add((key, ref))
        return out

    def copper_to_edge(self, rec, geo, moved):
        """Smallest distance from a K pad that stays (not displaced, not the link's own) to the slot edge."""
        slot = geo['slot']
        reach = sg.grow(slot, 3.0)
        own = {ref for key, ref in self.own_parts(rec, rec['geometry']) if key == 'K'}
        best = None
        for f in self.inp['ci']['boards']['K']:
            if f['ref'] in moved or f['ref'] in own:
                continue
            for p in f['pads']:
                b = p['bbox']
                if not sg.inter(b, reach):
                    continue
                d = rect_dist(b, slot)
                if best is None or d < best[0]:
                    best = (d, f['ref'])
        return {'mm': None if best is None else r4(best[0]), 'pad_of': None if best is None else best[1],
                'scope': 'K pads within 3.0 mm of the slot; tracks and zones are not in the tracked unrouted K '
                         'obstacle model (NOT RUN for copper other than pads)'}

    # ------------------------------------------------------------ displaced parts and their free positions
    def displaced(self, rec, geo):
        return lg.displaced(self.model, rec['front_board'], geo, self.ctx.latch)

    def part_rects(self, key, ref):
        out = []
        for face in 'FB':
            for rect, payload in self.model.disp[(key, face)].items:
                if payload[0] == ref:
                    out.append((face, rect))
        return out

    def free_position(self, key, ref, fields, taken):
        """The re-placement search of DS-60 as DS-88 rules it, on ST-04's rays (fixing-sites.json move_search:
        `directions` rays at `step_mm`): within 12 mm on the part's own face; for a K part within 12 mm on K's other
        face; then within 25 mm on either face. A position clears every other gate obstacle on its faces, every link
        field of the board (with the candidate in place), the K latch bands for a non-exempt K rear part, earlier
        free positions and the outline less `outline_margin_mm`. A part with rects on both faces (through-hole) keeps
        its faces. Returns (stage, shift, [dx, dy], faces) or (None, None, None, None)."""
        mv = self.move
        rects = self.part_rects(key, ref)
        if not rects:
            return 'no obstacle rect', 0.0, [0.0, 0.0], ''
        poly = self.k_real if key == 'K' else self.model.real_outline[key]
        faces = {f for f, _ in rects}
        stages = [('own face 12 mm', DS88_OWN_MM, False)]
        if len(faces) == 1:
            if key == 'K':
                stages.append(('K other face 12 mm', DS88_OWN_MM, True))
            stages.append(('either face 25 mm', DS88_EITHER_MM, None))
        for stage, limit, flip in stages:
            for k in range(1, int(round(limit / mv['step_mm'])) + 1):
                d = k * mv['step_mm']
                for i in range(mv['directions']):
                    a = math.radians(i * 360.0 / mv['directions'])
                    dx, dy = round(d * math.cos(a), 3), round(d * math.sin(a), 3)
                    for fl in ((False, True) if flip is None else (flip,)):
                        rr = [({'F': 'B', 'B': 'F'}[f] if fl else f, r) for f, r in rects]
                        exempt = lg.latch_exempt(self.model.lib.get(ref, '')) if key == 'K' else True
                        if self._free(key, ref, rr, dx, dy, poly, fields, taken, exempt):
                            return stage, r4(d), [dx, dy], ''.join(sorted({f for f, _ in rr}))
        return None, None, None, None

    def _free(self, key, ref, rects, dx, dy, poly, fields, taken, exempt):
        for face, r in rects:
            m = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
            if not sg.rect_inside_poly(m, poly, self.move['outline_margin_mm']):
                return False
            for g, payload in self.model.disp[(key, face)].near(m):
                if payload[0] != ref and sg.inter(m, g):
                    return False
            for _, (kind, g, label) in self.model.forb[(key, face)].near(m):
                if kind == 'rect':
                    if sg.inter(m, g):
                        return False
                elif sg.circle_rect_depth(g[0], g[1], g[2], m) > 1e-9:
                    return False
            for fk, ff, g in fields:
                if fk == key and ff == face and sg.inter(m, g):
                    return False
                if not exempt and fk == key == 'K' and face == 'B' and ff == 'latch' and sg.inter(m, g):
                    return False
            for tk, tf, g in taken:
                if tk == key and tf == face and sg.inter(m, g):
                    return False
        return True

    def fields_with(self, rec, geo):
        """(board, face, rect) of every placed link's fields with the candidate in place of the current site, and
        ('K', 'latch', rect) for every K connector grown by the latch margin."""
        out = []
        for r in self.out:
            if not r.get('placed') or r.get('gone'):
                continue
            g = geo if r['id'] == rec['id'] else r['geometry']
            f = r['front_board']
            out += [(f, 'B', g['front_connector']), (f, 'B', g['front_tail']), ('K', 'B', g['K_connector']),
                    ('K', 'B', g['K_tail']), ('K', 'F', g['slot']), ('K', 'B', g['slot'])]
            if self.ctx.latch is not None:
                out.append(('K', 'latch', sg.grow(g['K_connector'], self.ctx.latch)))
        return out

    def _static_sequence(self, rec, key, ref):
        """Every position free_position would try for (key, ref), in its order, that clears the obstacles which do
        not depend on the candidate (outline, gate obstacles, the other links' fields), cached per link; the
        candidate's own fields and earlier free positions are then tested on this list (_free is a conjunction of
        per-rect tests, so the first position passing both is the one free_position returns)."""
        cache = self._static.setdefault(rec['id'], {})
        if 'fields' not in cache:
            cache['fields'] = self._fields_without(rec)
        if (key, ref) in cache:
            return cache[(key, ref)]
        mv = self.move
        rects = self.part_rects(key, ref)
        poly = self.k_real if key == 'K' else self.model.real_outline[key]
        faces = {f for f, _ in rects}
        exempt = lg.latch_exempt(self.model.lib.get(ref, '')) if key == 'K' else True
        stages = [('own face 12 mm', DS88_OWN_MM, False)]
        if len(faces) == 1:
            if key == 'K':
                stages.append(('K other face 12 mm', DS88_OWN_MM, True))
            stages.append(('either face 25 mm', DS88_EITHER_MM, None))
        seq = []
        for stage, limit, flip in stages:
            for k in range(1, int(round(limit / mv['step_mm'])) + 1):
                d = k * mv['step_mm']
                for i in range(mv['directions']):
                    a = math.radians(i * 360.0 / mv['directions'])
                    dx, dy = round(d * math.cos(a), 3), round(d * math.sin(a), 3)
                    for fl in ((False, True) if flip is None else (flip,)):
                        rr = [({'F': 'B', 'B': 'F'}[f] if fl else f, r) for f, r in rects]
                        if self._free(key, ref, rr, dx, dy, poly, cache['fields'], (), exempt):
                            seq.append((stage, r4(d), [dx, dy], ''.join(sorted({f for f, _ in rr})), rr))
        cache[(key, ref)] = (seq, exempt)
        return cache[(key, ref)]

    def free_position_for(self, rec, key, ref, cand_fields, taken):
        """free_position with the candidate's fields `cand_fields` and `taken`, on the cached static sequence."""
        if not self.part_rects(key, ref):
            return 'no obstacle rect', 0.0, [0.0, 0.0], ''
        seq, exempt = self._static_sequence(rec, key, ref)
        for stage, d, off, faces, rr in seq:
            if self._free_dynamic(key, rr, off[0], off[1], cand_fields, taken, exempt):
                return stage, d, off, faces
        return None, None, None, None

    def _free_dynamic(self, key, rects, dx, dy, fields, taken, exempt):
        for face, r in rects:
            m = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
            for fk, ff, g in fields:
                if fk == key and ff == face and sg.inter(m, g):
                    return False
                if not exempt and fk == key == 'K' and face == 'B' and ff == 'latch' and sg.inter(m, g):
                    return False
            for tk, tf, g in taken:
                if tk == key and tf == face and sg.inter(m, g):
                    return False
        return True

    def _candidate_fields(self, rec, geo):
        cur = next((r for r in self.out if r['id'] == rec['id']), None)
        if cur is None or not cur.get('placed') or cur.get('gone'):
            return []
        f = cur['front_board']
        out = [(f, 'B', geo['front_connector']), (f, 'B', geo['front_tail']), ('K', 'B', geo['K_connector']),
               ('K', 'B', geo['K_tail']), ('K', 'F', geo['slot']), ('K', 'B', geo['slot'])]
        if self.ctx.latch is not None:
            out.append(('K', 'latch', sg.grow(geo['K_connector'], self.ctx.latch)))
        return out

    def _fields_without(self, rec):
        out = []
        for r in self.out:
            if not r.get('placed') or r.get('gone') or r['id'] == rec['id']:
                continue
            g = r['geometry']
            f = r['front_board']
            out += [(f, 'B', g['front_connector']), (f, 'B', g['front_tail']), ('K', 'B', g['K_connector']),
                    ('K', 'B', g['K_tail']), ('K', 'F', g['slot']), ('K', 'B', g['slot'])]
            if self.ctx.latch is not None:
                out.append(('K', 'latch', sg.grow(g['K_connector'], self.ctx.latch)))
        return out

    def free_positions(self, rec, geo, disp):
        cand = self._candidate_fields(rec, geo)
        taken, rows = [], []
        front = rec['front_board']
        parts = sorted({(front, p) for p in disp['front B']} |
                       {('K', p) for k in lg.K_KEYS if k in disp for p in disp[k]})
        for key, ref in parts:
            stage, shift, off, faces = self.free_position_for(rec, key, ref, cand, taken)
            rows.append({'board': key, 'ref': ref, 'lock_row': ref in self.lock, 'free_stage': stage,
                         'free_shift_mm': shift, 'free_offset_mm': off, 'free_faces': faces})
            if shift is not None:
                flip = faces != ''.join(sorted({f for f, _ in self.part_rects(key, ref)}))
                for face, r in self.part_rects(key, ref):
                    face = {'F': 'B', 'B': 'F'}[face] if flip else face
                    taken.append((key, face, [r[0] + off[0], r[1] + off[1], r[2] + off[0], r[3] + off[1]]))
        return rows

    # ------------------------------------------------------------ candidate enumeration
    def limit(self, rec):
        return LIMIT_BY_LINK.get(rec['id'], LIMIT_MM)

    def candidates(self, rec):
        """(distance, family, direction, offset, slot, d, ef, ek) of every candidate within the link's limit, nearest first."""
        limit = self.limit(rec)
        g0 = rec['geometry']
        d0 = {v: k for k, v in links.DIR_NAMES.items()}[rec['direction']]
        F0, K0 = centre(g0['front_connector']), centre(g0['K_connector'])
        s0 = rec['slot_centre']
        ef0, ek0 = g0['front_extension_mm'], g0['K_extension_mm']
        mx, my = (F0[0] + K0[0]) / 2, (F0[1] + K0[1]) / 2
        n = int(round(limit / GRID_MM))
        offs = [(i * GRID_MM, j * GRID_MM) for i in range(-n, n + 1) for j in range(-n, n + 1)]
        out = []
        for order, d in enumerate(DIRS):
            # the turned link: slot and connectors rotated about the connector midpoint
            k = (DIRS.index(d) - DIRS.index(d0)) % 4
            rot = [(1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0)][k]

            def turn(p):
                x, y = p[0] - mx, p[1] - my
                return (mx + rot[0] * x + rot[1] * y, my + rot[2] * x + rot[3] * y)
            sr, Fr, Kr = turn(s0), turn(F0), turn(K0)
            for ox, oy in offs:
                dist = max(math.hypot(Fr[0] + ox - F0[0], Fr[1] + oy - F0[1]), math.hypot(Kr[0] + ox - K0[0], Kr[1] + oy - K0[1]))
                if dist <= limit + 1e-9:
                    out.append((r4(dist), 0, order, (r4(ox), r4(oy)), (sr[0] + ox, sr[1] + oy), d, ef0, ek0))
        spare = rec['cable_length_mm'] - self.ctx.need(rec['front_board'], g0['a_mm'], g0['b_mm'])
        for fam, base in ((1, ef0), (2, ek0)):
            m = int(round(min(limit, spare + 1e-9) / GRID_MM))
            for step in range(-int(round(base / GRID_MM)), m + 1):
                if step == 0:
                    continue
                delta = step * GRID_MM
                ef, ek = (ef0 + delta, ek0) if fam == 1 else (ef0, ek0 + delta)
                out.append((r4(abs(delta)), fam, DIRS.index(d0), (r4(delta), 0.0), tuple(s0), d0, r4(ef), r4(ek)))
        out.sort(key=lambda c: (c[0], c[1], c[2], c[3]))
        return out

    # ------------------------------------------------------------ one link
    def site_row(self, rec, cand, gate_detail, geo):
        dist, fam, _, off, slot, d, ef, ek = cand
        disp = self.displaced(rec, geo)
        disp_now = self.displaced(rec, rec['geometry'])
        moved = {p for k in lg.K_KEYS if k in disp for p in disp[k]}
        free = self.free_positions(rec, geo, disp)
        ratio = self.ratios.get(rec['id'], {})
        new_parts = sorted({(r['board'], r['ref']) for r in free} -
                           ({(rec['front_board'], p) for p in disp_now['front B']} |
                            {('K', p) for k in lg.K_KEYS if k in disp_now for p in disp_now[k]}))
        checks = {
            'panel_hardware_screens': {'value': 0, 'rule': 'every panel-hardware screen 0 (links_gate.all_screens)', 'passed': True},
            'all_gate_screens': {'value': 0, 'rule': 'links_gate.evaluate and all_screens: no failing screen', 'passed': True},
            'field_margin_mm': {'value': self.field_margins(rec, geo), 'rule': 'each field at least %.1f mm inside its outline' % FIELD_MARGIN_MM},
            'slot_web_mm': {'value': self.slot_web(geo), 'rule': 'slot web %.1f mm to the real K outline (and to holes and forbidden items, gate)' % SLOT_WEB_MM},
            'slot_fillet': dict(self.fillet(rec, geo), rule='router fillet r %.1f mm (ASSUMED)' % FILLET_R_MM),
            'copper_to_slot_edge': dict(self.copper_to_edge(rec, geo, moved), rule='at least %.1f mm' % COPPER_TO_EDGE_MM),
            'contacts_and_allocation': {'value': positions_digest(rec), 'rule': 'positions, size, cable and length unchanged',
                                        'circuits': rec['circuits'], 'cable': rec['cable'], 'cable_length_mm': rec['cable_length_mm'], 'passed': True},
            'gate_check_4_ratio': {'value': ratio.get('ratio'), 'length_mm': ratio.get('length_mm'),
                                   'rule': 'at or under %.1f (link-ratios.json at the unchanged order and cable length)' % RATIO_LIMIT,
                                   'passed': ratio.get('ratio') is not None and ratio['ratio'] <= RATIO_LIMIT and ratio.get('length_mm') == rec['cable_length_mm']},
            'cable': dict(gate_detail, passed=True),
            'lock_rows_moved': {'value': sorted(r['ref'] for r in free if r['lock_row']), 'rule': 'no lock row moves'},
            'displaced_free_positions': {'value': sum(r['free_shift_mm'] is None for r in free),
                                         'rule': 'every displaced part has a free position (DS-60 search as ruled by DS-88: 12 mm own face, K 12 mm other face, 25 mm either face; rays %s)' % json.dumps(self.move, sort_keys=True)},
            'distance_mm': {'value': dist, 'rule': 'at most %.1f mm (ASSUMED)' % self.limit(rec)},
            'all_links_contacts': {'value': link_contacts(self.out, rec['id'], geo),
                                   'rule': 'DS-390: no item meets another link\'s connector, field, tail or slot (the '
                                           'screen half of the DS-390 check runs on the chosen sites, site_plan.py)'},
        }
        fm = checks['field_margin_mm']['value']
        checks['field_margin_mm']['passed'] = min(fm.values()) >= FIELD_MARGIN_MM - 1e-9
        checks['slot_web_mm']['passed'] = checks['slot_web_mm']['value'] >= SLOT_WEB_MM - 1e-9
        ce = checks['copper_to_slot_edge']
        ce['passed'] = ce['mm'] is None or ce['mm'] >= COPPER_TO_EDGE_MM - 1e-9
        checks['lock_rows_moved']['passed'] = not checks['lock_rows_moved']['value']
        checks['displaced_free_positions']['passed'] = checks['displaced_free_positions']['value'] == 0
        checks['distance_mm']['passed'] = dist <= self.limit(rec) + 1e-9
        checks['all_links_contacts']['passed'] = not checks['all_links_contacts']['value']
        g0 = rec['geometry']
        return {
            'family': ('translation', 'front extension', 'K extension')[fam], 'offset_mm': list(off),
            'slot_centre': [r4(slot[0]), r4(slot[1])], 'direction': links.DIR_NAMES[d],
            'front_extension_mm': r4(ef), 'K_extension_mm': r4(ek), 'geometry': geo,
            'front_connector_centre': [r4(v) for v in centre(geo['front_connector'])],
            'K_connector_centre': [r4(v) for v in centre(geo['K_connector'])],
            'front_move_mm': r4(math.dist(centre(geo['front_connector']), centre(g0['front_connector']))),
            'K_move_mm': r4(math.dist(centre(geo['K_connector']), centre(g0['K_connector']))),
            'checks': checks, 'passed': all(c['passed'] for c in checks.values()),
            'displaced': disp, 'parts_displaced': free,
            'newly_displaced': [{'board': b, 'ref': r} for b, r in new_parts],
        }

    def other_screens_changed(self, lid, geo):
        """DS-390 all-links disqualifier, screen half: every other placed link whose gate screens change when link lid
        moves to geo, with its screens before and after."""
        moved = [dict(r, geometry=geo) if r['id'] == lid else r for r in self.out]
        out = {}
        for r in self.out:
            if r['id'] == lid or not r.get('placed') or r.get('gone'):
                continue
            s = []
            for links_ in (self.out, moved):
                self.model.memo_for(None)
                s.append([list(x) for x in lg.all_screens(self.ctx, lg.placed_index(links_, skip=(r['id'],)),
                                                          r['front_board'], r['geometry'], lg.rec_own(r))])
            if s[0] != s[1]:
                out[r['id']] = {'before': s[0], 'after': s[1]}
        return out

    def all_links(self, rec, geo):
        """DS-390: a candidate that changes any other link's screens or meets another link's connector, field, tail
        or slot is disqualified before any count."""
        contacts = link_contacts(self.out, rec['id'], geo)
        changed = self.other_screens_changed(rec['id'], geo)
        return {'contacts': contacts, 'other_links_screens_changed': changed, 'passed': not contacts and not changed,
                'rule': 'DS-390: no other link\'s screens change and no item meets another link\'s connector, field, '
                        'tail or slot (closed rectangles, same board)'}

    def conflict(self, rec, geo):
        """Remaining conflict of a failed candidate: every failing screen of the gate with its depth in mm, and the
        largest depth; None when a screen without a depth fails (outline, cable, compliance)."""
        need = self.ctx.need(rec['front_board'], geo['a_mm'], geo['b_mm'])
        if need > rec['cable_length_mm'] + 1e-9:
            return None
        self.model.memo_for(None)
        screens = lg.all_screens(self.ctx, lg.placed_index(self.out, skip=(rec['id'],)), rec['front_board'], geo,
                                 lg.rec_own(rec))
        if not screens or any(d is None for _, d in screens):
            return None
        try:
            lg.k_outline_legality(self.ctx, [{'id': rec['id'], 'placed': True, 'geometry': geo}], self.k_real, self.cut,
                                  self.supports, lg.K_NOTCH_LINKS)
        except ValueError:
            return None
        return max(d for _, d in screens), [list(x) for x in screens]

    def resite(self, lid, max_full=None):
        """The nearest R5 site of one link, or the R6 return with the best site (smallest largest remaining screen
        depth, then the nearest) and its remaining conflict in mm."""
        rec = self.by[lid]
        cands = self.candidates(rec)
        tally = {}
        best = None
        full = 0
        for i, cand in enumerate(cands):
            geo = self.geometry(rec, cand[4], cand[5], cand[6], cand[7])
            ok, detail = self.gate_screens(rec, geo)
            if not ok:
                k = next(iter(detail))
                tally[k] = tally.get(k, 0) + 1
                if k in ('search_screen', 'all_screens'):
                    c = self.conflict(rec, geo)
                    if c is not None and (best is None or (c[0], cand[0]) < (best[0], best[1][0])):
                        best = (c[0], cand, {'screens': c[1]}, geo)
                continue
            row = self.site_row(rec, cand, detail, geo)
            full += 1
            if row['passed']:
                return {'status': 'R5 site', 'site': row, 'candidates_screened': i + 1,
                        'rejections_before': dict(sorted(tally.items())), 'search_space': self.search_space(rec)}
            k = 'r5: ' + ','.join(sorted(n for n, c in row['checks'].items() if not c['passed']))
            tally[k] = tally.get(k, 0) + 1
            if max_full is not None and full >= max_full:
                break
        out = {'status': 'R6 return', 'candidates_screened': i + 1 if cands else 0, 'candidates': len(cands), 'rejections': dict(sorted(tally.items())),
               'search_space': self.search_space(rec)}
        if best is not None:
            depth, cand, detail, geo = best
            out['best'] = {'family': ('translation', 'front extension', 'K extension')[cand[1]],
                           'offset_mm': list(cand[3]), 'slot_centre': [r4(cand[4][0]), r4(cand[4][1])],
                           'direction': links.DIR_NAMES[cand[5]], 'front_extension_mm': r4(cand[6]),
                           'K_extension_mm': r4(cand[7]), 'distance_mm': cand[0], 'geometry': geo,
                           'remaining_conflict_mm': depth, 'remaining_screens': detail['screens']}
        return out

    def search_space(self, rec):
        return {'grid_mm': GRID_MM, 'limit_mm': self.limit(rec), 'directions': [links.DIR_NAMES[d] for d in DIRS],
                'families': ['translation (turned links rotated about the connector midpoint)',
                             'front extension alone', 'K extension alone'],
                'distance': 'larger of the front and K connector centre moves', 'status': 'ASSUMED (T1 search space)'}

    def current(self, lid):
        rec = self.by[lid]
        g = rec['geometry']
        self.model.memo_for(None)
        screens = lg.all_screens(self.ctx, lg.placed_index(self.out, skip=(lid,)), rec['front_board'], g, lg.rec_own(rec))
        return {'slot_centre': rec['slot_centre'], 'direction': rec['direction'],
                'front_extension_mm': g['front_extension_mm'], 'K_extension_mm': g['K_extension_mm'],
                'front_connector_centre': [r4(v) for v in centre(g['front_connector'])],
                'K_connector_centre': [r4(v) for v in centre(g['K_connector'])],
                'geometry': g, 'gate_screens': [list(s) for s in screens]}
