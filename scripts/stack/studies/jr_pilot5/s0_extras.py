"""JR pilot 5 stage 0 extras (brief Revision 1, DS-315), oracle (KiCad python), read only. Recorded, not used for routing:

Usage: python3 s0_extras.py BASE_BOARD RULES.kicad_dru RELIEF_PINS_6L.json RELIEF_PINS_8L.json OUT.json
  1 the neck-down rule areas of the base board (removed in stage 1): outline, layers, and what the rule file lets a
    track inside one do (width and clearance), quoted from the rule file;
  2 the analysis's share-1.0 own-part pins (190 per branch, scripts/stack/studies/jr_relief_analysis at c01732d1): how
    many lie inside a neck-down area on their own face;
  3 the exposed pads: TMUX7412FRRPR pad 17 (footprint TI_RRP0016A) and every pad the footprint marks as a heat-sink pad
    (pad property) or names EP; rung d of class 6 uses this list.
Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

import pcbnew

MM = 1e6


def share1(path):
    d = json.loads(Path(path).read_text())
    return sorted(r['pin'] for r in d['pins'] if r['main_cause']['own_part'] and r['main_cause']['share'] == 1.0)


def main(board_p, dru_p, p6, p8, out_p):
    b = pcbnew.LoadBoard(board_p)
    dru = Path(dru_p).read_text()
    rules = [ln for ln in dru.splitlines() if 'neck-down' in ln or 'neckdown' in ln]
    areas = []
    for z in b.Zones():
        if not z.GetIsRuleArea() or 'neckdown' not in z.GetZoneName():
            continue
        o = z.Outline().Outline(0)
        pts = [(o.CPoint(k).x / MM, o.CPoint(k).y / MM) for k in range(o.PointCount())]
        areas.append({'name': z.GetZoneName(), 'uuid': z.m_Uuid.AsString(), 'layers': [b.GetLayerName(l) for l in z.GetLayerSet().Seq()],
                      'outline_mm': [[round(x, 4), round(y, 4)] for x, y in pts], 'zone': z})
    pads = {f'{fp.GetReference()}.{p.GetNumber()}': (fp, p) for fp in b.GetFootprints() for p in fp.Pads()}
    pins = {'6l': share1(p6), '8l': share1(p8)}
    inside = {}
    for br, names in pins.items():
        rows = []
        for n in names:
            fp, p = pads[n]
            hit = [a['name'] + ':' + a['uuid'][:8] for a in areas
                   if a['zone'].Outline().Contains(p.GetPosition()) and any(l in a['layers'] for l in [b.GetLayerName(x) for x in p.GetLayerSet().CuStack()])]
            rows.append({'pin': n, 'xy_mm': [round(p.GetPosition().x / MM, 4), round(p.GetPosition().y / MM, 4)], 'areas': hit})
        inside[br] = {'pins': len(names), 'inside_a_neckdown_area': sum(1 for r in rows if r['areas']), 'rows': rows}
    ep = []
    for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        lib = fp.GetFPID().GetLibItemName().wx_str()
        for p in fp.Pads():
            why = []
            if lib == 'TI_RRP0016A' and p.GetNumber() == '17':
                why.append('TMUX7412FRRPR pad 17 (footprint TI_RRP0016A)')
            if p.GetProperty() == pcbnew.PAD_PROP_HEATSINK:
                why.append('heat-sink pad property')
            if p.GetNumber().upper() == 'EP':
                why.append('pad named EP')
            if why:
                ep.append({'pad': f'{fp.GetReference()}.{p.GetNumber()}', 'footprint': lib, 'value': fp.GetValue(), 'net': p.GetNetname(),
                           'size_mm': [round(p.GetSize().x / MM, 4), round(p.GetSize().y / MM, 4)], 'why': why})
    for a in areas:
        a.pop('zone')
    res = {'neckdown_areas': {'count': len(areas), 'rules_quoted': rules,
                              'would_allow': 'inside an area: any track may be 0.15 mm wide (rule "neck-down track width"); Default-to-Default '
                                             'clearance 0.15 mm (rule "neck-down clearance"); Rails and AGND keep their net-class clearance '
                                             '(0.25 mm), as the rule file comment says. Removed in stage 1 (pilot 2 preparation); recorded only.',
                              'areas': areas},
           'share1_pins_in_neckdown_areas': inside,
           'exposed_pads': {'count': len(ep), 'by_reason': {r: sum(r in e['why'] for e in ep) for r in sorted({w for e in ep for w in e['why']})},
                            'values': sorted({e['value'] for e in ep}), 'pads': ep}}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print('neckdown areas', len(areas), 'share-1.0 pins inside', {k: v['inside_a_neckdown_area'] for k, v in inside.items()},
          'exposed pads', len(ep), res['exposed_pads']['values'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
