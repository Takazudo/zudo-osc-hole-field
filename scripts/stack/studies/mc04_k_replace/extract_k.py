"""Extract every K footprint with its local courtyard and pads, under the pinned oracle (pcbnew).

Usage (oracle): python3 extract_k.py BOARD OUT.json
Local geometry is taken with a clone of the footprint at the origin and angle 0, on its own face, so
a footprint can be re-posed by rotating its local geometry with KiCad's RotatePoint convention.
"""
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
    out = {'board': board_path, 'footprints': [],
           'counts': {'tracks': 0, 'vias': 0, 'zones': board.GetAreaCount()}}
    for t in board.GetTracks():
        out['counts']['vias' if t.Type() == pcbnew.PCB_VIA_T else 'tracks'] += 1
    edge = []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            edge.append({'shape': d.GetShapeStr(), 'start': [mm(d.GetStart().x), mm(d.GetStart().y)],
                         'end': [mm(d.GetEnd().x), mm(d.GetEnd().y)]})
    out['edge_cuts'] = edge
    for fp in board.GetFootprints():
        back = fp.GetLayer() == pcbnew.B_Cu
        c = pcbnew.FOOTPRINT(fp)
        c.SetOrientationDegrees(0)
        c.SetPosition(pcbnew.VECTOR2I(0, 0))
        cy_layer = pcbnew.B_CrtYd if back else pcbnew.F_CrtYd
        cy = None
        for g in c.GraphicalItems():
            if g.GetLayer() == cy_layer:
                b = g.GetBoundingBox()
                cy = bbox_mm(b) if cy is None else [min(cy[0], mm(b.GetLeft())), min(cy[1], mm(b.GetTop())),
                                                     max(cy[2], mm(b.GetRight())), max(cy[3], mm(b.GetBottom()))]
        world_xy = {}
        for p in fp.Pads():
            world_xy.setdefault(p.GetNumber(), []).append([mm(p.GetPosition().x), mm(p.GetPosition().y)])
        seen = {}
        pads = []
        for p in c.Pads():
            b = p.GetBoundingBox()
            attr = p.GetAttribute()
            pads.append({'num': p.GetNumber(), 'net': p.GetNetname(),
                         'xy': [mm(p.GetPosition().x), mm(p.GetPosition().y)], 'bbox': bbox_mm(b),
                         'th': attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH),
                         'npth': attr == pcbnew.PAD_ATTRIB_NPTH,
                         'wxy': world_xy[p.GetNumber()][seen.setdefault(p.GetNumber(), 0)]})
            seen[p.GetNumber()] += 1
        fields = {f.GetName(): f.GetText() for f in fp.GetFields()}
        out['footprints'].append({
            'ref': fp.GetReference(), 'value': fp.GetValue(), 'fpid': fp.GetFPIDAsString(),
            'xy': [mm(fp.GetPosition().x), mm(fp.GetPosition().y)], 'angle': round(fp.GetOrientationDegrees(), 4),
            'back': back, 'locked': fp.IsLocked(), 'courtyard': cy, 'pads': pads,
            'fields': {k: v for k, v in fields.items() if k not in ('Reference', 'Value', 'Datasheet', 'Description')},
            'uuid': fp.m_Uuid.AsString(), 'attrs': fp.GetAttributes(),
        })
    with open(out_path, 'w') as f:
        json.dump(out, f)
    print('footprints', len(out['footprints']), out['counts'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
