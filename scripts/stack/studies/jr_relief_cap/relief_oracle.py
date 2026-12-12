"""JR relief analysis (DS-314): read the footprints of one board through the KiCad oracle. Read only; never saved.

Usage: python3 relief_oracle.py BOARD OUT.json  (inside scripts/kicad/run.sh)
Per footprint: reference, face, position (nm), orientation, locked flag, schematic sheet file, attributes, library
footprint name, and the courtyard of its face as polygons (nm; KiCad's own courtyard cache). Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

import pcbnew


def rings(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        holes = []
        for h in range(ps.HoleCount(i)):
            hh = ps.Hole(i, h)
            holes.append([[hh.CPoint(k).x, hh.CPoint(k).y] for k in range(hh.PointCount())])
        out.append({'outline': [[o.CPoint(k).x, o.CPoint(k).y] for k in range(o.PointCount())], 'holes': holes})
    return out


def main(board_p, out_p):
    raw = Path(board_p).read_bytes()
    board = pcbnew.LoadBoard(board_p)
    fps = []
    for fp in board.GetFootprints():
        if hasattr(fp, 'BuildCourtyardCaches'):
            fp.BuildCourtyardCaches()
        side = board.GetLayerName(fp.GetLayer())
        cy = {}
        for lid, name in ((pcbnew.F_CrtYd, 'F.CrtYd'), (pcbnew.B_CrtYd, 'B.CrtYd')):
            ps = fp.GetCourtyard(lid)
            if ps.OutlineCount():
                cy[name] = rings(ps)
        p = fp.GetPosition()
        fps.append({'ref': fp.GetReference(), 'side': side, 'xy': [p.x, p.y], 'rot_deg': fp.GetOrientationDegrees(),
                    'locked': fp.IsLocked(), 'sheetfile': fp.GetSheetfile(), 'attrs': fp.GetAttributes(),
                    'fpid': fp.GetFPIDAsString(), 'pads': len(fp.Pads()), 'courtyards': cy})
    fps.sort(key=lambda f: f['ref'])
    out = {'board': board_p, 'board_sha256': hashlib.sha256(raw).hexdigest(), 'footprints': fps}
    if hashlib.sha256(Path(board_p).read_bytes()).hexdigest() != out['board_sha256']:
        raise SystemExit('board file changed while read')
    Path(out_p).write_text(json.dumps(out, sort_keys=True) + '\n')
    print(Path(board_p).name, 'footprints', len(fps), 'with courtyard', sum(bool(f['courtyards']) for f in fps))


if __name__ == '__main__':
    main(*sys.argv[1:3])
