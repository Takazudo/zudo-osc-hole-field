"""K capacity census for S3, item 3: a rough fit test of the 357 S3 parts on K. Host python with shapely and numpy (the
study venv). Desk only; writes the seat list a scratch board is written from (kc_place.py).

Usage: kc_fit.py K_EXTRACT.json K_RULEAREAS.json S3_EXTRACT.json CENSUS.json OUT_SEATS.json   (repository root)
Free area per face: the K outline less every K courtyard on that face, every through-hole pad, every footprint keep-out
of that face, the 62 K-side link connector boxes (B.Cu) and the lengthened slots, plus the L08 slot and K connector box of the census's fewest-conflict candidate clear of the other links;
rasterised on the 0.125 mm placer grid (level 2's grid), a cell free when its centre is free, then grown by one cell
(conservative).
Seeds: each S3 block keeps its JR layout (relative positions and faces as on JR, ASSUMED) translated so its courtyard
centroid sits at the mean K connector centre of the links that carry its ties (the K side of its links; L08 at the
census candidate).
Seat search, after level 2 (nearest legal seat by displacement, then dy, then dx; no window, as JRD_NO_WINDOW): blocks
largest first, each block's parts from its seed centre outward (ties by reference); a part's seat is its courtyard's
bounding box on free cells not taken by an earlier seated part; when its face has no seat anywhere, the other face is
tried (counted apart). Level 2's guards (M1, M2 and M3 distances), fan-out reserves and pad-level clearance are NOT
applied here: this is a courtyard-area fit only (the scratch board's DRC checks pads). Unvalidated draft tooling.
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kc_census as KC  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
GRID = 0.125


def main(kx_p, kr_p, sx_p, cen_p, out_p):
    kx = json.loads(Path(kx_p).read_text())
    kr = json.loads(Path(kr_p).read_text())['rule_areas']
    sx = json.loads(Path(sx_p).read_text())
    cen = json.loads(Path(cen_p).read_text())
    plan = json.loads((ROOT / '.circuit-cache/jr-ways-out/s3m/plan.json').read_text())
    outline = KC.mp(kx['outline'])
    sl, _ = KC.slots_long()
    l8 = cen['l08_slot']['fewest_conflicts_clear_of_other_links']
    l8s = LineString(l8['slot_core']).buffer(0.75)
    l8k = box(*l8['k_connector_box'])
    th = unary_union([KC.mp(p['poly']) for fp in kx['footprints'] for p in fp['pads'] if p['th']])
    x0, y0, x1, y1 = outline.bounds
    nx, ny = int(math.ceil((x1 - x0) / GRID)), int(math.ceil((y1 - y0) / GRID))
    xs = x0 + (np.arange(nx) + 0.5) * GRID
    ys = y0 + (np.arange(ny) + 0.5) * GRID
    X, Y = np.meshgrid(xs, ys)
    occ = {}
    for f in 'FB':
        cy = unary_union([KC.mp(ps) for fp in kx['footprints'] for ff, ps in fp['cy'].items() if ff == f])
        keep = unary_union([KC.mp(r['poly']) for r in kr if r['footprints'] and f'{f}.Cu' in r['layers']])
        extra = [l8s] + ([l8k] + list(KC.k_connectors().values()) if f == 'B' else [])
        free = outline.difference(unary_union([cy, th, keep, *sl.values(), *extra]))
        shapely.prepare(free)
        ok = shapely.contains_xy(free, X, Y)
        o = ~ok
        g = o.copy()   # grow the occupied cells by one cell
        g[1:, :] |= o[:-1, :]; g[:-1, :] |= o[1:, :]; g[:, 1:] |= o[:, :-1]; g[:, :-1] |= o[:, 1:]
        occ[f] = g
    print('raster', nx, ny, {f: round(float((~occ[f]).sum()) * GRID * GRID, 1) for f in 'FB'})
    pat = re.compile(r'_([A-Z0-9]+)_JR\.kicad_sch$')
    parts = []
    for fp in sx['footprints']:
        cys = [KC.mp(ps) for ps in fp['cy'].values()]
        face = next(iter(fp['cy']), fp['face'])
        g = unary_union(cys) if cys else unary_union([KC.mp(p['poly']) for p in fp['pads']]).buffer(0.25)
        parts.append({'ref': fp['ref'], 'block': pat.search(fp['sheet']).group(1), 'face': face, 'bbox': g.bounds, 'area': g.area,
                      'has_courtyard': bool(cys)})
    # seeds: mean K connector centre of the links carrying the block's ties
    b0 = {s['link']: s for s in json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())['slots']}
    link_of = {ref: c['link'] for ref, c in plan['connectors'].items()}
    kcen = {ln: ((s['K_connector'][0] + s['K_connector'][2]) / 2 + 100, (s['K_connector'][1] + s['K_connector'][3]) / 2 + 50) for ln, s in b0.items()}
    kb = l8['k_connector_box']
    kcen[plan['new_link']] = ((kb[0] + kb[2]) / 2, (kb[1] + kb[3]) / 2)
    block_links = {}
    tie_src = {s_: lands for s_, lands in plan['tie_lands'].items()}
    for s_, lands in tie_src.items():
        blk = s_.split('/')[1]
        for la in lands:
            block_links.setdefault(blk, []).append(link_of[la.split('.')[0]])
    seeds = {b: (float(np.mean([kcen[l][0] for l in ls])), float(np.mean([kcen[l][1] for l in ls]))) for b, ls in block_links.items()}
    order = sorted({p['block'] for p in parts}, key=lambda b: -sum(p['area'] for p in parts if p['block'] == b))
    seats, rows = {}, []
    for b in order:
        ps = [p for p in parts if p['block'] == b]
        cxj = np.mean([(p['bbox'][0] + p['bbox'][2]) / 2 for p in ps])
        cyj = np.mean([(p['bbox'][1] + p['bbox'][3]) / 2 for p in ps])
        sx_, sy_ = seeds[b]
        for p in ps:
            p['target'] = ((p['bbox'][0] + p['bbox'][2]) / 2 - cxj + sx_, (p['bbox'][1] + p['bbox'][3]) / 2 - cyj + sy_)
        ps.sort(key=lambda p: (math.dist(p['target'], (sx_, sy_)), p['ref']))
        for p in ps:
            w = max(1, int(math.ceil((p['bbox'][2] - p['bbox'][0]) / GRID)))
            h = max(1, int(math.ceil((p['bbox'][3] - p['bbox'][1]) / GRID)))
            best = None
            for face in (p['face'], 'B' if p['face'] == 'F' else 'F'):
                o = occ[face].astype(np.int32)
                S = np.zeros((ny + 1, nx + 1), np.int32)
                S[1:, 1:] = o.cumsum(0).cumsum(1)
                win = S[h:, w:] - S[:-h, w:] - S[h:, :-w] + S[:-h, :-w]   # occupied cells in the window at each top-left
                jj, ii = np.nonzero(win == 0)
                if len(jj):
                    cx = x0 + (ii + w / 2) * GRID
                    cyy = y0 + (jj + h / 2) * GRID
                    dx, dy = cx - p['target'][0], cyy - p['target'][1]
                    d = np.hypot(dx, dy)
                    k = np.lexsort((np.abs(dx), np.abs(dy), np.round(d, 6)))[0]
                    best = (face, int(jj[k]), int(ii[k]), float(d[k]), float(cx[k]), float(cyy[k]))
                    break
            if best is None:
                rows.append({'ref': p['ref'], 'block': b, 'seated': False})
                continue
            face, j, i, d, cx, cyy = best
            occ[face][max(0, j - 1):j + h + 1, max(0, i - 1):i + w + 1] = True
            seats[p['ref']] = {'face': face, 'flipped': face != p['face'], 'bbox_centre': [round(cx, 4), round(cyy, 4)]}
            rows.append({'ref': p['ref'], 'block': b, 'seated': True, 'face': face, 'flipped': face != p['face'],
                         'displacement_mm': round(d, 3), 'seed': [round(p['target'][0], 3), round(p['target'][1], 3)]})
    seated = [r for r in rows if r['seated']]
    disp = sorted(r['displacement_mm'] for r in seated)
    per = {}
    for b in order:
        rr = [r for r in rows if r['block'] == b]
        dd = sorted(r['displacement_mm'] for r in rr if r['seated'])
        per[b] = {'parts': len(rr), 'seated': len(dd), 'flipped': sum(1 for r in rr if r.get('flipped')),
                  'seed': [round(seeds[b][0], 3), round(seeds[b][1], 3)], 'links': sorted(set(block_links[b])),
                  'displacement_median_mm': round(dd[len(dd) // 2], 2) if dd else None, 'displacement_max_mm': round(dd[-1], 2) if dd else None,
                  'over_10mm': sum(1 for x in dd if x > 10), 'over_25mm': sum(1 for x in dd if x > 25)}
    out = {'status': 'UNVALIDATED DRAFT; scratch fit test, not a placement', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'grid_mm': GRID, 'parts': len(rows), 'seated': len(seated), 'unseated': len(rows) - len(seated),
           'flipped': sum(1 for r in seated if r['flipped']), 'displacement_median_mm': disp[len(disp) // 2] if disp else None,
           'displacement_max_mm': disp[-1] if disp else None, 'over_10mm': sum(1 for x in disp if x > 10), 'over_25mm': sum(1 for x in disp if x > 25),
           'parts_without_courtyard': [p['ref'] for p in parts if not p['has_courtyard']],
           'per_block': per, 'seats': seats, 'rows': rows}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: out[k] for k in ('parts', 'seated', 'unseated', 'flipped', 'displacement_median_mm', 'displacement_max_mm', 'over_10mm', 'over_25mm', 'parts_without_courtyard')}))
    for b, v in per.items():
        print(b, v)


if __name__ == '__main__':
    main(*sys.argv[1:6])
