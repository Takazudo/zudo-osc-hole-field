"""DS-247 adoption step: hand-fix the far feedback passives of run 2c without re-running the placer.
Each R/C part with an inverting-input pad more than 10 mm from its amplifier pin moves to the free spot nearest that
pin, on its own face, with its courtyard inside its own function rectangle (area-plan-run2c-r3), using the placer's
occupancy rule (courtyards grown by GROW on both sides, through-hole pads plus TH_GROW on the opposite face, reservations
and fixed parts from setup). Locked parts and decoupling capacitors (M1) are not moved.
Usage: hand_fix.py RUN_DIR PLAN.json RESULT.json OUT_DIR   (env as for the run: KR_RUN2C, KR_MOVE, KR_HAND, RESITE)"""
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_rows as K  # noqa: E402

LIMIT_MM = 10.0     # DS-247: "R1614, the five at U8110 and any others over 10 mm"
WINDOW_MM = 14.0
STEP_MM = 0.2
GAIN_MM = 1.0      # a hand move is made only when it brings the pad at least this much nearer


def main(run, plan_path, result_path, out):
    run, out = Path(run), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    c = K.setup(str(K.HERE.parents[3] / '.circuit-cache/mc04-k-replace/k-before.json'), K.HERE / K.RESITE)
    m, base = c['m'], c['base']
    P = json.loads((run / 'poses.json').read_text())
    meta = json.loads((run / 'meta.json').read_text())
    # poses.json is in the board frame; the placer's geometry is in the panel frame (board less TX, TY)
    poses = {r: (v[0] - K.TX, v[1] - K.TY, v[2], v[3]) for r, v in P['poses'].items()}
    flipped = set(P['flipped'])
    locked = set(P['fixed_locked']) | set(K.HAND_FIXED)
    for r, p in m.parts.items():
        p.flip = r in flipped
    rects = {(a['function'], a['face']): a['rect'] for a in json.loads(Path(plan_path).read_text())['functions']}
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
    # base without the fixed parts' own marks is not separable; fixed parts are in occ too, so base adds only
    # the outline, cut-out, reservations and the rail-protection reserve
    def free(face, r):
        x0, y0, x1, y1 = K.cells(r)
        return not base[face][y0:y1, x0:x1].any() and not occ[face][y0:y1, x0:x1].any()

    def pads(ref, pose):
        return {n: (net, xy) for n, net, xy in m.parts[ref].world_pads(pose)}

    net_pads = {}
    for ref, pose in poses.items():
        if ref in m.parts:
            for n, (net, xy) in pads(ref, pose).items():
                net_pads.setdefault(net, []).append((ref, xy))
    res = json.loads(Path(result_path).read_text())
    far = {}
    for x in res['feedback_beyond_5mm']['parts']:
        if x['distance_mm'] > LIMIT_MM and x['part'][0] in 'RC' and not x['part'].startswith('RV'):
            far.setdefault(x['part'], []).append(x)
    dec = set(meta['dec'])
    invnets = set()
    for amp, pins in meta['inv_pins'].items():
        if amp in poses:
            pa = pads(amp, poses[amp])
            invnets |= {pa[pn][0] for pn in pins if pn in pa}
    touched = set()

    def node(tgt):
        out = []
        for pd, net, ixy, amp, pn in tgt:
            mem = sorted({r2 for r2, xy in net_pads.get(net, []) if r2 != amp})
            near = sorted({r2 for r2, xy in net_pads.get(net, []) if r2 != amp and math.dist(xy, ixy) <= 5.0})
            face_b = poses[amp][3]
            occ5 = sorted(r2 for r2, v in poses.items() if r2 in m.parts and v[3] == face_b and r2 != amp
                          and math.dist(v[:2], ixy) <= 5.0)
            out.append({'amp_pin': f'{amp} pin {pn}', 'parts_on_net': len(mem), 'on_net_within_5mm': near,
                        'occupying_5mm_circle_same_face': [{'ref': r2, 'why_kept': ('M1 decoupling' if r2 in dec else
                                                            'locked' if r2 in locked else 'IC' if r2.startswith('U') else
                                                            'inverting-input net' if any(n in invnets for _, n, _ in m.parts[r2].pads)
                                                            else 'other function' if m.function_of(m.parts[r2]) != m.function_of(m.parts[amp])
                                                            else 'size differs or no fit')} for r2 in occ5]})
        return out

    def inside(r, R):
        return r[0] >= R[0] and r[1] >= R[1] and r[2] <= R[2] and r[3] <= R[3]
    moves = []
    for ref in sorted(far, key=lambda r: -max(e['distance_mm'] for e in far[r])):
        ents = far[ref]
        q = m.parts[ref]
        pose0 = poses[ref]
        face = 'B' if pose0[3] else 'F'
        fn = m.function_of(q)
        tgt = []
        for e in ents:
            net, ixy = pads(e['amp'], poses[e['amp']])[e['pin']]
            tgt.append((e['pad'], net, ixy, e['amp'], e['pin']))

        def dist(pose):
            pp = pads(ref, pose)
            return max(math.dist(pp[pd][1], ixy) for pd, _, ixy, _, _ in tgt)

        def other(pose):
            pp = pads(ref, pose)
            s = 0.0
            for n, (net, xy) in pp.items():
                if any(n == pd for pd, *_ in tgt) or not net or net in K.GROUND:
                    continue
                ds = [math.dist(xy, oxy) for r2, oxy in net_pads.get(net, []) if r2 != ref]
                s += min(ds) if ds else 0.0
            return s
        d0 = dist(pose0)
        row = {'ref': ref, 'function': fn, 'face': face, 'serves': [f'{a} pin {pn}' for _, _, _, a, pn in tgt],
               'before_mm': round(d0, 3), 'pose_before_board': P['poses'][ref]}
        R = rects.get((fn, face))
        if ref in locked:
            row.update(moved=False, reason='locked with its amplifier as fixed hardware (lock file); not moved')
            moves.append(row)
            continue
        if ref in dec:
            row.update(moved=False, reason='decoupling capacitor (M1); not moved')
            moves.append(row)
            continue
        if R is None:
            row.update(moved=False, reason=f'{fn} has no area on face {face}')
            moves.append(row)
            continue
        put(ref, pose0, -1)
        best = None
        cx, cy = tgt[0][2]
        for ang in (0.0, 90.0, 180.0, 270.0):
            for x in np.arange(cx - WINDOW_MM, cx + WINDOW_MM, STEP_MM):
                for y in np.arange(cy - WINDOW_MM, cy + WINDOW_MM, STEP_MM):
                    pose = (round(float(x), 2), round(float(y), 2), ang, pose0[3])
                    cr = q.world_rect(pose, 0.0)
                    if cr[0] < R[0] or cr[1] < R[1] or cr[2] > R[2] or cr[3] > R[3]:
                        continue
                    d = dist(pose)
                    if best is not None and d > best[0] + 2.0:
                        continue
                    if not free(face, q.world_rect(pose, K.GROW)):
                        continue
                    if any(not free('F' if face == 'B' else 'B', t) for t in q.th_rects(pose)):
                        continue
                    sc = d + 0.3 * other(pose)
                    if best is None or sc < best[1]:
                        best = (d, sc, pose)
        # a designer's swap: the far part trades places with a same-size passive of its own function nearer the pin
        # that is neither on an inverting-input net (M2) nor a decoupling capacitor (M1), nor locked
        swap = None
        dims = sorted([q.cy[2] - q.cy[0], q.cy[3] - q.cy[1]])
        for o in sorted(poses, key=lambda r: math.dist(poses[r][:2], (cx, cy))):
            if math.dist(poses[o][:2], (cx, cy)) > WINDOW_MM:
                break
            if o == ref or o not in m.parts or o in locked or o in dec or o in touched or o.startswith('U'):
                continue
            po = m.parts[o]
            opose = poses[o]
            if opose[3] != pose0[3] or m.function_of(po) != fn or sorted([po.cy[2] - po.cy[0], po.cy[3] - po.cy[1]]) != dims:
                continue
            if any(net in invnets for _, net, _ in po.pads):
                continue
            put(o, opose, -1)
            bq = None
            for ang in (0.0, 90.0, 180.0, 270.0):
                pq = (opose[0], opose[1], ang, pose0[3])
                if free(face, q.world_rect(pq, K.GROW)) and inside(q.world_rect(pq, 0.0), R):
                    d = dist(pq)
                    if bq is None or d < bq[0]:
                        bq = (d, pq)
            if bq is None or bq[0] >= (best[0] if best else d0) - GAIN_MM:
                put(o, opose, 1)
                continue
            put(ref, bq[1], 1)
            bo = None
            for ang in (opose[2], (opose[2] + 180) % 360, (opose[2] + 90) % 360, (opose[2] + 270) % 360):
                po_pose = (pose0[0], pose0[1], ang, pose0[3])
                if free(face, po.world_rect(po_pose, K.GROW)) and inside(po.world_rect(po_pose, 0.0), R):
                    bo = po_pose
                    break
            put(ref, bq[1], -1)
            put(o, opose, 1)
            if bo is None:
                continue
            if swap is None or bq[0] < swap[0]:
                swap = (bq[0], bq[1], o, opose, bo)
        use_swap = swap is not None and (best is None or swap[0] < best[0] - GAIN_MM)
        if (best is None or best[0] > d0 - GAIN_MM) and not use_swap:
            put(ref, pose0, 1)
            nearest_free = None if best is None else round(best[0], 3)
            amp_in = all(R[0] <= ixy[0] <= R[2] and R[1] <= ixy[1] <= R[3] for _, _, ixy, _, _ in tgt)
            gap = min(math.dist(ixy, (min(max(ixy[0], R[0]), R[2]), min(max(ixy[1], R[1]), R[3]))) for _, _, ixy, _, _ in tgt)
            row.update(moved=False, reason=('no free spot or swap partner in its own area nearer the pin than today' +
                                            ('' if amp_in else f'; the amplifier pin stands outside {fn} {face}, {gap:.1f} mm from its edge')),
                       nearest_free_in_area_mm=nearest_free, summing_node=node(tgt))
            moves.append(row)
            continue
        if use_swap:
            d, pose, o, opose, bo = swap
            put(o, opose, -1)
            put(o, bo, 1)
            poses[o] = bo
            touched.add(o)
            row['swapped_with'] = {'ref': o, 'pose_before_board': P['poses'][o],
                                   'pose_after_board': [round(bo[0] + K.TX, 4), round(bo[1] + K.TY, 4), bo[2], bo[3]]}
        else:
            d, pose = best[0], best[2]
        put(ref, pose, 1)
        poses[ref] = pose
        touched.add(ref)
        for r2 in [ref] + ([o] if use_swap else []):
            for net, lst in net_pads.items():
                net_pads[net] = [(r3, xy) for r3, xy in lst if r3 != r2]
            for n, (net, xy) in pads(r2, poses[r2]).items():
                net_pads.setdefault(net, []).append((r2, xy))
        row.update(moved=True, how='swap' if use_swap else 'free spot', after_mm=round(d, 3),
                   pose_after_board=[round(pose[0] + K.TX, 4), round(pose[1] + K.TY, 4), pose[2], pose[3]], met_5mm=d <= 5.0)
        moves.append(row)
    P['hand_moves_ds247_refs'] = sorted(touched)
    P['poses'] = {r: ([round(v[0] + K.TX, 4), round(v[1] + K.TY, 4), v[2], v[3]] if r in P['hand_moves_ds247_refs'] else P['poses'][r])
                  for r, v in poses.items()}
    (out / 'poses.json').write_text(json.dumps(P, indent=1) + '\n')
    for f in ('plan-draft.json', 'meta.json'):
        shutil.copy(run / f, out / f)
    (out / 'hand-moves.json').write_text(json.dumps({'rule': __doc__.split('Usage')[0].strip(), 'limit_mm': LIMIT_MM,
                                                     'moves': moves}, indent=1) + '\n')
    for r in moves:
        print(r['ref'], r['serves'], r['before_mm'], '->', r.get('after_mm'), r.get('reason', ''))


if __name__ == '__main__':
    main(*sys.argv[1:5])
