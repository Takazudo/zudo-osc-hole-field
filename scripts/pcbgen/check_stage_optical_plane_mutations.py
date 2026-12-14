"""Failing-mutation checks for check_stage_optical.in1_plane (DS-406 (3); review of c981bb3f items 1-3).

Run through scripts/kicad/run.sh. Each case loads the committed EL board in memory (nothing is saved), applies one
mutation and requires in1_plane to raise its error; the unmutated board must pass, and an In1 rule area whose name is
outside the pcbgen keep-out form is reported as a void that clears no listed item, not a crash.
"""
import sys
from pathlib import Path
import pcbnew

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.pcbgen.check_stage_optical import BOARD_ID,in1_plane

BOARD=ROOT/'boards'/BOARD_ID/(BOARD_ID+'.kicad_pcb')
MM=1_000_000


def load():
    return pcbnew.LoadBoard(str(BOARD))


def plane(board):
    layer=board.GetLayerID('In1.Cu')
    (zone,)=[z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(layer)]
    return layer,zone


def rule_area(board,layer,x0,y0,x1,y1,name):
    z=pcbnew.ZONE(board);z.SetIsRuleArea(True);z.SetLayer(layer)
    z.SetDoNotAllowZoneFills(True);z.SetDoNotAllowTracks(False);z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False);z.SetDoNotAllowFootprints(False);z.SetZoneName(name)
    o=z.Outline();o.NewOutline()
    for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)):o.Append(int(x),int(y))
    board.Add(z);return z


def wrong_net(board):
    _,zone=plane(board);other=next(n for n in board.GetNetsByName().values() if n.GetNetname() not in ('','AGND'))
    zone.SetNet(other)


def short_outline(board):
    _,zone=plane(board);bb=board.GetBoardEdgesBoundingBox();o=zone.Outline();o.RemoveAllContours();o.NewOutline()
    x0,y0,x1,y1=bb.GetLeft(),bb.GetTop(),bb.GetRight(),bb.GetBottom();xm=(x0+x1)//2
    for x,y in ((x0,y0),(xm,y0),(xm,y1),(x0,y1)):o.Append(x,y)


def two_islands(board):
    layer,_=plane(board);bb=board.GetBoardEdgesBoundingBox();ym=(bb.GetTop()+bb.GetBottom())//2
    rule_area(board,layer,bb.GetLeft()-MM,ym-MM,bb.GetRight()+MM,ym+MM,'pcbgen:'+BOARD_ID+':keepout:MUT-SPLIT:In1.Cu')


def via_cleared(board):
    # the reviewer's case: a 3 mm fill keep-out on In1 around one AGND via; the via still reaches AGND through F.Cu
    layer,_=plane(board);agnd=board.FindNet('AGND').GetNetCode()
    via=next(t for t in board.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetCode()==agnd);p=via.GetPosition()
    rule_area(board,layer,p.x-1.5*MM,p.y-1.5*MM,p.x+1.5*MM,p.y+1.5*MM,'pcbgen:'+BOARD_ID+':keepout:MUT-VIA:In1.Cu')


def duplicate_zone(board):
    _,zone=plane(board);board.Add(zone.Duplicate(False))


CASES=(('zone on a wrong net',wrong_net,'does not carry exactly one AGND zone'),
       ('zone outline not covering the board',short_outline,'does not cover the board'),
       ('fill split into two islands',two_islands,'has 2 islands, not 1'),
       ('AGND via cleared from the In1 fill',via_cleared,'AGND items not touching the In1.Cu plane fill'),
       ('duplicate AGND zone',duplicate_zone,'does not carry exactly one AGND zone'))


def odd_rule_area(board):
    """A 1 mm In1 rule area named outside the keep-out form, at a fill point at least 3 mm from every board item."""
    layer,zone=plane(board);pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    fill=pcbnew.SHAPE_POLY_SET(zone.GetFilledPolysList(layer));fill.Unfracture()
    points=[t.GetPosition() for t in board.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]+[p.GetPosition() for fp in board.GetFootprints() for p in fp.Pads()]
    bb=board.GetBoardEdgesBoundingBox()
    for y in range(bb.GetTop()+5*MM,bb.GetBottom()-5*MM,MM):
        for x in range(bb.GetLeft()+5*MM,bb.GetRight()-5*MM,MM):
            if not fill.Contains(pcbnew.VECTOR2I(x,y)):continue
            if all(max(abs(p.x-x),abs(p.y-y))>3*MM for p in points):
                rule_area(board,layer,x-MM//2,y-MM//2,x+MM//2,y+MM//2,'odd area')
                return x,y
    raise ValueError('no clear fill point for the unnamed rule area case')


def main():
    base=in1_plane(load())
    if base['islands']!=1 or any(not v['clears'] for v in base['voids']):raise SystemExit('unmutated board: plane check differs')
    print(f"unmutated: 1 island, {len(base['voids'])} voids, none unexplained")
    for label,mutate,expect in CASES:
        board=load();mutate(board)
        try:
            in1_plane(board)
        except ValueError as e:
            if expect not in str(e):raise SystemExit(f'{label}: raised {e!r}, expected {expect!r}')
            print(f'rejected: {label} ({str(e)[:90]})');continue
        raise SystemExit(f'{label}: in1_plane passed a mutated board')
    board=load();x,y=odd_rule_area(board);got=in1_plane(board)
    odd=[v for v in got['voids'] if not v['clears']]
    if len(odd)!=1 or len(got['voids'])!=len(base['voids'])+1:raise SystemExit(f'odd-named rule area: voids {len(got["voids"])}, unexplained {odd}')
    print(f"reported: an In1 rule area named outside the keep-out form makes one void that clears no listed item at {odd[0]['centre_mm']}")
    print(f'PASS: {len(CASES)} plane mutations rejected and 1 odd-named rule area reported; unvalidated draft')


if __name__=='__main__':
    main()
