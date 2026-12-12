"""DS-282 tidy pass, step 3 (gaps), shared by the JL/JR and P tidy scripts. Courtyards are the bare boxes (line
half-width removed) in the panel frame; a gap is the Euclidean distance between two boxes, negative when they overlap
(minus the smaller penetration). A pair is under target when its gap is below 0.20 mm, or below 0.35 mm when one side
is a locked (not movable) courtyard on the front face. For each such pair, smallest gap first (ties references), the
smaller movable part by courtyard area (not an IC; the other part when the smaller is an IC or fixed, or finds no pose)
is nudged by at most 0.5 mm, same face and rotation, on a 0.025 mm grid, nearest first (ties dx, dy). A nudge is taken
only when the pair reaches its target, no other gap of the part falls below the smaller of its target and its gap
before, the box stays clear of every plan obstacle grown by 0.005 mm, and every M1 pair and M2 pad the part met is kept.
Host python; imported."""
import math

import numpy as np

TARGET_MM = 0.20
TARGET_LOCKED_FRONT_MM = 0.35
NUDGE_MM = 0.5
NUDGE_GRID = 0.025
EPS_MM = 0.005


def gaps_to(R, O):
    """Signed gaps from each box of R (n, 4) to each box of O (m, 4): (n, m)."""
    if len(R) == 0 or len(O) == 0:
        return np.zeros((len(R), len(O)))
    dx = np.maximum(O[None, :, 0] - R[:, None, 2], R[:, None, 0] - O[None, :, 2])
    dy = np.maximum(O[None, :, 1] - R[:, None, 3], R[:, None, 1] - O[None, :, 3])
    sep = (dx > 0) | (dy > 0)
    return np.where(sep, np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)), np.maximum(dx, dy))


def target_of(kind, face):
    return TARGET_LOCKED_FRONT_MM if kind == 'locked' and face == 'F' else TARGET_MM


def under(movable, face, rect, fixed):
    """Pairs under target: [(gap, a, b, kind, face)], kind 'movable' (b movable) or 'locked' (b a fixed courtyard)."""
    out = []
    for fc in ('B', 'F'):
        refs = sorted(r for r in movable if face[r] == fc)
        R = np.array([rect(r) for r in refs]).reshape(-1, 4)
        g = gaps_to(R, R)
        iu = np.triu_indices(len(refs), 1)
        t = TARGET_MM
        for i, j in zip(*iu):
            if g[i, j] < t - 1e-9:
                out.append((round(float(g[i, j]), 4), refs[i], refs[j], 'movable', fc))
        fr = fixed[fc]
        if fr:
            O = np.array([x[1] for x in fr]).reshape(-1, 4)
            g2 = gaps_to(R, O)
            t = target_of('locked', fc)
            for i, j in zip(*np.nonzero(g2 < t - 1e-9)):
                out.append((round(float(g2[i, j]), 4), refs[i], fr[j][0], 'locked', fc))
    out.sort(key=lambda x: (x[0], x[1], x[2]))
    return out


def summary(pairs):
    def s(xs):
        return {'count': len(xs), 'smallest_mm': min((x[0] for x in xs), default=None)}
    return {'movable_pairs_under_0.20_mm': s([x for x in pairs if x[3] == 'movable']),
            'locked_rear_under_0.20_mm': s([x for x in pairs if x[3] == 'locked' and x[4] == 'B']),
            'locked_front_under_0.35_mm': s([x for x in pairs if x[3] == 'locked' and x[4] == 'F'])}


def gap_pass(movable, face, pose, rect_at, FA, exempt, fixed, area, is_ic, kept_set, keeps):
    """Nudge pass; changes pose in place. rect_at(r, p) -> bare box of r at pose p on its face."""
    rect = lambda r: rect_at(r, pose[r])  # noqa: E731
    pairs = under(movable, face, rect, fixed)
    offs = []
    n = int(round(NUDGE_MM / NUDGE_GRID))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            d = math.hypot(i * NUDGE_GRID, j * NUDGE_GRID)
            if 0 < d <= NUDGE_MM + 1e-9:
                offs.append((round(d, 6), round(i * NUDGE_GRID, 4), round(j * NUDGE_GRID, 4)))
    offs.sort()
    D = np.array([[o[1], o[2]] for o in offs])
    log = []
    for g0, a, b, kind, fc in pairs:
        fixed_rects = {x[0]: x[1] for x in fixed[fc]}
        tgt = target_of(kind, fc)
        cur = gaps_to(np.array([rect(a)]), np.array([rect(b) if kind == 'movable' else fixed_rects[b]]))[0, 0]
        if cur >= tgt - 1e-9:
            continue
        cand = [q for q in ((a, b) if kind == 'locked' else tuple(sorted((a, b), key=lambda q: (area(q), q))))
                if q in movable and not is_ic(q)]
        row = {'pair': [a, b], 'kind': kind, 'face': 'rear' if fc == 'B' else 'front', 'target_mm': tgt, 'gap_before_mm': round(float(cur), 4)}
        done = False
        for m in cand:
            other = b if m == a else a
            nb = sorted(q for q in movable if face[q] == fc and q != m)
            NB = np.array([rect(q) for q in nb]).reshape(-1, 4)
            FX = np.array([x[1] for x in fixed[fc]]).reshape(-1, 4)
            fxr = [x[0] for x in fixed[fc]]
            r0 = np.array(rect(m))
            tg_nb = np.full(len(nb), TARGET_MM)
            tg_fx = np.full(len(fxr), target_of('locked', fc))
            old_nb = gaps_to(r0[None], NB)[0]
            old_fx = gaps_to(r0[None], FX)[0]
            floor_nb = np.minimum(tg_nb, old_nb) - 1e-9
            floor_fx = np.minimum(tg_fx, old_fx) - 1e-9
            if other in nb:
                floor_nb[nb.index(other)] = tgt - 1e-9
            else:
                floor_fx[fxr.index(other)] = tgt - 1e-9
            C = np.concatenate([r0[None, :2] + D, r0[None, 2:] + D], axis=1)
            ok = FA.clear(fc, C + np.array([-EPS_MM, -EPS_MM, EPS_MM, EPS_MM]), exempt(m), [])
            win = [r0[0] - 2, r0[1] - 2, r0[2] + 2, r0[3] + 2]
            kn = np.nonzero((NB[:, 0] < win[2]) & (NB[:, 2] > win[0]) & (NB[:, 1] < win[3]) & (NB[:, 3] > win[1]))[0] if len(NB) else []
            kf = np.nonzero((FX[:, 0] < win[2]) & (FX[:, 2] > win[0]) & (FX[:, 1] < win[3]) & (FX[:, 3] > win[1]))[0] if len(FX) else []
            if len(kn):
                ok &= (gaps_to(C, NB[kn]) >= floor_nb[kn][None]).all(axis=1)
            if len(kf):
                ok &= (gaps_to(C, FX[kf]) >= floor_fx[kf][None]).all(axis=1)
            old = pose[m]
            before = kept_set([m])
            for k in np.nonzero(ok)[0]:
                p = (round(old[0] + D[k, 0], 4), round(old[1] + D[k, 1], 4), old[2])
                pose[m] = p
                if keeps([m], before):
                    g1 = gaps_to(np.array([rect(m)]), np.array([rect(other) if other in movable else fixed_rects[other]]))[0, 0]
                    row.update(moved=m, nudge_mm=offs[k][0], gap_after_mm=round(float(g1), 4))
                    done = True
                    break
                pose[m] = old
            if done:
                break
        if not done:
            row.update(moved=None, reason='no nudge of at most 0.5 mm reaches the target without another gap or M1/M2 loss'
                       if cand else 'neither part is a movable non-IC part')
        log.append(row)
    return pairs, log
