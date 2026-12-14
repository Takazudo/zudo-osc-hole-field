"""Addendum 11 T5 (DS-404 (4)): overlap of the P collar keep-outs and the courtyards of the four P parts the CI DRC
reports as items_not_allowed. Usage (repository root, WORK = a dir holding x.json (k_extract.py) and z.json
(dump_zones.py) of boards/osc-control/osc-control-layout.kicad_pcb): python collar_overlap.py WORK > OUT.json
Nothing moves; the rows go to T6. Scratch study; unvalidated draft.
"""
import json, sys
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
W = sys.argv[1]
z = json.load(open(W + '/z.json')); x = json.load(open(W + '/x.json'))
f = {q['ref']: q for q in x['footprints']}
cases = [('J702501', 'COLLAR-P-OPT-17', 'B.Cu'), ('J703001', 'COLLAR-P-SLV-L2', 'B.Cu'),
         ('J703201', 'COLLAR-P-SLV-L2', 'B.Cu'), ('SW607', 'COLLAR-P-SLV-L1', 'F.Cu')]
out = []
for ref, zn, l in cases:
    zz = [a for a in z if a['name'].endswith(zn + ':' + l)][0]
    zp = Polygon(zz['pts'])
    cy = unary_union([Polygon(p['outer'], p['holes']) for p in f[ref]['courtyard'][l[0]]])
    i = cy.intersection(zp)
    b = i.bounds if not i.is_empty else None
    out.append({'part': ref, 'face': l, 'zone': zn, 'side': f[ref]['side'], 'xy': f[ref]['xy'],
                'overlap_mm': [round(b[2] - b[0], 4), round(b[3] - b[1], 4)] if b else None,
                'area_mm2': round(i.area, 4), 'courtyard_bounds': [round(v, 4) for v in cy.bounds],
                'zone_bounds': [round(v, 4) for v in zp.bounds]})
print(json.dumps(out, indent=1))
