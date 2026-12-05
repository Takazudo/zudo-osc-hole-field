"""Via-site census (DS-311): read one candidate board through the KiCad oracle. Read only; the board is never saved.

Usage: python3 census_oracle.py BOARD OUT.json
Writes, for the host scripts:
  dump      pads (outline polygon per pad, layers, drill), tracks (arcs as 0.1 mm chords), vias, rule areas, Edge.Cuts
            as straight pieces (arcs and circles as chords): the geometry grid_dump.py exports, with arcs allowed
  ratsnest  the open edges of the complete native ratsnest after a zone refill in memory, each with its two ends (the
            method of jr_pilot2/s0_edges.py: per-net clusters from GetConnectedItems, zone-only islands left out, a
            minimum spanning tree over cluster anchors; the edge count must equal GetUnconnectedCount(False))
  fills     every filled copper zone after that refill: net, layer and each island's rings
  counts    SMD pads (all, on a net), footprints per face, each footprint's schematic sheet file, board outline area
Unvalidated draft tooling.
"""
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

import pcbnew

MM = 1e6
CHORD_NM = 100000


def ring(shape_line):
    return [[shape_line.CPoint(k).x, shape_line.CPoint(k).y] for k in range(shape_line.PointCount())]


def arc_points(c, r, a0, sweep):
    n = max(2, int(math.ceil(abs(sweep) * r / CHORD_NM)) + 1)
    return [[int(round(c[0] + r * math.cos(a0 + sweep * i / (n - 1)))), int(round(c[1] + r * math.sin(a0 + sweep * i / (n - 1))))] for i in range(n)]


def arc_of(item):
    c = item.GetCenter()
    s, e = item.GetStart(), item.GetEnd()
    r = math.hypot(s.x - c.x, s.y - c.y)
    a0 = math.atan2(s.y - c.y, s.x - c.x)
    a1 = math.atan2(e.y - c.y, e.x - c.x)
    m = item.GetMid() if hasattr(item, 'GetMid') else item.GetArcMid()
    am = math.atan2(m.y - c.y, m.x - c.x)
    sweep = (a1 - a0) % (2 * math.pi)
    if (am - a0) % (2 * math.pi) > sweep:
        sweep -= 2 * math.pi
    return arc_points((c.x, c.y), r, a0, sweep)


def outline(shape):
    return ring(shape.Outline(0)) if shape.OutlineCount() else []


def anchors(item):
    t = item.Type()
    if t == pcbnew.PCB_PAD_T:
        fp = item.GetParentFootprint()
        ls = item.GetLayerSet()
        kind = 'TH' if item.HasHole() and not item.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else ('B' if ls.Contains(pcbnew.B_Cu) and not ls.Contains(pcbnew.F_Cu) else 'F')
        p = item.GetPosition()
        return [(p.x / MM, p.y / MM, kind, f'{fp.GetReference()}.{item.GetNumber()}')]
    if t == pcbnew.PCB_VIA_T:
        p = item.GetPosition()
        return [(p.x / MM, p.y / MM, 'via', 'via')]
    if t in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T):
        k = {pcbnew.F_Cu: 'F', pcbnew.B_Cu: 'B'}.get(item.GetLayer(), item.GetLayerName())
        a, b = item.GetStart(), item.GetEnd()
        return [(a.x / MM, a.y / MM, k, 'track'), (b.x / MM, b.y / MM, k, 'track')]
    return []


def ratsnest(board):
    conn = board.GetConnectivity()
    conn.RecalculateRatsnest()
    seeds = [p for fp in board.GetFootprints() for p in fp.Pads()] + list(board.GetTracks())
    seen = set()
    clusters = collections.defaultdict(list)
    for item in seeds:
        if item.GetNetCode() <= 0 or item.m_Uuid.AsString() in seen:
            continue
        members = [m for m in conn.GetConnectedItems(item) if m.Type() != pcbnew.PCB_ZONE_T]
        keys = {m.m_Uuid.AsString() for m in members}
        keys.add(item.m_Uuid.AsString())
        seen.update(keys)
        an = []
        for m in [item] + members:
            an += anchors(m)
        clusters[item.GetNetname()].append(sorted(set(an)))
    total = conn.GetUnconnectedCount(False)
    edges = []
    for net in sorted(clusters):
        cs = clusters[net]
        if len(cs) < 2:
            continue
        rest = list(range(1, len(cs)))

        def dist(i, j):
            bd = None
            for a in cs[i]:
                for b in cs[j]:
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    if bd is None or d < bd[0]:
                        bd = (d, a, b)
            return bd
        best = {j: dist(0, j) for j in rest}
        while rest:
            j = min(rest, key=lambda k: (best[k][0], k))
            d, a, b = best[j]
            edges.append({'net': net, 'length_mm': round(d, 4), 'a': {'item': a[3], 'kind': a[2], 'xy': [round(a[0], 4), round(a[1], 4)]},
                          'b': {'item': b[3], 'kind': b[2], 'xy': [round(b[0], 4), round(b[1], 4)]}})
            rest.remove(j)
            for k in rest:
                c = dist(j, k)
                if c[0] < best[k][0]:
                    best[k] = c
    if len(edges) != total:
        raise SystemExit(f'edge count {len(edges)} differs from native {total}')
    return total, edges


def main(board_p, out_p):
    raw = Path(board_p).read_bytes()
    board = pcbnew.LoadBoard(board_p)
    LAYERS = {layer: board.GetLayerName(layer) for layer in board.GetEnabledLayers().CuStack()}
    pads, sheets, faces = [], {}, collections.Counter()
    smd_all = smd_net = 0
    for fp in board.GetFootprints():
        sheets[fp.GetReference()] = fp.GetSheetfile()
        faces[board.GetLayerName(fp.GetLayer())] += 1
        for pad in fp.Pads():
            layers = [name for layer, name in LAYERS.items() if pad.IsOnLayer(layer)]
            poly = outline(pad.GetEffectivePolygon(next(l for l in LAYERS if pad.IsOnLayer(l)), pcbnew.ERROR_INSIDE)) if layers else []
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                smd_all += 1
                smd_net += pad.GetNetCode() > 0
            pads.append({'uuid': pad.m_Uuid.AsString(), 'ref': fp.GetReference(), 'pad': pad.GetNumber(), 'net': pad.GetNetname(),
                         'xy': [pad.GetPosition().x, pad.GetPosition().y], 'layers': layers, 'poly': poly,
                         'drill': pad.GetDrillSize().x if pad.HasHole() else 0, 'npth': pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
                         'smd_attr': pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD, 'fp_side': board.GetLayerName(fp.GetLayer())})
    tracks, vias = [], []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias.append({'uuid': t.m_Uuid.AsString(), 'net': t.GetNetname(), 'xy': [t.GetPosition().x, t.GetPosition().y],
                         'diameter': t.GetWidth(pcbnew.F_Cu), 'drill': t.GetDrillValue()})
            continue
        pts = arc_of(t) if t.Type() == pcbnew.PCB_ARC_T else [[t.GetStart().x, t.GetStart().y], [t.GetEnd().x, t.GetEnd().y]]
        for a, b in zip(pts, pts[1:]):
            tracks.append({'uuid': t.m_Uuid.AsString(), 'net': t.GetNetname(), 'a': a, 'b': b, 'width': t.GetWidth(), 'layer': LAYERS[t.GetLayer()],
                           'arc': t.Type() == pcbnew.PCB_ARC_T})
    keepouts = []
    for z in board.Zones():
        if z.GetIsRuleArea():
            keepouts.append({'name': z.GetZoneName(), 'layers': [n for l, n in LAYERS.items() if z.IsOnLayer(l)], 'poly': outline(z.Outline()),
                             'tracks': z.GetDoNotAllowTracks(), 'vias': z.GetDoNotAllowVias(), 'pads': z.GetDoNotAllowPads()})
    edges, edge_kinds = [], collections.Counter()
    for s in board.GetDrawings():
        if s.GetLayer() != pcbnew.Edge_Cuts:
            continue
        sh = s.GetShape()
        edge_kinds[s.SHAPE_T_asString() if hasattr(s, 'SHAPE_T_asString') else str(sh)] += 1
        if sh == pcbnew.SHAPE_T_SEGMENT:
            pts = [[s.GetStart().x, s.GetStart().y], [s.GetEnd().x, s.GetEnd().y]]
        elif sh == pcbnew.SHAPE_T_ARC:
            pts = arc_of(s)
        elif sh == pcbnew.SHAPE_T_CIRCLE:
            c = s.GetCenter()
            pts = arc_points((c.x, c.y), s.GetRadius(), 0.0, 2 * math.pi)
        elif sh == pcbnew.SHAPE_T_RECT:
            x0, y0, x1, y1 = s.GetStart().x, s.GetStart().y, s.GetEnd().x, s.GetEnd().y
            pts = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
        else:
            raise SystemExit(f'Edge.Cuts shape {sh} not handled')
        for a, b in zip(pts, pts[1:]):
            edges.append([a[0], a[1], b[0], b[1]])
    poly_set = pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(poly_set, False):
        raise SystemExit('board outline is not closed')
    outline_rings = [{'outline': ring(poly_set.Outline(i)), 'holes': [ring(poly_set.Hole(i, h)) for h in range(poly_set.HoleCount(i))]}
                     for i in range(poly_set.OutlineCount())]
    area = sum(abs(poly_set.Outline(i).Area()) - sum(abs(poly_set.Hole(i, h).Area()) for h in range(poly_set.HoleCount(i)))
               for i in range(poly_set.OutlineCount())) / MM / MM
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise SystemExit('refill failed')
    board.BuildConnectivity()
    total, redges = ratsnest(board)
    fills = []
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        for layer, lname in LAYERS.items():
            if not z.IsOnLayer(layer):
                continue
            polys = z.GetFilledPolysList(layer)
            isl = [{'outline': ring(polys.Outline(i)), 'holes': [ring(polys.Hole(i, h)) for h in range(polys.HoleCount(i))],
                    'area_mm2': round(abs(polys.Outline(i).Area()) / MM / MM, 3)} for i in range(polys.OutlineCount())]
            isl.sort(key=lambda x: -x['area_mm2'])
            fills.append({'zone': z.GetZoneName(), 'net': z.GetNetname(), 'layer': lname, 'islands': isl})
    fills.sort(key=lambda f: (f['net'], f['layer'], f['zone']))
    out = {'board': board_p, 'board_sha256': hashlib.sha256(raw).hexdigest(), 'layers': list(LAYERS.values()),
           'pads': pads, 'tracks': tracks, 'vias': vias, 'keepouts': keepouts, 'edges': edges, 'edge_cuts_shapes': dict(sorted(edge_kinds.items())),
           'outline': outline_rings, 'board_area_mm2': round(area, 3),
           'ratsnest': {'native_unconnected_edges': total, 'refilled_in_memory': True, 'edges': redges},
           'fills': fills,
           'counts': {'smd_pads': smd_all, 'smd_pads_on_a_net': smd_net, 'footprints_per_face': dict(sorted(faces.items())),
                      'footprints': sum(faces.values())},
           'footprint_sheets': dict(sorted(sheets.items()))}
    if hashlib.sha256(Path(board_p).read_bytes()).hexdigest() != out['board_sha256']:
        raise SystemExit('board file changed while read')
    Path(out_p).write_text(json.dumps(out, sort_keys=True) + '\n')
    print(Path(board_p).name, 'pads', len(pads), 'tracks', len(tracks), 'vias', len(vias), 'open edges', total, 'fills', len(fills), 'area', round(area, 1))


if __name__ == '__main__':
    main(*sys.argv[1:3])
