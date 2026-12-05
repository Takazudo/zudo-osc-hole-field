"""JR pilot 3 stage 3 (brief Revision 1, DS-312): the clusters of every net left open, after an in-memory refill (oracle;
the board file is not saved).

Usage: python3 s3_ends.py BOARD OUT.json   (through scripts/kicad/run.sh)
The clusters are those of s0_edges.py (native GetConnectedItems, zones excluded as members, the fill rebuilt first), so
an open edge's two ends (s0_edges.py, refill) fall in two of them. Each cluster of a net with two or more clusters is
recorded with its pads (SMD or plated hole), track and via counts and its anchors, for the sort of open edges by their
ends. Unvalidated draft tooling.
"""
import collections
import hashlib
import json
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
        ms = {m.m_Uuid.AsString(): m for m in [item] + members}
        pads, tracks, vias, an = [], 0, 0, []
        for u in sorted(ms):
            m = ms[u]
            an += anchors(m)
            if m.Type() == pcbnew.PCB_PAD_T:
                th = m.HasHole() and m.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
                pads.append({'pad': f'{m.GetParentFootprint().GetReference()}.{m.GetNumber()}', 'smd': not th})
            elif m.Type() == pcbnew.PCB_VIA_T:
                vias += 1
            elif m.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T):
                tracks += 1
        clusters[item.GetNetname()].append({'pads': sorted(pads, key=lambda p: p['pad']), 'tracks': tracks, 'vias': vias,
                                            'anchors': [[round(a[0], 4), round(a[1], 4), a[2], a[3]] for a in sorted(set(an))]})
    out = {n: cs for n, cs in sorted(clusters.items()) if len(cs) > 1}
    Path(out_p).write_text(json.dumps({'board': board_p, 'board_sha256': hashlib.sha256(Path(board_p).read_bytes()).hexdigest(),
                                       'refilled_in_memory': True, 'nets': out}, indent=0) + '\n')
    print('open nets', len(out), 'clusters', sum(len(v) for v in out.values()))


if __name__ == '__main__':
    main(*sys.argv[1:3])
