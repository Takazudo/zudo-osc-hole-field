"""JR pilot stage 0: oracle extract of one JR board copy (read only).

Usage (oracle): python3 s0_extract.py BOARD OUT.json
Writes copper counts, layer types, net classes as the board resolves them, every zone (pours, keep-outs, rule
areas) with its polygon in board coordinates, and every footprint with its pads and courtyard polygons. Board
coordinates are KiCad millimetres; the panel frame is board less (100, 50). Unvalidated draft tooling.
"""
import hashlib
import json
import sys

import pcbnew

MM = 1e6


def mm(v):
    return round(v / MM, 4)


def poly_rings(sps):
    out = []
    for i in range(sps.OutlineCount()):
        ring = sps.Outline(i)
        pts = [[mm(ring.CPoint(k).x), mm(ring.CPoint(k).y)] for k in range(ring.PointCount())]
        holes = []
        for h in range(sps.HoleCount(i)):
            hr = sps.Hole(i, h)
            holes.append([[mm(hr.CPoint(k).x), mm(hr.CPoint(k).y)] for k in range(hr.PointCount())])
        out.append({'outline': pts, 'holes': holes})
    return out


def layer_names(board, lset):
    return [board.GetLayerName(l) for l in lset.Seq()]


def main(board_path, out_path):
    board = pcbnew.LoadBoard(board_path)
    ds = board.GetDesignSettings()
    res = {'board': board_path, 'board_sha256': hashlib.sha256(open(board_path, 'rb').read()).hexdigest()}
    segs = arcs = vias = 0
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
        elif t.Type() == pcbnew.PCB_ARC_T:
            arcs += 1
        else:
            segs += 1
    res['copper'] = {'tracks': segs, 'arcs': arcs, 'vias': vias}
    copper = []
    for lid in board.GetEnabledLayers().CuStack():
        copper.append({'id': int(lid), 'name': board.GetLayerName(lid),
                       'type': pcbnew.LAYER.ShowType(board.GetLayerType(lid))})
    res['copper_layers'] = copper
    ns = ds.m_NetSettings
    res['min_track_width_mm'] = mm(ds.m_TrackMinWidth)
    nets = {}
    for name, net in board.GetNetsByName().items():
        n = str(name)
        if not n:
            continue
        nets[n] = net.GetNetClassName()
    res['net_class_of'] = nets
    zones = []
    for z in board.Zones():
        row = {'uuid': z.m_Uuid.AsString(), 'name': z.GetZoneName(), 'net': z.GetNetname(),
               'layers': layer_names(board, z.GetLayerSet()), 'priority': z.GetAssignedPriority(),
               'rule_area': bool(z.GetIsRuleArea())}
        if z.GetIsRuleArea():
            row['disallow'] = {'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(),
                               'pads': z.GetDoNotAllowPads(), 'zone_fills': z.GetDoNotAllowZoneFills(),
                               'footprints': z.GetDoNotAllowFootprints()}
        else:
            lc = z.GetLocalClearance()
            row['clearance_mm'] = mm(lc.value()) if hasattr(lc, 'value') and lc.has_value() else (mm(lc) if isinstance(lc, int) else None)
            row['min_thickness_mm'] = mm(z.GetMinThickness())
            row['pad_connection'] = int(z.GetPadConnection())
            row['island_removal'] = int(z.GetIslandRemovalMode())
        row['polygon'] = poly_rings(z.Outline())
        row['area_mm2'] = round(z.Outline().Area() / MM / MM, 4)
        zones.append(row)
    res['zones'] = zones
    fps = []
    for fp in board.GetFootprints():
        back = fp.GetLayer() == pcbnew.B_Cu
        cy = {}
        for lname, lid in (('F.CrtYd', pcbnew.F_CrtYd), ('B.CrtYd', pcbnew.B_CrtYd)):
            sps = fp.GetCourtyard(lid)
            if sps.OutlineCount():
                cy[lname] = poly_rings(sps)
        pads = []
        for p in fp.Pads():
            attr = p.GetAttribute()
            bb = p.GetBoundingBox()
            pads.append({'num': p.GetNumber(), 'net': p.GetNetname(), 'xy': [mm(p.GetPosition().x), mm(p.GetPosition().y)],
                         'bbox': [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())],
                         'attr': {pcbnew.PAD_ATTRIB_PTH: 'PTH', pcbnew.PAD_ATTRIB_NPTH: 'NPTH', pcbnew.PAD_ATTRIB_SMD: 'SMD',
                                  pcbnew.PAD_ATTRIB_CONN: 'CONN'}.get(attr, str(attr)),
                         'layers': [n for n in layer_names(board, p.GetLayerSet()) if n.endswith('.Cu')],
                         'uuid': p.m_Uuid.AsString()})
        fps.append({'ref': fp.GetReference(), 'value': fp.GetValue(), 'fpid': fp.GetFPIDAsString(),
                    'xy': [mm(fp.GetPosition().x), mm(fp.GetPosition().y)], 'angle': round(fp.GetOrientationDegrees(), 4),
                    'back': back, 'locked': fp.IsLocked(), 'uuid': fp.m_Uuid.AsString(), 'courtyard': cy, 'pads': pads})
    res['footprints'] = fps
    edge = []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            edge.append({'shape': d.GetShapeStr(), 'start': [mm(d.GetStart().x), mm(d.GetStart().y)],
                         'end': [mm(d.GetEnd().x), mm(d.GetEnd().y)]})
    res['edge_cuts'] = edge
    with open(out_path, 'w') as f:
        json.dump(res, f, indent=0, sort_keys=True)
    print('footprints', len(fps), 'zones', len(zones), res['copper'], [c['type'] for c in copper])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
