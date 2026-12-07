"""JR ways out (DS-343, brief Addendum 1) stage 3, step 1: the site of the added 40-way connector J702001. Host python
with shapely (the study venv).

Usage: s3m_site.py SITE_INPUT.json OUT_SITE.json   (repository root; the input from s3m_make.py remove)
Rule: J702001 is a copy of J701301 (FH12-40S-0.5SH, B.Cu, the same orientation as the seven links), translated only. A
site on the 0.25 mm grid is legal when its B.CrtYd lies inside the board outline, its B.Cu pads lie at least 0.5 mm inside
the outline (the edge clearance the class scripts use, 0.51 mm, rounded down), its courtyard overlaps no other B.CrtYd,
its pads (bounding boxes grown by 0.25 mm) touch no other footprint's B.Cu pad, no other footprint's B.Cu pad (through-hole
pads included, as bounding boxes) touches its courtyard, and its courtyard touches no rule area
on B.Cu that disallows footprints or pads. Among legal sites the chosen one has the smallest sum of centre distances from
each tie land to the hardware pad its net reaches (the eight LED nets of the added link); ties by y, then x. The site is
on the S3-removed board before re-placement; the K side and its slot are listed, not placed. Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

GRID = 0.25
EDGE = 0.5
PAD_GROW = 0.25


def poly(rings):
    ps = [Polygon(r).buffer(0) for r in rings if len(r) >= 3]
    return unary_union(ps) if ps else None


def main(in_p, out_p):
    s = json.loads(Path(in_p).read_text())
    outline = poly(s['outline'])
    inner = outline.buffer(-EDGE)
    o = s['obstacles']
    cys = [Polygon(c['poly']).buffer(0) for c in o['courtyards'] if len(c['poly']) >= 3]
    pads = [box(*p['bbox']) for p in o['pads']]
    ras = [poly(r['poly']) for r in o['rule_areas'] if r['footprints'] or r['pads']]
    t_cy, t_tree, p_tree, r_tree = None, STRtree(cys), STRtree(pads), STRtree([r for r in ras if r is not None])
    tpl = s['template']
    tx, ty = tpl['xy']
    cy0 = poly(tpl['cy'])
    pads0 = [box(*p['bbox']) for p in tpl['pads']]
    land_of = {}
    for t in s['targets']:
        num = next(p for p, n in s['new_lands'].items() if n == t['net'])
        land_of[t['pad']] = (num, [tpl['lands'][num][0] - tx, tpl['lands'][num][1] - ty], t['xy'])
    minx, miny, maxx, maxy = outline.bounds
    cand = []
    pin = prep(outline)
    pinner = prep(inner)
    from shapely import affinity
    nx, ny = int((maxx - minx) / GRID), int((maxy - miny) / GRID)
    checked = 0
    for i in range(nx + 1):
        x = round(round((minx + i * GRID) / GRID) * GRID, 4)
        for j in range(ny + 1):
            y = round(round((miny + j * GRID) / GRID) * GRID, 4)
            dx, dy = x - tx, y - ty
            cost = sum(math.dist([x + l[0], y + l[1]], hw) for _, l, hw in land_of.values())
            cand.append((cost, y, x, dx, dy))
    cand.sort()
    chosen = None
    rejects = {'outline': 0, 'edge': 0, 'courtyard': 0, 'pad': 0, 'pad inside courtyard': 0, 'rule area': 0}
    for cost, y, x, dx, dy in cand:
        checked += 1
        cy = affinity.translate(cy0, dx, dy)
        if not pin.contains(cy):
            rejects['outline'] += 1
            continue
        pg = [affinity.translate(p, dx, dy) for p in pads0]
        if not all(pinner.contains(p) for p in pg):
            rejects['edge'] += 1
            continue
        if any(cys[k].intersection(cy).area > 1e-6 for k in t_tree.query(cy)):
            rejects['courtyard'] += 1
            continue
        if any(pads[k].intersects(p.buffer(PAD_GROW, join_style=2)) for p in pg for k in p_tree.query(p.buffer(PAD_GROW, join_style=2))):
            rejects['pad'] += 1
            continue
        if any(pads[k].intersects(cy) for k in p_tree.query(cy)):
            rejects['pad inside courtyard'] += 1
            continue
        rl = [r for r in ras if r is not None]
        if any(rl[k].intersects(cy) for k in r_tree.query(cy)):
            rejects['rule area'] += 1
            continue
        chosen = (cost, x, y)
        break
    if chosen is None:
        rec = {'site': None, 'stop': True, 'reason': 'no legal site on the board', 'rejects': rejects}
    else:
        cost, x, y = chosen
        lands = {hw: {'land': num, 'land_xy': [round(x + l[0], 4), round(y + l[1], 4)], 'pad_xy': p,
                      'distance_mm': round(math.dist([x + l[0], y + l[1]], p), 3)} for hw, (num, l, p) in land_of.items()}
        rec = {'status': 'UNVALIDATED DRAFT; scratch study site, not a proposal',
               'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
               'ref': 'J702001', 'copy_of': 'J701301', 'layer': tpl['layer'], 'rot_deg': tpl['rot'], 'xy': [x, y],
               'offset_from_J701301_mm': [round(x - tx, 4), round(y - ty, 4)],
               'reason': f'the legal site nearest the eight LED pads its ties reach: sum of land-to-pad distances {round(cost, 3)} mm '
                         f'(the most distant land {max(v["distance_mm"] for v in lands.values())} mm)',
               'tie_lands': lands, 'sites_checked_in_cost_order': checked, 'rejects_before_the_site': rejects,
               'k_side': 'NOT PLACED: the mating K connector and its slot are listed, not placed (Addendum 1)', 'stop': False}
    Path(out_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec.get(k) for k in ('xy', 'reason', 'rejects_before_the_site', 'stop')}))
    sys.exit(1 if rec['stop'] else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
