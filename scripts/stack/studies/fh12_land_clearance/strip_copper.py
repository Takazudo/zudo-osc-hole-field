"""DS-294 (2): P scratch check. Runs in the pinned KiCad oracle (scripts/kicad/run.sh python3), repository root.
Loads SRC, removes every track, arc, via and zone (rule areas included), leaves footprints and the outline untouched,
and saves OUT (a scratch copy; SRC is never written). The counts removed go to OUT_JSON.
Usage: strip_copper.py SRC OUT OUT_JSON"""
import json
import os
import sys

import pcbnew


def main(src, out, out_json):
    board = pcbnew.LoadBoard(src)
    rec = {'footprints': len(board.GetFootprints()), 'drawings': len(board.GetDrawings()),
           'tracks': 0, 'arcs': 0, 'vias': 0, 'zones_copper': 0, 'zones_rule_area': 0}
    tracks = list(board.GetTracks())
    zones = list(board.Zones())
    for t in tracks:
        c = t.GetClass()
        rec['vias' if c == 'PCB_VIA' else 'arcs' if c == 'PCB_ARC' else 'tracks'] += 1
    for z in zones:
        rec['zones_rule_area' if z.GetIsRuleArea() else 'zones_copper'] += 1
    for t in tracks:
        board.Remove(t)
    for z in zones:
        board.Remove(z)
    pcbnew.SaveBoard(out, board)
    with open(out_json, 'w') as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    print(json.dumps(rec, sort_keys=True))


if __name__ == '__main__':
    main(*sys.argv[1:4])
    sys.stdout.flush()
    os._exit(0)
