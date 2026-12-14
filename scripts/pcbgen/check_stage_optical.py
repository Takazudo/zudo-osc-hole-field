"""Pinned native source-pose, pin-map and connectivity gate for the stage-optical draft.

Run through scripts/kicad/run.sh. `--disposable` checks a temporary copy, so
the committed board and reports stay untouched. A pass means only: every
netlisted part sits at its source pose, every pad carries its source net, and
native KiCad 10 DRC with schematic parity reports no error, no unconnected
item and no parity issue, and (DS-406 (3)) one AGND zone on In1.Cu covers the
board, fills as one island and reaches every AGND via and through pad; its voids
are listed. Warnings (silkscreen) are counted, not gated.
Physical fit and electrical performance remain NOT RUN.
"""
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import pcbnew

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.pcbgen.definition import load_definition,load_lock,selected_hardware
from scripts.pcbgen.netlist import read_netlist
from scripts.pcbgen.pose import source_pose
from scripts.pcbgen.ratsnest import inspect
from scripts.pcbgen.route import drc_summary
from scripts.pcbgen.stage_optical_rules import SOCKET_AREA,socket_spec,verify_rules
from scripts.pcbgen.neckdown_areas import escape_rect,signal_layers

BOARD_ID='osc-stage-optical'


def socket_areas(board,definition):
    """DS-392 (2): one rule area per listed CLT socket, nothing disallowed, on the signal layers, over the courtyard
    grown by the declared growth; none once DS-403 withdrew EL from neckdown-areas.json."""
    spec=socket_spec();name=SOCKET_AREA.replace('{board}',BOARD_ID);refs=spec['boards'].get(BOARD_ID,[])
    zones=[z for z in board.Zones() if z.GetZoneName()==name]
    if len(zones)!=len(refs):raise ValueError('CLT socket area count differs')
    fps={f.GetReference():f for f in board.GetFootprints()}
    want=set()
    for ref in refs:
        x0,y0,x1,y1=escape_rect(fps[ref],spec['courtyard_growth_mm'])
        want.add(((x0,y0),(x1,y0),(x1,y1),(x0,y1)))
    layers=set(signal_layers(definition));got=set()
    for z in zones:
        if not z.GetIsRuleArea() or any(getattr(z,m)() for m in ('GetDoNotAllowTracks','GetDoNotAllowVias','GetDoNotAllowPads','GetDoNotAllowZoneFills','GetDoNotAllowFootprints')):
            raise ValueError('CLT socket area flags differ')
        if {board.GetLayerName(l) for l in z.GetLayerSet().Seq()}!=layers or z.GetNetCode()!=0:raise ValueError('CLT socket area layers differ')
        o=z.Outline().Outline(0);got.add(tuple((o.CPoint(i).x,o.CPoint(i).y) for i in range(o.PointCount())))
    if got!=want:raise ValueError('CLT socket area outline differs')
    return len(zones)


def panel_mm(point):
    # The board places panel coordinates at KiCad (x + 100, y + 50) mm, as the source-pose check below does.
    return round(pcbnew.ToMM(point.x)-100,3),round(pcbnew.ToMM(point.y)-50,3)


KEEPOUT_NAME=re.compile(r'^pcbgen:[^:]+:keepout:([^:]+):[^:]+$')


def touches(fill,item,layer):
    """True when the item's copper on `layer` overlaps the filled polygon set by a positive area."""
    shape=pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(shape,layer,0,pcbnew.FromMM(0.005),pcbnew.ERROR_INSIDE)
    if shape.OutlineCount()==0:return False
    common=pcbnew.SHAPE_POLY_SET(fill);common.BooleanIntersection(shape)
    return abs(common.Area())>0


def in1_plane(board):
    """DS-406 (3): exactly one AGND copper zone on In1.Cu whose outline covers the board outline; filled, it is one
    island and every AGND via and through pad touches its fill on In1.Cu. Returns the island count and the voids of the fill,
    each with its area, place and the items it clears (rule areas, other-net vias and pads, holes)."""
    layer=board.GetLayerID('In1.Cu');agnd=board.FindNet('AGND').GetNetCode()
    zones=[z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(layer)]
    if len(zones)!=1 or zones[0].GetNetCode()!=agnd:raise ValueError('In1.Cu does not carry exactly one AGND zone')
    zone=zones[0];outline=pcbnew.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(outline,True):raise ValueError('stage-optical board outline is not closed')
    uncovered=pcbnew.SHAPE_POLY_SET(outline);uncovered.BooleanSubtract(zone.Outline())
    if abs(uncovered.Area())>1e6:raise ValueError('In1.Cu AGND zone does not cover the board')  # 1 mm2 in nm2
    pcbnew.ZONE_FILLER(board).Fill(board.Zones());board.BuildConnectivity()
    fill=pcbnew.SHAPE_POLY_SET(zone.GetFilledPolysList(layer));fill.Unfracture()
    islands=fill.OutlineCount()
    if islands!=1:raise ValueError(f'In1.Cu AGND fill has {islands} islands, not 1')
    # Review of c981bb3f item 1: a shared AGND cluster is not enough (a via can reach AGND through F.Cu alone); each AGND
    # via and through pad must touch the In1.Cu fill itself, so its In1 copper shape must overlap the filled polygon.
    vias=[t for t in board.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetCode()==agnd]
    pads=[p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode()==agnd and p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
    loose=[('via '+str(panel_mm(i.GetPosition()))) if i.Type()==pcbnew.PCB_VIA_T else i.GetParentFootprint().GetReference()+'.'+i.GetNumber()
           for i in vias+pads if not touches(fill,i,layer)]
    if loose:raise ValueError('AGND items not touching the In1.Cu plane fill: '+', '.join(loose))
    # Review of c981bb3f item 3: an In1 rule area named outside the pcbgen:<board>:keepout:<id>:<layer> form is not a
    # listed item, so a void it makes is reported as clearing no listed item.
    rules=[(m.group(1),z.GetBoundingBox().Centre()) for z in board.Zones() if z.GetIsRuleArea() and z.IsOnLayer(layer)
           for m in [KEEPOUT_NAME.match(z.GetZoneName())] if m]
    others=[('via '+t.GetNetname(),t.GetPosition()) for t in board.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetCode()!=agnd]
    others+=[(p.GetParentFootprint().GetReference()+('.'+p.GetNumber() if p.GetNumber() else ''),p.GetPosition()) for fp in board.GetFootprints() for p in fp.Pads()
             if p.GetNetCode()!=agnd and (p.IsOnLayer(layer) or p.GetDrillSize().x>0)]
    voids=[]
    for i in range(islands):
        for j in range(fill.HoleCount(i)):
            hole=fill.Hole(i,j);box=hole.BBox()
            cleared=sorted({name for name,at in rules+others if hole.PointInside(at)})
            voids.append({'area_mm2':round(abs(hole.Area())/1e12,3),'centre_mm':panel_mm(box.Centre()),
                          'size_mm':(round(pcbnew.ToMM(box.GetWidth()),2),round(pcbnew.ToMM(box.GetHeight()),2)),'clears':cleared})
    voids.sort(key=lambda v:(-v['area_mm2'],v['centre_mm']))
    return {'islands':islands,'agnd_vias':len(vias),'agnd_through_pads':len(pads),'voids':voids}


def check(folder):
    board_path=folder/(BOARD_ID+'.kicad_pcb')
    definition=load_definition(ROOT/'design/boards'/(BOARD_ID+'.json'))
    components,pins=read_netlist(ROOT/definition.netlist)
    hardware={r['ref']:r for r in selected_hardware(definition,load_lock(ROOT/'design/grid/placements.lock.json'))}
    rules=verify_rules((folder/(BOARD_ID+'.kicad_dru')).read_text())
    board=pcbnew.LoadBoard(str(board_path))
    areas=socket_areas(board,definition)
    if board.GetCopperLayerCount()!=definition.layers or abs(pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness())-definition.thickness_mm)>1e-6:
        raise ValueError('stage-optical stack differs from its definition')
    # DS-403: a power-type stackup row (In1.Cu, the AGND plane) is a power layer on the board and carries no track.
    power={row['layer'] for row in definition.stackup if row.get('layer_type')=='power'}
    if {board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack() if board.GetLayerType(l)==pcbnew.LT_POWER}!=power:
        raise ValueError('stage-optical layer types differ from the definition')
    if any(t.Type()==pcbnew.PCB_TRACE_T and board.GetLayerName(t.GetLayer()) in power for t in board.GetTracks()):
        raise ValueError('track on a stage-optical plane layer')
    actual={fp.GetReference():fp for fp in board.GetFootprints() if not fp.GetReference().startswith('MH_')}
    if set(actual)!={c.ref for c in components}:raise ValueError('stage-optical footprint inventory differs from the netlist')
    for component in components:
        fp=actual[component.ref];fields=dict(component.fields)
        pose=source_pose(fields,hardware[component.ref]['rot_deg'] if component.ref in hardware else None)
        xy=tuple(float(v) for v in fields['FootprintOriginMm'].split(','))
        if len(xy)!=2 or not all(math.isfinite(v) for v in xy) or pose.side is None or pose.orientation is None:raise ValueError('incomplete source pose: '+component.ref)
        if component.ref in hardware and xy!=(hardware[component.ref]['x_mm'],hardware[component.ref]['y_mm']):raise ValueError('fixed source origin differs from lockfile: '+component.ref)
        native_xy=(pcbnew.ToMM(fp.GetPosition().x)-100,pcbnew.ToMM(fp.GetPosition().y)-50)
        if (any(abs(a-b)>1e-6 for a,b in zip(xy,native_xy)) or fp.GetLayerName()!=pose.side or
                abs((fp.GetOrientationDegrees()-pose.orientation+180)%360-180)>1e-6 or (component.ref in hardware and not fp.IsLocked())):
            raise ValueError('native source pose/lock differs: '+component.ref)
        expected={pad:net for (ref,pad),net in pins.items() if ref==component.ref}
        mapping={pad.GetNumber():pad.GetNetname() for pad in fp.Pads() if pad.GetNetname()}
        if mapping!=expected:raise ValueError('native pin mapping differs: '+component.ref)
    plane=in1_plane(board)
    drc_path=folder/'reports/drc.json';drc_path.parent.mkdir(parents=True,exist_ok=True);drc_path.unlink(missing_ok=True)
    subprocess.run(['kicad-cli','pcb','drc','--schematic-parity','--refill-zones','--format','json','--severity-all','-o',str(drc_path),str(board_path)],check=True)
    raw=json.loads(drc_path.read_text())
    if raw.get('kicad_version')!='10.0.6':raise ValueError('DRC oracle version differs')
    summary=drc_summary(raw)
    if summary['rule_errors'] or summary['unconnected_items'] or summary['schematic_parity_issues']:
        raise ValueError(f"native DRC gate failed: {summary['rule_errors']} errors, {summary['unconnected_items']} unconnected, {summary['schematic_parity_issues']} parity")
    native=inspect(board_path)
    if native['native_unconnected_edges'] or native['native_open_net_count']:raise ValueError('native connected copper incomplete')
    print(f"{BOARD_ID}: {len(components)} parts at source pose; DRC 0 errors / 0 unconnected / 0 parity "
          f"({summary['rule_warnings']} warnings); native open edges 0; DS-308/DS-392 rules {len(rules)} declared, {areas} socket areas; physical and electrical qualification NOT RUN")
    voids=plane['voids']
    print(f"In1.Cu AGND plane: {plane['islands']} island (pass: 1); {plane['agnd_vias']} AGND vias and {plane['agnd_through_pads']} AGND through pads "
          f"connected; {len(voids)} voids, {sum(v['area_mm2'] for v in voids):.1f} mm2; {sum(not v['clears'] for v in voids)} clear no listed item")
    for n,v in enumerate(voids,1):
        print(f"  void {n}: {v['area_mm2']} mm2 at {v['centre_mm']} size {v['size_mm']} clears {', '.join(v['clears']) or 'no listed item'}")


if __name__=='__main__':
    if sys.argv[1:] not in ([],['--disposable']):raise SystemExit('Usage: check_stage_optical.py [--disposable]')
    if sys.argv[1:]:
        (ROOT/'.circuit-cache').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='stage-optical-check-',dir=ROOT/'.circuit-cache') as temporary:
            folder=Path(temporary)
            shutil.copytree(ROOT/'boards'/BOARD_ID,folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('routing-work','*.kicad_prl'))
            check(folder)
    else:check(ROOT/'boards'/BOARD_ID)
