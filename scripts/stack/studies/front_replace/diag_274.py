"""DS-274 diagnostic: each function's rectangle sited alone on its face (no other rectangle taken), nearest its start
point, under the DS-274 fit rules (free over need >= 1.05, short side, usable cells). It reports, per face, the sum of
those rectangle areas against the face's grid and usable area, and the area covered by two or more of them: the
overlap that the plan must resolve by moving rectangles away from their start points.
Host python. Usage: diag_274.py BOARD EXTRACT.json RULE_AREAS.json OUT.json"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import common as C, screen as S, area_plan_274 as P
F = C.F
board, extract, ra_p = sys.argv[1:4]
d, parts, outline = F.load_board(extract)
fps = [f for f in d['footprints'] if f['ref']]
R = S.Raster(outline)
rear, front, rules = S.obstacles(board, d, fps, C.jload(ra_p)['rule_areas'])
usable = {'B': R.mask(rear + rules['B'])[1], 'F': R.mask(front + rules['F'])[1]}
groups = {}
for f in fps:
    if C.movable(f):
        groups.setdefault((f['fields'].get('Block') or '', 'B' if f['back'] else 'F'), []).append(f)
out = {}
for fc in 'BF':
    face = P.Face(usable[fc]); bii = P.integral(np.zeros_like(usable[fc]))
    cover = np.zeros(usable[fc].shape, int); rows = []
    for (blk, f_), fl in sorted(groups.items()):
        if f_ != fc: continue
        need = sum((lambda r: (r[2]-r[0])*(r[3]-r[1]))(C.rect_panel(f)) for f in fl) * C.NEED_FACTOR
        src = [f for f in fl if f['ref'].startswith('U')] or fl
        cs = [((C.rect_panel(f)[0]+C.rect_panel(f)[2])/2, (C.rect_panel(f)[1]+C.rect_panel(f)[3])/2) for f in src]
        st = (sum(c[0] for c in cs)/len(cs), sum(c[1] for c in cs)/len(cs))
        big = max(src, key=lambda f: (lambda r: (r[2]-r[0])*(r[3]-r[1]))(C.rect_panel(f))); br = C.rect_panel(big)
        ms = int(math.ceil(round((min(br[2]-br[0], br[3]-br[1]) + 2.0)/C.STEP, 9)))
        tgt = ((st[0]-R.x0)/C.STEP, (st[1]-R.y0)/C.STEP)
        c = P.candidates(int(math.ceil(need/C.STEP**2)), ms, tgt, face.ii_free, bii, face.H, face.W)
        rc, g, r = P.row_rect(c[0])
        cover[rc[1]:rc[3], rc[0]:rc[2]] += 1
        rows.append({'function': blk, 'offset_alone_mm': round(float(c[0][0]), 2), 'rect_mm2': round((rc[2]-rc[0])*(rc[3]-rc[1])*C.STEP**2, 1)})
    out['rear' if fc == 'B' else 'front'] = {'max_offset_alone_mm': max(x['offset_alone_mm'] for x in rows),
        'sum_rect_mm2': round(sum(x['rect_mm2'] for x in rows), 1), 'grid_mm2': round(cover.size*C.STEP**2, 1),
        'usable_mm2': round(usable[fc].sum()*C.STEP**2, 1),
        'cells_in_2plus_rects_mm2': round(float((cover >= 2).sum())*C.STEP**2, 1), 'rows': rows}
print(board, json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "rows"} for k, v in out.items()}))
C.write(sys.argv[4], {'board': board, 'rule': __doc__.split('Host python')[0].strip(), 'faces': out})
