"""DS-270 per-board metrics: metrics_front.py (DS-269, unchanged) on the before and after extracts, with the pose
verification redone so that a part moved to the front face is predicted from its flipped local geometry
(extract_flipped.py), pads that share a number (paste and thermal sub-pads) matched as one set, and the face
changes listed. Host python.
Usage: metrics270.py BOARD BEFORE.json AFTER.json POSES.json FLIPPED.json OUT.json"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402
import metrics_front as M  # noqa: E402


def main(board, before_p, after_p, poses_p, flipped_p, out_p):
    M.main(board, before_p, after_p, poses_p, out_p)
    res = json.loads(Path(out_p).read_text())
    A = json.loads(Path(before_p).read_text())['footprints']
    B = {f['ref']: f for f in json.loads(Path(after_p).read_text())['footprints']}
    rec = json.loads(Path(poses_p).read_text())
    P, faces = rec['poses'], rec.get('faces', {})
    fl = json.loads(Path(flipped_p).read_text())['footprints']
    worst, bad = 0.0, []
    for f in A:
        r = f['ref']
        if r not in P:
            continue
        g = dict(f, pads=fl[r]['pads'], courtyard=fl[r]['courtyard'], back=False) if faces.get(r) == 'F' else f
        p = F.Part(g)
        x, y, a = P[r]
        pred = p.pads((x - F.OFFSET[0], y - F.OFFSET[1], a))
        got = {}
        for q in B[r]['pads']:
            got.setdefault(q['num'], []).append(tuple(q['wxy']))
        for n, _, xy in pred:
            w = (xy[0] + F.OFFSET[0], xy[1] + F.OFFSET[1])
            lst = got.get(n) or []
            if not lst:
                bad.append({'ref': r, 'pad': n, 'mm': None})
                continue
            j = min(range(len(lst)), key=lambda i: math.dist(w, lst[i]))  # pads sharing a number are interchangeable
            d = math.dist(w, lst.pop(j))
            worst = max(worst, d)
            if d > 0.01:
                bad.append({'ref': r, 'pad': n, 'mm': round(d, 4)})
    wrong_face = sorted(r for r in faces if B[r]['back'])
    res['pose_verify'] = {'moved': len(P), 'worst_mm': round(worst, 4), 'mismatches': len(bad), 'first': bad[:20],
                          'face_changes': sorted(faces), 'face_changes_not_on_the_front': wrong_face,
                          'pass': not bad and not wrong_face}
    res['rule'] += '\n  PV  (DS-270) a part moved to the front face is predicted from its flipped local geometry; pads sharing a number match as a set'
    F.write(out_p, res)
    print('pose_verify', res['pose_verify']['pass'], 'M1', res['M1']['before'], res['M1']['after'])


if __name__ == '__main__':
    main(*sys.argv[1:7])
