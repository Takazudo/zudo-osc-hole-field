"""Re-planned first area plan (DS-274) for JL or JR, from today's layout; no part is placed.

Functions and need as in area_plan.py (DS-271): a function is the footprint's Block field, every movable part keeps
its face of today, need is the courtyard box areas times 1.05, and a rectangle's start point is the courtyard centroid
of the function's ICs on that face (with no IC there, of its parts there). DS-274 changes:

(1) Siting. Functions are taken largest total need first. Each rectangle is sited at the fitting position and
    proportion whose centre is nearest its target (ties to the smaller growth, then the squarer proportion). A rectangle
    fits when it lies in the panel grid, keeps a 2.0 mm channel to every rectangle already taken on its face, holds at
    least 1.05 x need of usable cells (need already includes the brief's 5 %), and has a short side of at least the
    short side of its largest IC courtyard plus 2.0 mm (with no IC on that face, its largest part). A rectangle that
    cannot fit with a 2.0 mm channel is tried with 1.0 mm and named; at most two such per board are allowed.
    Then one repair pass: each rectangle more than 25 mm from its start point, worst first, tries a swap with every
    other rectangle on its face: each is re-sited nearest its own start point with its centre inside the other's old
    rectangle. The swap with the largest fall in the sum of the two offsets is kept, if both fit and every pairing
    still holds.
(2) Pairing. A function's rear rectangle is sited first (target: its start point); the front rectangle is then sited
    nearest the rear rectangle's centre and must end with its centre at most 15 mm from the rear centre in plan, or
    overlapping the rear rectangle in plan. When no front position pairs, the rear rectangle is re-tried at its next
    nearest fitting positions (up to 200, at least 2 mm apart). A function with only front parts starts at its
    front start point.
(3) Record per rectangle: usable free area inside, free over need, short side and the required short side, offset of
    the centre from its start point and, for a pair, the centre distance and overlap.
FR274_LAMBDA (environment, default 0 = the DS-274 rule) adds that many mm per unit of growth to the distance; it is a
sensitivity knob only, and the record states the value used.
Gate (DS-274, a reported goal turned round-1 gate by the coordinator): pairing holds for every function, every
rectangle has free over need >= 1.05 and an adequate short side, median offset <= 15 mm, no offset > 40 mm.
Host python. Usage: area_plan_274.py BOARD EXTRACT.json RULE_AREAS.json OUT.json MASK_PREFIX"""
import math
import os
import statistics
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import screen as S  # noqa: E402
from area_plan import integral  # noqa: E402

F = C.F
CHANNELS = (2.0, 1.0)
MAX_NARROW = 2
FREE_FACTOR = 1.05
SHORT_EXTRA = 2.0
PAIR_MM = 15.0
SWAP_MM = 25.0
GOAL_MEDIAN = 15.0
GOAL_MAX = 40.0
POS_STEP = 2   # cells (0.5 mm)
GROWTHS = (1.0, 1.1, 1.2, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0)
ASPECTS = (1.0, 0.75, 1.33, 0.5, 2.0, 0.33, 3.0, 0.25, 4.0, 0.2, 5.0)
REAR_RETRY = 200
LAMBDA = float(os.environ.get('FR274_LAMBDA', '0'))


def candidates(need_cells, min_short, target, ii_free, blocked_ii, H, W, centre_box=None):
    """All fitting rectangles, as arrays (cost, i0, j0, w, h, g, r), sorted by cost. ii_*: integral images."""
    req = math.ceil(FREE_FACTOR * need_cells)
    out = []
    for g in GROWTHS:
        for r in ASPECTS:
            w = int(math.ceil(math.sqrt(need_cells * g * r)))
            h = int(math.ceil(need_cells * g / max(w, 1)))
            if min(w, h) < min_short or w >= W or h >= H or w * h < req:
                continue
            ys = np.arange(0, H - h + 1, POS_STEP)
            xs = np.arange(0, W - w + 1, POS_STEP)
            Y, X = np.meshgrid(ys, xs, indexing='ij')
            fa = ii_free[Y + h, X + w] - ii_free[Y, X + w] - ii_free[Y + h, X] + ii_free[Y, X]
            tk = blocked_ii[Y + h, X + w] - blocked_ii[Y, X + w] - blocked_ii[Y + h, X] + blocked_ii[Y, X]
            ok = (fa >= req) & (tk == 0)
            cx, cy = X + w / 2, Y + h / 2
            if centre_box is not None:
                ok &= (cx >= centre_box[0]) & (cx <= centre_box[2]) & (cy >= centre_box[1]) & (cy <= centre_box[3])
            if not ok.any():
                continue
            d = np.hypot(cx - target[0], cy - target[1])[ok] * C.STEP
            n = d.size
            out.append(np.stack([d + LAMBDA * (g - 1.0) + 1e-4 * g + 1e-6 * abs(math.log(r)), X[ok].astype(float), Y[ok].astype(float),
                                 np.full(n, w, float), np.full(n, h, float), np.full(n, g), np.full(n, r)], axis=1))
    if not out:
        return np.zeros((0, 7))
    a = np.concatenate(out)
    return a[np.lexsort((a[:, 2], a[:, 1], a[:, 0]))]


class Face:
    def __init__(self, usable):
        self.free = usable
        self.H, self.W = usable.shape
        self.ii_free = integral(usable)
        self.rects = {}   # key -> [i0, j0, i1, j1] cells

    def blocked_ii(self, chan_mm, skip=()):
        t = np.zeros_like(self.free)
        for k, (i0, j0, i1, j1) in self.rects.items():
            if k not in skip:
                t[j0:j1, i0:i1] = True
        c = int(round(chan_mm / C.STEP))
        if t.any() and c:
            t = ndimage.binary_dilation(t, structure=np.ones((2 * c + 1, 2 * c + 1), dtype=bool))
        return integral(t)

    def usable_in(self, rc):
        i0, j0, i1, j1 = rc
        return int(self.free[j0:j1, i0:i1].sum())


def centre(rc):
    return ((rc[0] + rc[2]) / 2, (rc[1] + rc[3]) / 2)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def pair_ok(a, b):
    return math.dist(centre(a), centre(b)) * C.STEP <= PAIR_MM + 1e-9 or overlap(a, b)


def row_rect(c):
    i0, j0, w, h = int(c[1]), int(c[2]), int(c[3]), int(c[4])
    return [i0, j0, i0 + w, j0 + h], float(c[5]), float(c[6])


def main(board, extract, rule_areas_p, out, mask_prefix):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    R = S.Raster(outline)
    rear, front, rules = S.obstacles(board, d, fps, ra)
    usable = {'B': R.mask(rear + rules['B'])[1], 'F': R.mask(front + rules['F'])[1]}
    faces = {k: Face(v) for k, v in usable.items()}
    mov = [f for f in fps if C.movable(f)]
    groups = {}
    for f in mov:
        groups.setdefault((f['fields'].get('Block') or '', 'B' if f['back'] else 'F'), []).append(f)

    def to_cells(xy):
        return ((xy[0] - R.x0) / C.STEP, (xy[1] - R.y0) / C.STEP)

    recs = {}
    for (blk, face), fl in groups.items():
        rects = [C.rect_panel(f) for f in fl]
        need = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects) * C.NEED_FACTOR
        ics = [f for f in fl if f['ref'].startswith('U')]
        src = ics or fl
        cs = [((C.rect_panel(f)[0] + C.rect_panel(f)[2]) / 2, (C.rect_panel(f)[1] + C.rect_panel(f)[3]) / 2) for f in src]
        start = (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs))
        big = max(src, key=lambda f: (lambda r: (r[2] - r[0]) * (r[3] - r[1]))(C.rect_panel(f)))
        br = C.rect_panel(big)
        short_req = min(br[2] - br[0], br[3] - br[1]) + SHORT_EXTRA
        recs[(blk, face)] = {'function': blk, 'face': 'rear' if face == 'B' else 'front', 'parts': len(fl),
                             'ics': sorted(f['ref'] for f in ics), 'need_mm2': round(need, 2),
                             'start_xy': [round(start[0], 3), round(start[1], 3)],
                             'start_from': 'IC courtyard centroid' if ics else 'part courtyard centroid (no IC on this face)',
                             'short_side_basis': big['ref'], 'short_side_required_mm': round(short_req, 3),
                             '_need_cells': int(math.ceil(need / (C.STEP * C.STEP))),
                             '_min_short': int(math.ceil(round(short_req / C.STEP, 9))), '_target': to_cells(start)}
    funcs = sorted({k[0] for k in recs}, key=lambda b: (-sum(recs[k]['need_mm2'] for k in recs if k[0] == b), b))
    narrow = []
    unplanned = []

    def site(key, target, chan, centre_box=None, skip=(), limit=None):
        fc = faces[key[1]]
        rc = recs[key]
        return candidates(rc['_need_cells'], rc['_min_short'], target, fc.ii_free, fc.blocked_ii(chan, skip), fc.H, fc.W, centre_box)

    def place_front(fkey, rear_rc, chan):
        cand = site(fkey, centre(rear_rc), chan)
        for c in cand:
            rc, g, r = row_rect(c)
            if pair_ok(rc, rear_rc):
                return rc, g, r
        return None

    for blk in funcs:
        rk, fk = (blk, 'B'), (blk, 'F')
        done = False
        for chan in CHANNELS:
            if chan < CHANNELS[0] and len(narrow) >= MAX_NARROW:
                break
            if rk in recs:
                rc_ = site(rk, recs[rk]['_target'], chan)
                if not len(rc_):
                    continue
                if fk not in recs:
                    rect, g, r = row_rect(rc_[0])
                    faces['B'].rects[rk] = rect
                    recs[rk].update(_g=g, _r=r, channel_mm=chan)
                    done = True
                    break
                tried = []
                for c in rc_:
                    rect, g, r = row_rect(c)
                    if any(math.dist(centre(rect), centre(t)) * C.STEP < 2.0 for t in tried):
                        continue
                    tried.append(rect)
                    faces['B'].rects[rk] = rect
                    fr = place_front(fk, rect, chan)
                    if fr is not None:
                        faces['F'].rects[fk] = fr[0]
                        recs[rk].update(_g=g, _r=r, channel_mm=chan, rear_retries=len(tried) - 1)
                        recs[fk].update(_g=fr[1], _r=fr[2], channel_mm=chan)
                        done = True
                        break
                    del faces['B'].rects[rk]
                    if len(tried) >= REAR_RETRY:
                        break
                if done:
                    break
            else:
                fc_ = site(fk, recs[fk]['_target'], chan)
                if len(fc_):
                    rect, g, r = row_rect(fc_[0])
                    faces['F'].rects[fk] = rect
                    recs[fk].update(_g=g, _r=r, channel_mm=chan)
                    done = True
                    break
        if not done:
            unplanned.append(blk)
            continue
        if chan < CHANNELS[0]:
            narrow += [k for k in (rk, fk) if k in recs]

    def off(key, rect=None):
        rect = rect or faces[key[1]].rects[key]
        c = centre(rect)
        return math.dist(c, recs[key]['_target']) * C.STEP

    swaps = []
    order = sorted((k for k in recs if k in faces[k[1]].rects and off(k) > SWAP_MM), key=lambda k: (-off(k), k))
    for a in order:
        fa = faces[a[1]]
        if off(a) <= SWAP_MM:
            continue
        best = None
        for b in sorted(k for k in fa.rects if k != a and k[1] == a[1]):
            chan = min(recs[a].get('channel_mm', 2.0), recs[b].get('channel_mm', 2.0))
            ra_, rb_ = fa.rects[a], fa.rects[b]
            ca = site(a, recs[a]['_target'], chan, centre_box=rb_, skip=(a, b))
            if not len(ca):
                continue
            na, ga, ra2 = row_rect(ca[0])
            fa.rects[a] = na
            del fa.rects[b]
            cb = site(b, recs[b]['_target'], chan, centre_box=ra_, skip=(b,))
            fa.rects[a], fa.rects[b] = ra_, rb_
            if not len(cb):
                continue
            nb, gb, rb2 = row_rect(cb[0])
            gain = off(a) + off(b) - off(a, na) - off(b, nb)
            if gain <= 1e-9:
                continue
            other = 'F' if a[1] == 'B' else 'B'
            okp = all(pair_ok(nr, faces[other].rects[(k[0], other)]) for k, nr in ((a, na), (b, nb))
                      if (k[0], other) in faces[other].rects)
            if okp and (best is None or gain > best[0] + 1e-9):
                best = (gain, b, na, nb, (ga, ra2), (gb, rb2))
        if best:
            gain, b, na, nb, pa, pb = best
            swaps.append({'a': f'{a[0]} ({recs[a]["face"]})', 'b': f'{b[0]} ({recs[b]["face"]})',
                          'offsets_before_mm': [round(off(a), 3), round(off(b), 3)],
                          'offsets_after_mm': [round(off(a, na), 3), round(off(b, nb), 3)], 'gain_mm': round(gain, 3)})
            fa.rects[a], fa.rects[b] = na, nb
            recs[a].update(_g=pa[0], _r=pa[1])
            recs[b].update(_g=pb[0], _r=pb[1])

    rows = []
    for k in sorted(recs, key=lambda k: (funcs.index(k[0]) if k[0] in funcs else 99, k[1] != 'B')):
        rc = recs[k]
        rect = faces[k[1]].rects.get(k)
        row = {x: v for x, v in rc.items() if not x.startswith('_')}
        if rect is None:
            row['rect'] = None
            rows.append(row)
            continue
        i0, j0, i1, j1 = rect
        w, h = (i1 - i0) * C.STEP, (j1 - j0) * C.STEP
        free = faces[k[1]].usable_in(rect) * C.STEP * C.STEP
        row.update({'rect': [round(R.x0 + i0 * C.STEP, 3), round(R.y0 + j0 * C.STEP, 3), round(R.x0 + i1 * C.STEP, 3),
                             round(R.y0 + j1 * C.STEP, 3)],
                    'rect_mm2': round(w * h, 2), 'usable_in_rect_mm2': round(free, 2),
                    'free_over_need': round(free / rc['need_mm2'], 4), 'short_side_mm': round(min(w, h), 3),
                    'short_side_ok': min(w, h) + 1e-9 >= rc['short_side_required_mm'],
                    'free_ok': free + 1e-9 >= FREE_FACTOR * rc['need_mm2'],
                    'centre_offset_from_start_mm': round(off(k), 3), 'growth': rc['_g'], 'aspect': rc['_r']})
        if rc.get('channel_mm', 2.0) < CHANNELS[0]:
            row['narrowed_channel'] = True
        other = (k[0], 'F' if k[1] == 'B' else 'B')
        if other in faces[other[1]].rects:
            o = faces[other[1]].rects[other]
            row['pair'] = {'centre_distance_mm': round(math.dist(centre(rect), centre(o)) * C.STEP, 3),
                           'overlap_in_plan': overlap(rect, o), 'ok': pair_ok(rect, o)}
        rows.append(row)
    placed = [r for r in rows if r['rect']]
    offs = [r['centre_offset_from_start_mm'] for r in placed]
    med = statistics.median(offs) if offs else None
    gate = {'pairing_all': all(r['pair']['ok'] for r in placed if 'pair' in r),
            'free_over_need_all': all(r['free_ok'] for r in placed), 'short_side_all': all(r['short_side_ok'] for r in placed),
            'all_planned': not unplanned, 'narrowed_channels': len([r for r in placed if r.get('narrowed_channel')]),
            'narrowed_within_limit': len([r for r in placed if r.get('narrowed_channel')]) <= MAX_NARROW,
            'median_offset_mm': round(med, 3) if med is not None else None, 'median_ok': med is not None and med <= GOAL_MEDIAN + 1e-9,
            'max_offset_mm': round(max(offs), 3) if offs else None, 'max_ok': bool(offs) and max(offs) <= GOAL_MAX + 1e-9}
    gate['pass'] = all(gate[k] for k in ('pairing_all', 'free_over_need_all', 'short_side_all', 'all_planned',
                                         'narrowed_within_limit', 'median_ok', 'max_ok'))
    exceptions = []
    for r in placed:
        why = []
        if r['centre_offset_from_start_mm'] > GOAL_MAX:
            why.append(f"offset {r['centre_offset_from_start_mm']:.1f} mm over {GOAL_MAX:.0f}")
        if 'pair' in r and not r['pair']['ok']:
            why.append(f"pair centres {r['pair']['centre_distance_mm']:.1f} mm apart, no overlap")
        if not r['free_ok']:
            why.append(f"free over need {r['free_over_need']}")
        if not r['short_side_ok']:
            why.append(f"short side {r['short_side_mm']} below {r['short_side_required_mm']}")
        if r.get('narrowed_channel'):
            why.append('1.0 mm channel')
        if why:
            exceptions.append({'function': r['function'], 'face': r['face'], 'why': why})
    for blk in unplanned:
        exceptions.append({'function': blk, 'face': ' and '.join(recs[k]['face'] for k in ((blk, 'B'), (blk, 'F')) if k in recs),
                           'why': ['unplanned: no fitting rectangle (pair) at a 2.0 or 1.0 mm channel']})
    U = {k: R.area(v) for k, v in usable.items()}
    res = {'board': board, 'brief': C.BRIEF, 'decision': 'DS-274', 'growth_penalty_mm': LAMBDA, 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'DRAFT re-planned area plan; not a placement', 'grid_mm': C.STEP, 'grid_origin_panel': [R.x0, R.y0],
           'grid_cells': [R.nx, R.ny], 'functions': sorted({r['function'] for r in rows}),
           'face_today': {'rear': {'usable_mm2': round(U['B'], 1)}, 'front': {'usable_mm2': round(U['F'], 1)}},
           'gate': gate, 'exceptions': exceptions, 'unplanned': unplanned, 'swaps': swaps, 'rectangles': rows}
    for fc, nm in (('B', 'rear'), ('F', 'front')):
        nd = sum(r['need_mm2'] for r in rows if r['face'] == nm)
        res['face_today'][nm].update(need_mm2=round(nd, 1), fill=round(nd / U[fc], 4))
    C.write(out, res)
    S._png(mask_prefix + '-rear.png', (usable['B'],))
    S._png(mask_prefix + '-front.png', (usable['F'],))
    print(board, 'rects', len(placed), 'unplanned', unplanned, 'swaps', len(swaps), 'gate', gate)


if __name__ == '__main__':
    main(*sys.argv[1:6])
