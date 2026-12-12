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
    p.add_argument('--el-socket',action='store_true',help='draw the EL CLT socket areas (DS-392) and leave the rule file alone');a=p.parse_args()
    src=json.loads(SOURCE.read_text());rule=src['rule']
    path=Path(a.board) if a.board else ROOT/'boards'/a.board_id/f'{a.board_id}.kicad_pcb'
    if a.fh12_escape:
        fh12_escape(a.board_id,path,src['fh12_escape']);return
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
