"""JR pilot 3 branch figures (Planes and Figures rows): read only, the board is never saved. Oracle.

Usage: python3 s3_figures.py BOARD OUT.json   (through scripts/kicad/run.sh)
After an in-memory refill: filled-area islands of every copper zone per layer; signal tracks on In1/In4; vias; track
length by layer and by net class; segments under 0.20 mm. (Pilot 1's s3_mp.py step 6, the mounting pads to AGND, is
not needed: the pilot 2 base already has the 14 FH12 mounting pads on AGND.) Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402

MM = 1e6


def main(board_path, out_path):
    board = pcbnew.LoadBoard(str(board_path))
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise RuntimeError('zone refill failed')
    rec = {'board': str(board_path)}
    zones = []
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        for layer in z.GetLayerSet().Seq():
            polys = z.GetFilledPolysList(layer)
            isl = []
            for i in range(polys.OutlineCount()):
                o = polys.Outline(i)
                bb = o.BBox()
                isl.append({'area_mm2': round(abs(o.Area()) / MM / MM, 3),
                            'bbox_mm': [round(bb.GetLeft() / MM, 3), round(bb.GetTop() / MM, 3), round(bb.GetRight() / MM, 3), round(bb.GetBottom() / MM, 3)]})
            isl.sort(key=lambda x: -x['area_mm2'])
            zones.append({'name': z.GetZoneName(), 'net': z.GetNetname(), 'layer': board.GetLayerName(layer), 'islands': len(isl),
                          'largest_mm2': isl[0]['area_mm2'] if isl else 0.0, 'island_list': isl})
    rec['zones'] = zones
    by_layer, by_class, narrow, inner_signal = {}, {}, [], []
    vias = 0
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
            continue
        ln = t.GetLength() / MM
        lname = board.GetLayerName(t.GetLayer())
        by_layer[lname] = round(by_layer.get(lname, 0.0) + ln, 3)
        cls = t.GetNetClassName() if hasattr(t, 'GetNetClassName') else ''
        by_class[cls] = round(by_class.get(cls, 0.0) + ln, 3)
        if t.GetWidth() < pcbnew.FromMM(0.2):
            narrow.append(t.m_Uuid.AsString())
        if lname in S.roles({6: '6l', 8: '8l', 10: '10l'}[board.GetCopperLayerCount()])['PLANE_LAYERS']:
            inner_signal.append({'uuid': t.m_Uuid.AsString(), 'net': t.GetNetname(), 'layer': lname})
    rec['copper'] = {'vias': vias, 'track_length_mm_by_layer': dict(sorted(by_layer.items())), 'track_length_mm_by_class': dict(sorted(by_class.items())),
                     'segments_under_0_20_mm': narrow, 'tracks_on_In1_In4': inner_signal}
    Path(out_path).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'zones': [(z['name'].split(':')[-2], z['layer'], z['islands']) for z in zones], 'vias': vias,
                      'narrow': len(narrow), 'tracks_on_In1_In4': len(inner_signal)}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
