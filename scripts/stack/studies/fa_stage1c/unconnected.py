#!/usr/bin/env python3
"""DS-376 (2): the exact unconnected-item count of each board (the DRC JSON caps its unconnected list).

    bash scripts/kicad/run.sh python3 scripts/stack/studies/fa_stage1c/unconnected.py OUT.json BOARD.kicad_pcb...

Zones are refilled before connectivity is built, as kicad-cli pcb drc --refill-zones does.
"""
import json
import sys

import pcbnew

out = {}
for path in sys.argv[2:]:
    b = pcbnew.LoadBoard(path)
    if b.Zones():
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    c = b.GetConnectivity()
    out[path] = {'unconnected': c.GetUnconnectedCount(False), 'unconnected_visible': c.GetUnconnectedCount(True)}
    print(path, out[path], flush=True)
json.dump(out, open(sys.argv[1], 'w'), indent=1)
