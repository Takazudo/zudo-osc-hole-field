"""Step 7 link re-check (DS-248 step 7, DS-287, DS-289): oracle extract of the FH12 parts on one stage 3 board copy.
Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root. Read only.
Per FH12 footprint (references J7nnnnn): layer, position, orientation, courtyard bounding box (it includes the
courtyard line width), and every pad with its number, position and net. For every net, the number of pads of other
footprints that carry it (the pass-through check), and (DS-301) those pads by reference and number; (DS-302) the
references of all other footprints, from which the check reads its joint mode. Board frame; the check subtracts (100, 50) mm for the panel frame.
Usage: extract.py BOARD OUT.json"""
import json
import os
import re
import sys
from pathlib import Path

import pcbnew

MM = 1e6


def main(board_path, out):
    board = pcbnew.LoadBoard(board_path)
    rows, other, other_pads, refs = {}, {}, {}, []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if not re.fullmatch(r'J7\d{5}', ref):
            refs.append(ref)
            for q in fp.Pads():
                n = q.GetNetname()
                if n:
                    other[n] = other.get(n, 0) + 1
                    other_pads.setdefault(n, []).append(f'{ref}.{q.GetNumber()}')
            continue
        layer = fp.GetLayerName()
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if layer == 'B.Cu' else pcbnew.F_CrtYd).BBox()
        p = fp.GetPosition()
        rows[ref] = {
            'footprint': fp.GetFPID().GetLibItemName().wx_str(), 'layer': layer,
            'at': [round(p.x / MM, 6), round(p.y / MM, 6)], 'orientation': round(fp.GetOrientationDegrees(), 6),
            'courtyard_bbox': [round(cy.GetLeft() / MM, 6), round(cy.GetTop() / MM, 6),
                               round(cy.GetRight() / MM, 6), round(cy.GetBottom() / MM, 6)],
            'pads': {q.GetNumber(): [round(q.GetPosition().x / MM, 6), round(q.GetPosition().y / MM, 6), q.GetNetname()]
                     for q in fp.Pads()}}
    Path(out).write_text(json.dumps({'fh12': rows, 'other_pad_nets': other,
                                    'other_pads': {k: sorted(v) for k, v in other_pads.items()},
                                    'other_refs': sorted(refs)}, indent=0, sort_keys=True) + '\n')
    print(f'{board_path}: {len(rows)} FH12 parts')


if __name__ == '__main__':
    main(*sys.argv[1:3])
    sys.stdout.flush()
    os._exit(0)
