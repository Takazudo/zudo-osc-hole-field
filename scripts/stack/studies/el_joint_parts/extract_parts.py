"""Stage 0 inventory (briefs C and D, Revision 2), read only. Runs in the pinned KiCad oracle
(scripts/kicad/run.sh python3). Writes, for one board, every footprint with its layer, value, footprint name,
courtyard bounding boxes (front and back), pad bounding box and whole-footprint bounding box, plus the Edge.Cuts
segments. Coordinates in the board frame (panel frame + (100, 50)).
Usage: extract_parts.py BOARD.kicad_pcb OUT.json"""
import json
import os
import sys

import pcbnew

MM = 1e6


def box(b):
    return [b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM]


def main(src, out):
    board = pcbnew.LoadBoard(src)
    fps = []
    for f in board.GetFootprints():
        cy = {}
        for name, lay in (('F', pcbnew.F_CrtYd), ('B', pcbnew.B_CrtYd)):
            s = f.GetCourtyard(lay)
            if s.OutlineCount():
                cy[name] = box(s.BBox())
        pads = [box(p.GetBoundingBox()) for p in f.Pads()]
        pb = [min(p[0] for p in pads), min(p[1] for p in pads), max(p[2] for p in pads), max(p[3] for p in pads)] \
            if pads else None
        fps.append({'ref': f.GetReference(), 'value': f.GetValue(), 'fpid': f.GetFPID().GetUniStringLibItemName(),
                    'layer': 'B' if f.GetLayer() == pcbnew.B_Cu else 'F',
                    'pos': [f.GetPosition().x / MM, f.GetPosition().y / MM],
                    'rot': f.GetOrientationDegrees(), 'courtyard': cy, 'pads_bbox': pb,
                    'bbox_no_text': box(f.GetBoundingBox(False)) if True else None,
                    'pads': [[p.GetNumber(), p.GetNetname()] for p in f.Pads()]})
    edges = []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            edges.append({'shape': d.GetShapeStr(), 'start': [d.GetStart().x / MM, d.GetStart().y / MM],
                          'end': [d.GetEnd().x / MM, d.GetEnd().y / MM]})
    with open(out, 'w') as fh:
        json.dump({'board': src, 'footprints': sorted(fps, key=lambda x: x['ref']), 'edge_cuts': edges}, fh,
                  indent=0, sort_keys=True)
    print(len(fps), 'footprints', len(edges), 'edge items')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
