"""Compare the native pad positions of the candidate (extract with world pads) with the placement model's
predicted pad positions at the same poses. Host Python. Usage: verify_poses.py BEFORE AFTER POSES OUT"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_rows as K  # noqa: E402


def main(before_path, after_path, poses_path, out_path):
    before = {f['ref']: f for f in json.loads(Path(before_path).read_text())['footprints']}
    after = {f['ref']: f for f in json.loads(Path(after_path).read_text())['footprints']}
    P = json.loads(Path(poses_path).read_text())
    flipped = set(P['flipped'])
    worst, bad, n = 0.0, [], 0
    for ref, pose in P['poses'].items():
        if ref not in after or ref not in before:
            continue
        p = K.Part(before[ref])
        p.flip = ref in flipped
        pred = {}
        for num, _, xy in p.world_pads(tuple(pose)):
            pred.setdefault(num, []).append(xy)
        got = {}
        for q in after[ref]['pads']:
            got.setdefault(q['num'], []).append(q['wxy'])
        for num, xs in got.items():
            for i, (gx, gy) in enumerate(xs):
                px, py = pred[num][i]
                d = math.hypot(gx - px, gy - py)
                n += 1
                worst = max(worst, d)
                if d > 0.01:
                    bad.append({'ref': ref, 'pad': num, 'native': [gx, gy], 'model': [round(px, 4), round(py, 4)], 'mm': round(d, 4)})
        if after[ref]['back'] != pose[3]:
            bad.append({'ref': ref, 'face': 'differs'})
    res = {'pads_compared': n, 'worst_mm': round(worst, 4), 'mismatches': len(bad), 'first': bad[:20], 'pass': not bad}
    Path(out_path).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'first'}))


if __name__ == '__main__':
    main(*sys.argv[1:5])
