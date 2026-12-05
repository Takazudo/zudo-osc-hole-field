"""Variant rebuild on eight layers (DS-325, brief Revision 2): the pilot 4 eight-layer transform (jr_pilot4/s8_make.py,
copied here) applied to a final six-layer variant copy mnta-<board> (oracle).

Changes against jr_pilot4/s8_make.py, each needed to run on the bare mnta- copies and on JL and K:
 a. any board id: the plane zones are found by the generator name suffix (':+12V_plane:In4.Cu', ':-12V_plane:In3.Cu'),
    which JR and JL both carry; the source need not be JR's prepared stage 1 board;
 b. K: a copy with no zone takes step 2 only (layer table); steps 3 to 5 run only on a copy that has both plane zones,
    and a copy with zones but without them is a STOP;
 c. step 6 (the jr-pilot no-signal copy onto In5.Cu) is removed: the mnta- copies have no jr-pilot rule areas and the
    brief writes no rule area;
 d. the record names the board and the source instead of the pilot.
 e. (DS-328, revision v8r2) the moved +12V plane and the new -12V plane take the generator's UUIDs,
    stable_uuid(board, 'pour', '<name>:<layer>') of scripts/pcbgen/uuid_tools.py, so the plane step recognises them
    (revision v8 kept the +12V plane's In4.Cu UUID and gave the -12V plane the pilot 4 namespace UUID).

The pilot's original description follows.
JR pilot 4 (brief Revision 1, DS-313): the scratch eight-layer copy of the stage 1 board (oracle).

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

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402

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
    planes = [z for z in b.Zones() if z.GetZoneName().endswith((':+12V_plane:In4.Cu', ':-12V_plane:In3.Cu'))]
    changed_zones = {'moved': [], 'removed': [], 'added': []}
    p12 = nz = p12_old = None
    if planes:
        p12 = zone_by(b, ':+12V_plane:In4.Cu')
        old12 = p12.GetZoneName()
        p12.UnFill()
        p12.SetLayer(b.GetLayerID('In5.Cu'))
        p12.SetZoneName(old12.replace(':In4.Cu', ':In5.Cu'))
        board_id = old12.split(':')[1]
        p12_old = p12.m_Uuid.AsString()
        p12.SetUuid(pcbnew.KIID(stable_uuid(board_id, 'pour', '+12V_plane:In5.Cu')))
        steps.append({'step': 3, 'zone': p12.GetZoneName(), 'uuid': p12.m_Uuid.AsString(), 'from': 'In4.Cu', 'to': 'In5.Cu', 'net': p12.GetNetname()})
        m12 = zone_by(b, ':-12V_plane:In3.Cu')
        m12_uuid = m12.m_Uuid.AsString()
        steps.append({'step': 4, 'removed_zone': m12.GetZoneName(), 'uuid': m12_uuid})
        b.Remove(m12)
        nz = pcbnew.Cast_to_ZONE(p12.Duplicate(False)) if hasattr(pcbnew, 'Cast_to_ZONE') else p12.Duplicate(False)
        name = old12.replace(':+12V_plane:In4.Cu', ':-12V_plane:In4.Cu')
        nz.SetParent(b)
        nz.SetUuid(pcbnew.KIID(stable_uuid(board_id, 'pour', '-12V_plane:In4.Cu')))
        nz.SetLayer(b.GetLayerID('In4.Cu'))
        nz.SetNet(b.FindNet('-12V'))
        nz.SetZoneName(name)
        b.Add(nz)
        steps.append({'step': 5, 'zone': name, 'uuid': nz.m_Uuid.AsString(), 'net': nz.GetNetname(), 'layer': 'In4.Cu', 'outline': 'the +12V plane area outline',
                      'clearance_mm': pcbnew.ToMM(nz.GetLocalClearance() or 0), 'priority': nz.GetAssignedPriority(),
                      'pad_connection': int(nz.GetPadConnection()), 'island_removal': int(nz.GetIslandRemovalMode()),
                      'min_thickness_mm': pcbnew.ToMM(nz.GetMinThickness())})
        changed_zones = {'moved': [p12_old, p12.m_Uuid.AsString()], 'removed': [m12_uuid], 'added': [nz.m_Uuid.AsString()]}
    elif len(list(b.Zones())):
        raise SystemExit('STOP: the copy has zones but not the +12V In4.Cu and -12V In3.Cu plane zones')
    else:
        steps.append({'step': '3-5', 'skipped': 'the copy carries no zone (layer table only; its planes enter at the prepare step)'})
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
    for u in changed_zones['moved'][:1] + changed_zones['removed']:
        zb.pop(u, None)
    for u in changed_zones['moved'][1:] + changed_zones['added']:
        za.pop(u, None)
    cmp = {k: before[k] == a[k] for k in ('footprints', 'pads', 'nets', 'edge', 'tracks')}
    cmp['other_zones'] = zb == za
    moved_outline = p12 is None or before['zones'][p12_old][4] == a['zones'][p12.m_Uuid.AsString()][4]
    new_outline = nz is None or before['zones'][p12_old][4] == a['zones'][nz.m_Uuid.AsString()][4]
    rec = {'brief': 'DS-325, variant rebuild on eight layers, Revision 2 (transform from jr_pilot4/s8_make.py)', 'status': 'UNVALIDATED DRAFT',
           'source': src, 'output': out, 'steps': steps,
           'copper_layers_after': [a_board.GetLayerName(l) for l in a_board.GetEnabledLayers().CuStack()], 'changed_zones': changed_zones,
           'zones_after': {u: v[:4] for u, v in a['zones'].items() if not v[3]},
           'unchanged': cmp, 'moved_plane_outline_unchanged': moved_outline, 'new_plane_outline_equals_plus12v': new_outline,
           'snapshot_sha256': {k: h(before[k]) for k in ('footprints', 'pads', 'nets', 'edge')},
           'dielectrics': 'NOT MODELLED: no stackup section in the board file; thickness, dielectric and aspect ratio are NOT RUN'}
    ok = all(cmp.values()) and moved_outline and new_outline and filled_after == 0
    rec['verdict'] = 'PASS' if ok else 'STOP'
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'unchanged': cmp, 'zones': [v[:3] for v in rec['zones_after'].values()]}))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
