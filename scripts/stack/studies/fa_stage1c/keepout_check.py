#!/usr/bin/env python3
"""DS-375 K keep-out check (KiCad 10.0.6 through scripts/kicad/run.sh).

  keepout_check.py ZONES_BOARD TARGET_BOARD OUT.json

Reads every rule area (keep-out zone) of ZONES_BOARD and lists each TARGET_BOARD item that overlaps it by a
positive area: pad copper on a zone layer, a courtyard on the zone's side, an inner Edge.Cuts loop (slot or
cut-out), and a drilled hole. The check is geometric and does not depend on the zone's keep-out flags; the flags
are recorded per zone.
"""
import json
import sys

import pcbnew

MIN_AREA_MM2 = 1e-6


def area_mm2(poly):
    return poly.Area() / 1e12


def overlap(zone_poly, item_poly):
    a = pcbnew.SHAPE_POLY_SET(zone_poly)
    a.BooleanIntersection(item_poly)
    return round(area_mm2(a), 6)


def zone_rows(board):
    out = []
    for z in board.Zones():
        if not z.GetIsRuleArea():
            continue
        out.append((z, {
            'name': z.GetZoneName(),
            'layers': [board.GetLayerName(l) for l in z.GetLayerSet().Seq()],
            'flags': {'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(),
                      'pads': z.GetDoNotAllowPads(), 'footprints': z.GetDoNotAllowFootprints(),
                      'zone_fills': z.GetDoNotAllowZoneFills()},
            'area_mm2': round(area_mm2(z.Outline()), 6)}))
    return out


def items(board):
    rows = []
    err = pcbnew.FromMM(0.001)
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        side = 'B' if fp.IsFlipped() else 'F'
        crt = fp.GetCourtyard(pcbnew.B_CrtYd if side == 'B' else pcbnew.F_CrtYd)
        if crt.OutlineCount():
            rows.append(('courtyard', ref, side, None, pcbnew.SHAPE_POLY_SET(crt)))
        for pad in fp.Pads():
            name = '%s.%s' % (ref, pad.GetNumber())
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if pad.IsOnLayer(layer):
                    p = pcbnew.SHAPE_POLY_SET()
                    pad.TransformShapeToPolygon(p, layer, 0, err, pcbnew.ERROR_INSIDE)
                    rows.append(('pad', name, board.GetLayerName(layer), None, p))
            if pad.HasHole():
                h = pcbnew.SHAPE_POLY_SET()
                pad.TransformHoleToPolygon(h, 0, err, pcbnew.ERROR_INSIDE)
                rows.append(('hole', name, 'all', None, h))
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    for o in range(outline.OutlineCount()):
        for hi in range(outline.HoleCount(o)):
            h = pcbnew.SHAPE_POLY_SET()
            h.AddOutline(outline.Hole(o, hi))
            bb = h.BBox()
            rows.append(('inner_edge_loop', 'loop@%.3f,%.3f' % (pcbnew.ToMM(bb.Centre().x), pcbnew.ToMM(bb.Centre().y)),
                         'all', None, h))
    return rows


def main(zones_path, target_path, out_path):
    zb = pcbnew.LoadBoard(zones_path)
    tb = pcbnew.LoadBoard(target_path)
    its = items(tb)
    report = []
    for z, row in zone_rows(zb):
        zl = set(row['layers'])
        hits = []
        for kind, name, layer, _, poly in its:
            if kind == 'pad' and layer not in zl:
                continue
            if kind == 'courtyard' and ('%s.Cu' % layer) not in zl:
                continue
            a = overlap(z.Outline(), poly)
            if a > MIN_AREA_MM2:
                hits.append({'kind': kind, 'item': name, 'layer': layer, 'overlap_mm2': a})
        row['inside'] = hits
        report.append(row)
    json.dump({'zones_board': zones_path, 'target_board': target_path, 'zones': report},
              open(out_path, 'w'), indent=1, sort_keys=True)
    print('zones %d, zones with items %d, items %d' % (len(report), sum(1 for r in report if r['inside']),
                                                         sum(len(r['inside']) for r in report)))


if __name__ == '__main__':
    main(*sys.argv[1:4])
