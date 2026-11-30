"""DS-246: incremental hand placement inside H2 (rear). Start with U219; whenever the round 3 overlap pass stops on
another H2 IC, give it a first-fit hand slot (whole cell free on the rear base and clear of earlier hand cells by
0.6/0.5 mm) and run again. Prints the KR_HAND string per iteration."""
import json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import k_rows as K
W_ = str(Path(__file__).resolve().parents[4])
C = f'{W_}/.circuit-cache/mc04-k-replace'
S = f'{W_}/scripts/stack/studies/mc04_k_replace'
OD = f'{C}/run2c/h2hand'
c = K.setup(f'{C}/k-before.json', K.HERE / K.RESITE)
m, base = c['m'], c['base']
plan = json.load(open(f'{C}/run2c/area-plan-r3.json'))
R = [a['rect'] for a in plan['functions'] if a['function'] == 'H2' and a['face'] == 'B'][0]
corner = sys.argv[1] if len(sys.argv) > 1 else 'x'   # scan order
def free(a, r):
    x0, y0, x1, y1 = K.cells(r)
    return not a[y0:y1, x0:x1].any()
def ok(r):
    return r[0] >= R[0] and r[1] >= R[1] and r[2] <= R[2] and r[3] <= R[3] and free(base['B'], r)
def slot(ref, taken):
    u = m.parts[ref]
    xs = np.arange(R[0], R[2], 0.5); ys = np.arange(R[1], R[3], 0.5)
    order = [(x, y) for x in xs for y in ys] if corner == 'x' else [(x, y) for y in ys for x in xs]
    for x, y in order:
        for ang in (0.0, 90.0):
            pose = (float(x), float(y), ang, True)
            e = K.ext_rect(u, pose)
            g = [e[0] - 0.3, e[1] - 0.25, e[2] + 0.3, e[3] + 0.25]
            if not ok(e) or any(not free(base['F'], t) for t in u.th_rects(pose)):
                continue
            if any(not (g[2] <= t[0] or g[0] >= t[2] or g[3] <= t[1] or g[1] >= t[3]) for t in taken):
                continue
            return pose, e
    return None, None
hand, taken, hist = {}, [], []
todo = ['U219']
for it in range(9):
    for ref in todo:
        pose, e = slot(ref, taken)
        if pose is None:
            print('NO SLOT', ref); json.dump({'no_slot': ref, 'hand': hand, 'hist': hist}, open(f'{OD}-{corner}.json', 'w'), indent=1); sys.exit(4)
        hand[ref] = pose; taken.append([e[0] - 0.3, e[1] - 0.25, e[2] + 0.3, e[3] + 0.25])
    kh = ';'.join(f'{r}:{p[0]},{p[1]},{p[2]}' for r, p in hand.items())
    od = f'{OD}-{corner}/it{it}'
    os.makedirs(od, exist_ok=True)
    env = dict(os.environ, KR_RUN2C='1', KR_MOVE='M5B', KR_OVERLAP='1', KR_HAND=kh, RESITE='link-resite-run2.json', PYTHONDONTWRITEBYTECODE='1')
    r = subprocess.run(['/home/user/venv312/bin/python', f'{S}/k_rows.py', '--run2', f'{C}/k-before.json', od, f'{C}/run2c/area-plan-r3.json'],
                       env=env, capture_output=True, text=True)
    st = json.load(open(f'{od}/stop.json')) if r.returncode == 3 else None
    fails = [i['ic'] for i in st.get('ics', [])] if st else []
    hist.append({'it': it, 'hand': kh, 'rc': r.returncode, 'stop': st and st.get('stop'), 'unplaced': fails})
    print(it, kh, r.returncode, st and st.get('stop'), fails, flush=True)
    if r.returncode == 0:
        break
    if r.returncode != 3 or not fails or any(i['function'] != 'H2' for i in st['ics']):
        break
    todo = fails
json.dump({'hand': hand, 'hist': hist, 'R': R}, open(f'{OD}-{corner}.json', 'w'), indent=1)
