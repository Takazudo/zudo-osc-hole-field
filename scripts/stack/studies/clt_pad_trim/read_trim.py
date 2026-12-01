"""CLT socket pad shortening (DS-308), stage 3: a fresh oracle read of one board. Runs in the pinned KiCad oracle
(scripts/kicad/run.sh python3), repository root. Writes every footprint pose (position, orientation, side), each
socket J60?01 SMD pad (number, net, size, board bounding box, layers) and NPTH (centre, drill), and per-zone filled
area, for check_trim.py.
Usage: read_trim.py BOARD OUT.json"""
import json
import os
import re
import sys
from pathlib import Path

import pcbnew

MM = 1e6
SOCKET = re.compile(r'J60\d01$')


def r6(v):
    return round(v / MM, 6)


def main(board_path, out):
    board = pcbnew.LoadBoard(board_path)
    poses, sockets = {}, {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        poses[ref] = [r6(fp.GetPosition().x), r6(fp.GetPosition().y), round(fp.GetOrientationDegrees(), 6),
                      'B' if fp.IsFlipped() else 'F', fp.GetFPID().GetUniStringLibItemName()]
        if not SOCKET.match(ref):
            continue
        pads, holes = [], []
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                holes.append({'uuid': p.m_Uuid.AsString(), 'at': [r6(p.GetPosition().x), r6(p.GetPosition().y)],
                              'drill': r6(p.GetDrillSizeX())})
                continue
            bb = p.GetBoundingBox()
            s = p.GetSize(pcbnew.F_Cu)
            pads.append({'number': p.GetNumber(), 'uuid': p.m_Uuid.AsString(), 'net': p.GetNetname(),
                         'size': [r6(s.x), r6(s.y)], 'at': [r6(p.GetPosition().x), r6(p.GetPosition().y)],
                         'box': [r6(bb.GetLeft()), r6(bb.GetTop()), r6(bb.GetRight()), r6(bb.GetBottom())],
                         'layers': [board.GetLayerName(l) for l in p.GetLayerSet().Seq()]})
        sockets[ref] = {'uuid': fp.m_Uuid.AsString(), 'pads': pads, 'npth': holes}
    zones = {}
    for z in board.Zones():
        key = f'{z.GetZoneName() or z.GetNetname()}|{z.m_Uuid.AsString()}'
        zones[key] = {'net': z.GetNetname(), 'filled': z.IsFilled(),
                      'area_mm2': round(sum(z.GetFilledPolysList(l).Area() for l in z.GetLayerSet().Seq()) / MM / MM, 6)}
    Path(out).write_text(json.dumps({'board': board_path, 'poses': poses, 'sockets': sockets, 'zones': zones,
                                     'tracks': len(board.GetTracks())}, indent=0, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:3])
    sys.stdout.flush()
    os._exit(0)
