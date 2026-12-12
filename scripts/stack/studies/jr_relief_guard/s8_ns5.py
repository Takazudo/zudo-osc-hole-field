"""JR block relief study (DS-327): the eight-layer part of pilot 6's preparation on a board that is already eight layers.

Usage: python3 s8_ns5.py BOARD RECORD.json   (through scripts/kicad/run.sh, after s1_prep_edit.py on the same copy)
The v8 variant copy already carries steps 2 to 5 of pilot 4's 8L transform (s8_make.py: eight copper layers, +12V plane on
In5.Cu, -12V plane on In4.Cu, no -12V fill on In3.Cu). What remains of pilot 6's preparation after s1_prep_edit.py is
s8_make step 6 and step 7: copy the jr-pilot:no-signal:In4.Cu rule area onto In5.Cu (UUID from s8_make's fixed
namespace and name, as pilot 6), and save with every zone unfilled. The reloaded board must keep every footprint pose,
pad, net, Edge.Cuts shape and every zone other than the added one. Refuses a board outside .circuit-cache/jr-relief-guard/*/.
Unvalidated draft tooling; a scratch study board, not a proposal.
"""
import json
import sys
import uuid
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s8_make import NS, snapshot, zone_by  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]


def main(board_p, rec_p):
    path = Path(board_p).resolve()
    if not str(path.relative_to(ROOT)).startswith('.circuit-cache/jr-relief-guard/'):
        raise SystemExit('refusing a board outside .circuit-cache/jr-relief-guard/*/')
    b = pcbnew.LoadBoard(str(path))
    if b.GetCopperLayerCount() != 8:
        raise SystemExit('STOP: the board is not eight layers')
    before = snapshot(b)
    names = sorted(z.GetZoneName() for z in b.Zones() if not z.GetIsRuleArea())
    ns4 = zone_by(b, 'jr-pilot:no-signal:In4.Cu')
    ns5 = pcbnew.Cast_to_ZONE(ns4.Duplicate(False)) if hasattr(pcbnew, 'Cast_to_ZONE') else ns4.Duplicate(False)
    ns5.SetParent(b)
    ns5.SetUuid(pcbnew.KIID(str(uuid.uuid5(NS, 'jr-pilot:no-signal:In5.Cu'))))
    ns5.SetLayer(b.GetLayerID('In5.Cu'))
    ns5.SetZoneName(ns4.GetZoneName().replace('In4.Cu', 'In5.Cu'))
    b.Add(ns5)
    filled_before = sum(1 for z in b.Zones() if z.IsFilled())
    for z in b.Zones():
        z.UnFill()
    pcbnew.SaveBoard(str(path), b)
    a_board = pcbnew.LoadBoard(str(path))
    a = snapshot(a_board)
    za = dict(a['zones'])
    za.pop(ns5.m_Uuid.AsString(), None)
    cmp = {k: before[k] == a[k] for k in ('footprints', 'pads', 'nets', 'edge', 'tracks')}
    cmp['other_zones'] = before['zones'] == za
    rec = {'board': str(path.relative_to(ROOT)), 'copper_zones': names, 'added': {'name': ns5.GetZoneName(), 'uuid': ns5.m_Uuid.AsString(),
           'layer': 'In5.Cu', 'tracks_allowed': not ns5.GetDoNotAllowTracks(), 'vias_allowed': not ns5.GetDoNotAllowVias()},
           'zones_filled_before_unfill': filled_before, 'zones_filled_in_file': sum(1 for z in a_board.Zones() if z.IsFilled()),
           'no_signal_areas_after': sorted(z.GetZoneName() for z in a_board.Zones() if z.GetIsRuleArea() and 'no-signal' in z.GetZoneName()),
           'unchanged': cmp}
    ok = all(cmp.values()) and rec['zones_filled_in_file'] == 0
    rec['verdict'] = 'PASS' if ok else 'STOP'
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'no_signal': rec['no_signal_areas_after'], 'unchanged': cmp}))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
