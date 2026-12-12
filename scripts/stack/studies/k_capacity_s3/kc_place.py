"""K capacity census for S3, item 3: write the fit test's seats into a scratch copy of the K candidate (oracle).

Usage: python3 kc_place.py K_BOARD JR_BOARD SEATS.json OUT_BOARD RECORD.json   (through scripts/kicad/run.sh)
Each seated S3 part is copied from the JR base copy (same footprint, value, pads), its pad nets created on K by name
where K lacks them, flipped when the fit test changed its face, and moved so that its courtyard's bounding-box centre is
the seat. K's own footprints are not touched; the board is compared after saving: every K footprint keeps its pose and
every K pad its net, and only the seated parts are added. Unvalidated draft tooling; a scratch board, not a proposal.
"""
import json
import sys
from pathlib import Path

import pcbnew

MM = 1e6


def snap(b):
    return ({fp.GetReference(): (fp.GetPosition().x, fp.GetPosition().y, fp.IsFlipped(), round(fp.GetOrientationDegrees(), 4))
             for fp in b.GetFootprints()},
            {f'{fp.GetReference()}.{p.GetNumber()}.{p.m_Uuid.AsString()}': p.GetNetname() for fp in b.GetFootprints() for p in fp.Pads()})


def main(kp, jp, sp, op, rp):
    seats = json.loads(Path(sp).read_text())['seats']
    kb = pcbnew.LoadBoard(kp)
    jb = pcbnew.LoadBoard(jp)
    before_fp, before_pad = snap(kb)
    clash = sorted(set(seats) & set(before_fp))
    if clash:
        raise SystemExit(f'STOP: references already on K: {clash[:5]}')
    jfp = {fp.GetReference(): fp for fp in jb.GetFootprints()}
    nets_added = set()
    for ref in sorted(seats):
        s = seats[ref]
        nf = pcbnew.Cast_to_FOOTPRINT(jfp[ref].Duplicate(False))
        kb.Add(nf)
        for p in nf.Pads():
            n = jfp[ref].FindPadByNumber(p.GetNumber())
            name = n.GetNetname() if n else ''
            if not name:
                continue
            net = kb.FindNet(name)
            if net is None:
                net = pcbnew.NETINFO_ITEM(kb, name)
                kb.Add(net)
                nets_added.add(name)
            p.SetNet(net)
        if s['flipped']:
            nf.Flip(nf.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        layer = pcbnew.B_CrtYd if nf.IsFlipped() else pcbnew.F_CrtYd
        nf.BuildCourtyardCaches()
        cy = nf.GetCourtyard(layer)
        bb = cy.BBox() if cy.OutlineCount() else nf.GetBoundingBox(False)
        c = bb.Centre()
        tx, ty = int(round(s['bbox_centre'][0] * MM)), int(round(s['bbox_centre'][1] * MM))
        nf.Move(pcbnew.VECTOR2I(tx - c.x, ty - c.y))
    pcbnew.SaveBoard(op, kb)
    a = pcbnew.LoadBoard(op)
    after_fp, after_pad = snap(a)
    chk = {'k_footprints_same_pose': all(after_fp.get(r) == v for r, v in before_fp.items()),
           'k_pad_nets_same': all(after_pad.get(k) == v for k, v in before_pad.items()),
           'added_only_seated': sorted(set(after_fp) - set(before_fp)) == sorted(seats)}
    rec = {'status': 'UNVALIDATED DRAFT; scratch board, not a proposal', 'k_board': kp, 'jr_board': jp, 'out': op,
           'added': len(seats), 'nets_added': len(nets_added), 'checks': chk, 'verdict': 'PASS' if all(chk.values()) else 'STOP'}
    Path(rp).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec))
    sys.exit(0 if rec['verdict'] == 'PASS' else 1)


if __name__ == '__main__':
    main(*sys.argv[1:6])
