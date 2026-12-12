"""First area plan (brief Revision 3, "Method", "First area plan") for JL or JR, drafted from today's layout, for the
design authority's check before round 1. No part is placed.

A function is the footprint's Block field. Every movable SMD part keeps its face of today (the plan is drafted from
today's layout). For each function and face, the rectangle starts where the function's ICs on that face stand today
(their courtyard centroid; with no IC on that face, the centroid of its parts there) and is sized to the need: the
courtyard box areas times 1.05, counted over usable cells only (the step 0 screen's usable area). Rectangles are
taken largest need first, each the smallest-waste rectangle whose centre is nearest its start point, with a 2.0 mm
channel to every rectangle already taken on that face (DS-245: 3 mm aim, 2 mm minimum); a function that finds no
such rectangle is searched again on a finer grid with more growth, then with a 1.0 mm channel, which is named as a
narrowed channel. This is the K plan_rect
method (DS-245 (3)); siting near the jacks served and jack-side rows are round-1 work. Parts without a Block and
INTERFACES parts are counted and named (none is movable on JL or JR).
Host python. Usage: area_plan.py BOARD EXTRACT.json RULE_AREAS.json OUT.json MASK_PREFIX"""
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import screen as S  # noqa: E402

F = C.F
CHANNEL = 2.0
# first try: 2.0 mm channel, coarse search; then a fine search with more growth; then a 1.0 mm channel, reported
ATTEMPTS = ((CHANNEL, 4, (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)),
            (CHANNEL, 1, (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)),
            (1.0, 1, (1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)))


def integral(a):
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.int64)
    s[1:, 1:] = np.cumsum(np.cumsum(a, axis=0, dtype=np.int64), axis=1)
    return s


def plan_rect(need_cells, target, free, taken, step=4, growths=(1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)):
    """(cost, [i0, j0, i1, j1], growth, ratio) or None. free/taken: bool [j, i]."""
    H, W = free.shape
    fi, ti = integral(free), integral(taken)
    best = None
    for g in growths:
        for r in (1.0, 0.67, 1.5, 0.5, 2.0, 0.33, 3.0):
            w = int(math.ceil(math.sqrt(need_cells * g * r)))
            h = int(math.ceil(need_cells * g / max(w, 1)))
            if w < 8 or h < 8 or w >= W or h >= H:
                continue
            ys = np.arange(0, H - h + 1, step)
            xs = np.arange(0, W - w + 1, step)
            Y, X = np.meshgrid(ys, xs, indexing='ij')
            fa = fi[Y + h, X + w] - fi[Y, X + w] - fi[Y + h, X] + fi[Y, X]
            tk = ti[Y + h, X + w] - ti[Y, X + w] - ti[Y + h, X] + ti[Y, X]
            ok = (fa >= need_cells) & (tk == 0)
            if not ok.any():
                continue
            d = np.hypot(X + w / 2 - target[0], Y + h / 2 - target[1]) * C.STEP + 25.0 * (g - 1.0)
            d = np.where(ok, d, np.inf)
            k = np.unravel_index(np.argmin(d), d.shape)
            cand = (round(float(d[k]), 6), [int(X[k]), int(Y[k]), int(X[k]) + w, int(Y[k]) + h], g, r)
            if best is None or cand[0] < best[0]:
                best = cand
        if best is not None and best[2] == g:
            break
    return best


def main(board, extract, rule_areas_p, out, mask_prefix):
    d, parts, outline = F.load_board(extract)
    fps = [f for f in d['footprints'] if f['ref']]
    ra = C.jload(rule_areas_p)['rule_areas']
    R = S.Raster(outline)
    rear, front, rules = S.obstacles(board, d, fps, ra)
    usable = {'B': R.mask(rear + rules['B'])[1], 'F': R.mask(front + rules['F'])[1]}
    mov = [f for f in fps if C.movable(f)]
    groups = {}
    for f in mov:
        blk = f['fields'].get('Block') or ''
        groups.setdefault((blk, 'B' if f['back'] else 'F'), []).append(f)
    no_block = sorted(f['ref'] for f in mov if not f['fields'].get('Block'))
    interfaces = sorted(f['ref'] for f in mov if (f['fields'].get('Block') or '').startswith('INTERFACES'))
    face_need = {'B': 0.0, 'F': 0.0}
    rows = []
    for (blk, face), fl in groups.items():
        rects = [C.rect_panel(f) for f in fl]
        need = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects) * C.NEED_FACTOR
        face_need[face] += need
        ics = [f for f in fl if f['ref'].startswith('U')]
        src = ics or fl
        cs = [((C.rect_panel(f)[0] + C.rect_panel(f)[2]) / 2, (C.rect_panel(f)[1] + C.rect_panel(f)[3]) / 2) for f in src]
        start = (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs))
        rows.append({'function': blk, 'face': 'rear' if face == 'B' else 'front', 'parts': len(fl), 'ics': sorted(f['ref'] for f in ics),
                     'need_mm2': round(need, 2), 'start_xy': [round(start[0], 3), round(start[1], 3)],
                     'start_from': 'IC courtyard centroid' if ics else 'part courtyard centroid (no IC on this face)'})
    rows.sort(key=lambda x: (-x['need_mm2'], x['function'], x['face']))
    taken = {'B': np.zeros_like(usable['B']), 'F': np.zeros_like(usable['F'])}
    unplanned = []
    for row in rows:
        fc = 'B' if row['face'] == 'rear' else 'F'
        tgt = ((row['start_xy'][0] - R.x0) / C.STEP, (row['start_xy'][1] - R.y0) / C.STEP)
        need_cells = int(math.ceil(row['need_mm2'] / (C.STEP * C.STEP)))
        b = None
        for chan, step, gs in ATTEMPTS:
            c_ = int(round(chan / C.STEP))
            blocked = (ndimage.binary_dilation(taken[fc], structure=np.ones((2 * c_ + 1, 2 * c_ + 1), dtype=bool))
                       if taken[fc].any() and c_ else taken[fc])
            b = plan_rect(need_cells, tgt, usable[fc], blocked, step, gs)
            if b is not None:
                row['channel_mm'] = chan
                if chan < CHANNEL:
                    row['narrowed_channel'] = True
                break
        if b is None:
            row['rect'] = None
            unplanned.append(f"{row['function']} ({row['face']})")
            continue
        i0, j0, i1, j1 = b[1]
        taken[fc][j0:j1, i0:i1] = True
        rect = [round(R.x0 + i0 * C.STEP, 3), round(R.y0 + j0 * C.STEP, 3), round(R.x0 + i1 * C.STEP, 3), round(R.y0 + j1 * C.STEP, 3)]
        usable_in = float(usable[fc][j0:j1, i0:i1].sum()) * C.STEP * C.STEP
        row.update({'rect': rect, 'rect_mm2': round((rect[2] - rect[0]) * (rect[3] - rect[1]), 2), 'usable_in_rect_mm2': round(usable_in, 2),
                    'centre_offset_from_start_mm': round(math.dist(((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2), row['start_xy']), 3),
                    'growth': b[2], 'aspect': b[3]})
    U = {k: R.area(v) for k, v in usable.items()}
    res = {'board': board, 'brief': C.BRIEF, 'rule': __doc__.split('Host python')[0].strip(), 'status': 'DRAFT for the design authority; not a placement',
           'channel_mm': CHANNEL, 'grid_mm': C.STEP, 'grid_origin_panel': [R.x0, R.y0], 'grid_cells': [R.nx, R.ny],
           'functions': sorted({r['function'] for r in rows}), 'parts_without_block': no_block, 'interfaces_parts_movable': interfaces,
           'face_today': {'rear': {'need_mm2': round(face_need['B'], 1), 'usable_mm2': round(U['B'], 1), 'fill': round(face_need['B'] / U['B'], 4)},
                          'front': {'need_mm2': round(face_need['F'], 1), 'usable_mm2': round(U['F'], 1), 'fill': round(face_need['F'] / U['F'], 4)}},
           'unplanned': unplanned, 'rectangles': rows}
    C.write(out, res)
    S._png(mask_prefix + '-rear.png', (usable['B'],))
    S._png(mask_prefix + '-front.png', (usable['F'],))
    print(board, 'functions', len(res['functions']), 'rects', len(rows), 'unplanned', unplanned, res['face_today'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
