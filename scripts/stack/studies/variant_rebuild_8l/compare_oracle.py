"""Variant rebuild on eight layers (DS-325): item-by-item comparison of a converted copy with its six-layer reference
(oracle, read only). Usage: compare_oracle.py REF_BOARD NEW_BOARD OUT.json
Footprints (reference, footprint id, position, rotation, face, lock, UUID, attributes), every footprint field (text,
position, visibility, size, thickness, layer), pads (net, attribute, shape, size, drill, position, layer names),
tracks and vias, zones and rule areas (name, net, layers, rule-area flags, priority, clearance, outline), graphic
drawings and the copper layer list. Zones are compared by UUID; the named zone changes of the conversion are reported
apart. Unvalidated draft tooling."""
import json
import sys

import pcbnew


def lname(b, ls):
    return sorted(b.GetLayerName(l) for l in ls.Seq())


def snap(path):
    b = pcbnew.LoadBoard(path)
    fps, fields, pads = {}, {}, {}
    for fp in b.GetFootprints():
        r = fp.GetReference()
        fps[r] = [fp.GetFPIDAsString(), fp.GetPosition().x, fp.GetPosition().y, round(fp.GetOrientationDegrees(), 6),
                  b.GetLayerName(fp.GetLayer()), fp.IsLocked(), fp.m_Uuid.AsString(), fp.GetAttributes()]
        for f in fp.GetFields():
            fields[f'{r}.{f.GetName()}'] = [f.GetText(), f.GetPosition().x, f.GetPosition().y, f.IsVisible(), f.GetTextWidth(),
                                           f.GetTextHeight(), f.GetTextThickness(), b.GetLayerName(f.GetLayer())]
        for p in fp.Pads():
            pads[f'{r}.{p.GetNumber()}.{p.m_Uuid.AsString()}'] = [p.GetNetname(), p.GetAttribute(), int(p.GetShape(pcbnew.F_Cu)),
                p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y, p.GetDrillSize().x, p.GetDrillSize().y,
                p.GetPosition().x, p.GetPosition().y, lname(b, p.GetLayerSet())]
    tracks = {t.m_Uuid.AsString(): [t.Type(), t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                                    t.GetWidth(), lname(b, t.GetLayerSet())] for t in b.GetTracks()}
    zones = {}
    for z in b.Zones():
        o = z.Outline()
        zones[z.m_Uuid.AsString()] = {'name': z.GetZoneName(), 'net': z.GetNetname(), 'layers': lname(b, z.GetLayerSet()),
            'rule_area': z.GetIsRuleArea(), 'keepout': [z.GetDoNotAllowTracks(), z.GetDoNotAllowVias(), z.GetDoNotAllowPads(),
            z.GetDoNotAllowZoneFills(), z.GetDoNotAllowFootprints()] if z.GetIsRuleArea() else None,
            'priority': z.GetAssignedPriority(), 'clearance': z.GetLocalClearance() or 0, 'min_thickness': z.GetMinThickness(),
            'pad_connection': int(z.GetPadConnection()), 'island_removal': int(z.GetIslandRemovalMode()),
            'outline': [[o.CVertex(i).x, o.CVertex(i).y] for i in range(o.TotalVertices())]}
    draw = sorted([d.GetClass(), b.GetLayerName(d.GetLayer()), d.GetPosition().x, d.GetPosition().y] for d in b.GetDrawings())
    cu = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
    return {'footprints': fps, 'fields': fields, 'pads': pads, 'tracks': tracks, 'zones': zones, 'drawings': draw, 'copper': cu,
            'vias': sum(1 for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T), 'segments': sum(1 for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T)}


def kdiff(a, b):
    ka, kb = set(a), set(b)
    return {'only_ref': sorted(ka - kb), 'only_new': sorted(kb - ka), 'differ': sorted(k for k in ka & kb if a[k] != b[k])}


def main(ref_p, new_p, out_p):
    a, b = snap(ref_p), snap(new_p)
    fpd = kdiff(a['footprints'], b['footprints'])
    pose = [r for r in fpd['differ'] if a['footprints'][r][1:5] != b['footprints'][r][1:5]]
    res = {'reference': ref_p, 'new': new_p, 'copper_ref': a['copper'], 'copper_new': b['copper'],
           'footprints': {'ref': len(a['footprints']), 'new': len(b['footprints']), **fpd, 'pose_or_face_differ': pose},
           'fields': {'count': len(a['fields']), **{k: v[:20] for k, v in kdiff(a['fields'], b['fields']).items()},
                      'differ_count': len(kdiff(a['fields'], b['fields'])['differ'])},
           'pads': {'count': len(a['pads']), **kdiff(a['pads'], b['pads'])},
           'tracks': {'ref_segments': a['segments'], 'new_segments': b['segments'], 'ref_vias': a['vias'], 'new_vias': b['vias'], **kdiff(a['tracks'], b['tracks'])},
           'drawings_equal': a['drawings'] == b['drawings'], 'drawings': len(a['drawings'])}
    zd = kdiff(a['zones'], b['zones'])
    res['zones'] = {'ref': len(a['zones']), 'new': len(b['zones']),
                    'rule_areas_ref': sum(1 for z in a['zones'].values() if z['rule_area']), 'rule_areas_new': sum(1 for z in b['zones'].values() if z['rule_area']),
                    'only_ref': [[u, a['zones'][u]['name'], a['zones'][u]['net'], a['zones'][u]['layers']] for u in zd['only_ref']],
                    'only_new': [[u, b['zones'][u]['name'], b['zones'][u]['net'], b['zones'][u]['layers']] for u in zd['only_new']],
                    'differ': [{'uuid': u, 'name': [a['zones'][u]['name'], b['zones'][u]['name']],
                                'fields': sorted(k for k in a['zones'][u] if a['zones'][u][k] != b['zones'][u][k])} for u in zd['differ']],
                    'new_planes': {z['name']: {k: v for k, v in z.items() if k != 'outline'} | {'outline_vertices': len(z['outline'])}
                                   for z in b['zones'].values() if not z['rule_area'] and '_plane:' in z['name']},
                    'plane_outlines': {z['name']: z['outline'] for z in b['zones'].values() if not z['rule_area'] and '_plane:' in z['name']}}
    nets = lambda s: {k.rsplit('.', 1)[0]: v[0] for k, v in s['pads'].items()}
    res['pad_nets_equal'] = nets(a) == nets(b)
    res['fh12_contact_nets'] = {k: v[0] for k, v in b['pads'].items() if k.startswith('J7')}
    open(out_p, 'w').write(json.dumps(res, indent=1, sort_keys=True) + '\n')
    print(json.dumps({'fp_pose_differ': len(pose), 'fp_only': [len(fpd['only_ref']), len(fpd['only_new'])], 'fields_differ': res['fields']['differ_count'],
                      'pads_differ': len(res['pads']['differ']), 'tracks': [a['segments'], b['segments'], a['vias'], b['vias']],
                      'zones': [len(a['zones']), len(b['zones'])], 'zone_only': [len(zd['only_ref']), len(zd['only_new'])], 'zone_differ': len(zd['differ'])}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
