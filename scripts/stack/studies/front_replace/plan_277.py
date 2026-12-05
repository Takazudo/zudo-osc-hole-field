"""Seats, bypass and patches for JL or JR under DS-277 (brief Revision 5 method, with the DS-277 changes), from today's
layout. The plan the placer (place_277.py) works inside.

1. Obstacles per face, exact rectangles in the panel frame: fixed courtyards (locked, through-hole and test-point
   footprints; bare outline), through-hole pad boxes grown by 0.20 mm (either face), on the rear the link bodies,
   latch margins (not for exempt low packages, as the link check reads them) and hard tail zones, the partition.json
   reserves on their sides, keep-out rule areas per layer, and the outline inset by 0.30 mm (holes included). No other
   grow. A movable courtyard is legal when it overlaps none of these and no courtyard already seated or posed.
2. An IC (reference U) whose courtyard is legal where it stands today keeps its pose and face (by reference order).
3. The others: legal poses within 40 mm (courtyard centre to today's courtyard centre) on the present face, four
   rotations, origins on a 0.25 mm grid (0.05 mm where 0.25 mm finds none), processed fewest legal poses first, ties
   by reference; each takes its nearest pose still legal.
4. An IC with no pose on its face takes the nearest legal pose on the other face within 40 mm if its height class
   allows the front - named; with neither, the owner condition (named, nearest legal seat searched out to 150 mm).
5. Bypass (DS-277 (1)): in the same order, each seated IC's bypass parts (io-partition decouples_ref) take a legal pose
   on the IC's face within M1 reach (a non-ground pad within 3.0 mm of the IC pad on that net). If one has none, the IC
   (kept ICs included, each named) moves to its next nearest seat at least 2.0 mm from every seat already tried, at
   most five seats. When the seats run out the IC returns to its first seat (if still clear) and each bypass part
   tries the same face, then the opposite face under the IC: a non-ground pad centre within 2.0 mm in plan of the IC
   pad on that net (connected by a via; reported as "M1 by via"; a front pose needs a front-allowed height class).
   A part with neither is carried as an M1 miss.
6. Patches: every seated IC is a seed (its courtyard cells); all seeds grow together over the usable cells (0.25 mm
   grid, wholly free cells, 2.0 mm opening), nearest cell first by 8-neighbour path; a function stops at 1.05 x its
   need on that face (courtyard areas x 1.05 of its parts on that face), counted as in Revision 4 (usable cells, less a
   0.5 mm band to other functions, less pieces under 4 mm2). A function without an IC on a face seeds at the
   courtyard centroid of its parts.
7. A function under 1.00 takes unclaimed usable cells within 25 mm of one of its seats, nearest first.
8. DS-277 (2), for JL F2 rear if still under 1.00 (the only function it names), in order: (i) functions above 1.05 x need release their cells nearest
   its seats (within 40 mm), 8 cells at a time, down to 1.05; (ii) it takes unclaimed usable cells within 40 mm of one
   of its seats, nearest first, up to 1.05; (iii) on the rear, its loose parts (not ICs, bypass or inverting-node
   parts; front-allowed height class; largest courtyard first, ties reference) move to its front area until the rear
   reaches 1.05 or none is left, each named, and the front area takes unclaimed usable cells within 40 mm of its seats
   up to 1.05 x its new need. A figure still under 1.00 is a named compromise; round 1 runs whatever it reaches.
9. Record: ICs kept and moved, kept ICs moved for bypass, face changes, bypass poses (same face, by via, carried),
   remedies, patches, fills and pairs; the part-to-function map and the poses for the placer.
10. Plan rounds 2 and 3 (brief: three plan rounds per board): BOOST.json raises the stop quota of a function whose
   parts spilled or stayed unplaced in the previous round (boost_277.py); 1.05 x need x its factor.
Host python. Usage: plan_277.py BOARD EXTRACT.json RULE_AREAS.json HEIGHTS.json FLIP.json OUT.json LABELS_PREFIX [BOOST.json]"""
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
import metrics_front as MF  # noqa: E402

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
VIA_MM = 2.0      # DS-277 (1): opposite-face bypass, rail pad centre within this distance in plan of the IC pad
REMEDY = {('JL', 'F2', 'B')}   # DS-277 (2) names JL F2 rear; any other function under 1.00 is a named compromise
RELEASE_BATCH = 8   # DS-277 (2)(i): cells released per step, the last step that would take a neighbour under 1.05 is undone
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


def take_unclaimed(lab, ki, U_, seed_cells, reach_mm, target_cells):
    """Unclaimed usable cells within reach_mm of one of the seeds go to ki, nearest first (ties row, column), checked
    every 64 cells, until the counted cells reach target_cells. Returns the number of cells taken."""
    from scipy.spatial import cKDTree
    js, is_ = np.nonzero((lab < 0) & U_)
    if not len(js) or not seed_cells:
        return 0
    dist, _ = cKDTree(np.array([(i + 0.5, j + 0.5) for j, i in seed_cells])).query(np.stack([is_ + 0.5, js + 0.5], axis=1))
    sel = np.nonzero(dist * C.STEP <= reach_mm)[0]
    sel = sel[np.lexsort((is_[sel], js[sel], dist[sel]))]
    taken = 0
    for s_ in sel:
        lab[js[s_], is_[s_]] = ki
        taken += 1
        if taken % 64 == 0 and T.counted(lab, ki, U_)[0] >= target_cells:
            break
    return taken


def inverting_parts(mov, G, io):
    """Parts with a pad on an amplifier inverting-input net (metrics_front AMP_PINS; followers left out)."""
    out = set()
    net_parts = {}
    for r in mov:
        for n, net, xy in G[r].pads[G[r].face0]:
            if net:
                net_parts.setdefault(net, set()).add(r)
    for u in sorted(mov):
        mpn = (io.get(u) or {}).get('mpn') or ''
        k = next((a for a in MF.AMP_PINS if mpn.startswith(a)), None)
        if not k:
            continue
        pn = {n: net for n, net, xy in G[u].pads[G[u].face0]}
        for ip in MF.AMP_PINS[k]['inv']:
            net = pn.get(ip)
            op = MF.AMP_PINS[k]['pairs'].get(ip)
            if not net or not F.sig(net) or pn.get(op) == net:
                continue
            out |= net_parts.get(net, set()) - {u}
    return out


def main(board, extract, rule_areas_p, heights_p, flip_p, out, labels_prefix, boost_p=None):
    boost = C.jload(boost_p)['boost'] if boost_p else {'rear': {}, 'front': {}}

    def qf(k):
        return QUOTA * boost['rear' if k[1] == 'B' else 'front'].get(k[0], 1.0)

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
    # step 5 (DS-276, with DS-277 (1)): bypass poses, same order (kept ICs first by reference, then the seating order)
    bypass_rec, bypass_stop, via_rec, carried = {}, [], {}, []

    def try_same(u, b, fc, ic_pads, extra):
        gb = G[b]
        if fc not in gb.cy:
            return None, 'no geometry on that face'
        if fc == 'F' and gb.face0 == 'B' and not H[b]['front_allowed']:
            return None, 'height class does not allow the front'
        rail = [xy for n, net, xy in ic_pads if net and net not in F.GROUND and any(net == bn for _, bn, _ in gb.pads[fc])]
        if not rail:
            return None, 'no shared non-ground net with the IC'
        ext = max(abs(v) for v in gb.cy[fc]) + 0.5
        best = None
        for step in GRIDS:
            for rx, ry in rail:
                for dd, x, y, a in FA.poses(gb, fc, (rx, ry), M1_MM + ext, occ_rects(fc) + extra.get(fc, []), step):
                    m = m1_dist(gb, fc, (x, y, a), ic_pads)
                    if m is not None and m <= M1_MM + 1e-9:
                        c_ = (round(m, 6), round(math.dist(centre(gb.rect(fc, (x, y, a))), c_today[b]), 6), x, y, a)
                        if best is None or c_ < best:
                            best = c_
            if best:
                break
        if best is None:
            return None, 'no legal pose within M1 reach'
        return (best[2], best[3], best[4]), None

    def try_via(u, b, fc, ic_pads, extra):
        """Opposite face under the IC: a non-ground pad centre within 2.0 mm in plan of the IC pad on that net."""
        gb = G[b]
        o = 'F' if fc == 'B' else 'B'
        if o not in gb.cy:
            return None, 'no geometry on the opposite face'
        if o == 'F' and gb.face0 == 'B' and not H[b]['front_allowed']:
            return None, 'height class does not allow the front'
        rail = [xy for n, net, xy in ic_pads if net and net not in F.GROUND and any(net == bn for _, bn, _ in gb.pads[o])]
        if not rail:
            return None, 'no shared non-ground net with the IC'
        ext = max(abs(v) for v in gb.cy[o]) + 0.5
        best = None
        for step in GRIDS:
            for rx, ry in rail:
                for dd, x, y, a in FA.poses(gb, o, (rx, ry), VIA_MM + ext, occ_rects(o) + extra.get(o, []), step):
                    m = m1_dist(gb, o, (x, y, a), ic_pads)
                    if m is not None and m <= VIA_MM + 1e-9:
                        c_ = (round(m, 6), round(math.dist(centre(gb.rect(o, (x, y, a))), c_today[b]), 6), x, y, a)
                        if best is None or c_ < best:
                            best = c_
            if best:
                break
        if best is None:
            return None, 'no clear opposite-face pose within 2.0 mm'
        return (best[2], best[3], best[4]), None

    def commit(u, fc, got, ic_pads):
        for b, (bf, p, kind) in got.items():
            face[b], pose[b] = bf, p
            posed.append(b)
            rec = {'ic': u, 'face': 'rear' if bf == 'B' else 'front', 'm1_mm': round(m1_dist(G[b], bf, p, ic_pads), 3),
                   'moved_mm': round(math.dist(centre(G[b].rect(bf, p)), c_today[b]), 3), 'face_changed': bf != G[b].face0,
                   'kind': kind}
            bypass_rec[b] = rec
            if kind == 'via':
                via_rec[b] = rec

    tried_c = {u: [centre(G[u].rect(face[u], pose[u]))] for u in moved}
    first_seat = {u: (face[u], pose[u]) for u in seated}
    for u in kept + [u for u in order if u in moved]:
        tries = 0
        trail = []
        k = moved.get(u, {}).get('seat_index', -1)
        while True:
            tries += 1
            fc = face[u]
            ic_pads = G[u].pad_xy(fc, pose[u])
            got, fail = {}, None
            extra = {}
            for b in byp.get(u, []):
                p, why = try_same(u, b, fc, ic_pads, extra)
                if p is None:
                    fixed_only = 0
                    gb = G[b]
                    if fc in gb.cy:
                        ext = max(abs(v) for v in gb.cy[fc]) + 0.5
                        for n_, net, (rx, ry) in ic_pads:
                            if net and net not in F.GROUND and any(net == bn for _, bn, _ in gb.pads[fc]):
                                for dd, x, y, a in FA.poses(gb, fc, (rx, ry), M1_MM + ext, [G[u].rect(fc, pose[u])], GRIDS[0]):
                                    m = m1_dist(gb, fc, (x, y, a), ic_pads)
                                    fixed_only += m is not None and m <= M1_MM + 1e-9
                    trail.append({'seat_board': [round(pose[u][0] + F.OFFSET[0], 4), round(pose[u][1] + F.OFFSET[1], 4), pose[u][2]],
                                  'face': 'rear' if fc == 'B' else 'front', 'bypass': b,
                                  'poses_in_m1_reach_against_fixed_obstacles_and_this_ic_only': fixed_only})
                    fail = (b, why)
                    break
                got[b] = (fc, p, 'same face')
                extra.setdefault(fc, []).append(G[b].rect(fc, p))
            if fail is None:
                commit(u, fc, got, ic_pads)
                if u in moved:
                    moved[u]['seats_tried'] = tries
                break
            nxt = None
            if tries < TRIES:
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
                for j in range(k + 1, len(cands[u])):
                    dd, x, y, a, fc2 = cands[u][j]
                    cc = centre(G[u].rect(fc2, (x, y, a)))
                    if any(math.dist(cc, t) < DISTINCT_MM for t in tried_c[u]):
                        continue
                    if FA.clear(fc2, arr([G[u].rect(fc2, (x, y, a))]), G[u].exempt, occ_rects(fc2, skip=(u,)))[0]:
                        nxt = j
                        break
            if nxt is not None:
                k = nxt
                dd, x, y, a, fc2 = cands[u][k]
                face[u], pose[u] = fc2, (x, y, a)
                tried_c[u].append(centre(G[u].rect(fc2, (x, y, a))))
                moved[u]['seat_index'] = k
                continue
            # DS-277 (1): back to the IC's first seat; each bypass part same face first, then opposite face by a via,
            # else carried as an M1 miss
            f0, p0 = first_seat[u]
            if not FA.clear(f0, arr([G[u].rect(f0, p0)]), G[u].exempt, occ_rects(f0, skip=(u,)))[0]:
                f0, p0 = face[u], pose[u]
            face[u], pose[u] = f0, p0
            if u in moved and moved[u].get('kept_today_then_moved') and p0 == G[u].pose0 and f0 == G[u].face0:
                del moved[u]
            elif u in moved:
                moved[u]['seats_tried'] = tries
            ic_pads = G[u].pad_xy(f0, p0)
            got, extra, miss = {}, {}, []
            for b in byp.get(u, []):
                p, why = try_same(u, b, f0, ic_pads, extra)
                if p is not None:
                    got[b] = (f0, p, 'same face')
                    extra.setdefault(f0, []).append(G[b].rect(f0, p))
                    continue
                o = 'F' if f0 == 'B' else 'B'
                p, why2 = try_via(u, b, f0, ic_pads, extra)
                if p is not None:
                    got[b] = (o, p, 'via')
                    extra.setdefault(o, []).append(G[b].rect(o, p))
                    continue
                miss.append({'ic': u, 'bypass': b, 'same_face': why, 'opposite_face': why2})
            commit(u, f0, got, ic_pads)
            carried += miss
            bypass_stop.append({'ic': u, 'bypass_failed_same_face_on_five_seats': fail[0], 'why': fail[1], 'seats_tried': tries,
                                'kept_today': u in kept, 'tried': trail, 'back_to_first_seat': True,
                                'by_via': sorted(b for b in got if got[b][2] == 'via'), 'carried_misses': [m['bypass'] for m in miss]})
            break
    # step 6 and 7: patches
    R = S.Raster(outline)
    usable = {fc: R.mask([list(r) for r in FA.all[fc]])[1] for fc in 'BF'}
    Gd = T.Grid(R)
    from scipy.spatial import cKDTree

    def area(q):
        return (q[2] - q[0]) * (q[3] - q[1])

    def group_map():
        g_ = {}
        for r in mov:
            g_.setdefault(((mov[r]['fields'].get('Block') or ''), face[r]), []).append(r)
        return g_
    groups = group_map()
    need = {k: sum(area(G[r].rect(face[r], pose[r])) for r in v) * C.NEED_FACTOR for k, v in groups.items()}
    need_today = {}
    for r in mov:
        k = ((mov[r]['fields'].get('Block') or ''), G[r].face0)
        need_today[k] = need_today.get(k, 0.0) + area(G[r].rect(G[r].face0, G[r].pose0)) * C.NEED_FACTOR
    keys_f, labs, seeds_f, needc = {}, {}, {}, {}
    fallback = {}
    for fc in 'BF':
        keys = sorted(k for k in groups if k[1] == fc)
        keys_f[fc] = keys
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
            q = math.ceil(qf(keys[ki]) * need_cells[ki])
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
        # step 7: a function under 1.00 takes unclaimed usable cells within 25 mm of one of its seats
        for ki, k in enumerate(keys):
            n_ = T.counted(lab, ki, U_)[0]
            if n_ < need_cells[ki] * FALLBACK:
                taken = take_unclaimed(lab, ki, U_, seeds[ki], REACH_MM, need_cells[ki] * FALLBACK)
                fallback[k] = {'cells_taken_within_25mm': taken}
        labs[fc], seeds_f[fc], needc[fc] = lab, seeds, need_cells

    def ratio(fc, ki):
        if not (labs[fc] == ki).any() or not needc[fc][ki]:
            return 0.0
        return T.counted(labs[fc], ki, usable[fc])[0] / needc[fc][ki]

    # DS-277 (2): remedies for a function below 1.00 x need after step 7, in order (i), (ii), (iii)
    amp_inv = inverting_parts(mov, G, io)
    bypass_all = {b for v in byp.values() for b in v}
    remedies = []
    for fc in 'BF':
        for ki, k in enumerate(keys_f[fc]):
            r0 = ratio(fc, ki)
            if r0 >= FALLBACK - 1e-9 or (board, k[0], fc) not in REMEDY:
                continue
            rec = {'function': k[0], 'face': 'rear' if fc == 'B' else 'front', 'after_step_7': round(r0, 4)}
            lab, U_ = labs[fc], usable[fc]
            tree = cKDTree(np.array([(i + 0.5, j + 0.5) for j, i in seeds_f[fc][ki]]))
            # (i) neighbours above 1.05 release their cells nearest this function's seats, down to 1.05
            rel = []
            for kj, k2 in enumerate(keys_f[fc]):
                if kj == ki or ratio(fc, kj) <= qf(k2) + 1e-9:
                    continue
                js, is_ = np.nonzero(lab == kj)
                dist, _ = tree.query(np.stack([is_ + 0.5, js + 0.5], axis=1))
                sel = np.nonzero(dist * C.STEP <= SEAT_MM)[0]
                if not len(sel):
                    continue
                sel = sel[np.lexsort((is_[sel], js[sel], dist[sel]))]
                q = math.ceil(qf(k2) * needc[fc][kj])
                before = ratio(fc, kj)
                n_rel = 0
                for s0 in range(0, len(sel), RELEASE_BATCH):
                    bt = sel[s0:s0 + RELEASE_BATCH]
                    lab[js[bt], is_[bt]] = -1
                    if T.counted(lab, kj, U_)[0] < q:
                        lab[js[bt], is_[bt]] = kj
                        break
                    n_rel += len(bt)
                if n_rel:
                    rel.append({'function': k2[0], 'before': round(before, 4), 'after': round(ratio(fc, kj), 4),
                                'cells_released': n_rel, 'released_mm2': round(n_rel * C.STEP ** 2, 2)})
            rec['i_released_by_neighbours'] = rel
            rec['after_i'] = round(ratio(fc, ki), 4)
            # (ii) unclaimed usable cells within 40 mm of one of its seats, nearest first, up to 1.05
            taken = take_unclaimed(lab, ki, U_, seeds_f[fc][ki], SEAT_MM, needc[fc][ki] * qf(k))
            rec['ii_cells_taken_within_40mm'] = taken
            rec['ii_taken_mm2'] = round(taken * C.STEP ** 2, 2)
            rec['after_ii'] = round(ratio(fc, ki), 4)
            # (iii) loose parts of a rear function to the same function's front area (front-allowed height class only)
            moved3 = []
            o = 'F'
            ko = (k[0], o)
            if fc == 'B' and ratio(fc, ki) < qf(k) - 1e-9 and ko in keys_f[o]:
                ko_i = keys_f[o].index(ko)
                loose = sorted((r for r in groups[k] if not r.startswith('U') and r not in bypass_all and r not in amp_inv
                                and o in G[r].cy and H[r]['front_allowed']),
                               key=lambda r: (-area(G[r].rect(fc, pose[r])), r))
                for r in loose:
                    if ratio(fc, ki) >= qf(k) - 1e-9:
                        break
                    a_ = area(G[r].rect(fc, pose[r])) * C.NEED_FACTOR
                    face[r] = o
                    groups[k].remove(r)
                    groups[ko].append(r)
                    need[k] -= a_
                    need[ko] += a_
                    needc[fc][ki] = int(math.ceil(need[k] / C.STEP ** 2))
                    needc[o][ko_i] = int(math.ceil(need[ko] / C.STEP ** 2))
                    moved3.append({'ref': r, 'height_class': H[r]['class'], 'height_mm': H[r].get('height_mm'),
                                   'courtyard_mm2': round(a_ / C.NEED_FACTOR, 3)})
                if moved3:
                    fr0 = ratio(o, ko_i)
                    t3 = 0
                    if fr0 < qf(ko) - 1e-9:
                        t3 = take_unclaimed(labs[o], ko_i, usable[o], seeds_f[o][ko_i], SEAT_MM, needc[o][ko_i] * qf(ko))
                    rec['iii_front_area'] = {'need_mm2': round(need[ko], 2), 'before_growth': round(fr0, 4),
                                             'cells_taken_within_40mm': t3, 'after': round(ratio(o, ko_i), 4)}
            rec['iii_moved_to_front'] = moved3
            rec['after_iii'] = round(ratio(fc, ki), 4)
            rec['result'] = ('1.05' if rec['after_iii'] >= QUOTA - 1e-9 else '1.00 (named fallback)' if rec['after_iii'] >= FALLBACK - 1e-9
                             else f"named compromise: {rec['after_iii']} x need")
            remedies.append(rec)
    res_faces = {}
    for fc in 'BF':
        rows = []
        lab, U_ = labs[fc], usable[fc]
        for ki, k in enumerate(keys_f[fc]):
            ratio_ = ratio(fc, ki) if needc[fc][ki] else None
            n_, pieces = (T.counted(lab, ki, U_)[:2]) if (lab == ki).any() else (0, 0)
            js, is_ = np.nonzero(lab == ki)
            cxy = (R.x0 + float(is_.mean() + 0.5) * C.STEP, R.y0 + float(js.mean() + 0.5) * C.STEP) if len(js) else None
            rows.append({'function': k[0], 'face': 'rear' if fc == 'B' else 'front', 'parts': len(groups[k]), 'quota_factor': round(qf(k), 4),
                         'ics': sorted(u for u in groups[k] if u.startswith('U')), 'need_mm2': round(need[k], 2),
                         'counted_usable_mm2': round(n_ * C.STEP ** 2, 2), 'counted_over_need': None if ratio_ is None else round(ratio_, 4),
                         'quota': '1.05' if ratio_ is not None and ratio_ >= QUOTA - 1e-9 else
                         ('1.00 (named fallback)' if ratio_ is not None and ratio_ >= FALLBACK - 1e-9 else 'below 1.00 (named compromise)'),
                         'fallback_25mm': fallback.get(k), 'patch_mm2': round(len(js) * C.STEP ** 2, 2), 'pieces': pieces,
                         'centroid_xy': None if cxy is None else [round(cxy[0], 3), round(cxy[1], 3)]})
        res_faces['rear' if fc == 'B' else 'front'] = {'functions': [k[0] for k in keys_f[fc]], 'patches': rows,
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
    gate = {'ics_seated': len(seated), 'ics': len(ics), 'all_ics_seated': not owner,
            'bypass_parts': sum(len(v) for v in byp.values()), 'bypass_posed_same_face': sum(1 for v in bypass_rec.values() if v['kind'] == 'same face'),
            'bypass_posed_by_via': len(via_rec), 'bypass_carried_misses': len(carried),
            'named_fallbacks': [f"{p['function']} ({p['face']})" for p in allp if p['quota'].startswith('1.00')],
            'named_compromises_below_1_00': [f"{p['function']} ({p['face']}): {p['counted_over_need']}" for p in allp if p['quota'].startswith('below')],
            'round_1': 'runs (DS-277: no further planning gate)'}
    stop = {'owner_condition': owner}
    moved_rows = []
    for u in order + [u for u in kept if u in moved]:
        if u in moved:
            moved_rows.append({'ref': u, 'block': mov[u]['fields'].get('Block'), 'legal_poses_within_40mm_on_face_today': counts.get(u),
                               'grid_mm': grid_used.get(u), 'kept_today_then_moved_for_bypass': u in kept, 'face': 'rear' if face[u] == 'B' else 'front',
                               'distance_mm': round(math.dist(centre(G[u].rect(face[u], pose[u])), c_today[u]), 3),
                               'seats_tried': moved[u].get('seats_tried', 1),
                               'pose_board': [round(pose[u][0] + F.OFFSET[0], 4), round(pose[u][1] + F.OFFSET[1], 4), pose[u][2]]})
    res = {'board': board, 'brief': C.BRIEF, 'decision': 'DS-277', 'rule': __doc__.split('Host python')[0].strip(),
           'status': 'DRAFT seats and patches; ICs and bypass parts posed in the model only (the placer applies them)',
           'grid_mm': C.STEP, 'grid_origin_panel': [R.x0, R.y0], 'grid_cells': [R.nx, R.ny],
           'quota_boost': boost, 'gate': gate, 'stop': stop, 'ics_kept': [u for u in kept if u not in moved], 'ics_moved': moved_rows,
           'kept_ics_moved_for_bypass': [x['ref'] for x in moved_rows if x['kept_today_then_moved_for_bypass']],
           'face_changes': face_changes, 'bypass': dict(sorted(bypass_rec.items())), 'bypass_by_via': dict(sorted(via_rec.items())),
           'bypass_carried_misses': carried, 'bypass_seat_trail': bypass_stop, 'remedies': remedies,
           'fills': fills, 'pairs': pairs, 'faces': res_faces,
           'part_function': {r: [(mov[r]['fields'].get('Block') or ''), 'rear' if face[r] == 'B' else 'front'] for r in sorted(mov)},
           'inverting_node_parts': sorted(amp_inv), 'bypass_of': {b: u for u, v in byp.items() for b in v},
           'rects_panel': {r: [round(v, 4) for v in G[r].rect(face[r], pose[r])] + ['rear' if face[r] == 'B' else 'front']
                           for r in sorted(seated + posed)},
           'poses_board': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2],
                               'rear' if face[r] == 'B' else 'front'] for r in sorted(seated + posed)}}
    C.write(out, res)
    for fc, nm in (('B', 'rear'), ('F', 'front')):
        np.save(f'{labels_prefix}-{nm}.npy', labs[fc])
        np.save(f'{labels_prefix}-{nm}-usable.npy', usable[fc])
    print(board, 'kept', len([u for u in kept if u not in moved]), 'moved', len(moved_rows), 'face changes', len(face_changes), 'owner', len(owner),
          'via', len(via_rec), 'carried', [m['bypass'] for m in carried], 'remedies', [(x['function'], x['after_step_7'], x['after_iii'], len(x['iii_moved_to_front'])) for x in remedies], 'compromises', gate['named_compromises_below_1_00'])


if __name__ == '__main__':
    main(*sys.argv[1:9])
