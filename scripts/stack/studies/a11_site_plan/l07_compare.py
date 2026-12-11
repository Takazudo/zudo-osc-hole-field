"""DS-385: the two JL-K-JL-L07 candidates compared by the number of displaced parts with no position under the DS-339
block rule. A displaced part may seat in its own instance region (the board definition's region rectangles of its
schematic-sheet instance, cut to the board outline) on either face, or, with no instance, in the board area outside
every instance region of that face. A bypass capacitor's rail pad stays within 3.0 mm of its IC pad on that net, on the
IC's face (DS-339 C1); an IC moves with its bypass capacitors as one group, so their C1 distances are kept. A position
clears the gate's obstacle model (other parts' courtyards +0.35 mm, holes and forbidden items, every link field with
the candidate in place, the K latch bands for a non-exempt K rear part) and earlier positions at the same site; the
search is nearest first on a REGION_GRID_MM grid. A face change keeps the box unmirrored (ASSUMED, as the DS-60
search). Fewer parts with no position wins; a tie goes to the 20.48 mm site. Courtyard level; unvalidated drafts.
"""
import json
import math

import fixings_plan as fp
import resite

REGION_GRID_MM = 0.5            # DS-385 comparison search step (ASSUMED)
TIE_GOES_TO = 'alternative'     # DS-385: a tie goes to the 20.48 mm site
FLIP = {'F': 'B', 'B': 'F'}


def clusters():
    """{capacitor ref: IC ref} and {IC ref: [capacitor refs]} from the adopted bypass clusters."""
    d = json.loads((fp.ROOT / 'design/partition/adopted-placement-pins.json').read_text())
    cap_of, caps = {}, {}
    for p in d['pins']:
        ic = p.get('bypass_cluster')
        if ic and p['ref'] != ic and p['ref'].startswith('C'):
            cap_of[(p['board'], p['ref'])] = ic
            caps.setdefault((p['board'], ic), []).append(p['ref'])
    return cap_of, {k: sorted(v) for k, v in caps.items()}


class Regions:
    def __init__(self):
        self.defs = {b: json.loads((fp.ROOT / ('design/boards/%s.json' % fp.BOARD_IDS[b])).read_text())['regions']
                     for b in ('K', 'JL')}
        self.inst = {}

    def instance(self, board, ref):
        if (board, ref) not in self.inst:
            self.inst[(board, ref)] = fp.instance_of(board, ref)
        return self.inst[(board, ref)]

    def rects(self, board, inst, face):
        return [r['rect'] for r in self.defs[board] if r['instance'] == inst and r['side'] == face + '.Cu']

    def all_rects(self, board, face):
        return [r['rect'] for r in self.defs[board] if r['side'] == face + '.Cu']


def inside_any(m, rects):
    return any(r[0] - 1e-9 <= m[0] and r[1] - 1e-9 <= m[1] and m[2] <= r[2] + 1e-9 and m[3] <= r[3] + 1e-9 for r in rects)


def meets_any(m, rects):
    return any(m[0] < r[2] and r[0] < m[2] and m[1] < r[3] and r[1] < m[3] for r in rects)


class Compare:
    def __init__(self, gate, scr):
        self.g, self.scr = gate, scr
        self.reg = Regions()
        self.cap_of, self.caps = clusters()
        self.fps = {b: {f['ref']: f for f, _ in scr.fcls[b]} for b in ('K', 'JL')}
        self._nets = {}

    def nets(self, board, refs):
        need = [r for r in refs if (board, r) not in self._nets]
        if need:
            for r, v in fp.pad_nets(board, need).items():
                self._nets[(board, r)] = v
        return {r: self._nets[(board, r)] for r in refs}

    def m1(self, board, ic, cap, ic_off, cap_off):
        """DS-339 C1 distance (pad centres) of `cap` to `ic`, each at its offset; None with no shared rail."""
        n = self.nets(board, [ic, cap])
        best = None
        for p in self.fps[board][cap]['pads']:
            net = n[cap].get(p['number'])
            if not net or net in fp.GROUND_NETS:
                continue
            for q in self.fps[board][ic]['pads']:
                if q['number'] and n[ic].get(q['number']) == net:
                    d = math.dist((p['center'][0] + cap_off[0], p['center'][1] + cap_off[1]),
                                  (q['center'][0] + ic_off[0], q['center'][1] + ic_off[1]))
                    best = d if best is None or d < best else best
        return best

    def free(self, key, group, rects_by_ref, dx, dy, fields, taken):
        g = self.g
        poly = g.k_real if key == 'K' else g.model.real_outline[key]
        for ref in group:
            exempt = resite.lg.latch_exempt(g.model.lib.get(ref, '')) if key == 'K' else True
            for face, r in rects_by_ref[ref]:
                m = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
                if not resite.sg.rect_inside_poly(m, poly, g.move['outline_margin_mm']):
                    return False
                for rr, payload in g.model.disp[(key, face)].near(m):
                    if payload[0] not in group and resite.sg.inter(m, rr):
                        return False
                for _, (kind, gg, label) in g.model.forb[(key, face)].near(m):
                    if kind == 'rect':
                        if resite.sg.inter(m, gg):
                            return False
                    elif resite.sg.circle_rect_depth(gg[0], gg[1], gg[2], m) > 1e-9:
                        return False
                for fk, ff, gg in fields:
                    if fk == key and ff == face and resite.sg.inter(m, gg):
                        return False
                    if not exempt and fk == key == 'K' and face == 'B' and ff == 'latch' and resite.sg.inter(m, gg):
                        return False
                for tk, tf, gg in taken:
                    if tk == key and tf == face and resite.sg.inter(m, gg):
                        return False
        return True

    def position(self, key, ref, taken, moved):
        """The nearest DS-339 position of `ref` (with its group), or None."""
        g = self.g
        if (key, ref) in self.caps:
            group = [ref] + [c for c in self.caps[(key, ref)] if g.part_rects(key, c) and (key, c) not in moved]
            anchor = None
        elif (key, ref) in self.cap_of:
            group, anchor = [ref], self.cap_of[(key, ref)]
        else:
            group, anchor = [ref], None
        inst, sheet = self.reg.instance(key, ref)
        own = {r: g.part_rects(key, r) for r in group}
        faces0 = {f for rs in own.values() for f, _ in rs}
        flips = (False,) if len(faces0) > 1 else (False, True)
        o = g.part_rects(key, ref)
        x0 = min(r[0] for _, r in o)
        y0 = min(r[1] for _, r in o)
        x1 = max(r[2] for _, r in o)
        y1 = max(r[3] for _, r in o)
        options = []
        for fl in flips:
            rb = {r: [(FLIP[f] if fl else f, rect) for f, rect in rs] for r, rs in own.items()}
            face = next(iter({f for rs in rb.values() for f, _ in rs}))
            if inst is not None:
                allowed = self.reg.rects(key, inst, face)
                region = 'instance %s %s.Cu' % (inst, face)
            else:
                allowed = None
                region = 'unassigned %s.Cu area' % face
            if inst is not None and not allowed:
                continue
            poly = g.k_real if key == 'K' else g.model.real_outline[key]
            box = allowed if allowed else [[min(v[0] for v in poly), min(v[1] for v in poly),
                                            max(v[0] for v in poly), max(v[1] for v in poly)]]
            bx0 = min(r[0] for r in box) - x0
            bx1 = max(r[2] for r in box) - x1
            by0 = min(r[1] for r in box) - y0
            by1 = max(r[3] for r in box) - y1
            i0, i1 = math.floor(bx0 / REGION_GRID_MM), math.ceil(bx1 / REGION_GRID_MM)
            j0, j1 = math.floor(by0 / REGION_GRID_MM), math.ceil(by1 / REGION_GRID_MM)
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    dx, dy = round(i * REGION_GRID_MM, 3), round(j * REGION_GRID_MM, 3)
                    options.append((round(math.hypot(dx, dy), 4), fl, dx, dy, face, region, rb, allowed))
        options.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
        unassigned = {f: self.reg.all_rects(key, f) for f in 'FB'}
        for dist, fl, dx, dy, face, region, rb, allowed in options:
            if dist == 0 and not fl:
                continue
            ok = True
            for r in group:
                for f, rect in rb[r]:
                    m = [rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy]
                    if allowed is not None and not inside_any(m, allowed):
                        ok = False
                    if allowed is None and meets_any(m, unassigned[f]):
                        ok = False
            if not ok:
                continue
            if anchor is not None:
                ia = moved.get((key, anchor), {'offset': [0.0, 0.0], 'face': None})
                ic_face = ia['face'] or self.fps[key][anchor]['side']
                d = self.m1(key, anchor, ref, ia['offset'], (dx, dy))
                if d is not None and (d > fp.M1_CAP_MM + 1e-9 or face != ic_face):
                    continue
            if not self.free(key, group, rb, dx, dy, self.fields, taken):
                continue
            for r in group:
                for f, rect in rb[r]:
                    taken.append((key, f, [rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy]))
                moved[(key, r)] = {'offset': [dx, dy], 'face': face}
            return {'group': group, 'offset_mm': [dx, dy], 'distance_mm': dist, 'face': face, 'flipped': fl,
                    'region': region, 'instance': inst, 'sheet': sheet, 'bypass_of': anchor}
        return {'group': group, 'offset_mm': None, 'instance': inst, 'sheet': sheet, 'bypass_of': anchor,
                'region': 'instance %s' % inst if inst else 'unassigned area'}

    def site(self, rec, geo):
        self.fields = self.g.fields_with(rec, geo)
        disp = self.g.displaced(rec, geo)
        parts = sorted({(rec['front_board'], p) for p in disp['front B']} |
                       {('K', p) for k in resite.lg.K_KEYS if k in disp for p in disp[k]},
                       key=lambda kr: (kr[0], (kr[0], kr[1]) not in self.caps, kr[1]))
        taken, moved, rows = [], {}, []
        for key, ref in parts:
            if (key, ref) in moved:
                rows.append({'board': key, 'ref': ref, 'moved_with': next(r for r in rows if r.get('position') and
                                                                          ref in r['position']['group'])['ref']})
                continue
            p = self.position(key, ref, taken, moved)
            rows.append({'board': key, 'ref': ref, 'lock_row': ref in self.g.lock, 'position': p,
                         'has_position': p['offset_mm'] is not None})
        none = [r for r in rows if r.get('has_position') is False]
        return {'displaced': len(parts), 'rows': rows, 'no_position': [[r['board'], r['ref']] for r in none],
                'no_position_count': len(none)}


def compare(gate, scr, lid, sites):
    """sites: {'plan': plan-site dict, 'alternative': best-site dict}, each with slot_centre and direction."""
    c = Compare(gate, scr)
    rec = gate.by[lid]
    g0 = rec['geometry']
    out = {}
    for name, ps in sites.items():
        d = {v: k for k, v in resite.links.DIR_NAMES.items()}[ps['direction']]
        geo = gate.geometry(rec, tuple(ps['slot_centre']), d, g0['front_extension_mm'], g0['K_extension_mm'])
        res = c.site(rec, geo)
        res.update({'slot_centre': ps['slot_centre'], 'direction': ps['direction'], 'distance_mm': ps['distance_mm'],
                    'remaining_conflict_mm': ps['remaining_conflict_mm']})
        out[name] = res
    n_plan, n_alt = out['plan']['no_position_count'], out['alternative']['no_position_count']
    chosen = 'plan' if n_plan < n_alt else 'alternative'
    return {'rule': 'DS-385: fewer displaced parts with no DS-339 block-rule position wins; a tie goes to the 20.48 mm site',
            'search': 'own instance region (or unassigned area), either face, bypass within %.1f mm same face, IC with its '
                      'bypass capacitors as one group; nearest first on a %.2f mm grid (ASSUMED); unmirrored face change '
                      '(ASSUMED)' % (fp.M1_CAP_MM, REGION_GRID_MM),
            'sites': out, 'chosen': chosen, 'tie': n_plan == n_alt}
