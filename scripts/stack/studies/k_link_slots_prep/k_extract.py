"""K link slot preparation (DS-340 addendum 1, part B): oracle extract of a K board, panel frame (KiCad - (100, 50)).

Run through scripts/kicad/run.sh (pcbnew 10.0.6). Read only.
Usage: k_extract.py BOARD.kicad_pcb OUT.json
Writes: Edge.Cuts loops as polygons (KiCad's board outline builder), board area (outer minus inner loops), mounting
holes (MH_* footprints: centre, drill), per footprint the courtyard polygons per face, every pad's copper polygon with
its layers and net, and the counts of tracks, vias and zones. Unvalidated draft tooling.
"""
import json
import sys

import pcbnew

TX, TY = 100.0, 50.0


def mm(v):
    return round(pcbnew.ToMM(v), 6)


def polys(sps):
    out = []
    for i in range(sps.OutlineCount()):
        o = sps.Outline(i)
        ring = [[mm(o.CPoint(k).x) - TX, mm(o.CPoint(k).y) - TY] for k in range(o.PointCount())]
        holes = []
        for h in range(sps.HoleCount(i)):
            hh = sps.Hole(i, h)
            holes.append([[mm(hh.CPoint(k).x) - TX, mm(hh.CPoint(k).y) - TY] for k in range(hh.PointCount())])
        out.append({'outer': ring, 'holes': holes})
    return out


def main(board_path, out_path):
    b = pcbnew.LoadBoard(board_path)
    outl = pcbnew.SHAPE_POLY_SET()
    ok = b.GetBoardPolygonOutlines(outl, True)
    cu = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
    fps, holes = [], []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        crt = {}
        for side, layer in (('F', pcbnew.F_CrtYd), ('B', pcbnew.B_CrtYd)):
            s = fp.GetCourtyard(layer)
            if s.OutlineCount():
                crt[side] = polys(s)
        pads = []
        for p in fp.Pads():
            layers = [n for n in cu if p.IsOnLayer(b.GetLayerID(n))]
            poly = None
            for n in ('F.Cu', 'B.Cu') + tuple(cu):
                if n in layers:
                    s = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(s, b.GetLayerID(n), 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                    poly = polys(s)
                    break
            dr = p.GetDrillSize()
            pads.append({'pad': p.GetNumber(), 'net': p.GetNetname(), 'layers': layers, 'poly': poly,
                         'drill_mm': [mm(dr.x), mm(dr.y)] if dr.x else None,
                         'xy': [mm(p.GetPosition().x) - TX, mm(p.GetPosition().y) - TY]})
        rec = {'ref': ref, 'side': 'B' if fp.GetLayer() == pcbnew.B_Cu else 'F', 'courtyard': crt, 'pads': pads,
               'xy': [mm(fp.GetPosition().x) - TX, mm(fp.GetPosition().y) - TY]}
        fps.append(rec)
        if ref.startswith('MH_'):
            d = [x for x in pads if x['drill_mm']]
            holes.append({'id': ref[3:], 'center': d[0]['xy'] if d else rec['xy'], 'diameter_mm': d[0]['drill_mm'][0] if d else None})
    loops = polys(outl)
    out = {'board': board_path, 'outline_ok': bool(ok), 'outline': loops, 'outline_area_mm2': round(outl.Area() / 1e12, 4),
           'edge_cuts_items': sum(1 for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts),
           'copper_layers': cu, 'counts': {'tracks': sum(1 for t in b.GetTracks() if t.GetClass() != 'PCB_VIA'),
                                           'vias': sum(1 for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'), 'zones': len(list(b.Zones()))},
           'mounting_holes': sorted(holes, key=lambda h: h['id']), 'footprints': fps}
    json.dump(out, open(out_path, 'w'))
    print('outline loops', len(loops), 'inner', sum(len(l['holes']) for l in loops), 'area', out['outline_area_mm2'],
          'holes', len(holes), 'footprints', len(fps), out['counts'])


if __name__ == '__main__':
    main(*sys.argv[1:3])
