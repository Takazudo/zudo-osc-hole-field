"""JR pilot 5: the native check of class 6's rail and ground pins after the class (oracle; the board file is not saved).

Usage: python3 s2_joins.py BOARD REC-6-FANOUT.json OUT.json
After an in-memory refill, for every +12V, -12V and AGND pin the class handled: whether native connectivity puts its pad
in one cluster with the net's plane zone on its plane layer (6L: AGND In1.Cu, -12V In3.Cu fill, +12V In4.Cu; 8L: AGND
In1.Cu, -12V In4.Cu, +12V In5.Cu), per rung. On 6L the -12V target of classes 1 to 6 is the In3.Cu fill, as pilot 4;
from class 7 that fill is no connection. Recorded beside the class's own rung c rule; it changes nothing.
Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402


def main(board_p, rec_p, out_p):
    b = pcbnew.LoadBoard(board_p)
    stack = {6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()]
    plane = S.roles(stack)['PLANE']
    if not pcbnew.ZONE_FILLER(b).Fill(b.Zones()):
        raise SystemExit('refill failed')
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    pads = {f'{fp.GetReference()}.{p.GetNumber()}': p for fp in b.GetFootprints() for p in fp.Pads()}
    zone_ids = {}
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for net, ln in plane.items():
            if z.GetNetname() == net and z.IsOnLayer(b.GetLayerID(ln)):
                zone_ids.setdefault(net, set()).add(z.m_Uuid.AsString())
    rec = json.loads(Path(rec_p).read_text())
    rows, by = [], {}
    for r in rec['pins']:
        if 'skipped' in r or r['net'] not in plane:
            continue
        p = pads[r['pin']]
        cl = {i.m_Uuid.AsString() for i in conn.GetConnectedItems(p)}
        ok = bool(cl & zone_ids.get(r['net'], set()))
        rung = r.get('rung') or 'none'
        rows.append({'pin': r['pin'], 'net': r['net'], 'rung': rung, 'class_record_sited': r['sited'], 'native_plane_connected': ok})
        k = f"{rung}: class record {'sited' if r['sited'] else 'not sited'}"
        by.setdefault(k, {'pins': 0, 'native_plane_connected': 0})
        by[k]['pins'] += 1
        by[k]['native_plane_connected'] += ok
    out = {'stack': stack, 'plane_layers': plane, 'by_rung': dict(sorted(by.items())), 'pins': rows,
           'rung_c_disagreements': [x for x in rows if x['rung'] == 'c' and x['class_record_sited'] != x['native_plane_connected']]}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print('joins', json.dumps(out['by_rung']), 'rung c disagreements', len(out['rung_c_disagreements']))


if __name__ == '__main__':
    main(*sys.argv[1:4])
