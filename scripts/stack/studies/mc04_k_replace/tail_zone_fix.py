"""DS-254 pre-review step: hand-move C1607 out of the K tail zone of P-K-P-L07 (DS-249 link check, K end).
C1607 (100 nF, -12V/AGND, OCTAVE_REF, rear) carries the role C_DEC_PACK_OPA4197IPWR_1_1 but no recorded decoupled IC
(no Decouples field, no decouples_ref), so it is outside M1; its target is the nearest -12V pin of a same-face
OCTAVE_REF OPA4197 today. C1607 is locked on today's K board with the OCTAVE_REF cluster (U1602, U1604), which stands
outside the OCTAVE_REF rectangle, so no function rectangle bounds the search; DS-254 orders this one move. It moves to
the free spot nearest that pin, on its own face, with its courtyard clear of every K connector body and of the whole
10 mm tail zone and the latch margin of every placed link, using the placer's occupancy rule (as hand_fix.py). Every
other part keeps its pose.
Usage: tail_zone_fix.py RUN_DIR OUT_DIR   (env as for the run: KR_RUN2D, KR_RUN2C, KR_MOVE, RESITE)"""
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

REF = 'C1607'
LINK = 'P-K-P-L07'
FN = 'OCTAVE_REF'
ICS = ('U1602', 'U1603', 'U1604')   # the OCTAVE_REF OPA4197 packages
NET = '-12V'
WINDOW_MM = 16.0
STEP_MM = 0.2


def main(run, out):
    run, out = Path(run), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    c = K.setup(str(K.HERE.parents[3] / '.circuit-cache/mc04-k-replace/k-before.json'), K.HERE / K.RESITE)
    m, base = c['m'], c['base']
    P = json.loads((run / 'poses.json').read_text())
    poses = {r: (v[0] - K.TX, v[1] - K.TY, v[2], v[3]) for r, v in P['poses'].items()}
    for r, p in m.parts.items():
        p.flip = r in set(P['flipped'])
    gate = {l['id']: l for l in json.loads((lc.ROOT / lc.GATE).read_text())['links'] if l.get('placed')}
    rs = {l['id']: l for l in json.loads((K.HERE / K.RESITE).read_text())['links']}
    keep_out = {}
    for lid, l in gate.items():
        g = (rs.get(lid) or l)['geometry']
        d = rs[lid].get('direction', l['direction']) if lid in rs else l['direction']
        _, _, zone_, margin_, _ = l9.bands(g['K_connector'], lc.toward(d, False), l9.LEAD_GAP_K)
        keep_out[lid] = (g['K_connector'], zone_, margin_)
    _, zone, margin = keep_out[LINK]
    stops = [r for v in keep_out.values() for r in v]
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

    q = m.parts[REF]
    pose0 = poses[REF]
    face = 'B' if pose0[3] else 'F'
    pn = [n for n, (net, _) in pads(REF, pose0).items() if net == NET][0]
    pins = [(ic, n, xy) for ic in ICS if ic in poses and poses[ic][3] == pose0[3]
            for n, (net, xy) in pads(ic, poses[ic]).items() if net == NET]
    dists = lambda pose: {f'{ic} pin {n}': round(math.dist(pads(REF, pose)[pn][1], xy), 3) for ic, n, xy in pins}  # noqa: E731
    before = dists(pose0)
    tgt = min(pins, key=lambda t: math.dist(pads(REF, pose0)[pn][1], t[2]))
    put(REF, pose0, -1)
    best = None
    cx, cy = tgt[2]
    if K.RUN2H:
        fit = X.Fit(c, {r: v for r, v in poses.items() if r != REF},
                    [cx - WINDOW_MM - 5, cy - WINDOW_MM - 5, cx + WINDOW_MM + 5, cy + WINDOW_MM + 5])
    for ang in (0.0, 90.0, 180.0, 270.0):
        for x in np.arange(cx - WINDOW_MM, cx + WINDOW_MM, STEP_MM):
            for y in np.arange(cy - WINDOW_MM, cy + WINDOW_MM, STEP_MM):
                pose = (round(float(x), 2), round(float(y), 2), ang, pose0[3])
                cr = q.world_rect(pose, 0.0)
                if any(lc.hit(z, cr) for z in stops):
                    continue
                dd = math.dist(pads(REF, pose)[pn][1], tgt[2])
                if best is not None and dd >= best[0]:
                    continue
                if K.RUN2H:
                    if fit.why(REF, pose) is None:
                        best = (dd, pose)
                    continue
                if not free(face, q.world_rect(pose, K.GROW)):
                    continue
                if any(not free('F' if face == 'B' else 'B', t) for t in q.th_rects(pose)):
                    continue
                best = (dd, pose)
    if best is None:
        raise SystemExit(f'STOP: no free spot for {REF} on face {face} outside every K connector keep-out')
    pose = best[1]
    put(REF, pose, 1)
    P['poses'][REF] = [round(pose[0] + K.TX, 4), round(pose[1] + K.TY, 4), pose[2], pose[3]]
    P['tail_zone_moves_ds254'] = [REF]
    (out / 'poses.json').write_text(json.dumps(P, indent=1) + '\n')
    poses[REF] = pose
    for f in ('plan-draft.json', 'meta.json', 'hand-moves.json'):
        shutil.copy(run / f, out / f)
    rec = {'rule': __doc__.split('Usage')[0].strip(), 'ref': REF, 'link': LINK, 'face': face, 'function': FN,
           'k_tail_zone_panel': [round(v, 3) for v in zone], 'latch_margin_panel': [round(v, 3) for v in margin],
           'locked_on_todays_board': True, 'function_rectangle': None,
           'pose_before_board': [round(pose0[0] + K.TX, 4), round(pose0[1] + K.TY, 4), pose0[2], pose0[3]],
           'pose_after_board': P['poses'][REF], 'moved_mm': round(math.dist(pose0[:2], pose[:2]), 3),
           'target_pin': f'{tgt[0]} pin {tgt[1]}', 'decoupled_ic_recorded': None,
           'pin_distance_mm_before': before, 'pin_distance_mm_after': dists(pose),
           **({'clearance_test': 'DS-266: exact_fit.py (exact rectangles; face-aware link keep-outs) and, as before, the courtyard '
                                 'clear of every K connector body, tail zone and latch margin',
               'check_after': X.Fit(c, {r: v for r, v in poses.items() if r != REF}, [pose[0] - 5, pose[1] - 5, pose[0] + 5, pose[1] + 5]).why(REF, pose) or 'clear'}
              if K.RUN2H else {}),
           'decoupling_reading': 'C1607 pad on -12V to the -12V pin of each same-face OCTAVE_REF OPA4197; no decoupled IC is recorded for C1607, so M1 (3 mm) does not count it'}
    (out / 'tail-zone-move.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:3])
