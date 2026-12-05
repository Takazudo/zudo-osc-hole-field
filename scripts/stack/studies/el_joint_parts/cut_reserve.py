"""EL joint parts task, DS-301 (1): the two EL reserve keep-outs cut to the DS-31 edge on a copy of the stage 4 EL board.
Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root.

UNSELECTED-BULK-2:F.Cu and UNSELECTED-BULK-3:F.Cu are clipped to x <= 314.5 mm in the board frame, which is the DS-31
edge x <= 214.5 mm of the panel frame (board frame = panel frame + (100, 50) mm; DS-31 reserve_overrides.EL panel
[210.5, 169, 214.5, 172] and [210.5, 173, 214.5, 176] read [310.5, 219, 314.5, 222] and [310.5, 223, 314.5, 226]).
Nothing else changes; J60101 does not move; the tracked EL board is not read or written.

Usage: cut_reserve.py BOARD_IN BOARD_OUT OUT.json"""
import json
import os
import sys
from pathlib import Path

import pcbnew

MM = 1e6
OFF = (100.0, 50.0)
EDGE_PANEL = 214.5
EDGE = EDGE_PANEL + OFF[0]
NAMES = ('pcbgen:osc-stage-optical:keepout:UNSELECTED-BULK-2:F.Cu', 'pcbgen:osc-stage-optical:keepout:UNSELECTED-BULK-3:F.Cu')


def pts(z):
    o = z.Outline().Outline(0)
    return [[o.CPoint(k).x / MM, o.CPoint(k).y / MM] for k in range(o.PointCount())]


def main(board_in, board_out, out):
    board = pcbnew.LoadBoard(board_in)
    poses = {fp.GetReference(): [fp.GetPosition().x, fp.GetPosition().y, fp.GetOrientationDegrees()] for fp in board.GetFootprints()}
    rows = []
    for z in board.Zones():
        if z.GetZoneName() not in NAMES:
            continue
        before, area0 = pts(z), z.Outline().Area() / MM / MM
        clip = pcbnew.SHAPE_POLY_SET()
        clip.NewOutline()
        bb = z.Outline().BBox()
        for x, y in ((bb.GetLeft() - MM, bb.GetTop() - MM), (round(EDGE * MM), bb.GetTop() - MM),
                     (round(EDGE * MM), bb.GetBottom() + MM), (bb.GetLeft() - MM, bb.GetBottom() + MM)):
            clip.Append(int(x), int(y))
        # in place: SetOutline() would take ownership of a Python-owned polygon
        z.Outline().BooleanIntersection(clip)
        z.HatchBorder()
        rows.append({'name': z.GetZoneName(), 'uuid': z.m_Uuid.AsString(), 'layers': [board.GetLayerName(l) for l in z.GetLayerSet().Seq()],
                     'outline_before': before, 'area_before_mm2': round(area0, 6), 'outline_after': pts(z),
                     'area_after_mm2': round(z.Outline().Area() / MM / MM, 6)})
    pcbnew.SaveBoard(board_out, board)
    after = pcbnew.LoadBoard(board_out)
    moved = sorted(r for r, p in ((fp.GetReference(), [fp.GetPosition().x, fp.GetPosition().y, fp.GetOrientationDegrees()])
                                  for fp in after.GetFootprints()) if poses.get(r) != p)
    res = {'edge_board_frame_mm': EDGE, 'edge_panel_frame_mm': EDGE_PANEL, 'frame': 'board = panel + (100, 50) mm',
           'zones': rows, 'footprints_moved': moved, 'footprints': len(poses)}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'{len(rows)} zones cut; areas ' + ', '.join(f"{r['area_before_mm2']} -> {r['area_after_mm2']}" for r in rows))


if __name__ == '__main__':
    main(*sys.argv[1:4])
    sys.stdout.flush()
    os._exit(0)
