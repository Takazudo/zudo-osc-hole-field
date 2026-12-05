"""Run 2f area step (DS-262), before placement: one re-balance pass of the run 2e hand layout.

Allowed (DS-262): on each face the row 1 lower edge moves down by at most 8.0 mm and the lower rows pay (the row 2 /
row 3 edge may follow); band splits may be re-weighted. Kept: every hand decision (N1, H1, the F-upper column
weights), the cut-out, PE-J67, every K link site and slot, SLV-U1, K-SUP-1 and the reserve (the K reservation raster
is the run 2e one). Each variant is drafted as the run 2c driver drafts round 1 (prune, then the short-side fix) with
the recorded H1 face move, and scored by its free/need ratios. The chosen layout is written to
area-plan-run2f-layout.json and the search to run2f-area-step.json.
Goal (DS-262): every function at least 1.00 of need (need + 5 % where the face allows); none at or above 1.00 in
run 2e falls below 1.00. STOP (DS-256): a face above 0.97 at the area step.
Host python with numpy/scipy, repository root. Usage: step_2f_area.py WORK_DIR"""
import copy
import itertools
import json
import os
import sys
from pathlib import Path

os.environ['KR_RUN2E'] = '1'
os.environ['KR_RUN2D'] = '1'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run2c as R  # noqa: E402

MAX_DROP = 8.0          # DS-262
FILL_STOP = 0.97        # DS-256
BASE = HERE / 'area-plan-run2e-layout.json'
RUN2E_PLAN = HERE / 'area-plan-run2e-r3.json'
ROW1 = {'F': ('F-row1-left', 'F-row1'), 'B': ('B-row1-left', 'B-row1')}
ROW2 = {'F': 'F-row2', 'B': 'B-row2'}
ROW3 = {'F': ('F-row3',), 'B': ('B-row3',)}
CORNER = {'F': 'F-corner', 'B': None}   # F-corner hangs from the row 2 lower edge


# the F-corner band hangs from the front row 2 lower edge, so on the front the two edges move together in small steps
GRID = {'F': [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0), (2.5, 2.5), (3.0, 3.0), (4.0, 4.0), (8.0, 0.0), (8.0, 8.0)],
        'B': list(itertools.product((0.0, 4.0, 8.0), (0.0, 4.0, 8.0, 12.0)))}


def band(lay, face, name):
    return next(b for b in lay['faces'][face] if b['name'] == name)


def variant(base, face, d1, d2):
    """Row 1 lower edge down by d1 (<= 8 mm); the row 2 / row 3 edge down by d2."""
    lay = copy.deepcopy(base)
    e1 = band(lay, face, ROW1[face][0])['band'][3]
    e2 = band(lay, face, ROW2[face])['band'][3]
    for n in ROW1[face]:
        band(lay, face, n)['band'][3] = e1 + d1
    r2 = band(lay, face, ROW2[face])['band']
    r2[1], r2[3] = e1 + d1, e2 + d2
    for n in ROW3[face]:
        band(lay, face, n)['band'][1] = e2 + d2
    if CORNER[face]:
        band(lay, face, CORNER[face])['band'][1] = e2 + d2
    return lay


def evaluate(lay, inp, inp_path, work, tag):
    L = copy.deepcopy(lay)
    R.prune_and_add(L, inp, [])
    plan = R.fix_short_sides(L, inp_path, work, tag, [], [])
    rows = {(a['function'], a['face']): a['free_over_need'] for a in plan['functions']}
    fill = {}
    for f in 'FB':
        nb = sum(a['need_mm2'] for a in plan['functions'] if a['face'] == f)
        uf = sum(a['free_mm2'] for a in plan['functions'] if a['face'] == f)
        fill[f] = round(nb / uf, 4)
    return rows, fill, plan.get('problems', [])


def score(rows, ref, face):
    r = {k: v for k, v in rows.items() if k[1] == face}
    broke = sorted(f'{k[0]} {k[1]}' for k, v in r.items() if ref.get(k, 0) >= 1.0 and v < 1.0)
    below = sorted(f'{k[0]} {k[1]}' for k, v in r.items() if v < 1.0)
    return (len(broke), -min(r.values()), len(below)), broke, below


def main(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    base = json.loads(BASE.read_text())
    moves = list(base['hand_face_moves']['moves'])
    inp = R.inputs(moves, work / 'map-1')
    inp_path = work / 'map-1' / 'plan-inputs.json'
    ref_rows, ref_fill, _ = evaluate(base, inp, inp_path, work, 'run2e')
    tried = []
    best = {}
    for face in 'FB':
        for d1, d2 in GRID[face]:
            lay = variant(base, face, d1, d2)
            rows, fill, probs = evaluate(lay, inp, inp_path, work, f'{face}-{d1:g}-{d2:g}')
            sc, broke, below = score(rows, ref_rows, face)
            row = {'face': face, 'row1_drop_mm': d1, 'row2_drop_mm': d2, 'fill': fill[face], 'min_ratio': -sc[1],
                   'below_1': below, 'fell_below_1': broke, 'problems': [p for p in probs if p.split()[1] == face],
                   'ratios': {k[0]: v for k, v in sorted(rows.items()) if k[1] == face}}
            tried.append(row)
            print(json.dumps({k: row[k] for k in ('face', 'row1_drop_mm', 'row2_drop_mm', 'fill', 'min_ratio', 'below_1', 'fell_below_1')}), flush=True)
            key = (sc, d1, d2)
            if face not in best or key < best[face][0]:
                best[face] = (key, d1, d2)
    lay = copy.deepcopy(base)
    for face in 'FB':
        _, d1, d2 = best[face]
        lay = variant(lay, face, d1, d2)
    rows, fill, probs = evaluate(lay, inp, inp_path, work, 'chosen')
    lay['note_run2f'] = ('DS-262 re-balance pass: row 1 lower edge down by %g mm on the front and %g mm on the rear (at most 8.0); the '
                         'row 2 / row 3 edge down by %g mm (F) and %g mm (B); every hand decision, the cut-out, PE-J67, link sites, '
                         'fixings and reserve as run 2e' % (best['F'][1], best['B'][1], best['F'][2], best['B'][2]))
    lay['run2f_band_changes'] = [{'band': b['name'], 'from': ob['band'], 'to': b['band']} for f in 'FB'
                                 for b, ob in zip(lay['faces'][f], base['faces'][f]) if b['band'] != ob['band']]
    stop = [f for f in 'FB' if fill[f] > FILL_STOP]
    res = {'status': 'RUN 2F AREA STEP (DS-262), before placement; unvalidated draft; nothing adopted',
           'rule': 'DS-262: row 1 lower edge down by at most 8.0 mm per face, lower rows pay; splits may be re-weighted; '
                   'every function at least 1.00 of need; none at or above 1.00 in run 2e below 1.00 after',
           'scoring': 'per face, fewest functions falling below 1.00 (DS-262 hard rule), then the highest minimum ratio, then fewest below 1.00; '
                      'ratios are the draft (round 1) free/need of draft_plan2.py with the H1 move',
           'run2e_ratios': {f'{k[0]} {k[1]}': v for k, v in sorted(ref_rows.items())}, 'run2e_fill': ref_fill,
           'tried': tried, 'chosen': {f: {'row1_drop_mm': best[f][1], 'row2_drop_mm': best[f][2]} for f in 'FB'},
           'chosen_ratios': {f'{k[0]} {k[1]}': v for k, v in sorted(rows.items())}, 'chosen_fill': fill, 'problems': probs,
           'below_1_after': sorted(f'{k[0]} {k[1]}' for k, v in rows.items() if v < 1.0),
           'fell_below_1': sorted(f'{k[0]} {k[1]}' for k, v in rows.items() if ref_rows.get(k, 0) >= 1.0 and v < 1.0),
           'stop': {'faces': stop, 'reason': 'a face above 0.97 at the area step (DS-256)'} if stop else None}
    (HERE / 'area-plan-run2f-layout.json').write_text(json.dumps(lay, indent=1) + '\n')
    (HERE / 'run2f-area-step.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('chosen', 'chosen_fill', 'below_1_after', 'fell_below_1', 'stop')}, indent=1))
    if stop:
        raise SystemExit('STOP: a face above 0.97')


if __name__ == '__main__':
    main(sys.argv[1])
