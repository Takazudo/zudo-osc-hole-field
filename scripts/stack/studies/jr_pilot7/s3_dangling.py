"""JR pilot 4 (DS-313 result review, finding 1): the uncapped count of dangling vias on the final boards (oracle, read
only; the boards are not saved).

Usage: python3 s3_dangling.py OUT.json BOARD...   (through scripts/kicad/run.sh)
kicad-cli DRC reports at most 199 items per type, so its via_dangling figure of 199 is a floor. Each board is refilled in
memory, its connectivity rebuilt, and every via tested with the native CONNECTIVITY_DATA.TestTrackEndpointDangling, the
test behind the DRC's via_dangling check. Checked against the DRC on boards under the cap: 118 = 118 after classes 1
and 5 on 6L. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

import pcbnew


def main(out, *boards):
    rows = []
    for p in boards:
        b = pcbnew.LoadBoard(p)
        if not pcbnew.ZONE_FILLER(b).Fill(b.Zones()):
            raise SystemExit('refill failed')
        b.BuildConnectivity()
        c = b.GetConnectivity()
        vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        rows.append({'board': p, 'board_sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest(), 'vias': len(vias),
                     'dangling_vias': sum(bool(c.TestTrackEndpointDangling(v, True)) for v in vias)})
    Path(out).write_text(json.dumps({'status': 'UNVALIDATED DRAFT', 'method': __doc__.split('\n\n')[1].replace('\n', ' '), 'boards': rows}, indent=1) + '\n')
    print(json.dumps(rows))


if __name__ == '__main__':
    main(*sys.argv[1:])
