"""K capacity census for S3 (manager request after DS-343): oracle extract of one board, KiCad frame (mm).

Usage: python3 kc_extract.py BOARD.kicad_pcb OUT.json [REFS.json]   (through scripts/kicad/run.sh; read only)
Writes the board outline (KiCad's outline builder, holes included), per footprint its reference, face, position,
rotation, lock flag, FPID, courtyard polygons per face, and every pad (number, net, copper layers, SMD or through-hole,
copper polygon on its first copper face); every rule area with its layers and flags; counts of tracks, vias and zones.
With REFS.json (a list), only those footprints are written. Unvalidated draft tooling.
"""
import json
import sys

import pcbnew


def mm(v):
    return round(pcbnew.ToMM(v), 5)


def polys(s):
    out = []
    for i in range(s.OutlineCount()):
        o = s.Outline(i)
        holes = [[[mm(s.Hole(i, h).CPoint(k).x), mm(s.Hole(i, h).CPoint(k).y)] for k in range(s.Hole(i, h).PointCount())]
                 for h in range(s.HoleCount(i))]
        out.append({'outer': [[mm(o.CPoint(k).x), mm(o.CPoint(k).y)] for k in range(o.PointCount())], 'holes': holes})
    return out


def main(bp, op, refs_p=None):
    b = pcbnew.LoadBoard(bp)
    want = set(json.load(open(refs_p))) if refs_p else None
    ol = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ol, True)
    fps = []
    for fp in b.GetFootprints():
        r = fp.GetReference()
        if want is not None and r not in want:
            continue
        cy = {}
        for side, l in (('F', pcbnew.F_CrtYd), ('B', pcbnew.B_CrtYd)):
            s = fp.GetCourtyard(l)
            if s.OutlineCount():
                cy[side] = polys(s)
        pads = []
        for p in fp.Pads():
            ls = [n for n in ('F.Cu', 'B.Cu') if p.IsOnLayer(b.GetLayerID(n))]
            s = pcbnew.SHAPE_POLY_SET()
            if ls:
                p.TransformShapeToPolygon(s, b.GetLayerID(ls[0]), 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
            pads.append({'pad': p.GetNumber(), 'net': p.GetNetname(), 'layers': ls, 'th': p.HasHole(),
                         'xy': [mm(p.GetPosition().x), mm(p.GetPosition().y)], 'poly': polys(s) if ls else []})
        fps.append({'ref': r, 'face': 'B' if fp.IsFlipped() else 'F', 'xy': [mm(fp.GetPosition().x), mm(fp.GetPosition().y)],
                    'rot': fp.GetOrientationDegrees(), 'locked': fp.IsLocked(), 'fpid': fp.GetFPIDAsString(),
                    'sheet': fp.GetSheetfile(), 'cy': cy, 'pads': pads})
    ras = []
    for z in b.Zones():
        if z.GetIsRuleArea():
            ras.append({'name': z.GetZoneName(), 'layers': [b.GetLayerName(l) for l in z.GetLayerSet().Seq()],
                        'footprints': z.GetDoNotAllowFootprints(), 'pads': z.GetDoNotAllowPads(), 'tracks': z.GetDoNotAllowTracks(),
                        'vias': z.GetDoNotAllowVias(), 'poly': polys(z.Outline())})
    out = {'board': bp, 'outline': polys(ol), 'footprints': fps, 'rule_areas': ras,
           'counts': {'footprints': len(b.GetFootprints()), 'tracks': len(b.GetTracks()), 'zones': len(b.Zones())}}
    json.dump(out, open(op, 'w'))
    print(json.dumps({'footprints': len(fps), 'rule_areas': len(ras), 'counts': out['counts']}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
