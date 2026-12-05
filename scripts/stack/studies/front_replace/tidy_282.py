"""DS-282 pre-routing tidy pass on the DS-281 candidate of JL or JR (a copy; no re-plan, no IC moves), once, with the
terms of mc04-tidy-and-net-allocation-brief-20261130.md (limits ASSUMED). M2 first, gaps last.
M2 rows as in measure_277 (metrics_front.AMP_PINS): each pad on an amplifier's inverting-pin net, met when on the
amplifier's face and within 5.0 mm in plan of the pin.
Step 1, M2: each missed pad 5 to 10 mm from its amplifier pin (either face), nearest first (ties amplifier, pin, part):
the part moves to the free pose nearest its present courtyard centre that brings the pad within 5.0 mm on the
amplifier's face (the other face only where its height class allows). A pose clear by 0.20 mm of every courtyard and
obstacle and by 0.35 mm of locked front courtyards is taken first, then a pose clear by 0.02 mm (as in DS-277). Failing
both, up to 4 small neighbours (0603, 1210, SOD-123, SOT-23 or SOT-363, no IC) may be shoved, each to its nearest free
pose with its courtyard centre at most 3.0 mm from where it stood.
Step 2, M2 other face: each missed pad already within 5.0 mm on the opposite face gets one try at a same-face pose
(the two clearance tiers of step 1, no shove); if none exists it stays and is named. It is not counted as met.
Every move keeps each M1 pair and M2 pad that was met among the parts it moves.
Step 3, gaps: gaps_282.py.
Host python. Usage: tidy_282.py BOARD RUN277_DIR RUN281_DIR OUT_DIR"""
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import metrics_front as MF  # noqa: E402
import plan_277 as P  # noqa: E402
import gaps_282 as GP  # noqa: E402

F = C.F
NEAR_MM = 10.0
M2_MM = 5.0
M2_BAND_MM = 10.0
SHOVE_MM = 3.0
SHOVE_MAX = 4
SHOVE_TRIES = 300
TIDY_MM = 0.20
TIDY_LOCKED_FRONT_MM = 0.35
SMALL = re.compile(r'^(R|C|L)0603$|^R_1210_3225Metric$|^C_1210|^SOD-123$|^SOT-23$|^SOT-363$')
GAP_MM = 0.02
EPS_MM = 0.005
GRID = 0.125


def main(board, run277, run281, out_dir):
    run277, run281, out_dir = Path(run277), Path(run281), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    W = run277 / board
    best = C.jload(W / 'best.json')['best_dir']
    d, parts, outline = F.load_board(W / 'extract.json')
    fps0 = [f for f in d['footprints'] if f['ref']]
    FA = P.Faces(board, d, fps0, C.jload(W / 'rule-areas.json')['rule_areas'], outline)
    flip = C.jload(W / 'flip.json')['footprints']
    H = {r['ref']: r for r in C.jload(W / 'heights.json')['parts']}
    plan = C.jload(W / best / 'plan.json')
    rec = C.jload(run281 / board / 'repair' / 'poses.json')
    io = F.load_io()
    mov = {f['ref']: f for f in fps0 if C.movable(f)}
    G = {r: P.Geo(f, flip) for r, f in mov.items()}
    face = {r: rec['faces'].get(r, G[r].face0) for r in mov}
    pose = {r: (x - F.OFFSET[0], y - F.OFFSET[1], a) for r, (x, y, a) in rec['poses'].items()}
    fixed_pads = {}
    for f in fps0:
        if f['ref'] not in mov:
            for p in f['pads']:
                if p['net']:
                    fixed_pads.setdefault(f['ref'], []).append((p['num'], p['net'], (p['wxy'][0] - F.OFFSET[0], p['wxy'][1] - F.OFFSET[1])))
    after = {f['ref']: f for f in C.jload(W / 'after.json')['footprints'] if f['ref']}
    def pads(r):
        if r in mov:
            return G[r].pad_xy(face[r], pose[r])
        return fixed_pads.get(r, [])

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

    def other(fc):
        return 'F' if fc == 'B' else 'B'

    def allowed(r, fc):
        return fc in G[r].cy and (fc == 'B' or fc == G[r].face0 or H[r]['front_allowed'])

    def faces_for(r):
        return [fc for fc in (face[r], other(face[r])) if allowed(r, fc)]

    fixed = {'B': [], 'F': []}
    for f in fps0:
        if f['ref'] not in mov:
            rr = C.rect_panel(f)
            if rr is not None:
                fixed['B' if f['back'] else 'F'].append((f['ref'], list(rr)))

    def amp_pin(row):
        u, ip, r, net = row
        return next(xy for n, _, xy in pads(u) if n == ip)

    def m2_dist(row):
        u, ip, r, net = row
        pxy = amp_pin(row)
        return min(math.dist(xy, pxy) for _, n2, xy in pads(r) if n2 == net)

    def tidy_ok(r, fc, A):
        """Rows of A whose box is clear by 0.20 mm of every obstacle and courtyard and by 0.35 mm of locked front ones."""
        R4 = A[:, 4:8]
        ok = FA.clear(fc, R4 + np.array([-TIDY_MM, -TIDY_MM, TIDY_MM, TIDY_MM]), G[r].exempt, [rect(q) for q in sorted(mov) if face[q] == fc and q != r])
        fx = np.array([x[1] for x in fixed[fc]]).reshape(-1, 4)
        if fc == 'F' and len(fx):
            ok &= ~P.overlap_any(R4 + np.array([-TIDY_LOCKED_FRONT_MM, -TIDY_LOCKED_FRONT_MM, TIDY_LOCKED_FRONT_MM, TIDY_LOCKED_FRONT_MM]), fx)
        return ok

    def m2_cands(r, fc, row):
        u, ip, _, net = row
        A = cands(r, fc, amp_pin(row), net, M2_MM)
        if not len(A):
            return A
        c0 = np.array(P.centre(rect(r)))
        cx, cy = (A[:, 4] + A[:, 6]) / 2, (A[:, 5] + A[:, 7]) / 2
        disp = np.round(np.hypot(cx - c0[0], cy - c0[1]), 6)
        A = np.concatenate([disp[:, None], A], axis=1)
        A = A[np.lexsort((A[:, 4], A[:, 3], A[:, 2], A[:, 1], A[:, 0]))]
        return A[:, 1:]

    def try_m2(r, fc, row, before):
        A = m2_cands(r, fc, row)
        if not len(A):
            return None, None
        old = (face[r], pose[r])

        def check(p):
            face[r], pose[r] = fc, p
            good = keeps([r], before) and m2_met(row)
            face[r], pose[r] = old
            return good
        t = tidy_ok(r, fc, A)
        if t.any():
            p = free_pose(r, fc, A[t], skip=(r,), check=check)
            if p is not None:
                return p, 'clear by 0.20 mm (0.35 mm to locked front)'
        p = free_pose(r, fc, A, skip=(r,), check=check)
        return (p, 'clear by 0.02 mm') if p is not None else (None, None)

    def try_shove(r, fc, row, before):
        A = m2_cands(r, fc, row)
        if not len(A):
            return None
        grow = np.array([-EPS_MM, -EPS_MM, EPS_MM, EPS_MM])
        A = A[FA.clear(fc, A[:, 4:8] + grow, G[r].exempt, [])]
        others = sorted(q for q in mov if face[q] == fc and q != r)
        orect = np.array([rect(q) for q in others]).reshape(-1, 4)
        tried = set()
        for rw in A:
            if len(tried) >= SHOVE_TRIES:
                break
            q4 = rw[4:8]
            hit = np.nonzero((orect[:, 0] - GAP_MM < q4[2]) & (orect[:, 2] + GAP_MM > q4[0]) &
                             (orect[:, 1] - GAP_MM < q4[3]) & (orect[:, 3] + GAP_MM > q4[1]))[0]
            nb = tuple(others[k] for k in hit)
            if not nb or len(nb) > SHOVE_MAX or nb in tried:
                continue
            tried.add(nb)
            if any(q.startswith('U') or not SMALL.search(C.pkg(mov[q])) for q in nb):
                continue
            pr = (round(float(rw[1]), 4), round(float(rw[2]), 4), float(rw[3]))
            saved = {q: (face[q], pose[q]) for q in (r,) + nb}
            bef = kept_set((r,) + nb)
            face[r], pose[r] = fc, pr
            new_rects = [rect(r)]
            moves, ok = {}, True
            for q in nb:
                c0 = P.centre(rect(q))
                B = cands(q, fc, c0, None, SHOVE_MM, centre_mode=True)
                p = free_pose(q, fc, B, skip=(r,) + nb, extra=[[v[0] - GAP_MM, v[1] - GAP_MM, v[2] + GAP_MM, v[3] + GAP_MM] for v in new_rects])
                if p is None:
                    ok = False
                    break
                pose[q] = p
                moves[q] = p
                new_rects.append(rect(q))
            if ok and keeps((r,) + nb, bef) and keeps([r], before) and m2_met(row):
                return {q: round(math.dist(P.centre(G[q].rect(fc, saved[q][1])), P.centre(G[q].rect(fc, moves[q]))), 3) for q in nb}
            for q, (f_, p_) in saved.items():
                face[q], pose[q] = f_, p_
        return None

    def met_count():
        return sum(1 for row in m2_rows if m2_met(row))

    m2_before = met_count()
    m1_before = sorted(c for c in byp if not m1_met(c))
    step1, step2 = [], []
    for row in m2_rows:
        u, ip, r, net = row
        if m2_met(row) or r not in mov or r.startswith('U'):
            continue
        d = m2_dist(row)
        if d <= M2_MM + 1e-9 and faceof(r) != face[u]:
            step2.append((round(d, 6), u, ip, r, net))
        elif M2_MM + 1e-9 < d <= M2_BAND_MM + 1e-9:
            step1.append((round(d, 6), u, ip, r, net))
    step1.sort()
    step2.sort()
    log = []
    for stepno, todo in ((1, step1), (2, step2)):
        for d0, u, ip, r, net in todo:
            row = (u, ip, r, net)
            rec_ = {'step': stepno, 'amplifier': u, 'pin': ip, 'ref': r, 'net': net, 'face_before': 'rear' if face[r] == 'B' else 'front',
                    'amplifier_face': 'rear' if face[u] == 'B' else 'front', 'distance_before_mm': round(d0, 3)}
            if m2_met(row):
                rec_.update(result='already met by an earlier move')
                log.append(rec_)
                continue
            fc = face[u]
            before = kept_set([r])
            if not allowed(r, fc):
                rec_.update(result='not moved: the height class does not allow the amplifier face')
                log.append(rec_)
                continue
            p, tier = try_m2(r, fc, row, before)
            if p is not None:
                face[r], pose[r] = fc, p
                rec_.update(result='moved', clearance=tier)
            elif stepno == 1:
                s_ = try_shove(r, fc, row, before)
                if s_ is not None:
                    rec_.update(result='moved with shoves', shoved_mm=s_)
                else:
                    rec_.update(result='not moved: no free pose and no shove of up to 4 small neighbours by 3.0 mm')
            else:
                rec_.update(result='named: no same-face pose within 5.0 mm')
            rec_['face_after'] = 'rear' if face[r] == 'B' else 'front'
            rec_['distance_after_mm'] = round(m2_dist(row), 3)
            log.append(rec_)
            print(board, 'step', stepno, r, u, ip, rec_['result'], flush=True)
    m2_after_m2 = met_count()

    def rect_at(r, p):
        return G[r].rect(face[r], p)
    pairs_before, gap_log = GP.gap_pass(set(mov), face, pose, rect_at, FA, lambda r: G[r].exempt, fixed,
                                        lambda r: (G[r].cy[face[r]][2] - G[r].cy[face[r]][0]) * (G[r].cy[face[r]][3] - G[r].cy[face[r]][1]),
                                        lambda r: r.startswith('U'), kept_set, keeps)
    pairs_after = GP.under(set(mov), face, rect, fixed)
    changed = sorted(r for r in mov if face[r] != G[r].face0)
    C.write(out_dir / 'poses.json', {'poses': {r: [round(pose[r][0] + F.OFFSET[0], 4), round(pose[r][1] + F.OFFSET[1], 4), pose[r][2]] for r in sorted(mov)},
                                     'faces': {r: face[r] for r in changed}})
    start = {r: (rec['faces'].get(r, G[r].face0), tuple((v - o) if k < 2 else v for k, (v, o) in enumerate(zip(rec['poses'][r], (*F.OFFSET, 0)))))
             for r in mov}
    moved = sorted(r for r in mov if (face[r], pose[r]) != start[r])
    res = {'board': board, 'decision': 'DS-282', 'rule': __doc__.split('Host python')[0].strip() + ' ' + GP.__doc__.split('Host python')[0].strip(),
           'source': 'DS-281 candidate', 'status': 'DRAFT tidy pass on a copy; no routing',
           'm2': {'rows': len(m2_rows), 'met_before': m2_before, 'met_after_m2_steps': m2_after_m2, 'met_after': met_count(),
                  'goal_fraction': 0.5, 'step1_rows': len(step1), 'step2_rows': len(step2),
                  'step1_moved': sum(1 for x in log if x['step'] == 1 and x['result'].startswith('moved')),
                  'step2_moved': sum(1 for x in log if x['step'] == 2 and x['result'] == 'moved'),
                  'step2_named': [f"{x['ref']} ({x['amplifier']} pin {x['pin']}, {x['distance_before_mm']} mm, opposite face)" for x in log
                                  if x['step'] == 2 and x['result'].startswith('named')]},
           'm1_missed_before': m1_before, 'm1_missed_after': sorted(c for c in byp if not m1_met(c)),
           'log': log, 'gaps': {'before': GP.summary(pairs_before), 'after': GP.summary(pairs_after),
                                'nudged': sum(1 for x in gap_log if x.get('moved')), 'log': gap_log,
                                'remaining': [{'gap_mm': g, 'a': a, 'b': b, 'kind': k, 'face': 'rear' if fc == 'B' else 'front'}
                                              for g, a, b, k, fc in pairs_after]},
           'moved_parts': moved}
    C.write(out_dir / 'tidy.json', res)
    C.write(out_dir / 'placement.json', {'unplaced': [], 'spills': [], 'spill_count': 0, 'spills_per_face': {'rear': 0, 'front': 0},
                                         'note': 'DS-282 does not count spills; see tidy.json'})
    print(board, 'M2', m2_before, '->', m2_after_m2, '->', res['m2']['met_after'], 'of', len(m2_rows), 'gaps', res['gaps']['before'], '->', res['gaps']['after'],
          'nudged', res['gaps']['nudged'], 'moved', len(moved))


if __name__ == '__main__':
    main(*sys.argv[1:5])
