#!/usr/bin/env python3
"""FA stage 1c oracle extract (KiCad 10.0.6 through scripts/kicad/run.sh): one JSON per board file.

  extract.py OUT.json BOARD.kicad_pcb [BOARD.kicad_pcb ...]   writes {path: extract}

Per footprint: library id, position, angle, layer, and per pad its number, net, centre, angle and layers.
Also the Edge.Cuts items (normalised, rounded to 1 nm), the enabled layer table and the copper item counts with
zone names. Positions are KiCad board coordinates in mm; every FA board and target uses the same frame offset.
"""
import json
import sys

import pcbnew

R = 6


def mm(v):
    return round(pcbnew.ToMM(v), R)


def pt(p):
    return [mm(p.x), mm(p.y)]


def edge(d):
    shape = d.GetShapeStr() if hasattr(d, 'GetShapeStr') else str(d.GetShape())
    if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        a, b = sorted([pt(d.GetStart()), pt(d.GetEnd())])
        return ['segment', a, b]
    if d.GetShape() == pcbnew.SHAPE_T_ARC:
        a, b = sorted([pt(d.GetStart()), pt(d.GetEnd())])
        return ['arc', a, b, pt(d.GetArcMid())]
    if d.GetShape() == pcbnew.SHAPE_T_CIRCLE:
        return ['circle', pt(d.GetCenter()), mm(d.GetRadius())]
    if d.GetShape() == pcbnew.SHAPE_T_RECT:
        return ['rect', pt(d.GetStart()), pt(d.GetEnd())]
    return [shape, pt(d.GetStart()), pt(d.GetEnd())]


def extract(path):
    board = pcbnew.LoadBoard(path)
    names = lambda ls: [board.GetLayerName(l) for l in ls.Seq()]
    fps = {}
    for fp in board.GetFootprints():
        pads = []
        for pad in fp.Pads():
            pads.append({'number': pad.GetNumber(), 'net': pad.GetNetname(), 'xy': pt(pad.GetPosition()),
                         'angle': round(pad.GetOrientationDegrees(), 4), 'layers': names(pad.GetLayerSet())})
        pads.sort(key=lambda p: (p['number'], p['xy']))
        fps[fp.GetReference()] = {'fpid': str(fp.GetFPID().GetUniStringLibId()), 'xy': pt(fp.GetPosition()),
                                  'angle': round(fp.GetOrientationDegrees(), 4),
                                  'layer': board.GetLayerName(fp.GetLayer()), 'pads': pads}
    edges = sorted((edge(d) for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts), key=json.dumps)
    tracks = list(board.GetTracks())
    vias = sum(1 for t in tracks if t.GetClass() == 'PCB_VIA')
    return {'footprints': fps, 'edges': edges,
            'layers': {'copper_count': board.GetCopperLayerCount(), 'enabled': names(board.GetEnabledLayers())},
            'copper': {'tracks': len(tracks) - vias, 'vias': vias,
                       'zones': sorted(z.GetZoneName() for z in board.Zones())}}


def main(argv):
    out = {p: extract(p) for p in argv[1:]}
    with open(argv[0], 'w') as f:
        json.dump(out, f, sort_keys=True)
    print(f'extracted {len(out)} boards')


if __name__ == '__main__':
    main(sys.argv[1:])
