"""JR pilot 4 branch 6L (brief Revision 1, DS-313): -12V completion with the In3.Cu fill removed (oracle).

Usage: python3 s3_m12.py BOARD WORK_BOARD OUT.json   (through scripts/kicad/run.sh; WORK_BOARD is a scratch copy in
its own folder, never the stage 2 board)
The -12V In3.Cu zone is removed from a copy of the board, which is saved as WORK_BOARD; s0_edges.py then refills that
copy in memory and lists its open edges (native clusters). The record holds the -12V open edges, the In3.Cu fill's
areas on the board as routed (refilled, reported only), and the -12V track length per layer and via count.
Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s0_edges  # noqa: E402

MM = 1e6


def main(board_p, work_p, out_p):
    b = pcbnew.LoadBoard(board_p)
    assert b.GetCopperLayerCount() == 6
    if not pcbnew.ZONE_FILLER(b).Fill(b.Zones()):
        raise SystemExit('refill failed')
    l3 = b.GetLayerID('In3.Cu')
    fill = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == '-12V' and z.IsOnLayer(l3)]
    assert len(fill) == 1, len(fill)
    fp = fill[0].GetFilledPolysList(l3)
    areas = sorted((round(abs(fp.Outline(i).Area()) / MM / MM, 3) for i in range(fp.OutlineCount())), reverse=True)
    length, vias = {}, 0
    for t in b.GetTracks():
        if t.GetNetname() != '-12V':
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
        else:
            length[t.GetLayerName()] = length.get(t.GetLayerName(), 0.0) + t.GetLength() / MM
    b2 = pcbnew.LoadBoard(board_p)
    z2 = [z for z in b2.Zones() if z.m_Uuid.AsString() == fill[0].m_Uuid.AsString()][0]
    b2.Remove(z2)
    pcbnew.SaveBoard(work_p, b2)
    edges_p = str(Path(work_p).with_suffix('.edges.json'))
    s0_edges.main(work_p, edges_p, 'refill')
    e = json.loads(Path(edges_p).read_text())
    m12 = [x for x in e['edges'] if x['net'] == '-12V']
    rec = {'stack': '6l', 'board': board_p, 'basis': 'the -12V In3.Cu zone removed from a copy, the rest refilled in memory; native clusters (s0_edges.py)',
           'removed_zone': fill[0].GetZoneName(), 'minus12v_open_edges': len(m12), 'target': 0, 'edges': m12,
           'all_open_edges_without_fill': e['native_unconnected_edges'],
           'in3_fill_as_routed': {'islands': len(areas), 'area_mm2': round(sum(areas), 3), 'largest_mm2': areas[0] if areas else 0.0, 'areas_mm2': areas[:20]},
           'minus12v_track_length_mm': {k: round(v, 3) for k, v in sorted(length.items())},
           'minus12v_track_length_total_mm': round(sum(length.values()), 3), 'minus12v_vias': vias}
    Path(out_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('minus12v_open_edges', 'all_open_edges_without_fill', 'minus12v_track_length_total_mm', 'minus12v_vias')}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
