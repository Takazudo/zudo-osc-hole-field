#!/usr/bin/env python3
"""Update a KiCad PCB in place from a netlist and the fixed placement lock.

Run only through scripts/kicad/run.sh with pcbnew 10.0.6. Draft output only.

The command line runs single passes, each in a fresh process, until one leaves the file byte-identical (DS-377 (3)),
so re-running it on its own output changes nothing. A board that does not settle within MAX_PASSES is restored to its
original bytes and the command exits non-zero. A pass that would lose a track, arc, via or unowned zone refuses
before saving.
"""
from __future__ import annotations
import collections
import argparse
import subprocess
import sys
from pathlib import Path
import pcbnew

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.geometry.panel_frame import to_kicad
from scripts.pcbgen.definition import load_definition,load_lock,selected_hardware
from scripts.pcbgen.netlist import TOKEN,many,one,parse,read_netlist
from scripts.pcbgen.uuid_tools import stable_uuid,normalize_file
from scripts.pcbgen.geometry import edge_segments,slot_segments,staging_position
from scripts.pcbgen.footprint_attributes import source_attribute_bits
from scripts.pcbgen.pose import source_pose
from scripts.pcbgen.octave_labels import place_default_reference
from scripts.pcbgen.pose_file import load_pose_file,check_pose_refs,check_pose_side,check_pose_orientation

LIB='zudo-osc-hole-field'
# Multi-unit packages here carry per-unit Role/LogicalCellKey/Island/SubVariant values;
# KiCad parity compares the netlist's representative `(fields ...)` values.
NATIVE_UNIT_FIELD_BOARDS={'osc-stage-optical','osc-core','osc-control'}
UNIT_FIELDS=('Role','LogicalCellKey','Island','SubVariant')
MAX_PASSES=3
FIXED_POINT_REFUSED=3

def read_native_fields(path:Path):
    """Return each component's netlist `(fields ...)` block, which KiCad parity compares."""
    root,_=parse(TOKEN.findall(Path(path).read_text()))
    result={}
    for comp in many(one(root,'components'),'comp'):
        fields={}
        for entry in many(one(comp,'fields'),'field'):
            name=one(entry,'name')[1]
            if name in fields or len(entry) not in (2,3):raise ValueError('malformed or duplicate native component field')
            fields[name]=entry[2] if len(entry)==3 else ''
        result[one(comp,'ref')[1]]=fields
    return result

def vec(x,y):return pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y))
def item_uuid(item):return item.m_Uuid.AsString()
def discard(board,item):
    # KiCad 10.0.6 SWIG quirk: BOARD.Remove() hands the item to Python, and freeing that wrapper breaks later item wrapping
    # (Zones() yields SwigPyObject, then exit 139). Delete() frees it in C++. Reproducer: scripts/stack/studies/fa_stage1a/records.
    board.Delete(item)
def fp_dir(library):
    if library==LIB:return ROOT/'footprints/kicad'/f'{LIB}.pretty'
    path=Path('/usr/share/kicad/footprints')/f'{library}.pretty'
    if not path.is_dir():raise FileNotFoundError(f'footprint library not found: {library}')
    return path

def draw_edges(board,board_id,definition,new_ids):
    """Generator-owned Edge.Cuts: the outline loop (with any notch spliced in) and one closed loop per slot."""
    # Keep existing generator-owned Edge.Cuts segments in place and only edit them.
    slots=definition.slots or {'items':[],'end_radius_mm':0.0}
    form=slots.get('form','full_round')
    outlines=edge_segments(definition.outline,definition.corner_radius_mm,slots['items'],slots['end_radius_mm'],form)
    existing={item_uuid(x):x for x in board.GetDrawings()}
    managed_outline_ids={stable_uuid(board_id,'outline',str(i)) for i in range(1024)}
    def put(stable,segment):
        shape=existing.pop(stable,None)
        if shape is None:
            shape=pcbnew.PCB_SHAPE(board);shape.SetLayer(pcbnew.Edge_Cuts);shape.SetWidth(pcbnew.FromMM(0.05));board.Add(shape)
            new_ids[item_uuid(shape)]=stable
        if segment[0]=='line':
            shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
            shape.SetStart(vec(*to_kicad(*segment[1])))
            shape.SetEnd(vec(*to_kicad(*segment[2])))
        else:
            shape.SetShape(pcbnew.SHAPE_T_ARC)
            shape.SetArcGeometry(*(vec(*to_kicad(*p)) for p in segment[1:]))
    for i,segment in enumerate(outlines):
        put(stable_uuid(board_id,'outline',str(i)),segment)
    for uid,shape in existing.items():
        if uid in managed_outline_ids:discard(board,shape)
    # Slot loops (DS-340, DS-345): stable ids by running segment index. put() pops every current id from existing, so
    # a managed slot id still left there is stale and removed.
    loops=[seg for item in slots['items'] if item['kind']=='slot' for seg in slot_segments(item,slots['end_radius_mm'],form)]
    managed_slot_ids={stable_uuid(board_id,'slot',str(i)) for i in range(4096)}
    if len(loops)>len(managed_slot_ids):raise ValueError('too many slot segments')
    for i,segment in enumerate(loops):
        put(stable_uuid(board_id,'slot',str(i)),segment)
    for uid,shape in existing.items():
        if uid in managed_slot_ids:discard(board,shape)
    return len(outlines),len(loops)

def _xy(v):return (v.x,v.y)

def copper_identity(item):
    """One hands-off copper item as its UUID and geometry (review of e1b21029 item F: counts alone let a removed track
    and an added one cancel). Net names are left out: sync assigns pad nets, never track geometry."""
    c=item.GetClass();uid=item.m_Uuid.AsString()
    if c=='PCB_VIA':return ('via',uid,_xy(item.GetPosition()),item.GetDrillValue(),item.TopLayer(),item.BottomLayer())
    if c=='PCB_ARC':return ('arc',uid,_xy(item.GetStart()),_xy(item.GetMid()),_xy(item.GetEnd()),item.GetWidth(),item.GetLayer())
    return ('track',uid,_xy(item.GetStart()),_xy(item.GetEnd()),item.GetWidth(),item.GetLayer())

def zone_identity(zone):
    outline=zone.Outline()
    return ('zone',zone.m_Uuid.AsString(),zone.GetZoneName(),tuple(zone.GetLayerSet().Seq()),
            tuple(_xy(outline.CVertex(i)) for i in range(outline.TotalVertices())))

def copper_census(board,board_id):
    """The copper sync never removes or changes: tracks, arcs and vias, and zones it does not own, as counts and as a
    multiset of identities."""
    kinds={'tracks':0,'arcs':0,'vias':0}
    ids=collections.Counter()
    for t in board.GetTracks():
        c=t.GetClass()
        kinds['vias' if c=='PCB_VIA' else 'arcs' if c=='PCB_ARC' else 'tracks']+=1
        ids[copper_identity(t)]+=1
    unowned=[z for z in board.Zones() if not z.GetZoneName().startswith(f'pcbgen:{board_id}:')]
    kinds['unowned_zones']=len(unowned)
    ids.update(zone_identity(z) for z in unowned)
    return kinds,ids

def copper_change(before,after):
    """Counts that dropped, and identities removed or added; empty when the hands-off copper is unchanged."""
    (kb,ib),(ka,ia)=before,after
    out={}
    lost={k:(kb[k],ka[k]) for k in kb if ka[k]<kb[k]}
    if lost:out['counts']=lost
    removed,added=ib-ia,ia-ib
    if removed:out['removed']=sorted(removed.elements())[:5]+(['... %d in all'%sum(removed.values())] if sum(removed.values())>5 else [])
    if added:out['added']=sorted(added.elements())[:5]+(['... %d in all'%sum(added.values())] if sum(added.values())>5 else [])
    return out

def sync(board_id:str,output:Path|None=None,netlist:Path|None=None,definition_path:Path|None=None,poses:Path|None=None):
    definition=load_definition(definition_path or ROOT/'design/boards'/f'{board_id}.json')
    if definition.board_id!=board_id:raise ValueError('definition describes a different board')
    lock=load_lock(ROOT/'design/grid/placements.lock.json')
    hardware=selected_hardware(definition,lock)
    by_ref={p['ref']:p for p in hardware}
    if len(by_ref)!=len(hardware):raise ValueError('lockfile selections share a reference')
    netpath=netlist or ROOT/definition.netlist
    components,pin_nets=read_netlist(netpath)
    native_fields=read_native_fields(netpath) if board_id in NATIVE_UNIT_FIELD_BOARDS else {}
    refs={c.ref for c in components}
    hole_refs={f"MH_{h['id']}" for h in definition.mounting_holes}
    if refs & hole_refs:raise ValueError('mounting-hole reference collides with netlist')
    desired_refs=refs | hole_refs
    path=output or ROOT/'boards'/board_id/f'{board_id}.kicad_pcb'
    path.parent.mkdir(parents=True,exist_ok=True)
    created=not path.exists()
    board=pcbnew.BOARD() if created else pcbnew.LoadBoard(str(path))
    board.SetFileName(str(path))
    copper_before=copper_census(board,board_id)
    settings=board.GetDesignSettings()
    settings.SetBoardThickness(pcbnew.FromMM(definition.thickness_mm))
    settings.SetCopperLayerCount(definition.layers)
    # DS-403: a stackup row's layer_type (EL In1.Cu power) is set on the board, so the router and finisher keep tracks off it.
    for row in definition.stackup:
        if 'layer_type' in row:
            board.SetLayerType(board.GetLayerID(row['layer']),pcbnew.LT_POWER if row['layer_type']=='power' else pcbnew.LT_SIGNAL)
    settings.SetAuxOrigin(vec(*to_kicad(0,0)))
    settings.SetGridOrigin(vec(*to_kicad(0,0)))
    # Only UUID-labelled generator items can be removed. All others are hands-off.
    old_managed={}
    by_current_ref={}
    for fp in list(board.GetFootprints()):
        ref=fp.GetReference()
        if ref in by_current_ref:raise ValueError(f'duplicate board reference {ref}')
        by_current_ref[ref]=fp
        if item_uuid(fp)==stable_uuid(board_id,'footprint:'+ref,'root'):
            if ref in desired_refs:old_managed[ref]=fp
            else:discard(board,fp)
    for ref in desired_refs:
        if ref in by_current_ref and ref not in old_managed:
            raise ValueError(f'cannot take over unowned footprint {ref}')
    # DS-346: optional generated poses for footprints already on the board; none when the file is absent.
    pose_rows=load_pose_file(poses,board_id,required=poses is not None)
    # An explicit --poses file is strict; the default file skips footprints not yet on this board.
    pose_rows=check_pose_refs(pose_rows,refs,set(by_ref),set(old_managed),strict=poses is not None)
    # FA stage 1a (DS-350): a retained placement (design/partition/retained-placement/<board>.json) is the other pose
    # source; a board takes poses from one source only.
    from scripts.pcbgen import retained_placement
    retained=retained_placement.load(board_id)
    if retained and (poses is not None or pose_rows):
        raise ValueError(f'{board_id}: both a retained placement and a pose file; one pose source per board')
    nets={}
    for name in sorted(set(pin_nets.values())):
        current=board.FindNet(name)
        if current is None:
            current=pcbnew.NETINFO_ITEM(board,name);board.Add(current)
        nets[name]=current
    cache={};new_ids={};owned_refs=set()
    for index,c in enumerate(sorted(components,key=lambda x:x.ref)):
        fields=dict(c.fields)
        try:
            pose=source_pose(fields,by_ref[c.ref]['rot_deg'] if c.ref in by_ref else None)
        except ValueError as error:
            raise ValueError(f'{c.ref}: {error}') from error
        if ':' not in c.footprint:raise ValueError(f'{c.ref}: footprint lacks library nickname')
        library,name=c.footprint.split(':',1)
        fp=old_managed.get(c.ref)
        if fp is None:
            if c.ref in by_current_ref:raise ValueError(f'cannot replace unowned footprint {c.ref}')
            if c.footprint not in cache:
                src=pcbnew.FootprintLoad(str(fp_dir(library)),name)
                if src is None:raise FileNotFoundError(c.footprint)
                cache[c.footprint]=src
            fp=pcbnew.FOOTPRINT(cache[c.footprint]);fp.SetParent(board)
            fp.SetFPID(pcbnew.LIB_ID(library,name))
            fp.SetReference(c.ref)
            if c.ref in by_ref:
                placement=by_ref[c.ref]
                fp.SetPosition(vec(*to_kicad(placement['x_mm'],placement['y_mm'])))
                fp.SetOrientationDegrees(placement['rot_deg'])
                fp.SetLocked(True)
            else:
                origin=fields.get('FootprintOriginMm','')
                if origin:
                    x,y=(float(v) for v in origin.split(','))
                    fp.SetPosition(vec(*to_kicad(x,y)))
                else:
                    # Temporary staging remains bounded for unproposed boards.
                    fp.SetPosition(vec(*to_kicad(*staging_position(index))))
            board.Add(fp)
        # KiCad 10 returns wxString wrappers; compare their text, not wrapper identity.
        elif str(fp.GetFPID().GetLibItemName())!=name or str(fp.GetFPID().GetLibNickname())!=library:
            prior_position=fp.GetPosition();prior_orientation=fp.GetOrientationDegrees()
            prior_layer=fp.GetLayer();prior_locked=fp.IsLocked()
            discard(board,fp)
            src=cache.get(c.footprint)
            if src is None:
                src=pcbnew.FootprintLoad(str(fp_dir(library)),name)
                if src is None:raise FileNotFoundError(c.footprint)
                cache[c.footprint]=src
            fp=pcbnew.FOOTPRINT(src);fp.SetParent(board);fp.SetFPID(pcbnew.LIB_ID(library,name));fp.SetReference(c.ref)
            fp.SetPosition(prior_position)
            if fp.GetLayer()!=prior_layer:fp.Flip(fp.GetPosition(),False)
            fp.SetOrientationDegrees(prior_orientation);fp.SetLocked(prior_locked);board.Add(fp)
        fp.SetValue(c.value)
        fp.SetPath(pcbnew.KIID_PATH(c.sheet_ts+c.symbol_ts))
        fp.SetSheetname(c.sheetname)
        fp.SetSheetfile(c.fields and dict(c.fields).get('Sheetfile',Path(definition.schematic).name) or Path(definition.schematic).name)
        for field_name,field_value in c.fields:
            if field_name not in {'Reference','Value','Footprint','Datasheet','Sheetname','Sheetfile'} and not field_name.startswith('ki_'):
                new_field=not fp.HasField(field_name)
                fp.SetField(field_name,field_value)
                field=fp.GetField(field_name)
                # KiCad 10 reloads an omitted new-field thickness as 0.15 mm.
                # Declare that default on first save; preserve existing styling.
                if new_field:field.SetTextThickness(pcbnew.FromMM(0.15))
                field.SetVisible(False)
        for unit_field in UNIT_FIELDS:
            if unit_field in native_fields.get(c.ref,{}):
                # The representative unit may carry a field the package properties lack.
                new_field=not fp.HasField(unit_field)
                fp.SetField(unit_field,native_fields[c.ref][unit_field])
                if new_field:
                    fp.GetField(unit_field).SetTextThickness(pcbnew.FromMM(0.15));fp.GetField(unit_field).SetVisible(False)
        if board_id=='osc-jack':
            for unit_field in ('Role','LogicalCellKey','Island'):
                if unit_field not in fields and fp.HasField(unit_field):
                    fp.SetField(unit_field,'')
        if c.ref in by_ref:
            p=by_ref[c.ref]
            fp.SetPosition(vec(*to_kicad(p['x_mm'],p['y_mm'])))
        moved=pose_rows.get(c.ref)
        if moved is not None:
            check_pose_side(c.ref,moved,pose.side)
            check_pose_orientation(c.ref,moved,pose.orientation)
            fp.SetPosition(vec(*to_kicad(moved['x_mm'],moved['y_mm'])))
        side=moved['side'] if moved is not None else pose.side
        if side:
            target_layer=pcbnew.F_Cu if side=='F.Cu' else pcbnew.B_Cu
            if fp.GetLayer()!=target_layer:fp.Flip(fp.GetPosition(),False)
        # Flipping changes native orientation; apply the source/lock angle last.
        if pose.orientation is not None:fp.SetOrientationDegrees(pose.orientation)
        if moved is not None and moved['kicad_orientation_deg'] is not None:fp.SetOrientationDegrees(moved['kicad_orientation_deg'])
        if pose.force_lock:fp.SetLocked(True)
        if board_id in {f"osc-octave-{n}" for n in range(1,6)} and c.ref in by_ref:
            place_default_reference(fp, by_ref[c.ref])
        fp.SetAttributes(source_attribute_bits(fp.GetAttributes(),fields,pcbnew.FP_DNP,pcbnew.FP_EXCLUDE_FROM_BOM))
        for pad in fp.Pads():
            net_name=pin_nets.get((c.ref,pad.GetNumber()))
            if net_name is None:pad.SetNetCode(0)
            else:pad.SetNet(nets[net_name])
        owned_refs.add(c.ref)
    # FA stage 1a (DS-350): the retained placement, when present, sets x, y, face and angle last; none, no change.
    if retained:
        retained_placement.check_refs(retained,refs,set(by_ref))
        retained_placement.apply(board,retained,pcbnew,vec,to_kicad)
    # Drawing-defined NPTH mounting holes are generator-owned footprints.
    for hole in definition.mounting_holes:
        ref=f"MH_{hole['id']}";fp=old_managed.get(ref)
        if fp is None:
            fp=pcbnew.FOOTPRINT(board);fp.SetReference(ref);fp.SetValue('NPTH mounting hole')
            pad=pcbnew.PAD(fp);pad.SetNumber('');pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE);mask=pcbnew.LSET();mask.AddLayer(pcbnew.F_Mask);mask.AddLayer(pcbnew.B_Mask);pad.SetLayerSet(mask)
            pad.SetPosition(vec(0,0));fp.Add(pad);board.Add(fp)
        pads=list(fp.Pads())
        if len(pads)!=1:raise ValueError(f'{ref}: expected one NPTH pad')
        diameter=pcbnew.FromMM(hole['diameter_mm'])
        pads[0].SetSize(pcbnew.VECTOR2I(diameter,diameter))
        pads[0].SetDrillSize(pcbnew.VECTOR2I(diameter,diameter))
        fp.SetPosition(vec(*to_kicad(*hole['center'])))
        fp.SetLocked(True);fp.SetBoardOnly(True)
        fp.SetAttributes(fp.GetAttributes()|pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        fp.Reference().SetVisible(False)
        owned_refs.add(ref)
    n_outline,n_slot=draw_edges(board,board_id,definition,new_ids)
    # Copper keepouts are rule-area zones. Names and UUIDs establish ownership;
    # all other zones, including hand-filled planes, are left untouched.
    keepout_prefix=f'pcbgen:{board_id}:keepout:'
    existing_keepouts={}
    for zone in list(board.Zones()):
        name=zone.GetZoneName()
        if name.startswith(keepout_prefix):
            if item_uuid(zone)!=stable_uuid(board_id,'keepout',name[len(keepout_prefix):]):
                raise ValueError(f'unowned keepout name conflict: {name}')
            existing_keepouts[name]=zone
    owned_zone_ids=set()
    for keepout in definition.keepouts:
        for layer_name in keepout['layers']:
            if layer_name not in {'F.Cu','B.Cu'} and not layer_name.startswith('In'):
                raise ValueError(f"unsupported keepout layer {layer_name}")
            key=f"{keepout['id']}:{layer_name}"
            name=keepout_prefix+key
            zone=existing_keepouts.pop(name,None)
            if zone is None:
                zone=pcbnew.ZONE(board);zone.SetZoneName(name);board.Add(zone)
                new_ids[item_uuid(zone)]=stable_uuid(board_id,'keepout',key)
            else:zone.RemoveAllContours()
            zone.SetLayer(board.GetLayerID(layer_name));zone.SetIsRuleArea(True)
            allow=set(keepout.get('allow',()))
            zone.SetDoNotAllowTracks(True);zone.SetDoNotAllowVias('vias' not in allow)
            zone.SetDoNotAllowPads('pads' not in allow);zone.SetDoNotAllowZoneFills(True)
            zone.SetDoNotAllowFootprints('footprints' not in allow)
            poly=zone.Outline();index=poly.NewOutline()
            for x,y in keepout['polygon']:
                px,py=to_kicad(x,y);poly.Append(vec(px,py),index)
            stable=stable_uuid(board_id,'keepout',key)
            owned_zone_ids.add(stable)
    for zone in existing_keepouts.values():discard(board,zone)
    lost=copper_change(copper_before,copper_census(board,board_id))
    if lost:raise ValueError(f'{board_id}: sync would drop or change copper {lost}; board not written')
    # A fresh in-memory board carries KiCad's default project; it must not replace an existing tracked project (DS-388:
    # a fresh O3 sync dropped the Ground class priority and the top-level sheet from osc-octave-3.kicad_pro).
    pcbnew.SaveBoard(str(path),board,created and path.with_suffix('.kicad_pro').exists())
    owned_zone_ids.update(item_uuid(z) for z in board.Zones() if z.GetZoneName().startswith(f'pcbgen:{board_id}:'))
    normalize_file(path,board_id,owned_refs,new_ids,created,owned_zone_ids)
    print(f'{board_id}: {len(components)} footprints, {n_outline} outline edges'+(f', {n_slot} slot edges' if n_slot else '')+'; unowned board items retained; unvalidated draft')
    return path

def fixed_point(argv,path:Path,max_passes:int=MAX_PASSES,run=None):
    """Run single passes until one leaves path byte-identical; else restore the original bytes and refuse."""
    run=run or (lambda: subprocess.run([sys.executable,__file__,*argv,'--single-pass'],check=True))
    original=path.read_bytes() if path.exists() else None
    def restore(why):
        if original is None:path.unlink(missing_ok=True)
        else:path.write_bytes(original)
        print(f'REFUSED: {path} {why}; original restored',file=sys.stderr)
    for n in range(1,max_passes+1):
        before=path.read_bytes() if path.exists() else None
        try:run()
        except subprocess.CalledProcessError as error:
            restore(f'pass {n} failed (exit {error.returncode})');return error.returncode or FIXED_POINT_REFUSED
        if path.read_bytes()==before:
            print(f'fixed point after {n} pass(es)');return 0
    restore(f'did not reach a fixed point in {max_passes} passes')
    return FIXED_POINT_REFUSED

def main():
    p=argparse.ArgumentParser();p.add_argument('board_id');p.add_argument('--output',type=Path);p.add_argument('--netlist',type=Path)
    p.add_argument('--definition',type=Path,help='a scratch definition file named <board_id>.json instead of design/boards')
    p.add_argument('--poses',type=Path,help='pose file for existing footprints (default design/poses/<board-id>.json when present)')
    p.add_argument('--single-pass',action='store_true',help='one pass only (the fixed-point loop runs these)')
    a=p.parse_args()
    if a.single_pass:
        sync(a.board_id,a.output,a.netlist,definition_path=a.definition,poses=a.poses);return 0
    path=a.output or ROOT/'boards'/a.board_id/f'{a.board_id}.kicad_pcb'
    return fixed_point(sys.argv[1:],path)
if __name__=='__main__':sys.exit(main())
