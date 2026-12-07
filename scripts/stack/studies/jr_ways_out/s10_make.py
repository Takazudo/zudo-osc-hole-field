"""JR ways out (DS-342 stage 2): the scratch ten-layer copy of the C4 trial's start board (oracle), as JR pilot 4 made
the eight-layer copy (s8_make.py, whose snapshot and comparison this script reuses).

Usage: python3 s10_make.py START_BOARD OUT_BOARD RECORD.json   (through scripts/kicad/run.sh; OUT_BOARD's folder holds
the project file, which the caller compares)
Steps: load the eight-layer board; set the copper layer count to 10 (board and design settings), In7.Cu and In8.Cu being
the two added signal layers; the AGND (In1.Cu), -12V (In4.Cu) and +12V (In5.Cu) planes and every rule area stay as they
are (the neck-down areas stay on F.Cu, B.Cu, In2.Cu and In3.Cu, as In6.Cu on eight layers); the board thickness entry
(1.6 mm) is kept and is not modelled (no stackup section); save with every zone unfilled; reload and compare
footprints, pads, nets, Edge.Cuts shapes, tracks and every zone with the source. Any difference is a STOP (exit 1).
Unvalidated draft tooling; a scratch study board, not a proposal.
"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

import pcbnew

NS = uuid.UUID('6f1d1f0e-5a8c-4c7e-9f36-0b5a3c2e4d81')   # fixed namespace of this study's added items


def kiid(name):
    return pcbnew.KIID(str(uuid.uuid5(NS, name)))


def snapshot(b):
    fps = {fp.GetReference(): [fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, b.GetLayerName(fp.GetLayer()),
                               round(fp.GetOrientationDegrees(), 6), fp.IsLocked()] for fp in b.GetFootprints()}
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            k = f'{fp.GetReference()}.{p.GetNumber()}.{p.m_Uuid.AsString()}'
            ls = p.GetLayerSet()
            pads[k] = [p.GetNetname(), p.GetAttribute(), p.GetPosition().x, p.GetPosition().y, p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y,
                       p.GetDrillSize().x, p.HasHole(), sorted(int(l) for l in ls.Seq())]
    nets = sorted(str(n) for n in b.GetNetsByName().keys())
    edge = sorted([d.GetShape(), d.GetStart().x, d.GetStart().y, d.GetEnd().x, d.GetEnd().y] for d in b.GetDrawings()
                  if d.GetLayer() == pcbnew.Edge_Cuts and d.Type() == pcbnew.PCB_SHAPE_T)
    zones = {z.m_Uuid.AsString(): [z.GetZoneName(), z.GetNetname(), sorted(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), z.GetIsRuleArea(),
                                   [[z.Outline().CVertex(i).x, z.Outline().CVertex(i).y] for i in range(z.Outline().TotalVertices())]]
             for z in b.Zones()}
    tracks = sorted([t.m_Uuid.AsString(), t.GetNetname(), t.Type()] for t in b.GetTracks())
    return {'footprints': fps, 'pads': pads, 'nets': [str(n) for n in nets], 'edge': edge, 'zones': zones, 'tracks': tracks}


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def main(src, out, rec_p):
    b = pcbnew.LoadBoard(src)
    assert b.GetCopperLayerCount() == 8
    before = snapshot(b)
    thick = pcbnew.ToMM(b.GetDesignSettings().GetBoardThickness())
    b.SetCopperLayerCount(10)
    b.GetDesignSettings().SetCopperLayerCount(10)
    names = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
    for z in b.Zones():
        z.UnFill()
    pcbnew.SaveBoard(out, b)
    a_board = pcbnew.LoadBoard(out)
    a = snapshot(a_board)
    cmp = {k: before[k] == a[k] for k in ('footprints', 'pads', 'nets', 'edge', 'tracks', 'zones')}
    rec = {'brief': 'DS-342 Revision 1, stage 2, JR 10-layer scratch copy', 'status': 'UNVALIDATED DRAFT; scratch study board, not a proposal',
           'source': src, 'output': out, 'copper_layers': a_board.GetCopperLayerCount(), 'copper_layer_names': names,
           'layers_after': {'F.Cu': 'signals, AGND surface fill', 'In1.Cu': 'AGND plane', 'In2.Cu': 'signals', 'In3.Cu': 'signals',
                            'In4.Cu': '-12V plane', 'In5.Cu': '+12V plane', 'In6.Cu': 'signals', 'In7.Cu': 'signals (new)',
                            'In8.Cu': 'signals (new)', 'B.Cu': 'signals, AGND surface fill'},
           'thickness_mm_in_file': {'before': thick, 'after': pcbnew.ToMM(a_board.GetDesignSettings().GetBoardThickness()),
                                    'note': 'not modelled: no stackup section; 10 layers in 1.6 mm, dielectrics and aspect ratio are NOT RUN'},
           'zones_filled_in_file': sum(1 for z in a_board.Zones() if z.IsFilled()),
           'unchanged': cmp, 'snapshot_sha256': {k: h(before[k]) for k in ('footprints', 'pads', 'nets', 'edge', 'zones')}}
    ok = all(cmp.values()) and rec['copper_layers'] == 10 and rec['zones_filled_in_file'] == 0 and len(names) == 10
    rec['verdict'] = 'PASS' if ok else 'STOP'
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({'verdict': rec['verdict'], 'unchanged': cmp, 'layers': names, 'thickness': rec['thickness_mm_in_file']}))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
