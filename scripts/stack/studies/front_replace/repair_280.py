"""DS-280 jack-side classification and widened stray repair on the DS-279 repaired placement of JL or JR (no re-plan,
no IC moves). Owners as in DS-278/DS-279 (result-ds278.json rows; others by spill_dist_278.py's rules on the DS-277
candidate). Owner distance: pad to owner pad on the owner net, in plan. Jack distance: the smallest distance from a pad
of the part on a signal net (ground and supply nets do not count) to a jack pin on the same net, in plan, either face.
A part is anchored when either distance is 10 mm or less.

Step 1, classify: each DS-279 remaining stray with a jack distance of 10 mm or less is jack-side; it stays and is named
with that distance.
Step 2, the widened repair of the other DS-279 strays, farthest first (ties reference), two sweeps (the second over
the parts of the first still unanchored and any part the first left unanchored); the first rule that works:
  1. the nearest free pose with its pad within 10 mm of the owner pad, own face first, then the other face where the
     height class allows the front (the rear is always allowed);
  2. an owner that is a movable passive (a resistor, capacitor or inductor package; not an IC) moves instead: its nearest free pose with its
     pad on that net within 10 mm of the stray's pad, own face first, then the other face where allowed; the owner must
     end anchored, its own owner taken as the stray only when no jack pin anchors it;
  3. a shove: the nearest pose within 10 mm of the owner pad (own face, then the other face where allowed) whose
     courtyard overlaps 1 to 8 movable parts, all 0603, 1210, SOD-123, SOT-23 or SOT-363 of any function (no IC),
     and no obstacle; each neighbour, by reference, takes its nearest free pose with its courtyard centre at most
     5.0 mm from where it stood, ending anchored or no farther from its anchor than it started;
  4. a chain swap of up to three same-footprint parts on the same face (not ICs): two-part swaps and both three-part
     cycles; the stray's owner distance shortens, and no part ends over 10 mm from its owner or jack pin unless it
     started farther (then it ends no farther); the shortest stray distance, then the smallest sum of the partners'
     anchor distances, then references;
  5. otherwise the stray is named "unanchored" with its distance.
Unanchored at the end: a DS-279 stray (not jack-side) still over 10 mm from its owner and not jack-side, or a part the
repair moved that ends unanchored when it started anchored or ends farther from its anchor than it started. A shoved
neighbour or chain partner that was already far and ends no farther is counted in step 3 only.
Every move keeps each M1 pair and M2 pad that was met among the parts it moves. Free means clear of every plan
obstacle grown by 0.005 mm and of every other movable courtyard grown by 0.02 mm; 0.125 mm grid, four rotations.
Step 3, recorded only: every movable part over 10 mm from its owner pad and not within 10 mm of a jack pin on its
net, inside its patch or not.
Host python. Usage: repair_280.py BOARD RUN277_DIR RUN279_DIR DS278.json OUT_DIR"""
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
SHOVE_MM = 5.0
SHOVE_MAX = 8
CHAIN_MAX = 3
GAP_MM = 0.02
EPS_MM = 0.005
GRID = 0.125
SWEEPS = 2
SHOVE_TRIES = 300
SMALL = re.compile(r'^(R|C|L)0603$|^R_1210_3225Metric$|^C_1210|^SOD-123$|^SOT-23$|^SOT-363$')
PASSIVE = re.compile(r'^(R|C|L)0(603|402|201)$|^(R|C|L)_')


def main(board, run277, run279, ds278_p, out_dir):
    run277, run279, out_dir = Path(run277), Path(run279), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    W = run277 / board
    best = C.jload(W / 'best.json')['best_dir']
    d, parts, outline = F.load_board(W / 'extract.json')
    fps0 = [f for f in d['footprints'] if f['ref']]
    FA = P.Faces(board, d, fps0, C.jload(W / 'rule-areas.json')['rule_areas'], outline)
    flip = C.jload(W / 'flip.json')['footprints']
    H = {r['ref']: r for r in C.jload(W / 'heights.json')['parts']}
    plan = C.jload(W / best / 'plan.json')
    rec = C.jload(run279 / board / 'repair' / 'poses.json')
    rep279 = C.jload(run279 / board / 'repair' / 'repair.json')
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

    def try_owner(r):
        o, net = owner_of(r)
        if o not in mov or o.startswith('U') or not PASSIVE.search(C.pkg(mov[o])):
            return None
        tg = [xy for _, n2, xy in pads(r) if n2 == net]
        old = (face[o], pose[o])
        bef = kept_set([o])
        for fc in faces_for(o):
            if not any(n == net for _, n, _ in G[o].pads[fc]):
                continue
            A = np.concatenate([cands(o, fc, t, net, NEAR_MM) for t in tg])
            A = A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]

            def check(p, fc=fc):
                face[o], pose[o] = fc, p
                own_o = owner_of(o)[0]
                a1 = adist(o, exclude_owner=r) if own_o == r and jdist(o) is not None else adist(o)
                ok = a1 is not None and a1 <= NEAR_MM + 1e-9 and keeps([o], bef)
                face[o], pose[o] = old
                return ok
            p = free_pose(o, fc, A, skip=(o,), check=check)
            if p is not None:
                return o, fc, p
        return None

    def try_shove(r, fc, before):
        tg, net = owner_targets(r)
        if not any(n == net for _, n, _ in G[r].pads[fc]):
            return None
        A = np.concatenate([cands(r, fc, t, net, NEAR_MM) for t in tg]) if tg else np.zeros((0, 8))
        if not len(A):
            return None
        A = A[np.lexsort((A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]
        grow = np.array([-EPS_MM, -EPS_MM, EPS_MM, EPS_MM])
        A = A[FA.clear(fc, A[:, 4:8] + grow, G[r].exempt, [])]
        others = sorted(q for q in mov if face[q] == fc and q != r)
        orect = np.array([rect(q) for q in others]).reshape(-1, 4)
        tried = set()
        for row in A:
            if len(tried) >= SHOVE_TRIES:
                break
            q4 = row[4:8]
            hit = np.nonzero((orect[:, 0] - GAP_MM < q4[2]) & (orect[:, 2] + GAP_MM > q4[0]) &
                             (orect[:, 1] - GAP_MM < q4[3]) & (orect[:, 3] + GAP_MM > q4[1]))[0]
            nb = tuple(others[k] for k in hit)
            if not nb or len(nb) > SHOVE_MAX or nb in tried:
                continue
            tried.add(nb)
            if any(q.startswith('U') or not SMALL.search(C.pkg(mov[q])) for q in nb):
                continue
            pr = (round(float(row[1]), 4), round(float(row[2]), 4), float(row[3]))
            saved = {q: pose[q] for q in (r,) + nb}
            f_r0 = face[r]
            bef = kept_set((r,) + nb)
            a0 = {q: adist(q) for q in nb}
            face[r], pose[r] = fc, pr
            new_rects = [rect(r)]
            moves, ok = {}, True
            for q in nb:
                c0 = P.centre(rect(q))
                B = cands(q, fc, c0, None, SHOVE_MM, centre_mode=True)
                q_old = pose[q]

                def check(p, q=q, q_old=q_old):
                    pose[q] = p
                    good = anchored_ok(q, a0[q])
                    pose[q] = q_old
                    return good
                p = free_pose(q, fc, B, skip=(r,) + nb, extra=[[v[0] - GAP_MM, v[1] - GAP_MM, v[2] + GAP_MM, v[3] + GAP_MM] for v in new_rects],
                              check=check)
                if p is None:
                    ok = False
                    break
                pose[q] = p
                moves[q] = p
                new_rects.append(rect(q))
            if ok and keeps((r,) + nb, bef) and before[0] <= kept_set([r])[0] and before[1] <= kept_set([r])[1]:
                return {q: round(math.dist(P.centre(G[q].rect(fc, saved[q])), P.centre(G[q].rect(fc, moves[q]))), 3) for q in nb}
            for q, p in saved.items():
                pose[q] = p
            face[r] = f_r0
        return None

    def try_chain(r):
        fc = face[r]
        d0 = odist(r)
        pool = [q for q in sorted(mov) if q != r and not q.startswith('U') and face[q] == fc and mov[q]['fpid'] == mov[r]['fpid']]
        a0 = {q: adist(q) for q in pool}
        p0 = {q: pose[q] for q in pool + [r]}

        def ok_end(q):
            a1 = adist(q)
            if a1 is None:
                return True, 0.0
            lim = NEAR_MM if a0[q] is None or a0[q] <= NEAR_MM + 1e-9 else a0[q]
            return a1 <= lim + 1e-9, a1

        # stray at a partner's pose must shorten
        gain = []
        for q in pool:
            pose[r] = p0[q]
            d1 = odist(r)
            pose[r] = p0[r]
            if d1 is not None and d1 < d0 - 1e-9:
                gain.append((q, d1))
        best_ = None
        for q1, d1 in gain:
            cycles = [(q1,)] + [(q1, q2) for q2 in pool if q2 != q1] if CHAIN_MAX >= 3 else [(q1,)]
            for cyc in cycles:
                # r -> pose of q1; q1 -> pose of q2 (or r); q2 -> pose of r
                chain = (r,) + cyc
                newp = {chain[k]: p0[chain[(k + 1) % len(chain)]] for k in range(len(chain))}
                for q, p in newp.items():
                    pose[q] = p
                good, s_ = True, 0.0
                for q in cyc:
                    g, v = ok_end(q)
                    good &= g
                    s_ += v
                for q in chain:
                    pose[q] = p0[q]
                if not good:
                    continue
                key = (round(d1, 6), round(s_, 6), cyc)
                if best_ is None or key < best_[0]:
                    bef = kept_set(chain)
                    for q, p in newp.items():
                        pose[q] = p
                    kept = keeps(chain, bef)
                    for q in chain:
                        pose[q] = p0[q]
                    if kept:
                        best_ = (key, cyc, newp)
        return best_

    jack_side, todo0 = [], []
    for x in rep279['strays']:
        r = x['ref']
        jd = jdist(r)
        if jd is not None and jd <= NEAR_MM + 1e-9:
            jack_side.append({'ref': r, 'function': func[r], 'face': 'rear' if face[r] == 'B' else 'front',
                              'owner': owner_of(r)[0], 'owner_distance_mm': round(odist(r), 3), 'jack_distance_mm': round(jd, 3)})
        else:
            todo0.append(r)
    log = []
    pool = set(todo0)
    a_start = {r: adist(r) for r in sorted(mov)}
    d_start = {r: odist(r) for r in sorted(mov)}
    for sweep in range(1, SWEEPS + 1):
        todo = sorted((r for r in pool if (odist(r) or 0) > NEAR_MM + 1e-9 and not ((jdist(r) or 1e9) <= NEAR_MM + 1e-9)),
                      key=lambda r: (-round(odist(r), 6), r))
        for r in todo:
            d0 = odist(r)
            if d0 <= NEAR_MM + 1e-9 or (jdist(r) or 1e9) <= NEAR_MM + 1e-9:
                continue
            before = kept_set([r])
            row = {'sweep': sweep, 'ref': r, 'owner': owner_of(r)[0], 'net': owner_of(r)[1], 'face_before': 'rear' if face[r] == 'B' else 'front',
                   'distance_before_mm': round(d0, 3)}
            done = False
            for fc in faces_for(r):
                p = try_move(r, fc, before)
                if p is not None:
                    face[r], pose[r] = fc, p
                    row.update(rule=1, height_class=H[r]['class'])
                    done = True
                    break
            if not done:
                w = try_owner(r)
                if w is not None:
                    o, fc, p = w
                    face[o], pose[o] = fc, p
                    row.update(rule=2, owner_moved_to=('rear' if fc == 'B' else 'front'))
                    pool.add(o)
                    done = True
            if not done:
                for fc in faces_for(r):
                    s = try_shove(r, fc, before)
                    if s is not None:
                        row.update(rule=3, shoved=s)
                        pool.update(s)
                        done = True
                        break
            if not done:
                w = try_chain(r)
                if w is not None:
                    _, cyc, newp = w
                    pre = {q: round(adist(q), 3) if adist(q) is not None else None for q in cyc}
                    for q, p in newp.items():
                        pose[q] = p
                    row.update(rule=4, chain=list(cyc), partners_anchor_before_mm=pre,
                               partners_anchor_after_mm={q: round(adist(q), 3) if adist(q) is not None else None for q in cyc})
                    pool.update(cyc)
                    done = True
            if not done:
                row.update(rule=5)
            row['face_after'] = 'rear' if face[r] == 'B' else 'front'
            row['distance_after_mm'] = round(odist(r), 3)
            log.append(row)
        print(board, 'sweep', sweep, {k: sum(1 for x in log if x['sweep'] == sweep and x['rule'] == k) for k in range(1, 6)}, flush=True)
    unanch = []
    for r in sorted(set(todo0) | pool):
        d_, j_ = odist(r), jdist(r)
        a_ = adist(r)
        made_worse = a_ is not None and a_ > NEAR_MM + 1e-9 and (a_start[r] is None or a_start[r] <= NEAR_MM + 1e-9 or a_ > a_start[r] + 1e-9)
        if r not in todo0 and not made_worse:
            continue
        if d_ is not None and d_ > NEAR_MM + 1e-9 and not (j_ is not None and j_ <= NEAR_MM + 1e-9):
            unanch.append({'ref': r, 'function': func[r], 'face': 'rear' if face[r] == 'B' else 'front', 'owner': owner_of(r)[0],
                           'net': owner_of(r)[1], 'distance_mm': round(d_, 3), 'jack_distance_mm': None if j_ is None else round(j_, 3),
                           'ds279_stray': r in todo0, 'distance_at_start_mm': None if d_start[r] is None else round(d_start[r], 3)})
    unanch.sort(key=lambda x: (-x['distance_mm'], x['ref']))
    census = []
    for r in sorted(mov):
        d_, j_ = odist(r), jdist(r)
        if d_ is not None and d_ > NEAR_MM + 1e-9 and not (j_ is not None and j_ <= NEAR_MM + 1e-9):
            census.append({'ref': r, 'ic': r.startswith('U'), 'function': func[r], 'face': 'rear' if face[r] == 'B' else 'front',
                           'owner': owner_of(r)[0], 'distance_mm': round(d_, 3)})
    changed = sorted(r for r in mov if face[r] != G[r].face0)
    C.write(out_dir / 'poses.json', {'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]] for r in sorted(mov)},
                                     'faces': {r: face[r] for r in changed}})
    moved = sorted(r for r in mov if (face[r], pose[r]) != (rec['faces'].get(r, G[r].face0),
                                                             tuple((v - o) if k < 2 else v for k, (v, o) in enumerate(zip(rec['poses'][r], (*F.OFFSET, 0))))))
    res = {'board': board, 'decision': 'DS-280', 'rule': __doc__.split('Host python')[0].strip(), 'source': 'DS-279 repaired placement',
           'status': 'DRAFT repair on a copy; no routing', 'jack_side': jack_side, 'repaired_strays_in': len(todo0), 'log': log,
           'rules_used': {k: sum(1 for x in log if x['rule'] == k) for k in range(1, 6)}, 'moved_parts': moved,
           'unanchored': unanch, 'unanchored_count': len(unanch), 'unanchored_over_40_mm': [x['ref'] for x in unanch if x['distance_mm'] > 40.0],
           'census_over_10mm_not_jack_side': {'count': len(census), 'ics': sum(x['ic'] for x in census),
                                              'rear': sum(1 for x in census if x['face'] == 'rear'),
                                              'front': sum(1 for x in census if x['face'] == 'front'), 'parts': census}}
    C.write(out_dir / 'repair.json', res)
    C.write(out_dir / 'placement.json', {'unplaced': [], 'spills': [], 'spill_count': 0, 'spills_per_face': {'rear': 0, 'front': 0},
                                         'note': 'DS-280 does not count spills; see repair.json'})
    print(board, 'jack-side', len(jack_side), 'unanchored', len(unanch), 'over 40', res['unanchored_over_40_mm'], 'rules', res['rules_used'],
          'moved', len(moved), 'census', len(census))


if __name__ == '__main__':
    main(*sys.argv[1:6])
