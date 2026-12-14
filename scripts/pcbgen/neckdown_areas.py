#!/usr/bin/env python3
"""Neck-down rule areas around IC pad fields, plus the board's custom DRC rules.

Source: design/partition/neckdown-areas.json ("rule" and per-board IC lists).
  --select  records, for the board, every IC (reference U*) with a pad on an open
            Default-class net (native connectivity), replacing that board's list.
  --fh12-escape  draws, from the "fh12_escape" entry, one rule area per listed FH12 connector over its courtyard
            grown by courtyard_growth_mm (DS-388); the rules come from design/rules/board-dru-rules.json, so the
            board rule file is left to scripts/pcbgen/board_rules.py. Draw it after routing: KiCad exports a rule
            area to Specctra as a keepout.
  --el-socket  the same from the "el_socket_neckdown" entry (DS-392): one area per CLT socket J60?01 on EL,
            named pcbgen:<board>:socket-neckdown.
  --agnd-guard  from the "fh12_agnd_guard" entry (DS-394): one track-only keepout per listed FH12, on its own copper layer, over the AGND fill
            corridor from the pin-7 land to the pin-8-side mounting pad. Draw it before routing so the router and the
            finisher keep signal tracks out; vias, pads and zone fills stay allowed.
  default   draws one rule area (nothing disallowed) per listed IC over its pads plus
            margin_mm on the signal layers, and writes <board>.kicad_dru so Default-class
            signal copper inside may use the neck-down width and clearance.
Runs inside the KiCad image (scripts/kicad/run.sh). Unvalidated draft tooling.
"""
from __future__ import annotations
import argparse,json,re,sys,tempfile
from pathlib import Path
import pcbnew
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.pcbgen.uuid_tools import stable_uuid,top_level_spans
from scripts.pcbgen.grid_dump import dump
from scripts.pcbgen.definition import load_definition

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'design/partition/neckdown-areas.json'


def signal_layers(definition):
    """Copper layers whose stackup role carries signals, in stack order (F, In2, In3, In6, B on eight layers)."""
    layers=tuple(r['layer'] for r in definition.stackup if r['layer'].endswith('.Cu') and 'signals' in r.get('role',''))
    if not layers:raise ValueError(f'{definition.board_id}: no signal layer in the stackup')
    return layers


def dru_text(area,rule):
    w,c,cls=rule['track_width_mm'],rule['clearance_mm'],rule['netclass']
    return ('(version 1)\n'
            f'# Neck-down at IC pin rows (design/partition/neckdown-areas.json): {rule["reason"]}\n'
            f'(rule "neck-down clearance" (condition "A.NetClass == \'{cls}\' && B.NetClass == \'{cls}\' && (A.intersectsArea(\'{area}\') || B.intersectsArea(\'{area}\'))") (constraint clearance (min {c}mm)))\n'
            f'(rule "neck-down track width" (condition "A.Type == \'track\' && A.intersectsArea(\'{area}\')") (constraint track_width (min {w}mm)))\n')


def escape_area_name(board_id):
    return f'pcbgen:{board_id}:fh12-neckdown'


def load_without_areas(path,area):
    """The board loaded after dropping earlier areas named `area` from its serialization."""
    # Removing zone objects through KiCad 10 SWIG corrupts later footprint wrappers (see source_zones.py).
    text=path.read_text()
    for start,end in reversed(list(top_level_spans(text))):
        block=text[start:end]
        if block.startswith('(zone') and re.search(r'\(name\s+"'+re.escape(area)+r'"\)',block):text=text[:start]+text[end:]
    with tempfile.TemporaryDirectory(prefix='neckdown-',dir=path.parent) as temporary:
        source=Path(temporary)/'input.kicad_pcb';source.write_text(text)
        if path.with_suffix('.kicad_pro').exists():source.with_suffix('.kicad_pro').write_bytes(path.with_suffix('.kicad_pro').read_bytes())
        board=pcbnew.LoadBoard(str(source))
    board.SetFileName(str(path))
    return board


def escape_rect(fp,growth_mm):
    """The footprint's courtyard bounding box on its own side, grown by growth_mm, in internal units."""
    layer=pcbnew.B_CrtYd if fp.GetLayer()==pcbnew.B_Cu else pcbnew.F_CrtYd
    poly=fp.GetCourtyard(layer)
    if poly.OutlineCount()==0:raise ValueError(f'{fp.GetReference()}: no courtyard on its side')
    box=poly.BBox();g=pcbnew.FromMM(growth_mm)
    return box.GetLeft()-g,box.GetTop()-g,box.GetRight()+g,box.GetBottom()+g


def socket_area_name(board_id):
    return f'pcbgen:{board_id}:socket-neckdown'


def fh12_escape(board_id,path,spec,area=None,tag='fh12-neckdown',what='FH12 escape'):
    refs=spec['boards'][board_id];area=area or escape_area_name(board_id)
    board=load_without_areas(path,area)
    board.BuildConnectivity()
    fps={f.GetReference():f for f in board.GetFootprints()}
    missing=[r for r in refs if r not in fps]
    if missing:raise ValueError(f'{what} refs not on {board_id}: {missing}')
    lset=pcbnew.LSET()
    for name in signal_layers(load_definition(ROOT/'design/boards'/f'{board_id}.json')):lset.AddLayer(board.GetLayerID(name))
    for ref in refs:
        x0,y0,x1,y1=escape_rect(fps[ref],spec['courtyard_growth_mm'])
        zone=pcbnew.ZONE(board);zone.SetZoneName(area);zone.SetIsRuleArea(True);zone.SetLayerSet(lset)
        for method in ('SetDoNotAllowTracks','SetDoNotAllowVias','SetDoNotAllowPads','SetDoNotAllowZoneFills','SetDoNotAllowFootprints'):getattr(zone,method)(False)
        outline=zone.Outline();index=outline.NewOutline()
        for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)):outline.Append(pcbnew.VECTOR2I(int(x),int(y)),index)
        zone.SetUuid(pcbnew.KIID(stable_uuid(board_id,tag,ref)))
        board.Add(zone)
    # Skip settings: the board was loaded through a temporary copy, whose project must not replace the board's own.
    pcbnew.SaveBoard(str(path),board,True)
    print(f'{board_id}: {len(refs)} {what} areas (courtyard + {spec["courtyard_growth_mm"]} mm, ASSUMED); unvalidated draft')


def guard_area_name(board_id):
    return f'pcbgen:{board_id}:fh12-agnd-guard'


def guard_corners(fp,spec):
    """DS-394: the fill corridor from the FH12 pin-7 land to the mounting pad on the pin-8 side, in internal units.
    u runs along the row toward pin 8, v across it toward the body; corners are pad-7 centre + a*u + b*v."""
    pads={p.GetNumber():p for p in fp.Pads()}
    p7,p8=pads[spec['pin']],pads[str(int(spec['pin'])+1)]
    c7,c8=p7.GetPosition(),p8.GetPosition()
    ux,uy=c8.x-c7.x,c8.y-c7.y;n=(ux*ux+uy*uy)**0.5;ux,uy=ux/n,uy/n
    mps=[p for p in fp.Pads() if p.GetNumber().startswith('MP')]
    mp=min(mps,key=lambda p:(p.GetPosition().x-c8.x)**2+(p.GetPosition().y-c8.y)**2)
    cm=mp.GetPosition();vx,vy=-uy,ux
    if (cm.x-c7.x)*vx+(cm.y-c7.y)*vy<0:vx,vy=-vx,-vy
    def extent(pad,ax,ay):
        bb=pad.GetBoundingBox();xs=(bb.GetLeft(),bb.GetRight());ys=(bb.GetTop(),bb.GetBottom())
        vals=[(x-c7.x)*ax+(y-c7.y)*ay for x in xs for y in ys];return min(vals),max(vals)
    f=pcbnew.FromMM
    a0=-f(spec['along_past_pin_mm']);a1=extent(mp,ux,uy)[0]+f(spec['past_mounting_pad_mm'])
    b0=extent(p7,vx,vy)[1]-f(spec['inside_land_end_mm']);b1=extent(mp,vx,vy)[0]+f(spec['past_mounting_pad_edge_mm'])
    if not (a1>a0 and b1>b0):raise ValueError(f'{fp.GetReference()}: AGND guard corridor is empty')
    return [(c7.x+a*ux+b*vx,c7.y+a*uy+b*vy) for a,b in ((a0,b0),(a1,b0),(a1,b1),(a0,b1))]


def agnd_guard(board_id,path,spec):
    refs=spec['boards'][board_id];area=guard_area_name(board_id)
    board=load_without_areas(path,area)
    fps={f.GetReference():f for f in board.GetFootprints()}
    missing=[r for r in refs if r not in fps]
    if missing:raise ValueError(f'AGND guard refs not on {board_id}: {missing}')
    for ref in refs:
        # Only the connector's own copper layer: the corridor is the AGND zone fill on that side.
        lset=pcbnew.LSET();lset.AddLayer(fps[ref].GetLayer())
        zone=pcbnew.ZONE(board);zone.SetZoneName(area);zone.SetIsRuleArea(True);zone.SetLayerSet(lset)
        for method in ('SetDoNotAllowVias','SetDoNotAllowPads','SetDoNotAllowZoneFills','SetDoNotAllowFootprints'):getattr(zone,method)(False)
        zone.SetDoNotAllowTracks(True)
        outline=zone.Outline();index=outline.NewOutline()
        for x,y in guard_corners(fps[ref],spec):outline.Append(pcbnew.VECTOR2I(int(round(x)),int(round(y))),index)
        zone.SetUuid(pcbnew.KIID(stable_uuid(board_id,'fh12-agnd-guard',ref)))
        board.Add(zone)
    pcbnew.SaveBoard(str(path),board,True)
    print(f'{board_id}: {len(refs)} FH12 AGND guard areas (track keepout, ASSUMED margins); unvalidated draft')


def select(board,path,netclass):
    """ICs with a pad on a net that has open pad islands and belongs to the neck-down net class."""
    # Net classes come from the project file; without it every net reads as Default.
    if not path.with_suffix('.kicad_pro').exists():raise ValueError(f'{path.with_suffix(".kicad_pro")} missing: net classes unknown')
    state=dump(str(path));klass={n.GetNetname():n.GetNetClassName() for n in board.GetNetsByName().values()}
    open_nets={n for n in state['islands'] if klass.get(n)==netclass}
    return sorted({p['ref'] for p in state['pads'] if p['net'] in open_nets and p['ref'].startswith('U')},key=lambda r:(len(r),r))


def main():
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('board_id');p.add_argument('--board')
    p.add_argument('--select',action='store_true',help='record the ICs with open-net pads for this board, then stop')
    p.add_argument('--fh12-escape',action='store_true',help='draw the FH12 escape areas (DS-388) and leave the rule file alone')
    p.add_argument('--el-socket',action='store_true',help='draw the EL CLT socket areas (DS-392) and leave the rule file alone')
    p.add_argument('--agnd-guard',action='store_true',help='draw the FH12 pin-7 AGND fill guard (DS-394) before routing');a=p.parse_args()
    src=json.loads(SOURCE.read_text());rule=src['rule']
    path=Path(a.board) if a.board else ROOT/'boards'/a.board_id/f'{a.board_id}.kicad_pcb'
    if a.fh12_escape:
        fh12_escape(a.board_id,path,src['fh12_escape']);return
    if a.agnd_guard:
        agnd_guard(a.board_id,path,src['fh12_agnd_guard']);return
    if a.el_socket:
        fh12_escape(a.board_id,path,src['el_socket_neckdown'],socket_area_name(a.board_id),'socket-neckdown','CLT socket');return
    board=pcbnew.LoadBoard(str(path))
    if a.select:
        src['boards'][a.board_id]=select(board,path,rule['netclass'])
        SOURCE.write_text(json.dumps(src,indent=1)+'\n')
        print(f"{a.board_id}: {len(src['boards'][a.board_id])} ICs with open-net pads recorded in {SOURCE.relative_to(ROOT)}");return
    refs=src['boards'][a.board_id];area=f'pcbgen:{a.board_id}:neckdown'
    # Drop the previous areas from the serialization before loading: removing zone objects through
    # KiCad 10 SWIG corrupts later footprint wrappers (see source_zones.py), so a rerun failed.
    text=path.read_text()
    for start,end in reversed(list(top_level_spans(text))):
        block=text[start:end]
        if block.startswith('(zone') and re.search(r'\(name\s+"'+re.escape(area)+r'"\)',block):text=text[:start]+text[end:]
    with tempfile.TemporaryDirectory(prefix='neckdown-',dir=path.parent) as temporary:
        source=Path(temporary)/'input.kicad_pcb';source.write_text(text)
        if path.with_suffix('.kicad_pro').exists():source.with_suffix('.kicad_pro').write_bytes(path.with_suffix('.kicad_pro').read_bytes())
        board=pcbnew.LoadBoard(str(source))
    board.SetFileName(str(path))
    fps={f.GetReference():f for f in board.GetFootprints()}
    missing=[r for r in refs if r not in fps]
    if missing:raise ValueError(f'neck-down refs not on {a.board_id}: {missing}')
    m=pcbnew.FromMM(rule['margin_mm']);lset=pcbnew.LSET()
    for name in signal_layers(load_definition(ROOT/'design/boards'/f'{a.board_id}.json')):lset.AddLayer(board.GetLayerID(name))
    for ref in refs:
        box=None
        for pad in fps[ref].Pads():
            bb=pad.GetBoundingBox()
            if box is None:box=pcbnew.BOX2I(bb.GetOrigin(),bb.GetSize())
            else:box.Merge(bb)
        x0,y0,x1,y1=box.GetLeft()-m,box.GetTop()-m,box.GetRight()+m,box.GetBottom()+m
        zone=pcbnew.ZONE(board);zone.SetZoneName(area);zone.SetIsRuleArea(True);zone.SetLayerSet(lset)
        for method in ('SetDoNotAllowTracks','SetDoNotAllowVias','SetDoNotAllowPads','SetDoNotAllowZoneFills','SetDoNotAllowFootprints'):getattr(zone,method)(False)
        outline=zone.Outline();index=outline.NewOutline()
        for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)):outline.Append(pcbnew.VECTOR2I(int(x),int(y)),index)
        zone.SetUuid(pcbnew.KIID(stable_uuid(a.board_id,'neckdown',ref)))
        board.Add(zone)
    pcbnew.SaveBoard(str(path),board)
    (path.parent/f'{path.stem}.kicad_dru').write_text(dru_text(area,rule))
    print(f'{a.board_id}: {len(refs)} neck-down areas ({rule["track_width_mm"]} mm / {rule["clearance_mm"]} mm); unvalidated draft')


if __name__=='__main__':main()
