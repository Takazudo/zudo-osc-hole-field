"""DS-277: apply a placer result to a copy of JL or JR under the pinned oracle (pcbnew). A part named in the faces map
goes to that face first (flipped top/bottom, as extract_flip_276.py reads it), then takes its pose. All tracks, arcs
and vias are removed and every zone's fill is cleared, since a re-placement of every movable part leaves no routing
that holds; routing is NOT RUN. Nothing else changes (no fixed part, net or footprint is touched).
Usage (oracle): python3 apply_277.py BOARD POSES.json OUT.kicad_pcb RECORD.json"""
import json
import sys

import pcbnew


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def main(board_path, poses_path, out_path, rec_path):
    board = pcbnew.LoadBoard(board_path)
    rec_in = json.load(open(poses_path))
    P = rec_in['poses']
    faces = rec_in.get('faces', {})
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    tracks = list(board.GetTracks())
    kinds = {'tracks': 0, 'arcs': 0, 'vias': 0}
    for t in tracks:
        kinds['vias' if t.Type() == pcbnew.PCB_VIA_T else 'arcs' if t.Type() == pcbnew.PCB_ARC_T else 'tracks'] += 1
    for t in tracks:
        board.Remove(t)
    zones = 0
    for z in board.Zones():
        if not z.GetIsRuleArea():
            z.UnFill()
            zones += 1
    moved, flipped = 0, []
    for ref in sorted(P):
        x, y, a = P[ref]
        fp = fps[ref]
        assert not fp.IsLocked(), ref
        want = faces.get(ref)
        if want and (want == 'F') != (fp.GetLayer() == pcbnew.F_Cu):
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
            flipped.append(ref)
        old = (fp.GetPosition().x, fp.GetPosition().y, fp.GetOrientationDegrees())
        fp.SetOrientationDegrees(a)
        fp.SetPosition(V(x, y))
        if (fp.GetPosition().x, fp.GetPosition().y, fp.GetOrientationDegrees()) != old or ref in flipped:
            moved += 1
    board.Save(out_path)
    rec = {'rule': __doc__.split('Usage')[0].strip(), 'posed': len(P), 'moved_or_turned': moved, 'flipped': flipped,
           'copper_removed': kinds, 'zones_unfilled': zones, 'routing': 'NOT RUN'}
    with open(rec_path, 'w') as f:
        json.dump(rec, f, indent=1)
        f.write('\n')
    print('posed', len(P), 'moved', moved, 'flipped', len(flipped), 'removed', kinds)


if __name__ == '__main__':
    main(*sys.argv[1:5])
