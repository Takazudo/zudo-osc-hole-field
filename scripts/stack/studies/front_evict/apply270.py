"""DS-270: apply the eviction poses to a copy of a front board under the pinned oracle (pcbnew). A part named in the
poses record's faces map goes to the front face first (flipped top/bottom, as extract_flipped.py reads it).
Copper that ends on a moved pad is void after the move: every track or arc with an end inside a moved pad of the same
net, and every via inside one, is removed and counted (zones are left as they are, unfilled again). Copper of other
nets that a moved pad now overlaps is counted and left for re-routing. Nothing else changes.
Usage (oracle): python3 apply270.py BOARD POSES.json OUT.kicad_pcb VOIDED.json"""
import json
import sys

import pcbnew

TX, TY = 100.0, 50.0


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def main(board_path, poses_path, out_path, voided_path):
    board = pcbnew.LoadBoard(board_path)
    rec_in = json.load(open(poses_path))
    P = rec_in['poses']
    faces = rec_in.get('faces', {})
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    tracks = list(board.GetTracks())
    by_net = {}
    for t in tracks:
        by_net.setdefault(t.GetNetCode(), []).append(t)
    before = {'tracks': sum(1 for t in tracks if t.Type() == pcbnew.PCB_TRACE_T),
              'arcs': sum(1 for t in tracks if t.Type() == pcbnew.PCB_ARC_T),
              'vias': sum(1 for t in tracks if t.Type() == pcbnew.PCB_VIA_T)}
    void = {}
    per = {}
    for ref in sorted(P):
        fp = fps[ref]
        n = 0
        for pad in fp.Pads():
            for t in by_net.get(pad.GetNetCode(), []):
                if pad.GetNetCode() <= 0:
                    continue
                k = t.m_Uuid.AsString()
                if k in void:
                    continue
                if t.Type() == pcbnew.PCB_VIA_T:
                    hit = pad.HitTest(t.GetPosition())
                else:
                    hit = pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())
                if hit:
                    void[k] = t
                    n += 1
        per[ref] = n
    kinds = {'tracks': 0, 'arcs': 0, 'vias': 0}
    for t in void.values():
        kinds['vias' if t.Type() == pcbnew.PCB_VIA_T else 'arcs' if t.Type() == pcbnew.PCB_ARC_T else 'tracks'] += 1
    for k in sorted(void):
        board.Remove(void[k])
    for ref in sorted(P):
        x, y, a = P[ref]
        fp = fps[ref]
        locked = fp.IsLocked()
        fp.SetLocked(False)
        if faces.get(ref) == 'F' and fp.GetLayer() == pcbnew.B_Cu:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        fp.SetOrientationDegrees(a)
        fp.SetPosition(V(x, y))
        fp.SetLocked(locked)
    # copper of other nets that a moved part's pads now overlap: counted (not removed); it needs re-routing
    under = {'tracks': set(), 'arcs': set(), 'vias': set()}
    left = [t for t in board.GetTracks()]
    for ref in sorted(P):
        for pad in fps[ref].Pads():
            bb = pad.GetBoundingBox()
            for t in left:
                if t.GetNetCode() == pad.GetNetCode():
                    continue
                if t.Type() == pcbnew.PCB_VIA_T:
                    if bb.Contains(t.GetPosition()) or t.HitTest(bb, False):
                        under['vias'].add(t.m_Uuid.AsString())
                elif t.IsOnLayer(pad.GetLayer() if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD else t.GetLayer()) and t.HitTest(bb, False):
                    under['arcs' if t.Type() == pcbnew.PCB_ARC_T else 'tracks'].add(t.m_Uuid.AsString())
    under = {k: len(v) for k, v in under.items()}
    board.Save(out_path)
    rec = {'rule': __doc__.split('Usage')[0].strip(), 'moved_footprints': len(P), 'face_changes': sorted(faces), 'copper_before': before,
           'voided': kinds, 'voided_total': sum(kinds.values()), 'voided_per_moved_part': per,
           'other_net_copper_under_moved_pads': under, 'other_net_copper_under_moved_pads_total': sum(under.values()),
           'note': 'zones are not refilled; the routing of every net that touched a moved pad is incomplete (NOT RUN)'}
    with open(voided_path, 'w') as f:
        json.dump(rec, f, indent=1)
        f.write('\n')
    print('moved', len(P), 'voided', kinds)


if __name__ == '__main__':
    main(*sys.argv[1:5])
