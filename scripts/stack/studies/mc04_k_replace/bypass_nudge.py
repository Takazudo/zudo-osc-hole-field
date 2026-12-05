"""DS-265 (1) step: nudge the bypass capacitors that miss the 3 mm M1 limit narrowly (C4123/U4106 and any other pair
whose rail pad is more than 3.0 and at most 3.2 mm from the IC supply pad). Each capacitor moves at most 0.5 mm, keeps
its face and angle, keeps its courtyard inside its own function rectangle, and must clear every courtyard (grown by
GROW, through-hole pads on the opposite face as in hand_fix.py), every reservation and every K connector body, tail
zone and latch margin (as tail_zone_fix.py). The pose taken is the smallest move that brings the rail pad within
TARGET_MM of the supply pad; TARGET_MM sits below 3.0 mm so the extracted board, rounded on apply, still meets 3.0 mm.
A pair with no such pose keeps its pose and is recorded. Every other part keeps its pose.
Usage: bypass_nudge.py RUN_DIR PLAN.json OUT_DIR   (env as for the run: KR_RUN2G, KR_RUN2C, KR_MOVE, RESITE)"""
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_rows as K  # noqa: E402
import link_check_2c as lc  # noqa: E402
import link_check_ds249 as l9  # noqa: E402
import exact_fit as X  # noqa: E402

LIMIT_MM = 3.0      # M1
BAND_MM = 3.2       # DS-265 (1): pairs between 3.0 and 3.2 mm may be nudged
TARGET_MM = 2.98
MAX_MOVE_MM = 0.5
STEP_MM = 0.02


def _gap(m, poses, ref, face, g):
    """Smallest distance from courtyard g to any other courtyard on the face (rectangle to rectangle)."""
    best = None
    for r, v in poses.items():
        if r == ref or r not in m.parts or ('B' if v[3] else 'F') != face:
            continue
        o = m.parts[r].world_rect(v, 0.0)
        dx = max(o[0] - g[2], g[0] - o[2], 0.0)
        dy = max(o[1] - g[3], g[1] - o[3], 0.0)
        if dx > 5 or dy > 5:
            continue
        d = math.hypot(dx, dy)
        best = d if best is None else min(best, d)
    return None if best is None else round(best, 3)


def main(run, plan_path, out):
    run, out = Path(run), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    c = K.setup(str(K.HERE.parents[3] / '.circuit-cache/mc04-k-replace/k-before.json'), K.HERE / K.RESITE)
    m, base = c['m'], c['base']
    P = json.loads((run / 'poses.json').read_text())
    meta = json.loads((run / 'meta.json').read_text())
    poses = {r: (v[0] - K.TX, v[1] - K.TY, v[2], v[3]) for r, v in P['poses'].items()}
    for r, p in m.parts.items():
        p.flip = r in set(P['flipped'])
    rects = {(a['function'], a['face']): a['rect'] for a in json.loads(Path(plan_path).read_text())['functions']}
    gate = {l['id']: l for l in json.loads((lc.ROOT / lc.GATE).read_text())['links'] if l.get('placed')}
    rs = {l['id']: l for l in json.loads((K.HERE / K.RESITE).read_text())['links']}
    stops = []
    for lid, l in gate.items():
        g = (rs.get(lid) or l)['geometry']
        d = rs[lid].get('direction', l['direction']) if lid in rs else l['direction']
        _, _, zone_, margin_, _ = l9.bands(g['K_connector'], lc.toward(d, False), l9.LEAD_GAP_K)
        stops += [g['K_connector'], zone_, margin_]
    occ = {f: np.zeros((K.H, K.W), dtype=np.int16) for f in 'FB'}

    def mark(face, r, v):
        x0, y0, x1, y1 = K.cells(r)
        occ[face][y0:y1, x0:x1] += v

    def put(ref, pose, v):
        p = m.parts[ref]
        face = 'B' if pose[3] else 'F'
        mark(face, p.world_rect(pose, K.GROW), v)
        for t in p.th_rects(pose):
            mark('F' if face == 'B' else 'B', t, v)

    for ref, pose in poses.items():
        if ref in m.parts:
            put(ref, pose, 1)

    def free(face, r):
        x0, y0, x1, y1 = K.cells(r)
        return not base[face][y0:y1, x0:x1].any() and not occ[face][y0:y1, x0:x1].any()

    def pads(ref, pose):
        return {n: (net, xy) for n, net, xy in m.parts[ref].world_pads(pose)}

    def rail(cap, ic, cpose):
        best = None
        ip = pads(ic, poses[ic])
        for n, (net, xy) in pads(cap, cpose).items():
            if not net or net in K.GROUND:
                continue
            for un, (unet, uxy) in ip.items():
                if unet == net:
                    d = math.dist(xy, uxy)
                    if best is None or d < best[0]:
                        best = (d, n, un, net)
        return best

    def board(pose):
        return [round(pose[0] + K.TX, 4), round(pose[1] + K.TY, 4), pose[2], pose[3]]

    offs = []
    n = int(round(MAX_MOVE_MM / STEP_MM))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            dd = math.hypot(i * STEP_MM, j * STEP_MM)
            if dd <= MAX_MOVE_MM + 1e-9:
                offs.append((round(dd, 4), i, j))
    offs.sort()
    rows = []
    moved = []
    for cap, ic in sorted(meta['dec'].items()):
        if cap not in poses or ic not in poses or cap not in m.parts or ic not in m.parts or poses[cap][3] != poses[ic][3]:
            continue
        b0 = rail(cap, ic, poses[cap])
        if b0 is None or not (LIMIT_MM < b0[0] <= BAND_MM):
            continue
        pose0 = poses[cap]
        q = m.parts[cap]
        face = 'B' if pose0[3] else 'F'
        fn = m.function_of(q)
        R = rects.get((fn, face))
        row = {'cap': cap, 'ic': ic, 'net': b0[3], 'cap_pad': b0[1], 'ic_pad': b0[2], 'function': fn, 'face': face,
               'before_mm': round(b0[0], 3), 'pose_before_board': board(pose0)}
        if R is None:
            row.update(moved=False, reason=f'{fn} has no area on face {face}')
            rows.append(row)
            continue
        put(cap, pose0, -1)
        if K.RUN2H:
            fit = X.Fit(c, {r: v for r, v in poses.items() if r != cap},
                        [pose0[0] - 6, pose0[1] - 6, pose0[0] + 6, pose0[1] + 6])
        found = None
        why = {}
        for dd, i, j in offs:
            pose = (round(pose0[0] + i * STEP_MM, 4), round(pose0[1] + j * STEP_MM, 4), pose0[2], pose0[3])
            b = rail(cap, ic, pose)
            if b[0] > TARGET_MM:
                continue
            cr = q.world_rect(pose, 0.0)
            if cr[0] < R[0] or cr[1] < R[1] or cr[2] > R[2] or cr[3] > R[3]:
                why['outside its function rectangle'] = why.get('outside its function rectangle', 0) + 1
                continue
            if K.RUN2H:
                w = fit.why(cap, pose)
                if w:
                    why[w] = why.get(w, 0) + 1
                    continue
                found = (dd, pose, b)
                break
            if any(lc.hit(z, cr) for z in stops):
                continue
            if not free(face, q.world_rect(pose, K.GROW)):
                continue
            if any(not free('F' if face == 'B' else 'B', t) for t in q.th_rects(pose)):
                continue
            found = (dd, pose, b)
            break
        if found is None:
            put(cap, pose0, 1)
            if K.RUN2H:
                row.update(moved=False, reason=(f'no pose within {MAX_MOVE_MM} mm on its face and angle inside {fn} {face} with the rail '
                                                f'pad within {TARGET_MM} mm passes the exact test (exact_fit.py)'),
                           refused_poses_by_reason=dict(sorted(why.items())))
                rows.append(row)
                continue
            row.update(moved=False, reason=(f'no pose within {MAX_MOVE_MM} mm on its face inside {fn} {face} clear of every '
                                            f'courtyard, reservation and K connector keep-out brings the rail pad within {TARGET_MM} mm'))
            rows.append(row)
            continue
        dd, pose, b = found
        put(cap, pose, 1)
        poses[cap] = pose
        P['poses'][cap] = board(pose)
        moved.append(cap)
        if K.RUN2H:
            row['smallest_courtyard_gap_after_mm'] = _gap(m, poses, cap, face, q.world_rect(pose, 0.0))
        row.update(moved=True, moved_mm=dd, after_mm=round(b[0], 3), pose_after_board=board(pose))
        rows.append(row)
    P['bypass_nudges_ds265'] = moved
    (out / 'poses.json').write_text(json.dumps(P, indent=1) + '\n')
    for f in ('plan-draft.json', 'meta.json', 'hand-moves.json', 'tail-zone-move.json'):
        if (run / f).exists():
            shutil.copy(run / f, out / f)
    rec = {'decision': 'DS-265 (1)' + (', DS-266' if K.RUN2H else ''), 'rule': __doc__.split('Usage')[0].strip() + (
        ' Under DS-266 (run 2h) the clearance test is exact_fit.py: ' + X.__doc__.split(':', 1)[1].strip() if K.RUN2H else ''), 'limit_mm': LIMIT_MM, 'band_mm': BAND_MM,
           'target_mm': TARGET_MM, 'max_move_mm': MAX_MOVE_MM, 'step_mm': STEP_MM, 'nudges': rows,
           'note': 'distances here are from the placer geometry; the extracted board figures are in result-run2g.json'}
    (out / 'bypass-nudge.json').write_text(json.dumps(rec, indent=1) + '\n')
    for r in rows:
        print(r['cap'], r['ic'], r['before_mm'], '->', r.get('after_mm'), r.get('moved_mm'), r.get('reason', ''))


if __name__ == '__main__':
    main(*sys.argv[1:4])
