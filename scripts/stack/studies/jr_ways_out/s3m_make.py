"""JR ways out (DS-343, brief Addendum 1) stage 3, step 1: the S3-removed scratch board (oracle).

Usage: python3 s3m_make.py remove BASE_BOARD PLAN.json OUT_BOARD SITE_INPUT.json
       python3 s3m_make.py add    BOARD PLAN.json SITE.json OUT_BOARD RECORD.json BASE_BOARD
(through scripts/kicad/run.sh; the output folder holds the project file, so pcbnew keeps the net classes).
remove: load the base copy; delete the plan's 357 parts (S3 instances, not locked, not FH12; there is no copper on the
base); set every land net of the seven links from the plan (a tie's board net, a kept link net, or AGND); save; write the
site input: the B-side obstacles (every B.CrtYd polygon, every pad with B.Cu copper as its bounding box, every rule area on
B.Cu with its flags), the board outline, the pose and geometry of J701301 (whose copy the added connector is), and the
centres of the hardware pads the added link's ties reach.
add: copy J701301 (same footprint, face B.Cu and orientation) as J702001 at the chosen site (SITE.json, host search),
new identifiers, value kept; set its land nets from the plan, mounting pads AGND; save; reload and compare with the base:
the removed parts are gone, the 63 locked parts and every other footprint keep their pose, only the planned FH12 lands
change net, the added connector is the only new footprint, zones and the outline are unchanged. Any difference is a STOP.
Unvalidated draft tooling; a scratch study board, not a proposal.
"""
import json
import sys
import uuid
from pathlib import Path

import pcbnew

NS = uuid.UUID('6f1d1f0e-5a8c-4c7e-9f36-0b5a3c2e4d81')
MM = 1e6


def pts(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([[o.CPoint(k).x / MM, o.CPoint(k).y / MM] for k in range(o.PointCount())])
    return out


def bbox(r):
    return [r.GetX() / MM, r.GetY() / MM, (r.GetX() + r.GetWidth()) / MM, (r.GetY() + r.GetHeight()) / MM]


def fp_geom(fp):
    return {'cy': pts(fp.GetCourtyard(pcbnew.B_CrtYd)),
            'pads': [{'pad': p.GetNumber(), 'bbox': bbox(p.GetBoundingBox())} for p in fp.Pads() if p.IsOnLayer(pcbnew.B_Cu)]}


def snapshot(b):
    fps = {fp.GetReference(): [fp.GetPosition().x, fp.GetPosition().y, b.GetLayerName(fp.GetLayer()),
                               round(fp.GetOrientationDegrees(), 6), fp.GetFPIDAsString()] for fp in b.GetFootprints()}
    pads = {f'{fp.GetReference()}.{p.GetNumber()}': p.GetNetname() for fp in b.GetFootprints() for p in fp.Pads()}
    zones = sorted([z.m_Uuid.AsString(), z.GetNetname(), z.GetZoneName(), z.Outline().TotalVertices()] for z in b.Zones())
    edge = sorted([d.GetStart().x, d.GetStart().y, d.GetEnd().x, d.GetEnd().y] for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
    return {'fps': fps, 'pads': pads, 'zones': zones, 'edge': edge, 'tracks': len(b.GetTracks())}


def remove(base, plan_p, out, site_p):
    plan = json.loads(Path(plan_p).read_text())
    b = pcbnew.LoadBoard(base)
    if len(b.GetTracks()):
        raise SystemExit('STOP: copper present on the base copy')
    gone = set(plan['removed_refs'])
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    missing = sorted(gone - set(fps))
    if missing:
        raise SystemExit(f'STOP: planned parts not on the base: {missing[:5]}')
    for r in sorted(gone):
        b.Remove(fps[r])
    for ref, c in plan['connectors'].items():
        if c['added']:
            continue
        for p in fps[ref].Pads():
            if p.GetNumber() in c['pads']:
                n = b.FindNet(c['pads'][p.GetNumber()])
                if n is None:
                    raise SystemExit(f'STOP: no net {c["pads"][p.GetNumber()]}')
                p.SetNet(n)
    pcbnew.SaveBoard(out, b)
    b = pcbnew.LoadBoard(out)
    ol = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ol, False)
    obst = {'courtyards': [], 'pads': [], 'rule_areas': []}
    for fp in b.GetFootprints():
        g = fp_geom(fp)
        for poly in g['cy']:
            obst['courtyards'].append({'ref': fp.GetReference(), 'poly': poly})
        for p in g['pads']:
            obst['pads'].append({'ref': fp.GetReference(), **p})
    for z in b.Zones():
        if z.GetIsRuleArea() and z.IsOnLayer(pcbnew.B_Cu):
            obst['rule_areas'].append({'name': z.GetZoneName(), 'footprints': z.GetDoNotAllowFootprints(), 'pads': z.GetDoNotAllowPads(),
                                       'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(), 'poly': pts(z.Outline())})
    j = {fp.GetReference(): fp for fp in b.GetFootprints()}['J701301']
    tgt = []
    pads = {f'{fp.GetReference()}.{p.GetNumber()}': p for fp in b.GetFootprints() for p in fp.Pads()}
    for h in plan['new_connector_tie_hardware_pads']:
        q = pads[h]
        tgt.append({'pad': h, 'xy': [q.GetPosition().x / MM, q.GetPosition().y / MM], 'net': q.GetNetname()})
    lands = {p.GetNumber(): [p.GetPosition().x / MM, p.GetPosition().y / MM] for p in j.Pads()}
    site = {'outline': pts(ol), 'obstacles': obst, 'template': {'ref': 'J701301', 'xy': [j.GetPosition().x / MM, j.GetPosition().y / MM],
            'rot': j.GetOrientationDegrees(), 'layer': b.GetLayerName(j.GetLayer()), **fp_geom(j), 'lands': lands},
            'targets': tgt, 'new_lands': {p: n for p, n in plan['connectors'][plan['new_ref']]['pads'].items()},
            'footprints_after': len(b.GetFootprints())}
    Path(site_p).write_text(json.dumps(site) + '\n')
    print(json.dumps({'removed': len(gone), 'footprints_after': len(b.GetFootprints()), 'targets': len(tgt)}))


def add(board, plan_p, site_p, out, rec_p, base=None):
    plan = json.loads(Path(plan_p).read_text())
    site = json.loads(Path(site_p).read_text())
    b = pcbnew.LoadBoard(board)
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    if plan['new_ref'] in fps:
        raise SystemExit('STOP: the added reference exists')
    src = fps['J701301']
    nf = pcbnew.Cast_to_FOOTPRINT(src.Duplicate(False)) if hasattr(pcbnew, 'Cast_to_FOOTPRINT') else src.Duplicate(False)
    nf.SetReference(plan['new_ref'])
    b.Add(nf)
    nf.SetPosition(pcbnew.VECTOR2I(int(round(site['xy'][0] * MM)), int(round(site['xy'][1] * MM))))
    c = plan['connectors'][plan['new_ref']]['pads']
    for p in nf.Pads():
        p.SetNet(b.FindNet(c.get(p.GetNumber(), 'AGND')))
    pcbnew.SaveBoard(out, b)
    a = pcbnew.LoadBoard(out)
    before, after = snapshot(pcbnew.LoadBoard(base)), snapshot(a)
    gone = set(plan['removed_refs'])
    chk = {}
    chk['removed_gone'] = all(r not in after['fps'] for r in gone)
    chk['new_only_added'] = sorted(set(after['fps']) - set(before['fps'])) == [plan['new_ref']]
    chk['others_same_pose'] = all(after['fps'][r] == v for r, v in before['fps'].items() if r not in gone)
    chk['locked_kept'] = all(r in after['fps'] for r in plan['kept_locked_refs'])
    exp = {f'{ref}.{p}': n for ref, cc in plan['connectors'].items() for p, n in cc['pads'].items()}
    bad = []
    for k, n in after['pads'].items():
        r = k.split('.')[0]
        if r in exp or k in exp:
            if k in exp and n != exp[k]:
                bad.append(k)
        elif r == plan['new_ref']:
            if n != 'AGND':
                bad.append(k)
        elif before['pads'].get(k) != n:
            bad.append(k)
    chk['pad_nets_as_planned'] = not bad
    chk['zones_edge_tracks_same'] = before['zones'] == after['zones'] and before['edge'] == after['edge'] and after['tracks'] == 0
    nfa = {fp.GetReference(): fp for fp in a.GetFootprints()}[plan['new_ref']]
    uu = {nfa.m_Uuid.AsString()} | {p.m_Uuid.AsString() for p in nfa.Pads()}
    used = {fp.m_Uuid.AsString() for fp in a.GetFootprints() if fp.GetReference() != plan['new_ref']} | \
           {p.m_Uuid.AsString() for fp in a.GetFootprints() if fp.GetReference() != plan['new_ref'] for p in fp.Pads()}
    chk['new_identifiers_unique'] = not (uu & used)
    rec = {'status': 'UNVALIDATED DRAFT; scratch study board, not a proposal', 'base': base, 'board': out,
           'removed': len(gone), 'footprints_before': len(before['fps']), 'footprints_after': len(after['fps']),
           'added': {'ref': plan['new_ref'], 'link': plan['new_link'], 'xy': site['xy'], 'layer': a.GetLayerName(nfa.GetLayer()),
                     'rot_deg': nfa.GetOrientationDegrees(), 'fpid': nfa.GetFPIDAsString(), 'value': nfa.GetValue()},
           'pad_net_differences': bad[:50], 'checks': chk}
    rec['verdict'] = 'PASS' if all(chk.values()) else 'STOP'
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'checks': chk, 'bad': bad[:5]}))
    sys.exit(0 if rec['verdict'] == 'PASS' else 1)


if __name__ == '__main__':
    if sys.argv[1] == 'remove':
        remove(*sys.argv[2:6])
    else:
        add(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7])
