"""JR pilot 2: open connections of a board with their two ends (oracle, read only).

Usage: python3 s0_edges.py BOARD OUT.json [refill]   (refill: zones filled in memory first; the file is not saved)
Clusters per net are those of scripts/pcbgen/ratsnest.py (native GetConnectedItems, zone islands included, orphan
zone-only islands excluded), so the edge count equals GetUnconnectedCount(False). SWIG exposes no ratsnest edge, so
each net's open edges are a minimum spanning tree over its clusters by the shortest distance between their anchors
(pad centres, track ends, via centres). Each end carries its item, layer kind (F, B, TH, via) and position in mm.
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


def main(board_p, out_p, refill=None):
    board = pcbnew.LoadBoard(board_p)
    if refill == 'refill' and not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise SystemExit('refill failed')
    if refill == 'refill':
        board.BuildConnectivity()   # the fill changes zone islands; the connectivity is rebuilt from it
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
        inside, rest = [0], list(range(1, len(cs)))
        best = {}
        def dist(i, j):
            bd = None
            for a in cs[i]:
                for b in cs[j]:
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    if bd is None or d < bd[0]:
                        bd = (d, a, b)
            return bd
        for j in rest:
            best[j] = dist(0, j)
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
    Path(out_p).write_text(json.dumps({'board': board_p, 'board_sha256': hashlib.sha256(Path(board_p).read_bytes()).hexdigest(),
                                       'native_unconnected_edges': total, 'refilled_in_memory': refill == 'refill', 'basis': __doc__.split('\n\n')[1].replace('\n', ' '),
                                       'edges': edges}, indent=1) + '\n')
    print('edges', len(edges), 'nets', len({e['net'] for e in edges}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
