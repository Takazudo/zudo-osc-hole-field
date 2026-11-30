"""DS-276: other-face local geometry of every movable SMD footprint of a front board (either face), under the pinned oracle
(pcbnew). A clone is flipped (top/bottom, as apply270.py flips), set to angle 0 at the origin, and its courtyard
box on its new face and pads are read, so that a face change can be posed with the same rotation convention as extract_k.py.
Usage (oracle): python3 extract_flip_276.py BOARD OUT.json"""
import json
import sys

import pcbnew

MM = 1e6


def mm(v):
    return round(v / MM, 4)


def bbox_mm(b):
    return [mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())]


def main(board_path, out_path):
    board = pcbnew.LoadBoard(board_path)
    out = {}
    for fp in board.GetFootprints():
        if fp.GetLayer() not in (pcbnew.B_Cu, pcbnew.F_Cu) or fp.IsLocked():
            continue
        if any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in fp.Pads()):
            continue
        c = pcbnew.FOOTPRINT(fp)
        c.Flip(c.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        c.SetOrientationDegrees(0)
        c.SetPosition(pcbnew.VECTOR2I(0, 0))
        cy = None
        for g in c.GraphicalItems():
            if g.GetLayer() == (pcbnew.F_CrtYd if c.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd):
                b = g.GetBoundingBox()
                cy = bbox_mm(b) if cy is None else [min(cy[0], mm(b.GetLeft())), min(cy[1], mm(b.GetTop())),
                                                     max(cy[2], mm(b.GetRight())), max(cy[3], mm(b.GetBottom()))]
        pads = [{'num': p.GetNumber(), 'net': p.GetNetname(), 'xy': [mm(p.GetPosition().x), mm(p.GetPosition().y)],
                 'bbox': bbox_mm(p.GetBoundingBox()), 'th': False, 'npth': False} for p in c.Pads()]
        out[fp.GetReference()] = {'courtyard': cy, 'pads': pads, 'layer': board.GetLayerName(c.GetLayer())}
    with open(out_path, 'w') as f:
        json.dump({'board': board_path, 'flip': 'top/bottom', 'footprints': dict(sorted(out.items()))}, f)
    print('flipped', len(out))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
