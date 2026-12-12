"""JR pilot 2: -12V fill islands on In3.Cu after a refill, in memory (oracle; the board file is not saved).

Usage: python3 s2_islands.py BOARD OUT.json
Each filled island of the -12V In3.Cu zone with its area, bounds, and the -12V vias and plated holes inside it; the
largest island is the main fill. An island other than the main one that holds -12V copper is joined when the native
connectivity (after the refill) puts its first -12V item in one cluster with a -12V item of the main island, through
any copper on any layer; otherwise it must be joined (brief).
JR pilot 5 adds 'surface': each filled island of the AGND surface pours on F.Cu and B.Cu with its rings and the AGND vias
and plated holes inside it (the "local fill" of class 6 rung c). Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402  JR pilot 4: -12V layer of the branch (In3.Cu fill on 6L, In4.Cu plane on 8L)

MM = 1e6


def main(board_p, out_p):
    b = pcbnew.LoadBoard(board_p)
    ROLE = S.roles({6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()])   # the oracle does not see JR4_STACK
    LAYER = b.GetLayerID(ROLE['M12_LAYER'])
    if not pcbnew.ZONE_FILLER(b).Fill(b.Zones()):
        raise SystemExit('refill failed')
    net = b.FindNet('-12V').GetNetCode()
    pts = [('via', t.m_Uuid.AsString(), t.GetPosition()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == net]
    pts += [(f'{fp.GetReference()}.{p.GetNumber()}', p.m_Uuid.AsString(), p.GetPosition()) for fp in b.GetFootprints() for p in fp.Pads()
            if p.GetNetCode() == net and p.HasHole()]
    out = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != net or not z.IsOnLayer(LAYER):
            continue
        polys = z.GetFilledPolysList(LAYER)
        for i in range(polys.OutlineCount()):
            o = polys.Outline(i)
            bb = o.BBox()
            inside = [{'item': k, 'uuid': u} for k, u, c in pts if polys.Contains(c, i)]
            ring = lambda r: [[round(r.CPoint(k).x / MM, 4), round(r.CPoint(k).y / MM, 4)] for k in range(r.PointCount())]
            out.append({'zone': z.GetZoneName(), 'area_mm2': round(abs(o.Area()) / MM / MM, 3),
                        'bbox_mm': [round(bb.GetLeft() / MM, 3), round(bb.GetTop() / MM, 3), round(bb.GetRight() / MM, 3), round(bb.GetBottom() / MM, 3)],
                        'minus12v_items': inside, 'rings': {'outline': ring(o), 'holes': [ring(polys.Hole(i, h)) for h in range(polys.HoleCount(i))]}})
    out.sort(key=lambda x: -x['area_mm2'])
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    items = {t.m_Uuid.AsString(): t for t in b.GetTracks()}
    items.update({p.m_Uuid.AsString(): p for fp in b.GetFootprints() for p in fp.Pads()})
    main_items = {it['uuid'] for it in out[0]['minus12v_items']} if out else set()
    for k, x in enumerate(out):
        x['main'] = k == 0
        x['holds_minus12v_copper'] = bool(x['minus12v_items'])
        x['connected_to_main'] = None
        if k > 0 and x['minus12v_items']:
            cluster = {g.m_Uuid.AsString() for g in conn.GetConnectedItems(items[x['minus12v_items'][0]['uuid']])}
            x['connected_to_main'] = bool(cluster & main_items)
        x['needs_join'] = k > 0 and bool(x['minus12v_items']) and not x['connected_to_main']
    planes = []
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for lid in z.GetLayerSet().Seq():
            ln = b.GetLayerName(lid)
            if ln in ROLE['PLANE_LAYERS'] + [ROLE['M12_LAYER']]:
                fp = z.GetFilledPolysList(lid)
                ar = sorted((round(abs(fp.Outline(i).Area()) / MM / MM, 3) for i in range(fp.OutlineCount())), reverse=True)
                planes.append({'zone': z.GetZoneName(), 'net': z.GetNetname(), 'layer': ln, 'islands': len(ar), 'area_mm2': round(sum(ar), 3),
                               'largest_mm2': ar[0] if ar else 0.0})
    gnd = b.FindNet('AGND').GetNetCode()
    gpts = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == gnd]
    gpts += [p.GetPosition() for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetCode() == gnd and p.HasHole()]
    surface = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != gnd:
            continue
        for ln in ('F.Cu', 'B.Cu'):
            lid = b.GetLayerID(ln)
            if not z.IsOnLayer(lid):
                continue
            polys = z.GetFilledPolysList(lid)
            for i in range(polys.OutlineCount()):
                o = polys.Outline(i)
                ring = lambda r: [[round(r.CPoint(k).x / MM, 4), round(r.CPoint(k).y / MM, 4)] for k in range(r.PointCount())]
                surface.append({'zone': z.GetZoneName(), 'layer': ln, 'area_mm2': round(abs(o.Area()) / MM / MM, 3),
                                'agnd_vias_or_plated_holes_inside': sum(1 for c in gpts if polys.Contains(c, i)),
                                'rings': {'outline': ring(o), 'holes': [ring(polys.Hole(i, h)) for h in range(polys.HoleCount(i))]}})
    surface.sort(key=lambda x: (x['layer'], -x['area_mm2']))
    Path(out_p).write_text(json.dumps({'stack': {6: '6l', 8: '8l', 10: '10l'}[b.GetCopperLayerCount()], 'minus12v_layer': ROLE['M12_LAYER'], 'planes': planes, 'islands': out, 'count': len(out), 'needing_join': [{k: v for k, v in x.items() if k != 'rings'} for x in out if x['needs_join']], 'surface': surface}) + '\n')
    print(ROLE['M12_LAYER'], '-12V islands', len(out), 'needing join', sum(x['needs_join'] for x in out), [x['area_mm2'] for x in out][:6])


if __name__ == '__main__':
    main(*sys.argv[1:3])
