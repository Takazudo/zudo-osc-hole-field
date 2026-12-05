"""Territories (DS-275, brief Revision 4 Method) for JL or JR, from today's layout; no part is placed.

Per face, on the step 0 screen's 0.25 mm grid. A function is the footprint's Block field; every movable part keeps its
face of today; need is the courtyard box areas times 1.05. Board cells are the cells wholly inside the outline inset by
0.30 mm. Path distance is the shortest 8-neighbour path through board cells (steps of 0.25 and 0.354 mm).

Growth. All functions of a face grow together. In each turn every active function, largest need first (ties by name),
claims the unclaimed board cell nearest its start by path distance among the cells 4-adjacent to its territory (the
start cell first), so a territory stays connected and no two overlap. A territory may hold unusable cells.
Quota: the usable cells of the territory, less a 0.5 mm band along each border with another territory and less any
4-connected piece of what remains under 4 mm², must reach 1.05 x need. A function stops when its quota is met and
all its ICs on that face have seats. When every function has stopped or run out of cells, each quota is checked
again (a neighbour's later growth can widen the band) and the short ones grow on; this repeats until nothing changes.
A function that runs out of cells below 1.05 x need is named at 1.00 x need; below 1.00 x need, or with an IC
unseated, it is a STOP, named with its face.

Seat. An IC's seat is a clear pose for its courtyard box (rotations 0, 90, 180, 270; every cell inside the territory
and wholly free of fixed obstacles) with a bypass box on its supply-pin side (the side of the courtyard nearest the
mean of its rail pads): as long as that side, deep enough to hold its bypass parts' courtyard area x 1.05 and at least
their largest short side, inside the territory and clear. An IC is legal where it stands today when its courtyard and
its bypass parts' courtyards of today are inside the territory and clear; it then keeps that seat (with those bypass
boxes). Courtyards are rounded outward to whole cells, and a clear cell is one wholly free of fixed obstacles.
Seats of one function do not overlap. Others are searched nearest the IC's centre of today.

An IC with no seat anywhere on its face (searched alone on the face's clear cells, before growth) is a STOP named
with its function and face; it is then left out of that territory's seat condition, so the growth of the rest can
still be reported.

Faces. The rear grows first, from the rear start points (the courtyard centroid of the function's ICs there, else of
its parts). A function's front territory starts from its rear territory's centroid (snapped to the nearest board cell),
or from its front start point when it has no rear territory.
Gate before round 1: every quota met (1.00 named fallback counted as met and named), every IC seated, and each
function's rear and front centroids at most 15 mm apart or the two territories overlapping in plan. Offsets and shapes
(usable area, pieces, bounding box) are reported, not gated.
Host python. Usage: terr_275.py BOARD EXTRACT.json RULE_AREAS.json OUT.json LABELS_PREFIX"""
import heapq
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import screen as S  # noqa: E402

F = C.F
QUOTA = 1.05
QUOTA_FALLBACK = 1.00
BAND_MM = 0.5
PIECE_MM2 = 4.0
PAIR_MM = 15.0
RECHECK = 0.01      # exact quota check again after the raw usable count grows by this fraction
SEAT_STEP = 1       # seat search position step, cells
N4 = ((0, 1), (0, -1), (1, 0), (-1, 0))


def graph(board_cells):
    ny, nx = board_cells.shape
    idx = -np.ones((ny, nx), dtype=np.int64)
    js, is_ = np.nonzero(board_cells)
    idx[js, is_] = np.arange(js.size)
    rows, cols, w = [], [], []
    for dj, di, c in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2))):
        b = idx[max(0, dj):ny + min(0, dj), max(0, di):nx + min(0, di)]
        a = idx[max(0, -dj):ny - max(0, dj), max(0, -di):nx - max(0, di)]
        m = (a >= 0) & (b >= 0)
        rows.append(a[m])
        cols.append(b[m])
        w.append(np.full(int(m.sum()), c * C.STEP))
    r, c_, ww = np.concatenate(rows), np.concatenate(cols), np.concatenate(w)
    g = coo_matrix((np.concatenate([ww, ww]), (np.concatenate([r, c_]), np.concatenate([c_, r]))), shape=(js.size, js.size)).tocsr()
    return idx, g


def disk(rc):
    y, x = np.mgrid[-rc:rc + 1, -rc:rc + 1]
    return (x * x + y * y) <= rc * rc


BAND = disk(int(round(BAND_MM / C.STEP)))
PIECE_CELLS = int(round(PIECE_MM2 / (C.STEP * C.STEP)))


def counted(lab, k, usable, bbox=None):
    """Counted usable cells of territory k: usable, outside the band to other territories, pieces of 4 mm2 or more."""
    ny, nx = lab.shape
    if bbox is None:
        js, is_ = np.nonzero(lab == k)
        bbox = (js.min(), js.max() + 1, is_.min(), is_.max() + 1)
    p = BAND.shape[0]
    j0, j1, i0, i1 = max(0, bbox[0] - p), min(ny, bbox[1] + p), max(0, bbox[2] - p), min(nx, bbox[3] + p)
    sub = lab[j0:j1, i0:i1]
    own = sub == k
    other = (sub >= 0) & ~own
    near = ndimage.binary_dilation(other, structure=BAND) if other.any() else other
    c = own & usable[j0:j1, i0:i1] & ~near
    cl, n = ndimage.label(c)
    if n == 0:
        return 0, 0, c, (j0, i0)
    sizes = np.bincount(cl.ravel())[1:]
    keep = np.isin(cl, np.nonzero(sizes >= PIECE_CELLS)[0] + 1)
    return int(keep.sum()), int((sizes >= PIECE_CELLS).sum()), keep, (j0, i0)


def integral(a):
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.int64)
    s[1:, 1:] = np.cumsum(np.cumsum(a, axis=0, dtype=np.int64), axis=1)
    return s


def boxsum(ii, j, i, h, w):
    return ii[j + h, i + w] - ii[j, i + w] - ii[j + h, i] + ii[j, i]


class Grid:
    def __init__(self, R):
        self.R = R

    def cells(self, r):
        s, R = C.STEP, self.R
        return (max(0, math.floor(round((r[1] - R.y0) / s, 9))), min(R.ny, math.ceil(round((r[3] - R.y0) / s, 9))),
                max(0, math.floor(round((r[0] - R.x0) / s, 9))), min(R.nx, math.ceil(round((r[2] - R.x0) / s, 9))))


def ic_specs(ics, byp, G):
    """Per IC: courtyard box size in cells at today's pose, today's cells, supply side, bypass box need."""
    out = []
    for f in ics:
        p = F.Part(f)
        r = C.rect_panel(f)
        j0, j1, i0, i1 = G.cells(r)
        rails = [xy for n, net, xy in p.pads() if net in F.RAILS]
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        if rails:
            vx = sum(x for x, _ in rails) / len(rails) - cx
            vy = sum(y for _, y in rails) / len(rails) - cy
            side = ('E' if vx > 0 else 'W') if abs(vx) >= abs(vy) else ('S' if vy > 0 else 'N')
        else:
            side = 'S'
        bl = byp.get(f['ref'], [])
        area = sum((lambda q: (q[2] - q[0]) * (q[3] - q[1]))(C.rect_panel(b)) for b in bl) * C.NEED_FACTOR
        short = max((min((lambda q: (q[2] - q[0], q[3] - q[1]))(C.rect_panel(b))) for b in bl), default=0.0)
        out.append({'ref': f['ref'], 'h': j1 - j0, 'w': i1 - i0, 'today': (j0, i0), 'side': side,
                    'bypass': sorted(b['ref'] for b in bl), 'bypass_area_mm2': round(area, 3), 'bypass_short_mm': round(short, 3),
                    'centre': ((i0 + i1) / 2, (j0 + j1) / 2),
                    'bypass_today': [(bj0 - j0, bi0 - i0, bj1 - bj0, bi1 - bi0)
                                     for bj0, bj1, bi0, bi1 in (G.cells(C.rect_panel(b)) for b in sorted(bl, key=lambda b: b['ref']))]})
    return out


ROT = {'N': 'E', 'E': 'S', 'S': 'W', 'W': 'N'}   # side after a quarter turn


def seat_boxes(h, w, side, s):
    """IC box (0, 0, h, w) and its bypass box offsets (dj, di, bh, bw) on side for spec s."""
    L = w if side in 'NS' else h
    dep = max(int(math.ceil(s['bypass_area_mm2'] / max(L * C.STEP, 1e-9) / C.STEP)), int(math.ceil(s['bypass_short_mm'] / C.STEP)))
    if not s['bypass']:
        dep = 0
    if side == 'N':
        return (-dep, 0, dep, w)
    if side == 'S':
        return (h, 0, dep, w)
    if side == 'W':
        return (0, -dep, h, dep)
    return (0, w, h, dep)


SEAT_K = 12          # candidate seats per IC in the search, at least SEAT_SPREAD_MM apart
SEAT_SPREAD_MM = 1.0
SEAT_BUDGET = 400    # search nodes per function and face


def seat_options(s, free):
    """(today_ok, candidates, count) for one IC on the free mask; candidates: up to SEAT_K tuples
    (distance, j, i, turn, h, w, bypass box, how), nearest the IC's centre of today first."""
    ny, nx = free.shape
    ii = integral(free)
    j0, i0 = s['today']
    b0 = list(s['bypass_today'])

    def ok_at(j, i, h, w, bl):
        if j < 0 or i < 0 or j + h > ny or i + w > nx or boxsum(ii, j, i, h, w) != h * w:
            return False
        for b in bl:
            jj, ii_ = j + b[0], i + b[1]
            if jj < 0 or ii_ < 0 or jj + b[2] > ny or ii_ + b[3] > nx or boxsum(ii, jj, ii_, b[2], b[3]) != b[2] * b[3]:
                return False
        return True
    if ok_at(j0, i0, s['h'], s['w'], b0):
        return True, [(0.0, j0, i0, 0, s['h'], s['w'], b0, 'today')], 1
    found, count = [], 0
    side, h, w = s['side'], s['h'], s['w']
    for q in range(4):
        b = seat_boxes(h, w, side, s)
        pj0, pi0 = min(0, b[0]), min(0, b[1])
        pj1, pi1 = max(h, b[0] + b[2]), max(w, b[1] + b[3])
        ys = np.arange(-pj0, ny - pj1 + 1, SEAT_STEP)
        xs = np.arange(-pi0, nx - pi1 + 1, SEAT_STEP)
        if ys.size and xs.size:
            Y, X = np.meshgrid(ys, xs, indexing='ij')
            ok = boxsum(ii, Y, X, h, w) == h * w
            if b[2] and b[3]:
                ok &= boxsum(ii, Y + b[0], X + b[1], b[2], b[3]) == b[2] * b[3]
            n = int(ok.sum())
            if n:
                count += n
                d = np.hypot(X + w / 2 - s['centre'][0], Y + h / 2 - s['centre'][1])[ok] * C.STEP + 1e-4 * q
                yy, xx = Y[ok], X[ok]
                o = np.lexsort((xx, yy, d))[:4000]
                bl = [b] if b[2] and b[3] else []
                found += [(float(d[k]), int(yy[k]), int(xx[k]), q * 90, h, w, bl, 'searched') for k in o]
        side, h, w = ROT[side], w, h
    found.sort(key=lambda c: (c[0], c[1], c[2], c[3]))
    out = []
    for c in found:
        cc = (c[2] + c[5] / 2, c[1] + c[4] / 2)
        if all(math.dist(cc, (o[2] + o[5] / 2, o[1] + o[4] / 2)) * C.STEP >= SEAT_SPREAD_MM for o in out):
            out.append(c)
            if len(out) >= SEAT_K:
                break
    return False, out, count


def seats(specs, allowed):
    """Seat every IC of one function on one face. allowed: bool mask (territory and clear). ICs whose pose of today
    is a seat keep it (by reference order). The others are seated by a bounded depth-first search: most constrained
    IC first (fewest seat positions; ties larger box, then reference), its candidate seats nearest its centre of
    today first; up to SEAT_K candidates per IC at least SEAT_SPREAD_MM apart, SEAT_BUDGET search nodes. Returns (seats,
    None) or (None, the IC that could not be seated)."""
    if not specs:
        return [], None
    js, is_ = np.nonzero(allowed)
    if js.size == 0:
        return None, sorted(s['ref'] for s in specs)[0]
    oj, oi = int(js.min()), int(is_.min())
    free0 = allowed[oj:int(js.max()) + 1, oi:int(is_.max()) + 1].copy()
    loc = [dict(s, today=(s['today'][0] - oj, s['today'][1] - oi), centre=(s['centre'][0] - oi, s['centre'][1] - oj)) for s in specs]

    def take(free, best):
        _, j, i, a, h, w, b, how = best
        f2 = free.copy()
        f2[max(0, j):j + h, max(0, i):i + w] = False
        for bb in b:
            f2[max(0, j + bb[0]):j + bb[0] + bb[2], max(0, i + bb[1]):i + bb[1] + bb[3]] = False
        return f2

    def rec(s, best):
        _, j, i, a, h, w, b, how = best
        return {'ref': s['ref'], 'cells': [j + oj, i + oi, j + oj + h, i + oi + w], 'turn_deg': a, 'kept_today': how == 'today',
                'bypass_box_cells': [[j + bb[0] + oj, i + bb[1] + oi, j + bb[0] + bb[2] + oj, i + bb[1] + bb[3] + oi] for bb in b],
                'bypass': s['bypass'], 'supply_side_today': s['side'], 'distance_mm': round(best[0], 3)}
    free = free0
    res, rest = [], []
    for s in sorted(loc, key=lambda s: s['ref']):
        today, cands, _ = seat_options(s, free)
        if today:
            free = take(free, cands[0])
            res.append(rec(s, cands[0]))
        else:
            rest.append(s)
    budget = [SEAT_BUDGET]
    worst = [None]

    def dfs(free, rest):
        if not rest:
            return []
        budget[0] -= 1
        if budget[0] < 0:
            return None
        opts = [(seat_options(s, free), s) for s in rest]
        for (t, cands, n), s in opts:
            if not cands:
                worst[0] = worst[0] or s['ref']
                return None
        (t, cands, n), s = min(opts, key=lambda o: (o[0][2], -(o[1]['h'] * o[1]['w']), o[1]['ref']))
        others = [x for x in rest if x is not s]
        for c in cands:
            sub = dfs(take(free, c), others)
            if sub is not None:
                return [rec(s, c)] + sub
            if budget[0] < 0:
                break
        worst[0] = worst[0] or s['ref']
        return None
    sub = dfs(free, rest)
    if sub is None:
        return None, worst[0] or sorted(s['ref'] for s in rest)[0]
    return sorted(res + sub, key=lambda r: r['ref']), None


def grow(face_key, units, board_cells, usable, clear, idx, g):
    """units: list of dict(key, need_cells, start_cell (j, i), specs). Returns label map and per-unit records."""
    ny, nx = board_cells.shape
    lab = -np.ones((ny, nx), dtype=np.int32)
    order = sorted(range(len(units)), key=lambda k: (-units[k]['need_cells'], units[k]['key']))
    starts = [int(idx[u['start_cell']]) for u in units]
    dist = dijkstra(g, directed=False, indices=starts) if units else np.zeros((0, 0))
    flat = lambda j, i: j * nx + i  # noqa: E731
    heaps = [[] for _ in units]
    for k, u in enumerate(units):
        j, i = u['start_cell']
        heaps[k].append((float(dist[k, idx[j, i]]), j, i))
    st = [{'raw': 0, 'next_check': 0, 'met': False, 'seated': None, 'out': False, 'checks': 0} for _ in units]
    bbox = [[ny, 0, nx, 0] for _ in units]

    def claim(k):
        h = heaps[k]
        while h:
            d, j, i = heapq.heappop(h)
            if lab[j, i] >= 0:
                continue
            lab[j, i] = k
            b = bbox[k]
            b[0], b[1], b[2], b[3] = min(b[0], j), max(b[1], j + 1), min(b[2], i), max(b[3], i + 1)
            if usable[j, i]:
                st[k]['raw'] += 1
            for dj, di in N4:
                jj, ii = j + dj, i + di
                if 0 <= jj < ny and 0 <= ii < nx and board_cells[jj, ii] and lab[jj, ii] < 0:
                    heapq.heappush(h, (float(dist[k, idx[jj, ii]]), jj, ii))
            return True
        return False

    def satisfied(k, force=False):
        s, u = st[k], units[k]
        q = math.ceil(QUOTA * u['need_cells'])
        if not force and s['raw'] < max(q, s['next_check']):
            return False
        s['checks'] += 1
        n, _, _, _ = counted(lab, k, usable, bbox[k])
        if n < q:
            s['next_check'] = s['raw'] + max(1, int(RECHECK * q))
            s['met'] = False
            return False
        s['met'] = True
        if u['specs']:
            res, bad = seats(u['specs'], (lab == k) & clear)
            if res is None:
                s['seated'] = None
                s['unseated'] = bad
                s['next_check'] = s['raw'] + max(1, int(RECHECK * q))
                return False
            s['seated'] = res
        else:
            s['seated'] = []
        return True

    active = set(order)
    rounds = 0
    while True:
        rounds += 1
        while active:
            for k in order:
                if k not in active:
                    continue
                if not claim(k):
                    active.discard(k)
                    st[k]['out'] = True
                    continue
                if satisfied(k):
                    active.discard(k)
        again = [k for k in order if not st[k]['out'] and not satisfied(k, force=True)]
        if not again or rounds > 50:
            break
        active = set(again)
    recs = []
    for k, u in enumerate(units):
        n, pieces, keep, _ = counted(lab, k, usable)
        q105 = math.ceil(QUOTA * u['need_cells'])
        q100 = math.ceil(QUOTA_FALLBACK * u['need_cells'])
        sres = st[k]['seated']
        if sres is None and u['specs']:
            sres, bad = seats(u['specs'], (lab == k) & clear)
        js, is_ = np.nonzero(lab == k)
        recs.append({'counted_cells': n, 'pieces': pieces, 'quota_105': n >= q105, 'quota_100': n >= q100,
                     'ran_out_of_cells': st[k]['out'], 'seats': sres if sres is not None else None,
                     'all_seated': (sres is not None) or not u['specs'], 'cells': int(js.size),
                     'usable_cells': int(usable[js, is_].sum()), 'centroid_cell': (float(is_.mean() + 0.5), float(js.mean() + 0.5)),
                     'bbox_cells': [int(js.min()), int(is_.min()), int(js.max()) + 1, int(is_.max()) + 1], 'exact_checks': st[k]['checks']})
    return lab, recs, rounds


def main(board, extract, rule_areas_p, out, labels_prefix):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    R = S.Raster(outline)
    G = Grid(R)
    rear, front, rules = S.obstacles(board, d, fps, ra)
    masks = {'B': R.mask(rear + rules['B']), 'F': R.mask(front + rules['F'])}
    board_cells = R.base
    idx, g = graph(board_cells)
    io = F.load_io()
    mov = [f for f in fps if C.movable(f)]
    groups = {}
    for f in mov:
        groups.setdefault((f['fields'].get('Block') or '', 'B' if f['back'] else 'F'), []).append(f)
    no_block = sorted(f['ref'] for f in mov if not f['fields'].get('Block'))

    def to_cell(x, y):
        ci, cj = (x - R.x0) / C.STEP, (y - R.y0) / C.STEP
        j, i = int(math.floor(cj)), int(math.floor(ci))
        if 0 <= j < R.ny and 0 <= i < R.nx and board_cells[j, i]:
            return (j, i)
        js, is_ = np.nonzero(board_cells)
        k = int(np.argmin((js + 0.5 - cj) ** 2 + (is_ + 0.5 - ci) ** 2))
        return (int(js[k]), int(is_[k]))

    def unit(blk, face, start_xy, start_from):
        fl = groups[(blk, face)]
        need = sum((lambda r: (r[2] - r[0]) * (r[3] - r[1]))(C.rect_panel(f)) for f in fl) * C.NEED_FACTOR
        ics = [f for f in fl if f['ref'].startswith('U')]
        byp = {}
        for f in fl:
            dr = (io.get(f['ref']) or {}).get('decouples_ref')
            if dr and not f['ref'].startswith('U'):
                byp.setdefault(dr, []).append(f)
        return {'key': blk, 'face': face, 'parts': len(fl), 'need_mm2': need, 'need_cells': int(math.ceil(need / C.STEP ** 2)),
                'start_xy': start_xy, 'start_from': start_from, 'start_cell': to_cell(*start_xy), 'ics': sorted(f['ref'] for f in ics),
                'specs': ic_specs(ics, byp, G)}

    def start_of(fl):
        ics = [f for f in fl if f['ref'].startswith('U')]
        src = ics or fl
        cs = [((C.rect_panel(f)[0] + C.rect_panel(f)[2]) / 2, (C.rect_panel(f)[1] + C.rect_panel(f)[3]) / 2) for f in src]
        return (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs)), ('IC courtyard centroid' if ics else 'part courtyard centroid')

    res = {'board': board, 'brief': C.BRIEF, 'decision': 'DS-275', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'DRAFT territories; not a placement', 'grid_mm': C.STEP, 'grid_origin_panel': [R.x0, R.y0],
           'grid_cells': [R.nx, R.ny], 'parts_without_block': no_block, 'faces': {}}
    labs = {}
    rear_centroid = {}
    for face in ('B', 'F'):
        units = []
        for (blk, fc), fl in sorted(groups.items()):
            if fc != face:
                continue
            if face == 'F' and blk in rear_centroid:
                units.append(unit(blk, face, rear_centroid[blk], 'rear territory centroid'))
            else:
                sxy, how = start_of(fl)
                units.append(unit(blk, face, sxy, how))
        usable = masks[face][1]
        clear = masks[face][0]
        nowhere = {}
        for u in units:
            keep = []
            for sp in u['specs']:
                if seat_options(sp, clear)[2] == 0:
                    nowhere.setdefault(u['key'], []).append(sp['ref'])
                else:
                    keep.append(sp)
            u['specs'] = keep
        lab, recs, rounds = grow(face, units, board_cells, usable, clear, idx, g)
        labs[face] = lab
        rows = []
        for u, r in zip(units, recs):
            cx, cy = r['centroid_cell']
            cxy = (R.x0 + cx * C.STEP, R.y0 + cy * C.STEP)
            if face == 'B':
                rear_centroid[u['key']] = cxy
            own_start, _ = start_of(groups[(u['key'], face)])
            b = r['bbox_cells']
            rows.append({'function': u['key'], 'face': 'rear' if face == 'B' else 'front', 'parts': u['parts'], 'ics': u['ics'],
                         'need_mm2': round(u['need_mm2'], 2), 'start_xy': [round(u['start_xy'][0], 3), round(u['start_xy'][1], 3)],
                         'start_from': u['start_from'],
                         'quota_mm2': round(QUOTA * u['need_mm2'], 2),
                         'counted_usable_mm2': round(r['counted_cells'] * C.STEP ** 2, 2),
                         'counted_over_need': round(r['counted_cells'] * C.STEP ** 2 / u['need_mm2'], 4),
                         'quota': '1.05' if r['quota_105'] else ('1.00 (named fallback)' if r['quota_100'] else 'below 1.00'),
                         'ran_out_of_cells': r['ran_out_of_cells'],
                         'territory_mm2': round(r['cells'] * C.STEP ** 2, 2), 'usable_mm2': round(r['usable_cells'] * C.STEP ** 2, 2),
                         'pieces': r['pieces'], 'centroid_xy': [round(cxy[0], 3), round(cxy[1], 3)],
                         'offset_from_start_mm': round(math.dist(cxy, u['start_xy']), 3),
                         'offset_from_own_start_mm': round(math.dist(cxy, own_start), 3),
                         'bbox': [round(R.x0 + b[1] * C.STEP, 3), round(R.y0 + b[0] * C.STEP, 3), round(R.x0 + b[3] * C.STEP, 3),
                                  round(R.y0 + b[2] * C.STEP, 3)],
                         'all_seated': r['all_seated'] and not nowhere.get(u['key']),
                         'ics_with_no_seat_anywhere_on_face': nowhere.get(u['key'], []),
                         'seats': [dict(s, pose_panel_box=[round(R.x0 + s['cells'][1] * C.STEP, 3), round(R.y0 + s['cells'][0] * C.STEP, 3),
                                                            round(R.x0 + s['cells'][3] * C.STEP, 3), round(R.y0 + s['cells'][2] * C.STEP, 3)])
                                   for s in (r['seats'] or [])]})
        res['faces']['rear' if face == 'B' else 'front'] = {'growth_rounds': rounds, 'functions': [u['key'] for u in units],
                                                            'territories': rows}
    pairs = []
    rr = {t['function']: t for t in res['faces']['rear']['territories']}
    ff = {t['function']: t for t in res['faces']['front']['territories']}
    kr = {u: k for k, u in enumerate(res['faces']['rear']['functions'])}
    kf = {u: k for k, u in enumerate(res['faces']['front']['functions'])}
    for fn in sorted(set(rr) & set(ff)):
        dd = math.dist(rr[fn]['centroid_xy'], ff[fn]['centroid_xy'])
        ov = bool(((labs['B'] == kr[fn]) & (labs['F'] == kf[fn])).any())
        pairs.append({'function': fn, 'centroid_distance_mm': round(dd, 3), 'overlap_in_plan': ov, 'ok': dd <= PAIR_MM + 1e-9 or ov})
    allt = res['faces']['rear']['territories'] + res['faces']['front']['territories']
    stops = [f"{t['function']} ({t['face']}): {why}" for t in allt for why in
             (['below 1.00 x need'] if t['quota'] == 'below 1.00' else [])
             + ([f"no seat anywhere on the face for {', '.join(t['ics_with_no_seat_anywhere_on_face'])}"]
                if t['ics_with_no_seat_anywhere_on_face'] else [])
             + ([] if t['all_seated'] or t['ics_with_no_seat_anywhere_on_face'] else ['an IC has no seat in its territory'])]
    named = [f"{t['function']} ({t['face']}): quota met at 1.00 x need only" for t in allt if t['quota'].startswith('1.00')]
    offs = sorted(t['offset_from_own_start_mm'] for t in allt)
    res['pairs'] = pairs
    res['gate'] = {'quota_all': all(t['quota'] != 'below 1.00' for t in allt), 'named_fallbacks': named,
                   'seats_all': all(t['all_seated'] for t in allt), 'pairing_all': all(p['ok'] for p in pairs),
                   'stops': stops}
    res['gate']['pass'] = res['gate']['quota_all'] and res['gate']['seats_all'] and res['gate']['pairing_all']
    res['reported'] = {'median_offset_from_own_start_mm': offs[len(offs) // 2] if len(offs) % 2 else round((offs[len(offs) // 2 - 1] + offs[len(offs) // 2]) / 2, 3),
                       'max_offset_from_own_start_mm': offs[-1], 'over_40_mm': sum(o > 40 for o in offs)}
    C.write(out, res)
    for face, nm in (('B', 'rear'), ('F', 'front')):
        np.save(f'{labels_prefix}-{nm}.npy', labs[face])
        np.save(f'{labels_prefix}-{nm}-usable.npy', masks[face][1])
    print(board, 'gate', {k: v for k, v in res['gate'].items() if k != 'named_fallbacks'}, 'named', len(named), res['reported'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
