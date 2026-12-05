"""CLT socket pad shortening (DS-308), stage 1 probe board builder. Runs in the pinned KiCad oracle (scripts/kicad/run.sh
python3), repository root. Builds one small scratch board per probe case from the current library footprint, with the
pads of each socket instance edited on the board to the DS-308 trimmed land (0.89 x 1.33 at y 2.295, NPTH-side edge
1.63), so the probe does not depend on the stage 2 library change. Sockets sit on B.Cu as place_joint.py places them
(left-right flip, orientation 180). The library and every tracked file are untouched.

Cases (references J60101/J60201 match the EL socket pattern J60?01; R1 is another footprint):
  pos_020       one socket, every pad 0.20 to its own NPTH
  neg_pad_019   one socket, pad 1 at 0.19 to its own NPTH (NPTH-side edge 1.62), the other pads at 0.20
  neg_track_022 one socket, a B.Cu track (no net) 0.22 from the edge of a socket NPTH
  neg_other_022 one socket, a one-pad SMD footprint R1 on B.Cu whose pad is 0.22 from a socket NPTH
  neg_cross_022 two sockets; J60201 sits with one NPTH 0.22 from J60101 pad 1. By the land symmetry that placement also
                puts one J60201 pad 0.22 from a J60101 NPTH; both cross pairs are 0.22 and every other cross gap
                (pad to NPTH and pad to pad) is >= 0.30
Writes DIR/<case>/probe.kicad_pcb and DIR/<case>/geometry.json (designed gaps read back from the board).
Usage: probe_build.py DIR"""
import json
import sys
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[4]
LIB = str(ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty')
NAME = 'Samtec_CLT-104-02-xx-D-BE_2x04_P2.00mm_BottomEntry'
MM = 1e6
OUTER, WIDTH, R_HOLE, HOLE_Y = 2.96, 0.89, 0.43, 1.0


def mm(v):
    return round(v * MM)


def socket(board, ref, x, y, rot=0, inner=None):
    """inner: {pad number: NPTH-side edge}; default 1.63 for every pad."""
    fp = pcbnew.FOOTPRINT(pcbnew.FootprintLoad(LIB, NAME))
    fp.SetFPID(pcbnew.LIB_ID('zudo-osc-hole-field', NAME))
    fp.SetReference(ref)
    board.Add(fp)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            continue
        e = (inner or {}).get(p.GetNumber(), 1.63)
        lx, ly = p.GetFPRelativePosition().x / MM, p.GetFPRelativePosition().y / MM
        s = 1 if ly > 0 else -1
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(WIDTH), mm(OUTER - e)))
        p.SetFPRelativePosition(pcbnew.VECTOR2I(mm(lx), mm(s * (OUTER + e) / 2)))
    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(180 + rot)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    return fp


def other(board, x, y):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID('probe', 'one_pad'))
    fp.SetReference('R1')
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECTANGLE)
    p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(0.4), mm(0.4)))
    p.SetNumber('1')
    ls = pcbnew.LSET()
    for lay in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask):
        ls.AddLayer(lay)
    p.SetLayerSet(ls)
    fp.Add(p)
    board.Add(fp)
    fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    return fp


def track(board, a, b, w=0.2):
    # A no-net track is not checked against a no-net NPTH by KiCad 10.0.6 (seen in a scratch run), so the probe track
    # carries a net, as every EL track does.
    net = pcbnew.NETINFO_ITEM(board, 'PROBE_TRACK')
    board.Add(net)
    t = pcbnew.PCB_TRACK(board)
    t.SetNet(net)
    t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
    t.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
    t.SetWidth(mm(w))
    t.SetLayer(pcbnew.B_Cu)
    board.Add(t)


def outline(board, x0, y0, x1, y1):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for k in range(4):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(pcbnew.VECTOR2I(mm(pts[k][0]), mm(pts[k][1])))
        s.SetEnd(pcbnew.VECTOR2I(mm(pts[(k + 1) % 4][0]), mm(pts[(k + 1) % 4][1])))
        board.Add(s)


def items(board):
    pads, holes = [], []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            c = p.GetPosition()
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                holes.append({'ref': fp.GetReference(), 'x': c.x / MM, 'y': c.y / MM, 'r': p.GetDrillSizeX() / MM / 2,
                              'uuid': p.m_Uuid.AsString()})
            else:
                bb = p.GetBoundingBox()
                pads.append({'ref': fp.GetReference(), 'pad': p.GetNumber(), 'uuid': p.m_Uuid.AsString(),
                             'box': [bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM]})
    return pads, holes


def gap(box, h):
    dx = max(box[0] - h['x'], 0, h['x'] - box[2])
    dy = max(box[1] - h['y'], 0, h['y'] - box[3])
    return round((dx * dx + dy * dy) ** 0.5 - h['r'], 4)


def box_gap(a, b):
    dx = max(a[0] - b[2], 0, b[0] - a[2])
    dy = max(a[1] - b[3], 0, b[1] - a[3])
    return (dx * dx + dy * dy) ** 0.5


def gaps(board):
    pads, holes = items(board)
    rows = [{'pad': f"{p['ref']}.{p['pad']}", 'pad_uuid': p['uuid'], 'hole_ref': h['ref'], 'hole_uuid': h['uuid'],
             'hole_at': [round(h['x'], 4), round(h['y'], 4)], 'gap': gap(p['box'], h), 'own': p['ref'] == h['ref']}
            for p in pads for h in holes]
    return [r for r in rows if r['gap'] < 0.30 or (r['own'] and r['gap'] < 0.5)]


def build(case, out):
    board = pcbnew.CreateEmptyBoard() if hasattr(pcbnew, 'CreateEmptyBoard') else pcbnew.BOARD()
    outline(board, 30, 30, 80, 70)
    a = socket(board, 'J60101', 50, 50, inner={'1': 1.62} if case == 'neg_pad_019' else None)
    note = {}
    pads, holes = items(board)
    ha = sorted(holes, key=lambda h: (h['x'], h['y']))[-1]  # rightmost-lowest NPTH of J60101
    if case == 'neg_track_022':
        x = ha['x'] + ha['r'] + 0.22 + 0.1
        track(board, (x, ha['y'] - 0.3), (x, ha['y'] + 0.3))
        note['track'] = {'x': x, 'width': 0.2, 'to_npth_at': [ha['x'], ha['y']]}
    elif case == 'neg_other_022':
        x = ha['x'] + ha['r'] + 0.22 + 0.2
        other(board, x, ha['y'])
        note['R1_pad_centre'] = [x, ha['y']]
    elif case == 'neg_cross_022':
        p1 = [p for p in pads if p['ref'] == 'J60101' and p['pad'] == '1'][0]['box']
        best = None
        ap, ah = items(board)
        for rot in (0, 90, 180, 270):
            probe = pcbnew.BOARD()
            socket(probe, 'J60201', 0, 0, rot=rot)
            bp, bh = items(probe)
            for h in bh:
                for side in ('left', 'right', 'top', 'bottom'):
                    for f in [k / 10 for k in range(-4, 5)]:
                        cx = (p1[0] + p1[2]) / 2 + f * (p1[2] - p1[0])
                        cy = (p1[1] + p1[3]) / 2 + f * (p1[3] - p1[1])
                        tx, ty = {'right': (p1[2] + 0.22 + h['r'], cy), 'left': (p1[0] - 0.22 - h['r'], cy),
                                  'bottom': (cx, p1[3] + 0.22 + h['r']), 'top': (cx, p1[1] - 0.22 - h['r'])}[side]
                        ox, oy = round(tx - h['x'], 4), round(ty - h['y'], 4)
                        mb = [[q['box'][0] + ox, q['box'][1] + oy, q['box'][2] + ox, q['box'][3] + oy] for q in bp]
                        mh = [dict(q, x=q['x'] + ox, y=q['y'] + oy) for q in bh]
                        cross = sorted([gap(q['box'], hh) for q in ap for hh in mh] + [gap(q, hh) for q in mb for hh in ah])
                        pp = min(box_gap(q['box'], r) for q in ap for r in mb)
                        near = [c for c in cross if c < 0.30]
                        if near and all(abs(c - 0.22) < 1e-3 for c in near) and pp >= 0.30:
                            best = (rot, ox, oy, f'{side} of pad 1, offset {f} of the edge')
                            break
                    if best:
                        break
                if best:
                    break
            if best:
                break
        if best is None:
            raise SystemExit('no clean cross-instance site found')
        socket(board, 'J60201', best[1], best[2], rot=best[0])
        note['J60201'] = {'rotation_extra': best[0], 'at': [round(best[1], 4), round(best[2], 4)], 'side_of_pad_1': best[3]}
    d = Path(out) / case
    d.mkdir(parents=True, exist_ok=True)
    pcbnew.SaveBoard(str(d / 'probe.kicad_pcb'), board)
    (d / 'geometry.json').write_text(json.dumps({'case': case, 'note': note, 'gaps_under_0_30': gaps(board)}, indent=1) + '\n')


if __name__ == '__main__':
    for c in ('pos_020', 'neg_pad_019', 'neg_track_022', 'neg_other_022', 'neg_cross_022'):
        build(c, sys.argv[1])
