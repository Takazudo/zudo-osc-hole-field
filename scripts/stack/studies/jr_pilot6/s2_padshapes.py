"""JR pilot 5: the true copper shape of every pad, per copper layer, for the exact clearance check (oracle).

Usage: python3 s2_padshapes.py BOARD OUT.json
Per pad uuid and copper layer: shape (circle, rectangle, roundrect, or other), centre of the shape in board nm (pad
position plus its rotated offset), size in nm, orientation in degrees and the roundrect corner radius in nm. Parts do
not move in this study, so the file of the board after class 5 serves every later class of its branch.
Unvalidated draft tooling.
"""
import json
import math
import sys

import pcbnew

NAMES = {pcbnew.PAD_SHAPE_CIRCLE: 'circle', pcbnew.PAD_SHAPE_RECTANGLE: 'rectangle', pcbnew.PAD_SHAPE_ROUNDRECT: 'roundrect'}


def main(board, out):
    b = pcbnew.LoadBoard(board)
    cu = [l for l in b.GetEnabledLayers().CuStack()]
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            per = {}
            for l in cu:
                if not p.IsOnLayer(l):
                    continue
                s = p.GetShape(l)
                sz, off = p.GetSize(l), p.GetOffset(l)
                a = math.radians(p.GetOrientationDegrees())
                # KiCad's board y axis points down and orientation is counter-clockwise on screen: rotate the offset by -a
                ox = off.x * math.cos(a) + off.y * math.sin(a)
                oy = -off.x * math.sin(a) + off.y * math.cos(a)
                per[b.GetLayerName(l)] = {'shape': NAMES.get(s, f'other:{s}'), 'centre_nm': [p.GetPosition().x + round(ox), p.GetPosition().y + round(oy)],
                                          'size_nm': [sz.x, sz.y], 'orientation_deg': p.GetOrientationDegrees(),
                                          'radius_nm': p.GetRoundRectCornerRadius(l) if s == pcbnew.PAD_SHAPE_ROUNDRECT else 0}
            if per:
                pads[p.m_Uuid.AsString()] = {'ref': fp.GetReference(), 'pad': p.GetNumber(), 'layers': per}
    with open(out, 'w') as f:
        json.dump({'board': board, 'pads': pads}, f, indent=0, sort_keys=True)
        f.write('\n')
    print('padshapes', len(pads), 'shapes', sorted({v['shape'] for x in pads.values() for v in x['layers'].values()}))


if __name__ == '__main__':
    main(*sys.argv[1:3])
