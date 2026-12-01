"""FH12 land clearance (DS-287, brief Revision 2), stage 1: oracle extract of the FH12 lands on one stage 3 board copy.
Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root. Read only.
Per FH12 footprint (references J7nnnnn): every pad with number, net, effective net class, bounding box (board frame),
size, shape and solder-mask expansion; the board's solder-mask minimum web; the UUIDs of every track, via and zone.
Usage: extract_lands.py BOARD OUT.json"""
import json
import os
import re
import sys
from pathlib import Path

import pcbnew

MM = 1e6


def r(v):
    return round(v / MM, 6)


def main(board_path, out):
    board = pcbnew.LoadBoard(board_path)
    ds = board.GetDesignSettings()
    fps = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if not re.fullmatch(r'J7\d{5}', ref):
            continue
        pads = {}
        for q in fp.Pads():
            bb = q.GetBoundingBox()
            try:
                mask = r(q.GetSolderMaskExpansion(pcbnew.B_Mask))
            except TypeError:
                mask = r(q.GetSolderMaskExpansion())
            pads[q.GetNumber()] = {
                'net': q.GetNetname(), 'netclass': q.GetNetClassName(),
                'bbox': [r(bb.GetLeft()), r(bb.GetTop()), r(bb.GetRight()), r(bb.GetBottom())],
                'size': [r(q.GetSizeX()), r(q.GetSizeY())], 'shape': int(q.GetShape(pcbnew.B_Cu)),
                'orientation': round(q.GetOrientationDegrees(), 6), 'mask_expansion': mask}
        fps[ref] = {'footprint': fp.GetFPID().GetLibItemName().wx_str(), 'layer': fp.GetLayerName(), 'pads': pads}
    copper = sorted([t.m_Uuid.AsString() for t in board.GetTracks()] + [z.m_Uuid.AsString() for z in board.Zones()])
    res = {'fh12': fps, 'solder_mask_min_web_mm': r(ds.m_SolderMaskMinWidth),
           'solder_mask_expansion_mm': r(ds.m_SolderMaskExpansion), 'track_via_zone_uuids': copper}
    Path(out).write_text(json.dumps(res, indent=0, sort_keys=True) + '\n')
    print(f'{board_path}: {len(fps)} FH12 parts, {len(copper)} tracks, vias and zones')


if __name__ == '__main__':
    main(*sys.argv[1:3])
    sys.stdout.flush()
    os._exit(0)
