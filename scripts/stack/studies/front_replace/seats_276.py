"""Seats first, then patches (DS-276, brief Revision 5 method, steps 1 to 10) for JL or JR, from today's layout.

1. Obstacles per face, exact rectangles in the panel frame: fixed courtyards (locked, through-hole and test-point
   footprints; bare outline), through-hole pad boxes grown by 0.20 mm (either face), on the rear the link bodies,
   latch margins (not for exempt low packages, as the link check reads them) and hard tail zones, the partition.json
   reserves on their sides, keep-out rule areas per layer, and the outline inset by 0.30 mm (holes included). No other
   grow. A movable courtyard is legal when it overlaps none of these and no courtyard already seated or posed.
2. An IC (reference U) whose courtyard is legal where it stands today keeps its pose and face (by reference order).
3. The others: legal poses within 40 mm (courtyard centre to today's courtyard centre) on the present face, four
   rotations, origins on a 0.25 mm grid (0.05 mm where 0.25 mm finds none). Counted against the obstacles and the kept
   ICs; processed fewest legal poses first, ties by reference; each takes its nearest pose still legal.
4. An IC with no pose on its face takes the nearest legal pose on the other face within 40 mm, if its height class
   allows the front (going to the front) - named. With neither, it is the owner condition: named with the distance to
   its nearest legal seat on either face (searched out to 150 mm).
5. In the same order, each seated IC's bypass parts (io-partition decouples_ref; they stand on the IC's face) each get
   a legal pose within M1 reach (a non-ground pad within 3.0 mm of the IC pad on that net), the nearest such pad
   distance first. If one has none, the IC (kept or moved) moves to its next nearest seat whose centre is at least
   2.0 mm from every seat already tried for it, and its bypass is tried again, at most five seats.
6. Patches: every seated IC is a seed (its courtyard cells); all seeds grow together over the usable cells (the step 0
   screen definition with these obstacles: 0.25 mm grid, wholly free cells, 2.0 mm opening), nearest cell first by
   8-neighbour path through usable cells; a cell goes to the first seed that reaches it. A function stops at 1.05 x its
   need on that face (courtyard areas x 1.05 of its parts on that face after face changes), counted as in Revision 4
   (usable cells, less a 0.5 mm band to other functions, less pieces under 4 mm2). A function's area is the union of
   its ICs' patches. A function without an IC on that face seeds at its start point (courtyard centroid of its parts).
7. A function short of 1.05 stops at 1.00 x need, named; below 1.00 it takes unclaimed usable cells within 25 mm of
   one of its seats, nearest first.
8. Gate before round 1: every IC seated, every bypass part posed, every function at 1.00 x need or more. Pairing
   (rear and front centroids within 15 mm, or overlapping) and offsets are reported.
9. STOP: an IC with no seat within 40 mm on either face; a bypass part without a pose after five seats; a function
   under 1.00 x need after step 7.
10. Record: ICs kept, ICs moved with distance, face changes, patch areas and three fill figures per face: need of
   today's faces over usable area; need after face changes over usable area; patch area over usable area.
Host python. Usage: seats_276.py BOARD EXTRACT.json RULE_AREAS.json HEIGHTS.json FLIP.json OUT.json LABELS_PREFIX"""
import heapq
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import screen as S  # noqa: E402
import terr_275 as T  # noqa: E402

F = C.F
SEAT_MM = 40.0
FAR_MM = 150.0
M1_MM = 3.0
TRIES = 5
GRIDS = (0.25, 0.05)
ANGLES = (0.0, 90.0, 180.0, 270.0)
QUOTA = 1.05
FALLBACK = 1.00
REACH_MM = 25.0
PAIR_MM = 15.0
TILE = 4.0
DISTINCT_MM = 2.0   # a next seat in step 5 stands at least this far from every seat already tried for that IC


def arr(rs):
    return np.array(rs, dtype=float).reshape(-1, 4)


def overlap_any(c, o):
    if len(o) == 0 or len(c) == 0:
        return np.zeros(len(c), dtype=bool)
    out = np.zeros(len(c), dtype=bool)
    for i in range(0, len(c), 2000):
        a = c[i:i + 2000]
        out[i:i + 2000] = ((a[:, None, 0] < o[None, :, 2]) & (a[:, None, 2] > o[None, :, 0]) &
                           (a[:, None, 1] < o[None, :, 3]) & (a[:, None, 3] > o[None, :, 1])).any(axis=1)
    return out


def near(o, win):
    if len(o) == 0:
        return o
    m = (o[:, 0] < win[2]) & (o[:, 2] > win[0]) & (o[:, 1] < win[3]) & (o[:, 3] > win[1])
    return o[m]


class Geo:
    """Local courtyard (bare) and pads of a movable part on either face."""

    def __init__(self, f, flip):
        self.ref = f['ref']
        self.face0 = 'B' if f['back'] else 'F'
        hw = F.LINE_HALF
        self.cy = {self.face0: [c + d for c, d in zip(f['courtyard'], (hw, hw, -hw, -hw))]}
        self.pads = {self.face0: [(p['num'], p['net'], tuple(p['xy'])) for p in f['pads']]}
        g = flip.get(self.ref)
        if g and g['courtyard']:
            o = 'F' if self.face0 == 'B' else 'B'
            self.cy[o] = [c + d for c, d in zip(g['courtyard'], (hw, hw, -hw, -hw))]
            self.pads[o] = [(p['num'], p['net'], tuple(p['xy'])) for p in g['pads']]
        self.pose0 = (f['xy'][0] - F.OFFSET[0], f['xy'][1] - F.OFFSET[1], f['angle'])
        self.exempt = bool(F.EXEMPT.search(C.pkg(f)))

    def rect(self, face, pose):
        r = F.rbbox(self.cy[face], pose[2])
        return [pose[0] + r[0], pose[1] + r[1], pose[0] + r[2], pose[1] + r[3]]

    def pad_xy(self, face, pose):
        out = []
        for n, net, (x, y) in self.pads[face]:
            dx, dy = F.rot(x, y, pose[2])
            out.append((n, net, (pose[0] + dx, pose[1] + dy)))
        return out


def centre(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


class Faces:
    def __init__(self, board, d, fps, rule_areas, outline):
        self.inner = outline.buffer(-C.EDGE, join_style=2)
        shapely.prepare(self.inner)
        self.holes = [shapely.Polygon(h) for h in (self.inner.interiors if self.inner.geom_type == 'Polygon' else [])]
        self.hole_boxes = arr([h.bounds for h in self.holes])
        self.b = self.inner.bounds
        fixed = {'B': [], 'F': []}
        th = []
        for f in fps:
            th += F.Part(f).th_rects()
            if C.movable(f):
                continue
            r = C.rect_panel(f)
            if r is not None:
                fixed['B' if f['back'] else 'F'].append(r)
        keep_all, keep_nonex = [], []
        for s in F.link_sites(board, C.ROOT / C.RESITE):
            keep_all += [s['body'], s['hard']]
            keep_nonex.append(s['margin'])
        res = {'B': [], 'F': []}
        for rv in C.reserves(board):
            for lay, k in (('B.Cu', 'B'), ('F.Cu', 'F')):
                if lay in rv['sides']:
                    res[k].append(list(rv['rect']))
        rules = {'B': [], 'F': []}
        for ra in rule_areas:
            if ra['no_footprints'] or ':keepout:' in ra['name']:
                bx = [ra['box'][0] - F.OFFSET[0], ra['box'][1] - F.OFFSET[1], ra['box'][2] - F.OFFSET[0], ra['box'][3] - F.OFFSET[1]]
                for lay, k in (('B.Cu', 'B'), ('F.Cu', 'F')):
                    if lay in ra['layers']:
                        rules[k].append(bx)
        self.all = {k: arr(fixed[k] + th + res[k] + rules[k] + (keep_all if k == 'B' else [])) for k in 'BF'}
        self.nonex = {'B': arr(keep_nonex), 'F': arr([])}
        self.lists = {'fixed': fixed, 'th': th, 'reserves': res, 'rules': rules, 'keep_all': keep_all, 'keep_nonex': keep_nonex}

    def clear(self, face, rects, exempt, occ):
        """rects (n, 4) -> bool (n,): legal against the face's obstacles and the occupied rects occ (m, 4)."""
        if len(rects) == 0:
            return np.zeros(0, dtype=bool)
        b = self.b
        ok = (rects[:, 0] >= b[0]) & (rects[:, 1] >= b[1]) & (rects[:, 2] <= b[2]) & (rects[:, 3] <= b[3])
        win = [rects[:, 0].min(), rects[:, 1].min(), rects[:, 2].max(), rects[:, 3].max()]
        obs = near(self.all[face], win)
        if not exempt:
            obs = np.concatenate([obs, near(self.nonex[face], win)])
        if len(occ):
            obs = np.concatenate([obs, near(arr(occ), win)])
        idx = np.nonzero(ok)[0]
        ok[idx] = ~overlap_any(rects[idx], obs)
        idx = np.nonzero(ok)[0]
        if len(idx):
            r = rects[idx]
            ins = (shapely.contains_xy(self.inner, r[:, 0], r[:, 1]) & shapely.contains_xy(self.inner, r[:, 2], r[:, 1]) &
                   shapely.contains_xy(self.inner, r[:, 2], r[:, 3]) & shapely.contains_xy(self.inner, r[:, 0], r[:, 3]))
            if len(self.hole_boxes):
                hb = overlap_any(r, self.hole_boxes)
                for k in np.nonzero(ins & hb)[0]:
                    bx = shapely.box(*r[k])
                    if any(bx.intersects(h) for h in self.holes):
                        ins[k] = False
            ok[idx] = ins
        return ok

    def poses(self, g, face, c0, radius, occ, step, rmin=0.0):
        """Legal poses of g on face with courtyard centre within radius of c0 (and beyond rmin): list of
        (distance, x, y, angle), nearest first (ties x, y, angle)."""
        out = []
        for a in ANGLES:
            lr = F.rbbox(g.cy[face], a)
            ox, oy = (lr[0] + lr[2]) / 2, (lr[1] + lr[3]) / 2
            x0 = math.floor((c0[0] - radius - ox) / step) * step
            y0 = math.floor((c0[1] - radius - oy) / step) * step
            n = int(math.ceil(2 * radius / step)) + 2
            t = int(TILE / step)
            for ti in range(0, n, t):
                for tj in range(0, n, t):
                    xs = x0 + step * np.arange(ti, min(n, ti + t))
                    ys = y0 + step * np.arange(tj, min(n, tj + t))
                    X, Y = np.meshgrid(xs, ys)
                    X, Y = X.ravel(), Y.ravel()
                    dd = np.hypot(X + ox - c0[0], Y + oy - c0[1])
                    m = (dd <= radius + 1e-9) & (dd >= rmin - 1e-9)
                    if not m.any():
                        continue
                    X, Y, dd = X[m], Y[m], dd[m]
                    R = np.stack([X + lr[0], Y + lr[1], X + lr[2], Y + lr[3]], axis=1)
                    ok = self.clear(face, R, g.exempt, occ)
                    for k in np.nonzero(ok)[0]:
                        out.append((round(float(dd[k]), 6), round(float(X[k]), 4), round(float(Y[k]), 4), a))
        out.sort()
        return out


def m1_dist(gc, face, pose, ic_pads):
    """Smallest distance from a non-ground pad of the bypass part to the IC pad on the same net."""
    best = None
    for n, net, xy in gc.pad_xy(face, pose):
        if not net or net in F.GROUND:
            continue
        for un, unet, uxy in ic_pads:
            if unet == net:
                dd = math.dist(xy, uxy)
                if best is None or dd < best:
                    best = dd
    return best


def main(board, extract, rule_areas_p, heights_p, flip_p, out, labels_prefix):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    H = {r['ref']: r for r in C.jload(heights_p)['parts']}
    flip = C.jload(flip_p)['footprints']
    io = F.load_io()
    FA = Faces(board, d, fps, ra, outline)
    mov = {f['ref']: f for f in fps if C.movable(f)}
    G = {r: Geo(f, flip) for r, f in mov.items()}
    ics = sorted(r for r in mov if r.startswith('U'))
    byp = {}
    for r in sorted(mov):
        u = (io.get(r) or {}).get('decouples_ref')
        if u in mov and not r.startswith('U'):
            byp.setdefault(u, []).append(r)
    face = {r: G[r].face0 for r in mov}
    pose = {r: G[r].pose0 for r in mov}
    c_today = {r: centre(G[r].rect(G[r].face0, G[r].pose0)) for r in mov}

    def occ_rects(fc, skip=()):
        return [G[r].rect(face[r], pose[r]) for r in seated if face[r] == fc and r not in skip] + \
               [G[r].rect(face[r], pose[r]) for r in posed if face[r] == fc and r not in skip]

    seated, posed = [], []
    kept = []
    for u in ics:
        g = G[u]
        r0 = arr([g.rect(g.face0, g.pose0)])
        if FA.clear(g.face0, r0, g.exempt, occ_rects(g.face0))[0]:
            kept.append(u)
            seated.append(u)
    rest = [u for u in ics if u not in kept]
    cands, counts, grid_used = {}, {}, {}
    occ_k = {fc: [G[u].rect(face[u], pose[u]) for u in kept if face[u] == fc] for fc in 'BF'}
    for u in rest:
        g = G[u]
        for step in GRIDS:
            c = FA.poses(g, g.face0, c_today[u], SEAT_MM, occ_k[g.face0], step)
            if c:
                break
        cands[u] = [(dd, x, y, a, g.face0) for dd, x, y, a in c]
        counts[u] = len(c)
        grid_used[u] = step
    order = sorted(rest, key=lambda u: (counts[u], u))
    face_changes, owner, moved = [], [], {}
    for u in order:
        g = G[u]
        took = None
        for k, (dd, x, y, a, fc) in enumerate(cands[u]):
            if FA.clear(fc, arr([g.rect(fc, (x, y, a))]), g.exempt, occ_rects(fc))[0]:
                took = k
                break
        if took is None:
            o = 'F' if g.face0 == 'B' else 'B'
            allowed = o == 'B' or H[u]['front_allowed']
            oc = []
            if allowed and o in g.cy:
                for step in GRIDS:
                    oc = [(dd, x, y, a, o) for dd, x, y, a in FA.poses(g, o, c_today[u], SEAT_MM, occ_rects(o), step)]
                    if oc:
                        break
            if oc:
                cands[u] = oc
                took = 0
                face_changes.append({'ref': u, 'from': 'rear' if g.face0 == 'B' else 'front', 'to': 'rear' if o == 'B' else 'front',
                                     'height_class': H[u]['class'], 'distance_mm': round(oc[0][0], 3)})
            else:
                nearest = None
                for fc in ('B', 'F'):
                    if fc not in g.cy or (fc == 'F' and g.face0 == 'B' and not H[u]['front_allowed']):
                        continue
                    for lo in range(int(SEAT_MM), int(FAR_MM), 10):
                        c = FA.poses(g, fc, c_today[u], lo + 10, occ_rects(fc), GRIDS[0], rmin=lo)
                        if c:
                            if nearest is None or c[0][0] < nearest[0]:
                                nearest = (c[0][0], 'rear' if fc == 'B' else 'front')
                            break
                owner.append({'ref': u, 'block': mov[u]['fields'].get('Block'), 'face_today': 'rear' if g.face0 == 'B' else 'front',
                              'nearest_legal_seat_mm': None if nearest is None else round(nearest[0], 3),
                              'nearest_on': None if nearest is None else nearest[1],
                              'front_allowed': H[u]['front_allowed']})
                continue
        dd, x, y, a, fc = cands[u][took]
        face[u], pose[u] = fc, (x, y, a)
        moved[u] = {'seat_index': took}
        seated.append(u)
    # step 5: bypass poses, same order (kept ICs first by reference, then the seating order)
    bypass_rec, bypass_stop = {}, []
    tried_c = {u: [centre(G[u].rect(face[u], pose[u]))] for u in moved}
    for u in kept + [u for u in order if u in moved]:
        tries = 0
        trail = []
        k = moved.get(u, {}).get('seat_index', -1)
        while True:
            tries += 1
            fc = face[u]
            ic_pads = G[u].pad_xy(fc, pose[u])
            got, fail = {}, None
            for b in byp.get(u, []):
                gb = G[b]
                if fc not in gb.cy:
                    fail = (b, 'no geometry on that face')
                    break
                if fc == 'F' and gb.face0 == 'B' and not H[b]['front_allowed']:
                    fail = (b, 'height class does not allow the front')
                    break
                rail = [xy for n, net, xy in ic_pads if net and net not in F.GROUND and
                        any(net == bn for _, bn, _ in gb.pads[fc])]
                if not rail:
                    fail = (b, 'no shared non-ground net with the IC')
                    break
                ext = max(abs(v) for v in gb.cy[fc]) + 0.5
                best = None
                for step in GRIDS:
                    for rx, ry in rail:
                        for dd, x, y, a in FA.poses(gb, fc, (rx, ry), M1_MM + ext, occ_rects(fc) + [G[q].rect(fc, got[q]) for q in got], step):
                            m = m1_dist(gb, fc, (x, y, a), ic_pads)
                            if m is not None and m <= M1_MM + 1e-9:
                                c_ = (round(m, 6), round(math.dist(centre(gb.rect(fc, (x, y, a))), c_today[b]), 6), x, y, a)
                                if best is None or c_ < best:
                                    best = c_
                    if best:
                        break
                if best is None:
                    fixed_only = 0
                    for rx, ry in rail:
                        for dd, x, y, a in FA.poses(gb, fc, (rx, ry), M1_MM + ext, [G[u].rect(fc, pose[u])], GRIDS[0]):
                            m = m1_dist(gb, fc, (x, y, a), ic_pads)
                            fixed_only += m is not None and m <= M1_MM + 1e-9
                    trail.append({'seat_board': [round(pose[u][0] + F.OFFSET[0], 4), round(pose[u][1] + F.OFFSET[1], 4), pose[u][2]],
                                  'face': 'rear' if fc == 'B' else 'front', 'bypass': b,
                                  'poses_in_m1_reach_against_fixed_obstacles_and_this_ic_only': fixed_only})
                    fail = (b, 'no legal pose within M1 reach')
                    break
                got[b] = (best[2], best[3], best[4])
            if fail is None:
                for b, p in got.items():
                    face[b], pose[b] = fc, p
                    posed.append(b)
                    bypass_rec[b] = {'ic': u, 'face': 'rear' if fc == 'B' else 'front', 'm1_mm': round(m1_dist(G[b], fc, p, ic_pads), 3),
                                     'moved_mm': round(math.dist(centre(G[b].rect(fc, p)), c_today[b]), 3),
                                     'face_changed': fc != G[b].face0}
                if u in moved:
                    moved[u]['seats_tried'] = tries
                break
            if tries >= TRIES:
                bypass_stop.append({'ic': u, 'bypass': fail[0], 'why': fail[1], 'seats_tried': tries,
                                    'kept_today': u in kept, 'tried': trail})
                break
            if u not in cands:
                g = G[u]
                for step in GRIDS:
                    c = FA.poses(g, g.face0, c_today[u], SEAT_MM, [], step)
                    if c:
                        break
                cands[u] = [(0.0, g.pose0[0], g.pose0[1], g.pose0[2], g.face0)] + [(dd, x, y, a, g.face0) for dd, x, y, a in c]
                k = 0
                moved[u] = {'seat_index': 0, 'kept_today_then_moved': True}
                tried_c[u] = [c_today[u]]
            nxt = None
            for j in range(k + 1, len(cands[u])):
                dd, x, y, a, fc2 = cands[u][j]
                cc = centre(G[u].rect(fc2, (x, y, a)))
                if any(math.dist(cc, t) < DISTINCT_MM for t in tried_c[u]):
                    continue
                if FA.clear(fc2, arr([G[u].rect(fc2, (x, y, a))]), G[u].exempt, occ_rects(fc2, skip=(u,)))[0]:
                    nxt = j
                    break
            if nxt is None:
                bypass_stop.append({'ic': u, 'bypass': fail[0], 'why': fail[1] + '; no further seat', 'seats_tried': tries,
                                    'kept_today': u in kept, 'tried': trail})
                break
            k = nxt
            dd, x, y, a, fc2 = cands[u][k]
            face[u], pose[u] = fc2, (x, y, a)
            tried_c[u].append(centre(G[u].rect(fc2, (x, y, a))))
            moved[u]['seat_index'] = k
    # step 6 and 7: patches
    R = S.Raster(outline)
    usable = {}
    for fc in 'BF':
        obs = [list(r) for r in FA.all[fc]]
        usable[fc] = R.mask(obs)[1]
    groups = {}
    for r in mov:
        groups.setdefault(((mov[r]['fields'].get('Block') or ''), face[r]), []).append(r)
    need = {k: sum((lambda q: (q[2] - q[0]) * (q[3] - q[1]))(G[r].rect(face[r], pose[r])) for r in v) * C.NEED_FACTOR
            for k, v in groups.items()}
    need_today = {}
    for r in mov:
        k = ((mov[r]['fields'].get('Block') or ''), G[r].face0)
        need_today[k] = need_today.get(k, 0.0) + (lambda q: (q[2] - q[0]) * (q[3] - q[1]))(G[r].rect(G[r].face0, G[r].pose0)) * C.NEED_FACTOR
    Gd = T.Grid(R)
    res_faces, labs = {}, {}
    for fc in 'BF':
        keys = sorted(k for k in groups if k[1] == fc)
        U_ = usable[fc]
        ny, nx = U_.shape
        lab = -np.ones((ny, nx), dtype=np.int32)
        seeds = []
        for ki, k in enumerate(keys):
            us = [u for u in groups[k] if u.startswith('U') and u in seated]
            cells = []
            for u in us:
                j0, j1, i0, i1 = Gd.cells(G[u].rect(fc, pose[u]))
                for j in range(j0, j1):
                    for i in range(i0, i1):
                        if U_[j, i]:
                            cells.append((j, i))
            if not cells:
                cs = [centre(G[r].rect(fc, pose[r])) for r in groups[k]]
                sx, sy = sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs)
                js, is_ = np.nonzero(U_)
                q = int(np.argmin((js + 0.5 - (sy - R.y0) / C.STEP) ** 2 + (is_ + 0.5 - (sx - R.x0) / C.STEP) ** 2))
                cells = [(int(js[q]), int(is_[q]))]
            seeds.append(cells)
        need_cells = [int(math.ceil(need[k] / C.STEP ** 2)) for k in keys]
        heap = []
        for ki, cells in enumerate(seeds):
            for j, i in sorted(set(cells)):
                heapq.heappush(heap, (0.0, ki, j, i))
        raw = [0] * len(keys)
        done = [False] * len(keys)
        nextc = [0] * len(keys)
        bbox = [[ny, 0, nx, 0] for _ in keys]
        SQ = math.sqrt(2)
        while heap:
            dd, ki, j, i = heapq.heappop(heap)
            if done[ki] or lab[j, i] >= 0:
                continue
            lab[j, i] = ki
            raw[ki] += 1
            b = bbox[ki]
            b[0], b[1], b[2], b[3] = min(b[0], j), max(b[1], j + 1), min(b[2], i), max(b[3], i + 1)
            q = math.ceil(QUOTA * need_cells[ki])
            if raw[ki] >= max(q, nextc[ki]):
                n_, _, _, _ = T.counted(lab, ki, U_, b)
                if n_ >= q:
                    done[ki] = True
                    continue
                nextc[ki] = raw[ki] + max(1, int(0.01 * q))
            for dj, di, w in ((0, 1, 1.0), (0, -1, 1.0), (1, 0, 1.0), (-1, 0, 1.0), (1, 1, SQ), (1, -1, SQ), (-1, 1, SQ), (-1, -1, SQ)):
                jj, ii = j + dj, i + di
                if 0 <= jj < ny and 0 <= ii < nx and U_[jj, ii] and lab[jj, ii] < 0:
                    heapq.heappush(heap, (dd + w * C.STEP, ki, jj, ii))
        rows = []
        for ki, k in enumerate(keys):
            n_, pieces, _, _ = T.counted(lab, ki, U_)
            fb = None
            if n_ < need_cells[ki] * QUOTA and n_ < need_cells[ki] * FALLBACK:
                seed_xy = np.array([((i + 0.5), (j + 0.5)) for j, i in seeds[ki]])
                js, is_ = np.nonzero((lab < 0) & U_)
                if len(js):
                    from scipy.spatial import cKDTree
                    dist, _ = cKDTree(seed_xy).query(np.stack([is_ + 0.5, js + 0.5], axis=1))
                    sel = np.nonzero(dist * C.STEP <= REACH_MM)[0]
                    sel = sel[np.lexsort((is_[sel], js[sel], dist[sel]))]
                    taken = 0
                    for s_ in sel:
                        lab[js[s_], is_[s_]] = ki
                        taken += 1
                        if taken % 64 == 0:
                            n_, pieces, _, _ = T.counted(lab, ki, U_)
                            if n_ >= need_cells[ki] * FALLBACK:
                                break
                    n_, pieces, _, _ = T.counted(lab, ki, U_)
                    fb = {'cells_taken_within_25mm': taken}
            ratio = n_ / need_cells[ki] if need_cells[ki] else None
            js, is_ = np.nonzero(lab == ki)
            cxy = (R.x0 + float(is_.mean() + 0.5) * C.STEP, R.y0 + float(js.mean() + 0.5) * C.STEP) if len(js) else None
            rows.append({'function': k[0], 'face': 'rear' if fc == 'B' else 'front', 'parts': len(groups[k]),
                         'ics': sorted(u for u in groups[k] if u.startswith('U')), 'need_mm2': round(need[k], 2),
                         'counted_usable_mm2': round(n_ * C.STEP ** 2, 2), 'counted_over_need': None if ratio is None else round(ratio, 4),
                         'quota': '1.05' if ratio is not None and ratio >= QUOTA - 1e-9 else
                         ('1.00 (named fallback)' if ratio is not None and ratio >= FALLBACK - 1e-9 else 'below 1.00'),
                         'fallback_25mm': fb, 'patch_mm2': round(len(js) * C.STEP ** 2, 2), 'pieces': pieces,
                         'centroid_xy': None if cxy is None else [round(cxy[0], 3), round(cxy[1], 3)]})
        labs[fc] = lab
        res_faces['rear' if fc == 'B' else 'front'] = {'functions': [k[0] for k in keys], 'patches': rows,
                                                         'usable_mm2': round(float(U_.sum()) * C.STEP ** 2, 1),
                                                         'claimed_mm2': round(float((lab >= 0).sum()) * C.STEP ** 2, 1)}
    fills = {}
    for fc, nm in (('B', 'rear'), ('F', 'front')):
        U_mm = res_faces[nm]['usable_mm2']
        fills[nm] = {'usable_mm2': U_mm,
                     'need_today_faces_fill': round(sum(v for k, v in need_today.items() if k[1] == fc) / U_mm, 4),
                     'need_after_face_changes_fill': round(sum(v for k, v in need.items() if k[1] == fc) / U_mm, 4),
                     'patch_fill': round(res_faces[nm]['claimed_mm2'] / U_mm, 4)}
    pairs = []
    rr = {p['function']: p for p in res_faces['rear']['patches']}
    ff = {p['function']: p for p in res_faces['front']['patches']}
    kr = {f: i for i, f in enumerate(res_faces['rear']['functions'])}
    kf = {f: i for i, f in enumerate(res_faces['front']['functions'])}
    for fn in sorted(set(rr) & set(ff)):
        if rr[fn]['centroid_xy'] is None or ff[fn]['centroid_xy'] is None:
            continue
        dd = math.dist(rr[fn]['centroid_xy'], ff[fn]['centroid_xy'])
        ov = bool(((labs['B'] == kr[fn]) & (labs['F'] == kf[fn])).any())
        pairs.append({'function': fn, 'centroid_distance_mm': round(dd, 3), 'overlap_in_plan': ov, 'ok': dd <= PAIR_MM + 1e-9 or ov})
    allp = res_faces['rear']['patches'] + res_faces['front']['patches']
    unposed = sorted(b for u in byp for b in byp[u] if b not in posed)
    gate = {'ics_seated': len(seated), 'ics': len(ics), 'all_ics_seated': not owner,
            'bypass_parts': sum(len(v) for v in byp.values()), 'bypass_posed': len(posed), 'all_bypass_posed': not unposed,
            'functions_at_or_over_1_00': all(p['quota'] != 'below 1.00' for p in allp),
            'named_fallbacks': [f"{p['function']} ({p['face']})" for p in allp if p['quota'].startswith('1.00')],
            'below_1_00': [f"{p['function']} ({p['face']}): {p['counted_over_need']}" for p in allp if p['quota'] == 'below 1.00']}
    gate['pass'] = gate['all_ics_seated'] and gate['all_bypass_posed'] and gate['functions_at_or_over_1_00']
    stop = {'owner_condition': owner, 'bypass_without_pose': bypass_stop, 'functions_below_1_00': gate['below_1_00']}
    moved_rows = []
    for u in order + [u for u in kept if u in moved]:
        if u in moved:
            moved_rows.append({'ref': u, 'block': mov[u]['fields'].get('Block'), 'legal_poses_within_40mm_on_face_today': counts.get(u),
                               'grid_mm': grid_used.get(u), 'kept_today_then_moved_for_bypass': u in kept, 'face': 'rear' if face[u] == 'B' else 'front',
                               'distance_mm': round(math.dist(centre(G[u].rect(face[u], pose[u])), c_today[u]), 3),
                               'seats_tried': moved[u].get('seats_tried', 1),
                               'pose_board': [round(pose[u][0] + F.OFFSET[0], 4), round(pose[u][1] + F.OFFSET[1], 4), pose[u][2]]})
    res = {'board': board, 'brief': C.BRIEF, 'decision': 'DS-276', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'DRAFT seats and patches; ICs and bypass parts posed in the model only, nothing applied',
           'grid_mm': C.STEP, 'grid_origin_panel': [R.x0, R.y0], 'grid_cells': [R.nx, R.ny],
           'gate': gate, 'stop': stop, 'ics_kept': [u for u in kept if u not in moved], 'ics_moved': moved_rows, 'face_changes': face_changes,
           'bypass': dict(sorted(bypass_rec.items())), 'fills': fills, 'pairs': pairs, 'faces': res_faces,
           'rects_panel': {r: [round(v, 4) for v in G[r].rect(face[r], pose[r])] + ['rear' if face[r] == 'B' else 'front']
                           for r in sorted(seated + posed)},
           'poses_board': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2],
                               'rear' if face[r] == 'B' else 'front'] for r in sorted(seated + posed)}}
    C.write(out, res)
    for fc, nm in (('B', 'rear'), ('F', 'front')):
        np.save(f'{labels_prefix}-{nm}.npy', labs[fc])
        np.save(f'{labels_prefix}-{nm}-usable.npy', usable[fc])
    print(board, 'kept', len([u for u in kept if u not in moved]), 'moved', len(moved_rows), 'face changes', len(face_changes), 'owner', len(owner),
          'bypass stops', len(bypass_stop), 'gate', {k: v for k, v in gate.items() if k not in ('named_fallbacks',)})


if __name__ == '__main__':
    main(*sys.argv[1:8])
