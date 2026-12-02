"""JR pilot 4 (brief Revision 1, DS-313): the scratch eight-layer copy of the stage 1 board (oracle).

Usage: python3 s8_make.py STAGE1_BOARD OUT_BOARD RECORD.json   (through scripts/kicad/run.sh; OUT_BOARD's folder holds
the project file, which SaveBoard writes and the caller compares)
Steps, in order:
 1. load the stage 1 board and record its footprints, pads, nets, Edge.Cuts shapes and zones;
 2. set the copper layer count to 8 (board and design settings); In5.Cu and In6.Cu are new signal layers; the stage 1
    board has no stackup section and none is added (dielectric thicknesses are not modelled);
 3. move the +12V plane area from In4.Cu to In5.Cu, renamed ...:+12V_plane:In5.Cu (same outline and settings);
 4. remove the -12V fill area on In3.Cu;
 5. add a -12V plane area on In4.Cu: a copy of the +12V plane area (same outline, clearance, priority, pad connection,
    island removal, thickness), net -12V, name ...:-12V_plane:In4.Cu, UUID fixed from its name;
 6. copy the In4.Cu no-signal rule area onto In5.Cu (jr-pilot:no-signal:In5.Cu, UUID fixed); the In1.Cu and In4.Cu
    no-signal areas stay as they are;
 7. save with every zone unfilled, as the stage 1 board is saved (a saved fill would change the router's starting
    connectivity, so classes 1 to 9 would not run on the same basis as 6L); the planes are checked after an in-memory
    refill by the caller (s2_islands.py);
 8. reload the saved board and compare footprints (pose, side, lock, UUID), pads (net, layers, shape, size, position),
    nets, Edge.Cuts shapes and the remaining zones with step 1. Any difference is a STOP (exit 1).
No footprint, pad, net, rule file or outline is changed. Unvalidated draft tooling; a scratch study board, not a proposal.
"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

import pcbnew

NS = uuid.UUID('6f1d1f0e-5a8c-4c7e-9f36-0b5a3c2e4d81')   # fixed namespace of this study's added items


def kiid(name):
    return pcbnew.KIID(str(uuid.uuid5(NS, name)))


def snapshot(b):
    fps = {fp.GetReference(): [fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, b.GetLayerName(fp.GetLayer()),
                               round(fp.GetOrientationDegrees(), 6), fp.IsLocked()] for fp in b.GetFootprints()}
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            k = f'{fp.GetReference()}.{p.GetNumber()}.{p.m_Uuid.AsString()}'
            ls = p.GetLayerSet()
            pads[k] = [p.GetNetname(), p.GetAttribute(), p.GetPosition().x, p.GetPosition().y, p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y,
                       p.GetDrillSize().x, p.HasHole(), sorted(int(l) for l in ls.Seq())]
    nets = sorted(str(n) for n in b.GetNetsByName().keys())
    edge = sorted([d.GetShape(), d.GetStart().x, d.GetStart().y, d.GetEnd().x, d.GetEnd().y] for d in b.GetDrawings()
                  if d.GetLayer() == pcbnew.Edge_Cuts and d.Type() == pcbnew.PCB_SHAPE_T)
    zones = {z.m_Uuid.AsString(): [z.GetZoneName(), z.GetNetname(), sorted(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), z.GetIsRuleArea(),
                                   [[z.Outline().CVertex(i).x, z.Outline().CVertex(i).y] for i in range(z.Outline().TotalVertices())]]
             for z in b.Zones()}
    tracks = sorted([t.m_Uuid.AsString(), t.GetNetname(), t.Type()] for t in b.GetTracks())
    return {'footprints': fps, 'pads': pads, 'nets': [str(n) for n in nets], 'edge': edge, 'zones': zones, 'tracks': tracks}


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def zone_by(b, frag):
    zs = [z for z in b.Zones() if frag in z.GetZoneName()]
    assert len(zs) == 1, (frag, [z.GetZoneName() for z in zs])
    return zs[0]


def main(src, out, rec_p):
    b = pcbnew.LoadBoard(src)
    assert b.GetCopperLayerCount() == 6
    before = snapshot(b)
    steps = []
    b.SetCopperLayerCount(8)
    b.GetDesignSettings().SetCopperLayerCount(8)
    steps.append({'step': 2, 'copper_layers': b.GetCopperLayerCount(),
                  'copper_layer_names': [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()],
                  'stackup': 'the stage 1 board has no stackup section (m_HasStackup false) and none is added; dielectric '
                             'thicknesses are not modelled'})
    p12 = zone_by(b, ':+12V_plane:In4.Cu')
    old12 = p12.GetZoneName()
    p12.UnFill()
    p12.SetLayer(b.GetLayerID('In5.Cu'))
    p12.SetZoneName(old12.replace(':In4.Cu', ':In5.Cu'))
    steps.append({'step': 3, 'zone': p12.GetZoneName(), 'uuid': p12.m_Uuid.AsString(), 'from': 'In4.Cu', 'to': 'In5.Cu', 'net': p12.GetNetname()})
    m12 = zone_by(b, ':-12V_plane:In3.Cu')
    m12_uuid = m12.m_Uuid.AsString()
    steps.append({'step': 4, 'removed_zone': m12.GetZoneName(), 'uuid': m12_uuid})
    b.Remove(m12)
    nz = pcbnew.Cast_to_ZONE(p12.Duplicate(False)) if hasattr(pcbnew, 'Cast_to_ZONE') else p12.Duplicate(False)
    name = old12.replace(':+12V_plane:In4.Cu', ':-12V_plane:In4.Cu')
    nz.SetParent(b)
    nz.SetUuid(kiid(name))
    nz.SetLayer(b.GetLayerID('In4.Cu'))
    nz.SetNet(b.FindNet('-12V'))
    nz.SetZoneName(name)
    b.Add(nz)
    steps.append({'step': 5, 'zone': name, 'uuid': nz.m_Uuid.AsString(), 'net': nz.GetNetname(), 'layer': 'In4.Cu', 'outline': 'the +12V plane area outline',
                  'clearance_mm': pcbnew.ToMM(nz.GetLocalClearance() or 0), 'priority': nz.GetAssignedPriority(),
                  'pad_connection': int(nz.GetPadConnection()), 'island_removal': int(nz.GetIslandRemovalMode()),
                  'min_thickness_mm': pcbnew.ToMM(nz.GetMinThickness())})
    ns4 = zone_by(b, 'jr-pilot:no-signal:In4.Cu')
    ns5 = pcbnew.Cast_to_ZONE(ns4.Duplicate(False)) if hasattr(pcbnew, 'Cast_to_ZONE') else ns4.Duplicate(False)
    ns5.SetParent(b)
    ns5.SetUuid(kiid('jr-pilot:no-signal:In5.Cu'))
    ns5.SetLayer(b.GetLayerID('In5.Cu'))
    ns5.SetZoneName(ns4.GetZoneName().replace('In4.Cu', 'In5.Cu'))
    b.Add(ns5)
    steps.append({'step': 6, 'rule_area': ns5.GetZoneName(), 'uuid': ns5.m_Uuid.AsString(), 'tracks_allowed': not ns5.GetDoNotAllowTracks(),
                  'vias_allowed': not ns5.GetDoNotAllowVias(), 'kept': [z.GetZoneName() for z in b.Zones() if 'jr-pilot:no-signal:' in z.GetZoneName()]})
    filled_before = sum(1 for z in b.Zones() if z.IsFilled())
    for z in b.Zones():
        z.UnFill()
    pcbnew.SaveBoard(out, b)
    a_board = pcbnew.LoadBoard(out)
    filled_after = sum(1 for z in a_board.Zones() if z.IsFilled())
    steps.append({'step': 7, 'saved': out, 'zones_filled_in_file': filled_after, 'zones_filled_before_unfill': filled_before,
                  'fill_state': 'saved unfilled, as the stage 1 board (no filled polygons); the plane check refills in memory (s2_islands.py)'})
    a = snapshot(a_board)
    zb, za = dict(before['zones']), dict(a['zones'])
    changed_zones = {'moved': [p12.m_Uuid.AsString()], 'removed': [m12_uuid],
                     'added': [nz.m_Uuid.AsString(), ns5.m_Uuid.AsString()]}
    for u in changed_zones['moved'] + changed_zones['removed']:
        zb.pop(u, None)
    for u in changed_zones['moved'] + changed_zones['added']:
        za.pop(u, None)
    cmp = {k: before[k] == a[k] for k in ('footprints', 'pads', 'nets', 'edge', 'tracks')}
    cmp['other_zones'] = zb == za
    moved_outline = before['zones'][p12.m_Uuid.AsString()][4] == a['zones'][p12.m_Uuid.AsString()][4]
    new_outline = before['zones'][p12.m_Uuid.AsString()][4] == a['zones'][nz.m_Uuid.AsString()][4]
    rec = {'brief': 'DS-313 Revision 1, JR pilot 4, branch 8L scratch copy', 'status': 'UNVALIDATED DRAFT; scratch study board, not a proposal',
           'source': src, 'output': out, 'steps': steps,
           'layers_after': {'F.Cu': 'signals, AGND surface fill', 'In1.Cu': 'AGND plane', 'In2.Cu': 'signals', 'In3.Cu': 'signals (-12V fill removed)',
                            'In4.Cu': '-12V plane (new, +12V plane outline)', 'In5.Cu': '+12V plane (moved from In4.Cu)', 'In6.Cu': 'signals (new)',
                            'B.Cu': 'signals, AGND surface fill'},
           'zones_after': {u: v[:4] for u, v in a['zones'].items() if not v[3]},
           'no_signal_areas_after': sorted(v[0] for v in a['zones'].values() if v[3] and 'no-signal' in v[0]),
           'unchanged': cmp, 'moved_plane_outline_unchanged': moved_outline, 'new_plane_outline_equals_plus12v': new_outline,
           'snapshot_sha256': {k: h(before[k]) for k in ('footprints', 'pads', 'nets', 'edge')},
           'dielectrics': 'NOT MODELLED: no stackup section in the board file; thickness, dielectric and aspect ratio are NOT RUN'}
    ok = all(cmp.values()) and moved_outline and new_outline and filled_after == 0
    rec['verdict'] = 'PASS' if ok else 'STOP'
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'unchanged': cmp, 'zones': [v[:3] for v in rec['zones_after'].values()], 'no_signal': rec['no_signal_areas_after']}))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
