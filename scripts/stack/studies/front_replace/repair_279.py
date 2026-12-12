"""DS-279 stray repair on the DS-277 best-round placement of JL or JR (no re-plan, no IC moves). Owners and the
stray set come from result-ds278.json (owner reference and shared net). Distances are pad to owner pad on that net,
in plan; a stray is more than 10 mm from its owner.

Strays farthest first, ties by reference; the first step that works:
  1. the nearest free pose on its own face with its pad within 10 mm of the owner pad;
  2. the same on the opposite face, where the height class allows the front (the rear is always allowed);
  3. a shove: the nearest own-face pose within 10 mm whose courtyard overlaps 1 to 4 movable small parts (0603 or
     smaller chips, SOD-123, SOT-23, SOT-363; no IC) and no obstacle; each neighbour, by reference, takes its nearest
     free pose with its courtyard centre at most 3.0 mm from where it stood; own face first, then the opposite face
     where step 2 allows it;
  4. a swap with a same-footprint part on the same face (not an IC): the stray's owner distance and the sum of the two
     owner distances both fall, and the partner ends within 10 mm or nearer than it was; a partner that would not end
     a stray first (outside its patch and over 10 mm), then the shortest stray distance, the smallest sum, reference;
  5. otherwise it stays and is named with its distance.
Every move keeps each M1 pair and M2 pad that was met (M1 by via counts as met) among the parts it moves; a shoved part
or swap partner does not end over 10 mm from its owner unless nearer than before. Parts within 10 mm of their owner
move only as shoved neighbours or swap partners. Two sweeps: the first over the DS-278 strays, the second over every
part (not an IC) that is a stray at that point (outside its patch and over 10 mm, swap partners included). Free means: clear of every plan obstacle grown by
0.005 mm and of every other movable courtyard grown by 0.02 mm (as place_277.py); poses on a 0.125 mm grid, four
rotations. Owners of parts outside the DS-278 rows (neighbours, partners) follow spill_dist_278.py's rules on the
DS-277 candidate. Host python.
Usage: repair_279.py BOARD RUN277_DIR DS278.json OUT_DIR"""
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
SHOVE_MM = 3.0
SHOVE_MAX = 4
GAP_MM = 0.02
EPS_MM = 0.005
GRID = 0.125
SWEEPS = 2
SHOVE_TRIES = 300
SMALL = re.compile(r'^(R|C|L)0(603|402|201)$|^SOD-123$|^SOT-23$|^SOT-363$')


def main(board, run277, ds278_p, out_dir):
    run277, out_dir = Path(run277), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    W = run277 / board
    best = C.jload(W / 'best.json')['best_dir']
    d, parts, outline = F.load_board(W / 'extract.json')
    fps0 = [f for f in d['footprints'] if f['ref']]
    FA = P.Faces(board, d, fps0, C.jload(W / 'rule-areas.json')['rule_areas'], outline)
    flip = C.jload(W / 'flip.json')['footprints']
    H = {r['ref']: r for r in C.jload(W / 'heights.json')['parts']}
    plan = C.jload(W / best / 'plan.json')
    rec = C.jload(W / best / 'place' / 'poses.json')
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
    stray0 = {x['ref'] for x in ds['rows'] if x['class'] == 'stray'}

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

    def try_shove(r, fc, before):
        if fc not in G[r].cy:
            return None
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
            nb_d0 = {q: odist(q) for q in nb}
            face[r], pose[r] = fc, pr
            new_rects = [rect(r)]
            moves, ok = {}, True
            for q in nb:
                c0 = P.centre(rect(q))
                B = cands(q, fc, c0, None, SHOVE_MM, centre_mode=True)

                def check(p, q=q):
                    pose[q] = p
                    d1 = odist(q)
                    good = d1 is None or d1 <= NEAR_MM + 1e-9 or (nb_d0[q] is not None and d1 <= nb_d0[q] + 1e-9)
                    return good
                p = free_pose(q, fc, B, skip=(r,) + nb, extra=[[v[0] - GAP_MM, v[1] - GAP_MM, v[2] + GAP_MM, v[3] + GAP_MM] for v in new_rects])
                if p is not None:
                    p = p if check(p) else None
                if p is None:
                    ok = False
                    break
                pose[q] = p
                moves[q] = p
                new_rects.append(rect(q))
            if ok and keeps((r,) + nb, bef) and before[0] <= kept_set([r])[0] and before[1] <= kept_set([r])[1]:
                return pr, moves, {q: round(math.dist(P.centre(G[q].rect(fc, saved[q])), P.centre(G[q].rect(fc, moves[q]))), 3) for q in nb}
            for q, p in saved.items():
                pose[q] = p
            face[r] = f_r0
        return None

    def in_patch(r):
        fc = face[r]
        c = P.centre(rect(r))
        j, i = int(math.floor((c[1] - R.y0) / C.STEP)), int(math.floor((c[0] - R.x0) / C.STEP))
        lab = int(labs[fc][j, i]) if 0 <= j < R.ny and 0 <= i < R.nx else -1
        return lab == fidx[fc].get(func[r], -2)

    def try_swap(r, before):
        fc = face[r]
        d0 = odist(r)
        best_ = None
        for q in sorted(mov):
            if q == r or q.startswith('U') or face[q] != fc or mov[q]['fpid'] != mov[r]['fpid']:
                continue
            dq0 = odist(q)
            if dq0 is None:
                continue
            bef = kept_set([r, q])
            pose[r], pose[q] = pose[q], pose[r]
            d1, dq1 = odist(r), odist(q)
            ok = (d1 is not None and d1 < d0 - 1e-9 and d1 + dq1 < d0 + dq0 - 1e-9 and (dq1 <= NEAR_MM + 1e-9 or dq1 < dq0 - 1e-9)
                  and keeps([r, q], bef))
            q_stray = ok and dq1 > NEAR_MM + 1e-9 and not in_patch(q)
            pose[r], pose[q] = pose[q], pose[r]
            if ok:
                key = (q_stray, round(d1, 6), round(d1 + dq1, 6), q)
                if best_ is None or key < best_[0]:
                    best_ = (key, q, d1, dq0, dq1)
        return best_

    log = []
    for sweep in range(1, SWEEPS + 1):
        pool = stray0 if sweep == 1 else {r for r in mov if not r.startswith('U') and not in_patch(r)}
        todo = sorted((r for r in pool if (odist(r) or 0) > NEAR_MM + 1e-9), key=lambda r: (-round(odist(r), 6), r))
        for r in todo:
            d0 = odist(r)
            if d0 is None or d0 <= NEAR_MM + 1e-9:
                continue
            before = kept_set([r])
            row = {'sweep': sweep, 'ref': r, 'owner': owner_of(r)[0], 'net': owner_of(r)[1], 'face_before': 'rear' if face[r] == 'B' else 'front',
                   'distance_before_mm': round(d0, 3)}
            p = try_move(r, face[r], before)
            if p is not None:
                pose[r] = p
                row.update(step=1)
            else:
                o = 'F' if face[r] == 'B' else 'B'
                allowed = o == 'B' or H[r]['front_allowed']
                p = try_move(r, o, before) if allowed else None
                if p is not None:
                    face[r], pose[r] = o, p
                    row.update(step=2, height_class=H[r]['class'])
                else:
                    s = try_shove(r, face[r], before)
                    if s is None and allowed:
                        s = try_shove(r, o, before)
                    if s is not None:
                        row.update(step=3, shoved=s[2])
                    else:
                        w = try_swap(r, before)
                        if w is not None:
                            _, q, d1, dq0, dq1 = w
                            pose[r], pose[q] = pose[q], pose[r]
                            row.update(step=4, partner=q, partner_before_mm=round(dq0, 3), partner_after_mm=round(dq1, 3))
                        else:
                            row.update(step=5)
            row['face_after'] = 'rear' if face[r] == 'B' else 'front'
            row['distance_after_mm'] = round(odist(r), 3)
            log.append(row)
        print(board, 'sweep', sweep, {k: sum(1 for x in log if x['sweep'] == sweep and x['step'] == k) for k in range(1, 6)}, flush=True)
    # final strays: outside its own patch and over 10 mm from its owner
    final = []
    for r in sorted(mov):
        fc = face[r]
        c = P.centre(rect(r))
        j, i = int(math.floor((c[1] - R.y0) / C.STEP)), int(math.floor((c[0] - R.x0) / C.STEP))
        lab = int(labs[fc][j, i]) if 0 <= j < R.ny and 0 <= i < R.nx else -1
        if lab == fidx[fc].get(func[r], -2):
            continue
        dd = odist(r)
        q = rect(r)
        final.append({'ref': r, 'function': func[r], 'face': 'rear' if fc == 'B' else 'front', 'owner': owner_of(r)[0],
                      'net': owner_of(r)[1], 'distance_mm': None if dd is None else round(dd, 3),
                      'class': None if dd is None else ('near' if dd <= NEAR_MM + 1e-9 else 'stray'),
                      'pass': 3, 'in': 'outside own patch', 'courtyard_mm2': round((q[2] - q[0]) * (q[3] - q[1]), 4)})
    strays = [x for x in final if x['class'] == 'stray']
    changed = sorted(r for r in mov if face[r] != G[r].face0)
    C.write(out_dir / 'poses.json', {'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]] for r in sorted(mov)},
                                     'faces': {r: face[r] for r in changed}})
    moved = sorted(r for r in mov if (face[r], pose[r]) != (rec['faces'].get(r, G[r].face0),
                                                             tuple((v - o) if k < 2 else v for k, (v, o) in enumerate(zip(rec['poses'][r], (*F.OFFSET, 0))))))
    res = {'board': board, 'decision': 'DS-279', 'rule': __doc__.split('Host python')[0].strip(), 'source': f'DS-277 {best}',
           'status': 'DRAFT repair on a copy; no routing', 'log': log, 'moved_parts': moved,
           'steps': {k: sum(1 for x in log if x['step'] == k) for k in range(1, 6)},
           'strays': sorted(strays, key=lambda x: (-x['distance_mm'], x['ref'])), 'stray_count': len(strays),
           'stray_max_mm': max((x['distance_mm'] for x in strays), default=None),
           'spills_near': sum(1 for x in final if x['class'] == 'near'), 'spills': final}
    C.write(out_dir / 'repair.json', res)
    # placement-shaped record for measure_277.py
    C.write(out_dir / 'placement.json', {'unplaced': [], 'spills': final, 'spill_count': len(final),
                                         'spills_per_face': {nm: sum(1 for x in final if x['face'] == nm) for nm in ('rear', 'front')}})
    print(board, 'strays', len(strays), 'max', res['stray_max_mm'], 'steps', res['steps'], 'moved', len(moved))


if __name__ == '__main__':
    main(*sys.argv[1:5])
