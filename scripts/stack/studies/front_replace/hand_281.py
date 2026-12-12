"""DS-281 hand rule on the DS-280 placement of JL or JR (copies; no re-plan, no IC moves). The parts are the DS-280
unanchored parts (repair.json 'unanchored'), taken once each, farthest first by their owner distance at the start of
the pass (ties reference), one at a time. Owners and distances as in DS-280: pad to owner pad on the owner net, in
plan, owners from result-ds278.json rows and otherwise spill_dist_278.py's rules on the DS-277 candidate.
Hand rule: the free pose nearest the owner pad, at any distance, on the part's own face or the other face where its
height class allows (the rear is always allowed; the front where the part started there or its class is front-allowed);
the nearer face wins, the part's own face on a tie. The move is applied only when it brings the part at least 2.0 mm
nearer its owner pad; otherwise the part stays. Nothing else moves. Every move keeps each M1 pair and M2 pad that was
met among the parts it moves. Free means clear of every plan obstacle grown by 0.005 mm and of every other movable
courtyard grown by 0.02 mm; 0.125 mm grid, four rotations; the search widens in 5 mm rings up to 2.0 mm short of the
part's present distance.
Remaining strays: every hand-rule part still over 10 mm from its owner pad and not within 10 mm of a jack pin on a
signal net of its own, named, those over 40 mm first.
Host python. Usage: hand_281.py BOARD RUN277_DIR RUN280_DIR DS278.json OUT_DIR"""
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import metrics_front as MF  # noqa: E402
import plan_277 as P  # noqa: E402
import screen as S  # noqa: E402
import spill_dist_278 as SD  # noqa: E402

F = C.F
NEAR_MM = 10.0
GAIN_MM = 2.0
RING_MM = 5.0
OVER_MM = 40.0
GAP_MM = 0.02
EPS_MM = 0.005
GRID = 0.125


def main(board, run277, run280, ds278_p, out_dir):
    run277, run280, out_dir = Path(run277), Path(run280), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    W = run277 / board
    best = C.jload(W / 'best.json')['best_dir']
    d, parts, outline = F.load_board(W / 'extract.json')
    fps0 = [f for f in d['footprints'] if f['ref']]
    FA = P.Faces(board, d, fps0, C.jload(W / 'rule-areas.json')['rule_areas'], outline)
    flip = C.jload(W / 'flip.json')['footprints']
    H = {r['ref']: r for r in C.jload(W / 'heights.json')['parts']}
    plan = C.jload(W / best / 'plan.json')
    rec = C.jload(run280 / board / 'repair' / 'poses.json')
    rep280 = C.jload(run280 / board / 'repair' / 'repair.json')
    io = F.load_io()
    mov = {f['ref']: f for f in fps0 if C.movable(f)}
    G = {r: P.Geo(f, flip) for r, f in mov.items()}
    face = {r: rec['faces'].get(r, G[r].face0) for r in mov}
    pose = {r: (x - F.OFFSET[0], y - F.OFFSET[1], a) for r, (x, y, a) in rec['poses'].items()}
    func = {r: v[0] for r, v in plan['part_function'].items()}
    R = S.Raster(outline)
    labs = {'B': np.load(W / best / 'labels-rear.npy'), 'F': np.load(W / best / 'labels-front.npy')}
    fidx = {'B': {fn: i for i, fn in enumerate(plan['faces']['rear']['functions'])},
            'F': {fn: i for i, fn in enumerate(plan['faces']['front']['functions'])}}
    fixed_pads = {}
    for f in fps0:
        if f['ref'] not in mov:
            for p in f['pads']:
                if p['net']:
                    fixed_pads.setdefault(f['ref'], []).append((p['num'], p['net'], (p['wxy'][0] - F.OFFSET[0], p['wxy'][1] - F.OFFSET[1])))
    # owners: DS-278 rows, others by the same rules on the DS-277 candidate
    after = {f['ref']: f for f in C.jload(W / 'after.json')['footprints'] if f['ref']}
    ics_of = {}
    for r in sorted(func):
        if r.startswith('U'):
            ics_of.setdefault(func[r], []).append(r)
    ds = C.jload(ds278_p)['boards'][board]
    own = {x['ref']: (x['owner'], x['net']) for x in ds['rows'] if x['owner']}

    def owner_of(r):
        if r not in own:
            o = SD.owner(r, after, func, io, ics_of)
            own[r] = (o[1], o[2]) if o else (None, None)
        return own[r]

    def pads(r):
        if r in mov:
            return G[r].pad_xy(face[r], pose[r])
        return fixed_pads.get(r, [])

    def odist(r):
        o, net = owner_of(r)
        if not o:
            return None
        best_ = None
        for _, n1, a in pads(r):
            if n1 != net:
                continue
            for _, n2, b in pads(o):
                if n2 == net:
                    dd = math.dist(a, b)
                    best_ = dd if best_ is None or dd < best_ else best_
        return best_

    # M1 / M2 rows on the model
    byp = {}
    for r in sorted(mov):
        u = (io.get(r) or {}).get('decouples_ref')
        if u in mov and not r.startswith('U'):
            byp[r] = u
    m2_rows = []
    for u in sorted(mov):
        mpn = (io.get(u) or {}).get('mpn') or ''
        k = next((a for a in MF.AMP_PINS if mpn.startswith(a)), None)
        if not k:
            continue
        pn = {n: net for n, net, _ in G[u].pads[G[u].face0]}
        for ip in MF.AMP_PINS[k]['inv']:
            net = pn.get(ip)
            op = MF.AMP_PINS[k]['pairs'].get(ip)
            if not net or not F.sig(net) or pn.get(op) == net:
                continue
            for r in sorted(set(mov) | set(fixed_pads)):
                if r != u and any(n2 == net for _, n2, _ in pads(r)):
                    m2_rows.append((u, ip, r, net))

    def faceof(r):
        return face[r] if r in mov else ('B' if after[r]['back'] else 'F')

    def m1_met(c):
        u = byp[c]
        dmin = None
        for _, n1, a in pads(c):
            if not n1 or n1 in F.GROUND:
                continue
            for _, n2, b in pads(u):
                if n2 == n1:
                    dd = math.dist(a, b)
                    dmin = dd if dmin is None or dd < dmin else dmin
        if dmin is None:
            return False
        return dmin <= 3.0 + 1e-9 if face[c] == face[u] else dmin <= 2.0 + 1e-9

    def m2_met(row):
        u, ip, r, net = row
        if faceof(r) != face[u]:
            return False
        pxy = next(xy for n, _, xy in pads(u) if n == ip)
        return any(n2 == net and math.dist(xy, pxy) <= 5.0 + 1e-9 for _, n2, xy in pads(r))

    def kept_set(refs):
        refs = set(refs)
        m1 = {c for c in byp if (c in refs or byp[c] in refs) and m1_met(c)}
        m2 = {row for row in m2_rows if (row[0] in refs or row[2] in refs) and m2_met(row)}
        return m1, m2

    def keeps(refs, before):
        a1, a2 = kept_set(refs)
        return before[0] <= a1 and before[1] <= a2

    def rect(r, fc=None, p=None):
        return G[r].rect(fc or face[r], p or pose[r])

    def occ(fc, skip=()):
        return [[q[0] - GAP_MM, q[1] - GAP_MM, q[2] + GAP_MM, q[3] + GAP_MM]
                for q in (rect(r) for r in sorted(mov) if face[r] == fc and r not in skip)]

    def cands(r, fc, target, pad_net, radius, centre_mode=False):
        """Poses of r on fc, nearest first: pad on pad_net (or the courtyard centre) within radius of target."""
        g = G[r]
        local = g.pads[fc]
        out = []
        for a in P.ANGLES:
            lr = F.rbbox(g.cy[fc], a)
            if centre_mode:
                offs = [((lr[0] + lr[2]) / 2, (lr[1] + lr[3]) / 2)]
            else:
                offs = [F.rot(x, y, a) for _, n, (x, y) in local if n == pad_net]
            for ox, oy in offs:
                xs = np.round(np.arange(math.floor((target[0] - ox - radius) / GRID), math.ceil((target[0] - ox + radius) / GRID) + 1) * GRID, 4)
                ys = np.round(np.arange(math.floor((target[1] - oy - radius) / GRID), math.ceil((target[1] - oy + radius) / GRID) + 1) * GRID, 4)
                X, Y = np.meshgrid(xs, ys)
                X, Y = X.ravel(), Y.ravel()
                dd = np.hypot(X + ox - target[0], Y + oy - target[1])
                m = dd <= radius + 1e-9
                X, Y, dd = X[m], Y[m], dd[m]
                out.append(np.stack([np.round(dd, 6), X, Y, np.full(len(X), a), X + lr[0], Y + lr[1], X + lr[2], Y + lr[3]], axis=1))
        if not out:
            return np.zeros((0, 8))
        A = np.concatenate(out)
        return A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]

    def free_pose(r, fc, A, skip, extra=(), check=None):
        o = occ(fc, skip=skip) + [list(q) for q in extra]
        grow = np.array([-EPS_MM, -EPS_MM, EPS_MM, EPS_MM])
        for s0 in range(0, len(A), 3000):
            B = A[s0:s0 + 3000]
            ok = FA.clear(fc, B[:, 4:8] + grow, G[r].exempt, o)
            for k in np.nonzero(ok)[0]:
                p = (round(float(B[k, 1]), 4), round(float(B[k, 2]), 4), float(B[k, 3]))
                if check is None or check(p):
                    return p
        return None

    def owner_targets(r):
        o, net = owner_of(r)
        return [xy for _, n2, xy in pads(o) if n2 == net], net

    def try_move(r, fc, before):
        if fc not in G[r].cy:
            return None
        tg, net = owner_targets(r)
        if not any(n == net for _, n, _ in G[r].pads[fc]):
            return None
        A = np.concatenate([cands(r, fc, t, net, NEAR_MM) for t in tg]) if tg else np.zeros((0, 8))
        if not len(A):
            return None
        A = A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]
        old = (face[r], pose[r])

        def check(p):
            face[r], pose[r] = fc, p
            ok = keeps([r], before)
            face[r], pose[r] = old
            return ok
        return free_pose(r, fc, A, skip=(r,), check=check)

    jack_pins = {}
    for f in fps0:
        if C.pkg(f).startswith('Jack_'):
            for p in f['pads']:
                if p['net'] and F.sig(p['net']):
                    jack_pins.setdefault(p['net'], []).append((p['wxy'][0] - F.OFFSET[0], p['wxy'][1] - F.OFFSET[1]))

    def jdist(r):
        b_ = None
        for _, n1, a in pads(r):
            for j in jack_pins.get(n1, []):
                dd = math.dist(a, j)
                b_ = dd if b_ is None or dd < b_ else b_
        return b_

    def adist(r, exclude_owner=None):
        """Anchor distance: the smaller of the owner and jack distances (None when neither exists)."""
        vals = [v for v in (None if owner_of(r)[0] == exclude_owner else odist(r), jdist(r)) if v is not None]
        return min(vals) if vals else None

    def anchored_ok(q, a0):
        a1 = adist(q)
        if a1 is None:
            return True
        return a1 <= NEAR_MM + 1e-9 or (a0 is not None and a1 <= a0 + 1e-9)

    def other(fc):
        return 'F' if fc == 'B' else 'B'

    def allowed(r, fc):
        return fc in G[r].cy and (fc == 'B' or fc == G[r].face0 or H[r]['front_allowed'])

    def faces_for(r):
        return [fc for fc in (face[r], other(face[r])) if allowed(r, fc)]

    def ring_cands(r, fc, targets, net, lo, hi):
        g = G[r]
        out = []
        for t in targets:
            for a in P.ANGLES:
                lr = F.rbbox(g.cy[fc], a)
                for ox, oy in [F.rot(x, y, a) for _, n, (x, y) in g.pads[fc] if n == net]:
                    xs = np.round(np.arange(math.floor((t[0] - ox - hi) / GRID), math.ceil((t[0] - ox + hi) / GRID) + 1) * GRID, 4)
                    ys = np.round(np.arange(math.floor((t[1] - oy - hi) / GRID), math.ceil((t[1] - oy + hi) / GRID) + 1) * GRID, 4)
                    X, Y = np.meshgrid(xs, ys)
                    X, Y = X.ravel(), Y.ravel()
                    dd = np.hypot(X + ox - t[0], Y + oy - t[1])
                    m = (dd <= hi + 1e-9) & (dd > lo + 1e-9)
                    X, Y, dd = X[m], Y[m], dd[m]
                    out.append(np.stack([np.round(dd, 6), X, Y, np.full(len(X), a), X + lr[0], Y + lr[1], X + lr[2], Y + lr[3]], axis=1))
        if not out:
            return np.zeros((0, 8))
        A = np.concatenate(out)
        return A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]

    def nearest_on(r, fc, before, cap):
        """The free pose of r on fc nearest the owner pad, with its distance, searched out to cap; None if none."""
        tg, net = owner_targets(r)
        if fc not in G[r].cy or not tg or not any(n == net for _, n, _ in G[r].pads[fc]):
            return None
        old = (face[r], pose[r])

        def check(p):
            face[r], pose[r] = fc, p
            ok = keeps([r], before)
            face[r], pose[r] = old
            return ok
        lo = -1.0
        while lo < cap:
            hi = min(cap, (math.floor(max(lo, 0.0) / RING_MM) + 1) * RING_MM)
            A = ring_cands(r, fc, tg, net, lo, hi)
            if len(A):
                p = free_pose(r, fc, A, skip=(r,), check=check)
                if p is not None:
                    face[r], pose[r] = fc, p
                    dn = odist(r)
                    face[r], pose[r] = old
                    return dn, p
            lo = hi
        return None

    todo = sorted(x['ref'] for x in rep280['unanchored'])
    d_start = {r: odist(r) for r in todo}
    todo.sort(key=lambda r: (-round(d_start[r], 6), r))
    log = []
    for r in todo:
        d0 = odist(r)
        before = kept_set([r])
        row = {'ref': r, 'owner': owner_of(r)[0], 'net': owner_of(r)[1], 'height_class': H[r]['class'],
               'face_before': 'rear' if face[r] == 'B' else 'front', 'distance_before_mm': round(d0, 3)}
        cap = d0 - GAIN_MM
        best_ = None
        for k, fc in enumerate(faces_for(r)):
            w = nearest_on(r, fc, before, cap) if cap > 0 else None
            if w is not None and (best_ is None or round(w[0], 6) < round(best_[0], 6)):
                best_ = (w[0], fc, w[1])
        if best_ is not None and best_[0] <= d0 - GAIN_MM + 1e-9:
            face[r], pose[r] = best_[1], best_[2]
            row.update(moved=True, face_after='rear' if face[r] == 'B' else 'front', distance_after_mm=round(odist(r), 3),
                       gain_mm=round(d0 - odist(r), 3))
        else:
            row.update(moved=False, face_after=row['face_before'], distance_after_mm=round(d0, 3), gain_mm=0.0,
                       reason='no free pose at least 2.0 mm nearer on an allowed face')
        log.append(row)
        print(board, r, row['distance_before_mm'], '->', row['distance_after_mm'], row['face_after'], flush=True)
    remaining = []
    for r in todo:
        d_, j_ = odist(r), jdist(r)
        if d_ > NEAR_MM + 1e-9 and not (j_ is not None and j_ <= NEAR_MM + 1e-9):
            remaining.append({'ref': r, 'function': func[r], 'face': 'rear' if face[r] == 'B' else 'front', 'owner': owner_of(r)[0],
                              'net': owner_of(r)[1], 'distance_mm': round(d_, 3), 'jack_distance_mm': None if j_ is None else round(j_, 3),
                              'distance_at_start_mm': round(d_start[r], 3)})
    remaining.sort(key=lambda x: (-x['distance_mm'], x['ref']))
    changed = sorted(r for r in mov if face[r] != G[r].face0)
    C.write(out_dir / 'poses.json', {'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]] for r in sorted(mov)},
                                     'faces': {r: face[r] for r in changed}})
    moved = [x['ref'] for x in log if x['moved']]
    res = {'board': board, 'decision': 'DS-281', 'rule': __doc__.split('Host python')[0].strip(), 'source': 'DS-280 placement',
           'status': 'DRAFT hand rule on a copy; no routing', 'parts_in': len(todo), 'log': log, 'moved_parts': sorted(moved),
           'remaining': remaining, 'remaining_count': len(remaining),
           'remaining_over_40_mm': [x['ref'] for x in remaining if x['distance_mm'] > OVER_MM]}
    C.write(out_dir / 'repair.json', res)
    C.write(out_dir / 'placement.json', {'unplaced': [], 'spills': [], 'spill_count': 0, 'spills_per_face': {'rear': 0, 'front': 0},
                                         'note': 'DS-281 does not count spills; see repair.json'})
    print(board, 'in', len(todo), 'moved', len(moved), 'remaining', len(remaining), 'over 40', res['remaining_over_40_mm'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
