"""Run 2g (DS-264 (1)): hand site for U6101 (NOISE2, through-hole DIP-8) on the rear face inside N1's rear rectangle
[100, 10, 135.3, 96] (run 2f area plan), near panel (124, 26). The nearest pose on a 0.5 mm grid (angle 0, rear) whose
courtyard, grown by the placer's 0.175 mm, lies inside the rectangle and clears every reservation on both faces (a
hand-placed through-hole part reserves both faces, DS-264 (2)). The board is the run 2f setup without U6101
(KR_U6101_SEARCH). Writes u6101-run2g.json. Host python with numpy, repository root. Usage: u6101_site.py"""
import json
import math
import os
import sys
from pathlib import Path

os.environ.update(KR_RUN2G='1', KR_RUN2F='1', KR_RUN2E='1', KR_RUN2D='1', KR_RUN2C='1', KR_MOVE='H1', KR_U6101_SEARCH='1')
os.environ.pop('KR_HAND', None)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import k_rows as K  # noqa: E402

N1_RECT = [100.0, 10.0, 135.3, 96.0]   # DS-264: N1 rear rectangle of the run 2f area plan
TARGET = (124.0, 26.0)                 # DS-264: near panel (124, 26)
STEP = 0.5


def clear(a, r):
    x0, y0, x1, y1 = K.cells(r)
    if x0 < 0 or y0 < 0 or x1 > a.shape[1] or y1 > a.shape[0]:
        return False
    return not a[y0:y1, x0:x1].any()


def main():
    c = K.setup(K.ROOT / '.circuit-cache/mc04-k-replace/k-before.json', K.HERE / K.RESITE)
    u = c['m'].parts['U6101']
    base = c['base']
    pts = []
    n = 200
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            pts.append((math.hypot(i * STEP, j * STEP), i, j))
    pts.sort()
    found = None
    tried = 0
    for d, i, j in pts:
        x, y = TARGET[0] + i * STEP, TARGET[1] + j * STEP
        pose = (x, y, 0.0, True)
        r = u.world_rect(pose, K.GROW)
        if not (r[0] >= N1_RECT[0] and r[1] >= N1_RECT[1] and r[2] <= N1_RECT[2] and r[3] <= N1_RECT[3]):
            continue
        tried += 1
        if clear(base['B'], r) and clear(base['F'], r):
            found = (round(d, 3), x, y, r)
            break
    if found is None:
        raise SystemExit('STOP: no clear U6101 pose inside N1 rear')
    d, x, y, r = found
    rec = {'decision': 'DS-264 (1), (2)', 'ref': 'U6101', 'value': 'NOISE2 (DIP-8, through-hole)', 'pose': [x, y, 0.0, True],
           'face': 'B', 'search_rect': N1_RECT,
           'search_rect_note': ('N1 rear of the run 2f area plan, which the search used; the run 2g area plan gives N1 rear '
                                '[100, 10, 137.8, 96] (DS-266 record correction) and U6101 lies inside both'), 'target': list(TARGET), 'distance_from_target_mm': d, 'grid_mm': STEP,
           'courtyard_grown': [round(v, 3) for v in r], 'candidates_inside_rect_tested': tried,
           'rule': ('nearest pose to the target on a 0.5 mm grid, angle 0, rear; courtyard grown by 0.175 mm inside N1 rear and clear '
                    'of every reservation, locked part and fixing on both faces (run 2f setup without U6101); the courtyard is '
                    'reserved on both faces before the area plan; its block is placed by the tool beside it'),
           'previous_pose': [278.0, 24.5, 0.0, True], 'previous_note': 'DS-245 (1) pose inside M4A rear since DS-254 (review adee27cd, HIGH)'}
    (HERE / 'u6101-run2g.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec, indent=1))


if __name__ == '__main__':
    main()
