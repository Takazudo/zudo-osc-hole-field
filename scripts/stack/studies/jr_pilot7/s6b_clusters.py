"""JR pilot 6b (DS-321): the refilled open edges of a board with the item UUIDs of the clusters at their ends (oracle,
read only).

Usage: python3 s6b_clusters.py BOARD OUT.json
Zones are filled in memory and the connectivity is rebuilt (the file is not saved). Clusters per net and the open edges
are exactly those of s0_edges.py with refill (pilot 2, copied unchanged): native GetConnectedItems, zone islands
included, orphan zone-only islands excluded; each net's open edges are a minimum spanning tree over its clusters by the
shortest distance between their anchors, so the edge count equals GetUnconnectedCount(False). Each cluster also lists
the UUIDs of its pads, tracks and vias (the UUIDs grid_dump.py uses) and whether it holds a via or a plated hole.
Unvalidated draft tooling.
"""
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s0_edges import anchors  # noqa: E402


def main(board_p, out_p):
    board = pcbnew.LoadBoard(board_p)
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
        raise SystemExit('refill failed')
    board.BuildConnectivity()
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
        uu, hole = set(), False
        for m in [item] + members:
            an += anchors(m)
            uu.add(m.m_Uuid.AsString())
            if m.Type() == pcbnew.PCB_VIA_T or (m.Type() == pcbnew.PCB_PAD_T and m.HasHole() and m.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH):
                hole = True
        clusters[item.GetNetname()].append({'an': sorted(set(an)), 'uuids': sorted(uu), 'via_or_hole': hole})
    total = conn.GetUnconnectedCount(False)
    edges, out_clusters = [], {}
    for net in sorted(clusters):
        cs = clusters[net]
        if len(cs) < 2:
            continue
        out_clusters[net] = [{'uuids': c['uuids'], 'via_or_hole': c['via_or_hole']} for c in cs]
        rest = list(range(1, len(cs)))
        best = {}

        def dist(i, j):
            bd = None
            for a in cs[i]['an']:
                for b in cs[j]['an']:
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    if bd is None or d < bd[0]:
                        bd = (d, a, b, i)
            return bd
        for j in rest:
            best[j] = dist(0, j)
        while rest:
            j = min(rest, key=lambda k: (best[k][0], k))
            d, a, b, i = best[j]
            edges.append({'net': net, 'length_mm': round(d, 4), 'a': {'item': a[3], 'kind': a[2], 'xy': [round(a[0], 4), round(a[1], 4)]},
                          'b': {'item': b[3], 'kind': b[2], 'xy': [round(b[0], 4), round(b[1], 4)]}, 'cluster_a': i, 'cluster_b': j})
            rest.remove(j)
            for k in rest:
                c = dist(j, k)
                if c[0] < best[k][0]:
                    best[k] = c
    if len(edges) != total:
        raise SystemExit(f'edge count {len(edges)} differs from native {total}')
    Path(out_p).write_text(json.dumps({'board': board_p, 'board_sha256': hashlib.sha256(Path(board_p).read_bytes()).hexdigest(),
                                       'native_unconnected_edges': total, 'refilled_in_memory': True,
                                       'basis': __doc__.split('\n\n')[1].replace('\n', ' '), 'edges': edges, 'clusters': out_clusters}) + '\n')
    print('edges', len(edges), 'nets', len(out_clusters))


if __name__ == '__main__':
    main(*sys.argv[1:3])
