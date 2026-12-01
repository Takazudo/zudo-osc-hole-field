"""JR pilot stage 3 steps 6 and 7: FH12 mounting pads to AGND, final refill, plane and copper figures. Oracle.

Usage: python3 s3_mp.py BOARD OUT.json   (through scripts/kicad/run.sh; board under .circuit-cache/jr-pilot-*/)
  6 the 14 FH12 mounting pads (J7xxxxx MP1/MP2) take AGND; after a refill each pad is checked for a connection to
    other AGND copper (the B.Cu AGND surface fill or a track/via). A pad still unconnected gets one AGND via
    (0.7/0.3 mm, the Ground class) at its centre, to the In1 plane, and the board is refilled again. The native DRC
    that follows decides whether such a via is legal; a pad that stays unconnected is listed.
  7 final refill and save; filled-area islands of every copper zone per layer; signal tracks on In1/In4; track
    length by layer and net class; segments under 0.20 mm.
Footprint poses are compared before and after; nothing else is moved. Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
MM = 1e6


def poses(board):
    return {fp.GetReference(): (fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, fp.GetLayer(),
                                fp.GetOrientationDegrees(), fp.IsLocked()) for fp in board.GetFootprints()}


def connected(board, pad):
    conn = board.GetConnectivity()
    conn.RecalculateRatsnest()
    return [m.GetClass() for m in conn.GetConnectedItems(pad) if m.m_Uuid.AsString() != pad.m_Uuid.AsString()]


def refill(board):
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise RuntimeError('zone refill failed')
    board.BuildConnectivity()


def main(board_path, out_path):
    path = Path(board_path).resolve()
    if not str(path.relative_to(ROOT)).startswith('.circuit-cache/jr-pilot-'):
        raise SystemExit('refusing a board outside .circuit-cache/jr-pilot-*/')
    board = pcbnew.LoadBoard(str(path))
    before = poses(board)
    agnd = board.FindNet('AGND')
    mps = [(fp, p) for fp in board.GetFootprints() if re.fullmatch(r'J7\d{5}', fp.GetReference())
           for p in fp.Pads() if p.GetNumber().startswith('MP')]
    rec = {'mounting_pads': []}
    for fp, p in mps:
        rec['mounting_pads'].append({'pad': f'{fp.GetReference()}.{p.GetNumber()}', 'uuid': p.m_Uuid.AsString(), 'net_before': p.GetNetname()})
        p.SetNet(agnd)
    refill(board)
    added = []
    for (fp, p), r in zip(mps, rec['mounting_pads']):
        items = connected(board, p)
        r['after_refill'] = sorted(set(items))
        if items:
            r['method'] = 'AGND surface fill' if any('ZONE' in c.upper() for c in items) else 'existing AGND copper'
            continue
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(p.GetPosition())
        v.SetWidth(pcbnew.FromMM(0.7))
        v.SetDrill(pcbnew.FromMM(0.3))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(agnd)
        board.Add(v)
        added.append((r, v))
        r['method'] = 'one via to In1 at the pad centre'
        r['via'] = {'uuid': v.m_Uuid.AsString(), 'at_mm': [round(p.GetPosition().x / MM, 4), round(p.GetPosition().y / MM, 4)]}
    if added:
        refill(board)
    for (fp, p), r in zip(mps, rec['mounting_pads']):
        items = connected(board, p)
        r['connected'] = bool(items)
        r['net_after'] = p.GetNetname()
    if poses(board) != before:
        raise SystemExit('a footprint pose changed; nothing saved')
    pcbnew.SaveBoard(str(path), board)
    board = pcbnew.LoadBoard(str(path))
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
        if lname in ('In1.Cu', 'In4.Cu'):
            inner_signal.append({'uuid': t.m_Uuid.AsString(), 'net': t.GetNetname(), 'layer': lname})
    rec['copper'] = {'vias': vias, 'track_length_mm_by_layer': dict(sorted(by_layer.items())), 'track_length_mm_by_class': dict(sorted(by_class.items())),
                     'segments_under_0_20_mm': narrow, 'tracks_on_In1_In4': inner_signal}
    Path(out_path).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'mounting_pads': [(r['pad'], r['method'], r['connected']) for r in rec['mounting_pads']],
                      'zones': [(z['name'].split(':')[-2], z['layer'], z['islands']) for z in zones], 'vias': vias,
                      'narrow': len(narrow), 'tracks_on_In1_In4': len(inner_signal)}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
