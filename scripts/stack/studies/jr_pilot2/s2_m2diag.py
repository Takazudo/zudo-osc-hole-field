"""JR pilot 2 stage 2 STOP diagnostic for open inverting nodes (M2). Host python, read only.

Usage: s2_m2diag.py DUMP_AFTER_M2.json REC_M2.json OUT.json
For every pad of an incomplete node that rung 1 to 3 left open, scripts/pcbgen/grid_router.py (unchanged) is asked for any
path from the pad to the inverting-input pin on F.Cu, In2.Cu, In3.Cu and B.Cu with any number of vias (0.2 mm track,
0.21 mm clearance, 0.6 mm vias, 40 mm window, 6,000,000 expansions), with the rail tracks as plan-view keep-outs outside
the rail pads' own area grown by 0.25 mm. A path with more than two vias or two inner layers is outside rung 3.
Diagnostic only; nothing is placed.
"""
import json, sys, copy, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import s2_route as R
d = json.load(open(sys.argv[1]))
rec = json.load(open(sys.argv[2]))
pads = {(p['ref'], p['pad']): p for p in d['pads']}
out = []
for n in rec['nodes']:
    if n['complete']:
        continue
    a, pn = n['amp_pin'].split('.')
    pin = pads[(a, pn)]
    for x in n['pads']:
        if x.get('ok') is not False:
            continue
        r_, p_ = x['pad'].split('.')
        pad = pads[(r_, p_)]
        res_ = {'node': n['amp_pin'], 'pad': x['pad'], 'distance_mm': x['distance_mm']}
        for mode in ('with rail plan keep-out',):
            dd = copy.deepcopy(d)
            if mode.startswith('with'):
                from shapely.geometry import LineString as LS
                R.add_plan_keepouts(dd, [LS([t['a'], t['b']]).buffer(t['width'] / 2, quad_segs=4) for t in dd['tracks'] if t['net'] in R.RAILS], 'rail track')
            diag = []
            kw = dict(R.COMMON); kw.update(window_mm=40.0, max_expansions=6_000_000)
            pnn = f"{n['net']}#diag"
            for k in ('pads', 'tracks', 'vias'):
                for it in dd[k]:
                    if it['uuid'] in (pad['uuid'], pin['uuid']):
                        it['net'] = pnn
            dd['islands'] = {pnn: [[pad['uuid']], [pin['uuid']]]}
            res, _ = R.GR.route(dd, nets=[pnn], clearance=0.21, signal_width=0.2, rail_width=0.2, via_diameter=0.6, signal_via_diameter=0.6,
                                allowed_layers=['F.Cu', 'In2.Cu', 'In3.Cu', 'B.Cu'], grow=R.GROW, log=lambda m: None, diagnostics=diag, **kw)
            ok = bool(res) and all(r['path'] for r in res)
            res_[mode] = {'connected': ok, 'vias': (len({(round(a_[1]), round(a_[2])) for r in res for a_, b_ in zip(r['path'], r['path'][1:]) if a_[0] != b_[0]}) if ok else None), 'layers': (sorted({s[0] for r in res for s in r['path']}) if ok else None), 'reason': [q.get('reason') for q in diag[:2]]}
        print(json.dumps(res_), flush=True)
        out.append(res_)
json.dump(out, open(sys.argv[3], 'w'), indent=1)
