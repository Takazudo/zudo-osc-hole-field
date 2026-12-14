"""Strict, dependency-free board definition and placement-lock parsing."""
from __future__ import annotations
from dataclasses import dataclass
import json
from pathlib import Path
import math
from scripts.pcbgen.geometry import FORMS,OPEN_SIDES,cutout_bounds,cutout_parts,edge_segments,segments_polyline,slot_segments,cutout_distance,cutout_edge_distance,cutout_point_distance,cutout_polygon_distance,notch_edge,point_in_polygon

ROOT=Path(__file__).resolve().parents[2]

@dataclass(frozen=True)
class BoardDefinition:
    board_id: str
    outline: tuple[tuple[float,float], ...]
    corner_radius_mm: float
    layers: int
    thickness_mm: float
    stackup: tuple[dict, ...]
    mounting_holes: tuple[dict, ...]
    keepouts: tuple[dict, ...]
    domains: tuple[str, ...]
    placement_uids: tuple[str, ...]
    netlist: str
    schematic: str
    regions: tuple[dict, ...] = ()
    routing: dict | None = None
    slots: dict | None = None


def _point(raw, name):
    if not isinstance(raw,(list,tuple)) or len(raw)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) for v in raw):
        raise ValueError(f'{name}: expected [x_mm,y_mm]')
    return float(raw[0]),float(raw[1])


def load_definition(path: Path) -> BoardDefinition:
    data=json.loads(path.read_text())
    required={'schema_version','board_id','outline','corner_radius_mm','layers','thickness_mm','stackup','mounting_holes','keepouts','domains','placement_uids','netlist','schematic'}
    if not required.issubset(data) or set(data)-required-{'regions','routing','slots'} or data['schema_version']!=1:raise ValueError('board definition keys/version mismatch')
    board_id=data['board_id']
    if not isinstance(board_id,str) or not board_id or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in board_id):raise ValueError('invalid board_id')
    if path.stem!=board_id:raise ValueError('board_id must match filename')
    outline=tuple(_point(p,'outline') for p in data['outline'])
    if len(outline)<3 or len(set(outline))!=len(outline):raise ValueError('outline needs three distinct points')
    radius=data['corner_radius_mm']
    if isinstance(radius,bool) or not isinstance(radius,(float,int)) or radius<0:raise ValueError('invalid corner radius')
    layers=data['layers'];thick=data['thickness_mm']
    if layers not in (2,4,6,8) or isinstance(layers,bool):raise ValueError('unsupported layer count')
    if isinstance(thick,bool) or not isinstance(thick,(float,int)) or thick<=0:raise ValueError('invalid thickness')
    stack=data['stackup']
    if not isinstance(stack,list) or not stack or any(not isinstance(x,dict) for x in stack):raise ValueError('stackup must be a nonempty layer list')
    copper=[x.get('layer') for x in stack if isinstance(x.get('layer'),str) and x['layer'].endswith('.Cu')]
    if len(copper)!=layers or len(set(copper))!=layers or 'F.Cu' not in copper or 'B.Cu' not in copper:
        raise ValueError('stackup copper layers do not match layer count')
    # DS-403: an inner copper row may set layer_type power (a plane layer: no tracks, vias pass); outer layers stay signal.
    for x in stack:
        if 'layer_type' in x and (x['layer_type'] not in ('signal','power') or x.get('layer') in ('F.Cu','B.Cu') or x.get('layer') not in copper):
            raise ValueError('invalid stackup layer type')
    for key in ('mounting_holes','keepouts','domains','placement_uids'):
        if not isinstance(data[key],list):raise ValueError(f'{key}: expected list')
    if any(not isinstance(v,str) or not v for key in ('domains','placement_uids') for v in data[key]):raise ValueError('blank domain or UID')
    if len(set(data['domains']))!=len(data['domains']) or len(set(data['placement_uids']))!=len(data['placement_uids']):raise ValueError('duplicate domain or UID')
    if len({h.get('id') for h in data['mounting_holes']})!=len(data['mounting_holes']):raise ValueError('duplicate mounting hole id')
    if len({k.get('id') for k in data['keepouts']})!=len(data['keepouts']):raise ValueError('duplicate keepout id')
    for h in data['mounting_holes']:
        if set(h)!={'id','center','diameter_mm'} or not isinstance(h['id'],str) or h['diameter_mm']<=0:raise ValueError('invalid mounting hole')
        _point(h['center'],'mounting hole center')
    for k in data['keepouts']:
        # DS-376 (2): an optional `allow` lists the items a keep-out admits (P POWER-* terminal reservations admit
        # their owning land's vias, pad and footprint); tracks and zone fills stay prohibited.
        if not {'id','polygon','layers'}<=set(k)<={'id','polygon','layers','allow'} or len(k['polygon'])<3:raise ValueError('invalid keepout')
        if 'allow' in k and (not isinstance(k['allow'],list) or not k['allow'] or len(set(k['allow']))!=len(k['allow']) or not set(k['allow'])<={'vias','pads','footprints'}):raise ValueError('invalid keepout allow')
        polygon=[_point(p,'keepout polygon') for p in k['polygon']]
        if len(set(polygon))!=len(polygon):raise ValueError('keepout polygon repeats a vertex')
        if not isinstance(k['layers'],list) or not k['layers'] or any(x not in copper for x in k['layers']):raise ValueError('keepout layer unavailable in stackup')
    for key in ('netlist','schematic'):
        if not isinstance(data[key],str) or not data[key] or Path(data[key]).is_absolute() or '..' in Path(data[key]).parts:raise ValueError(f'invalid {key} path')
    regions=data.get('regions',[])
    if not isinstance(regions,list):raise ValueError('regions must be a list')
    for region in regions:
        keys={'instance','family','rect','side','edge_clearance_mm','mounting_clearance_mm'}
        if not isinstance(region,dict) or set(region)!=keys:raise ValueError('invalid region keys')
        if any(not isinstance(region[k],str) or not region[k] for k in ('instance','family')):raise ValueError('invalid region identity')
        if region['side'] not in ('F.Cu','B.Cu'):raise ValueError('invalid region side')
        box=region['rect']
        if not isinstance(box,list) or len(box)!=4 or any(isinstance(x,bool) or not isinstance(x,(int,float)) for x in box) or box[0]>=box[2] or box[1]>=box[3]:raise ValueError('invalid region rect')
        for key in ('edge_clearance_mm','mounting_clearance_mm'):
            if isinstance(region[key],bool) or not isinstance(region[key],(int,float)) or region[key]<0:raise ValueError('invalid '+key)
    routing=data.get('routing')
    if routing is not None:
        if not isinstance(routing,dict) or not {'min_track_width_mm','net_classes','zones'}<=set(routing) or set(routing)-{'min_track_width_mm','net_classes','zones','load_terminal_transfer','local_escape_overrides'}:raise ValueError('invalid routing keys')
        if 'load_terminal_transfer' in routing:
            transfer=routing['load_terminal_transfer']
            if not isinstance(transfer,dict) or transfer.get('status','').split()[0]!='PROPOSAL':raise ValueError('terminal transfer must remain a proposal')
            for key in ('minimum_finished_via_barrel_copper_mm','plane_copper_thickness_mm','array_pitch_mm','via_diameter_mm','via_drill_mm'):
                if isinstance(transfer.get(key),bool) or not isinstance(transfer.get(key),(int,float)) or transfer[key]<=0:raise ValueError('invalid terminal transfer '+key)
            for key in ('array_rows','array_columns'):
                if isinstance(transfer.get(key),bool) or not isinstance(transfer.get(key),int) or transfer[key]<1:raise ValueError('invalid terminal array '+key)
            if transfer['via_drill_mm']>=transfer['via_diameter_mm'] or transfer.get('nets')!=['AGND','+12V','-12V','+5V']:raise ValueError('invalid terminal transfer copper/net')
            if not transfer.get('process_requirement') or not transfer.get('resistance_requirement'):raise ValueError('terminal transfer lacks manufacturing/resistance gate')
        if isinstance(routing['min_track_width_mm'],bool) or not isinstance(routing['min_track_width_mm'],(int,float)) or routing['min_track_width_mm']<=0:raise ValueError('invalid minimum track width')
        for escape in routing.get('local_escape_overrides',[]):
            if set(escape)!={'ref','pad','net','width_mm','maximum_search_radius_mm'} or any(not isinstance(escape[k],str) or not escape[k] for k in ('ref','pad','net')):raise ValueError('invalid explicit escape identity')
            if any(isinstance(escape[k],bool) or not isinstance(escape[k],(int,float)) for k in ('width_mm','maximum_search_radius_mm')) or escape['width_mm']<routing['min_track_width_mm'] or escape['maximum_search_radius_mm']<=0:raise ValueError('invalid explicit escape geometry')
        if not isinstance(routing['net_classes'],list) or not routing['net_classes']:raise ValueError('routing needs net classes')
        seen=set()
        for cls in routing['net_classes']:
            required={'name','nets','track_width_mm','clearance_mm','via_diameter_mm','via_drill_mm'}
            if not isinstance(cls,dict) or not required<=set(cls) or set(cls)-required-{'local_escape_track_width_mm'}:raise ValueError('invalid net class')
            if not isinstance(cls['name'],str) or not cls['name'] or cls['name'] in seen:raise ValueError('duplicate/blank net class')
            seen.add(cls['name'])
            if not isinstance(cls['nets'],list) or any(not isinstance(n,str) or not n for n in cls['nets']):raise ValueError('invalid class nets')
            for key in ('track_width_mm','clearance_mm','via_diameter_mm','via_drill_mm'):
                if isinstance(cls[key],bool) or not isinstance(cls[key],(int,float)) or cls[key]<=0:raise ValueError('invalid '+key)
            if cls['via_drill_mm']>=cls['via_diameter_mm']:raise ValueError('via drill must be smaller than diameter')
            if 'local_escape_track_width_mm' in cls:
                escape=cls['local_escape_track_width_mm']
                if isinstance(escape,bool) or not isinstance(escape,(int,float)) or not routing['min_track_width_mm']<=escape<=cls['track_width_mm']:raise ValueError('invalid finite local escape width')
        if not isinstance(routing['zones'],list):raise ValueError('invalid routing zones')
        for zone in routing['zones']:
            if not isinstance(zone,dict) or set(zone)-{'name','net','layers','clearance_mm','min_thickness_mm','pad_connection','polygon'} or not {'name','net','layers','clearance_mm','min_thickness_mm'}.issubset(zone):raise ValueError('invalid routing zone')
            if zone.get('pad_connection','thermal') not in ('thermal','full'):raise ValueError('invalid zone pad connection')
            if not isinstance(zone['name'],str) or not zone['name'] or not isinstance(zone['net'],str) or not zone['net']:raise ValueError('invalid zone identity')
            if not isinstance(zone['layers'],list) or not zone['layers'] or any(layer not in copper for layer in zone['layers']):raise ValueError('invalid zone layers')
            if 'polygon' in zone and (not isinstance(zone['polygon'],list) or len(zone['polygon'])<3 or len({_point(p,'routing zone polygon') for p in zone['polygon']})!=len(zone['polygon'])):raise ValueError('invalid routing zone polygon')
            for key in ('clearance_mm','min_thickness_mm'):
                if isinstance(zone[key],bool) or not isinstance(zone[key],(int,float)) or zone[key]<=0:raise ValueError('invalid zone '+key)
    slots=data.get('slots')
    if slots is not None:
        # octave_geometry.verify_geometry admits only a sharp gr_line outline on the octave adapters.
        if board_id.startswith('osc-octave-'):raise ValueError('octave adapter boards carry no slots')
        validate_slots(slots)
        findings=slot_findings(slots,outline,data['mounting_holes'],data['keepouts'],float(radius))
        if findings:raise ValueError('slot checks failed: '+'; '.join(findings))
    return BoardDefinition(board_id,outline,float(radius),layers,float(thick),tuple(stack),tuple(data['mounting_holes']),tuple(data['keepouts']),tuple(data['domains']),tuple(data['placement_uids']),data['netlist'],data['schematic'],tuple(regions),routing,slots)


def _num(v,name,positive=True):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or (positive and v<=0):raise ValueError('invalid '+name)
    return float(v)


def validate_slots(slots):
    """Structure of the optional `slots` field: inner cut-outs through the board (DS-340, DS-345). Each item is a slot or
    a notch, which also opens onto the outline edge on its open side; keepout_exceptions lists the keep-outs it may cut.
    form full_round (the default): start-end is the straight core, the width is twice end_radius_mm (round ends).
    form corner_fillet: start-end spans the recorded rectangle, width_mm across, corners filleted to end_radius_mm;
    it also needs cable_thickness_mm, cable_thickness_tolerance_mm and end_flat_over_thickness_mm: the end flat
    (width - 2 r) must be at least the upper-tolerance cable thickness plus the margin (DS-347)."""
    base={'end_radius_mm','min_web_mm','straight_over_cable_mm','items'};fillet={'cable_thickness_mm','cable_thickness_tolerance_mm','end_flat_over_thickness_mm'}
    if not isinstance(slots,dict) or not base<=set(slots):raise ValueError('invalid slots keys')
    form=slots.get('form','full_round')
    if form not in FORMS:raise ValueError('invalid slot form')
    if set(slots)-base-{'form'}!=(fillet if form=='corner_fillet' else set()):raise ValueError('invalid slots keys')
    r=_num(slots['end_radius_mm'],'slot end radius');_num(slots['min_web_mm'],'slot web');_num(slots['straight_over_cable_mm'],'slot straight margin',False)
    if form=='corner_fillet':_num(slots['cable_thickness_mm'],'cable thickness');_num(slots['cable_thickness_tolerance_mm'],'cable thickness tolerance',False);_num(slots['end_flat_over_thickness_mm'],'slot end flat margin',False)
    if not isinstance(slots['items'],list) or not slots['items']:raise ValueError('slots need items')
    seen=set()
    for item in slots['items']:
        if not isinstance(item,dict) or not {'id','kind','start','end','width_mm','cable_width_mm'}<=set(item) or set(item)-{'id','kind','start','end','width_mm','cable_width_mm','open_side','keepout_exceptions'}:raise ValueError('invalid slot item keys')
        if not isinstance(item['id'],str) or not item['id'] or item['id'] in seen:raise ValueError('duplicate/blank slot id')
        seen.add(item['id'])
        if item['kind'] not in ('slot','notch'):raise ValueError('invalid slot kind')
        if (item['kind']=='notch')!=('open_side' in item) or ('open_side' in item and item['open_side'] not in OPEN_SIDES):raise ValueError('a notch, and only a notch, names its open side')
        a=_point(item['start'],'slot start');b=_point(item['end'],'slot end')
        if a==b:raise ValueError('slot core has zero length')
        width=_num(item['width_mm'],'slot width')
        if form=='full_round' and abs(width-2*r)>1e-9:raise ValueError('slot width must be twice the end radius (full round ends)')
        if form=='corner_fillet' and (width<2*r-1e-9 or math.dist(a,b)<=2*r):raise ValueError('a filleted slot needs width and length of at least twice the fillet radius')
        _num(item['cable_width_mm'],'slot cable width')
        ex=item.get('keepout_exceptions',[])
        if not isinstance(ex,list) or any(not isinstance(k,str) or not k for k in ex) or len(set(ex))!=len(ex):raise ValueError('invalid keepout exceptions')


_CUTOUTS={}

def slot_cutouts(definition):
    """(bounds, parts) of each slot and notch of a loaded definition, for placement and export; cached per slots field."""
    slots=definition.slots
    if not slots:return []
    hit=_CUTOUTS.get(id(slots))
    if hit is None or hit[0] is not slots:
        form=slots.get('form','full_round');r=float(slots['end_radius_mm']);pts=[tuple(p) for p in definition.outline]
        parts=[cutout_parts(item,r,pts,form) for item in slots['items']]
        hit=_CUTOUTS[id(slots)]=(slots,[(cutout_bounds(p),p) for p in parts])
    return hit[1]


def outline_export(definition,arc_steps=16):
    """Native-frame (panel + (100, 50)) outline for geometry exports. Without slots it is the definition's sharp
    polygon, as before. With slots, a notch is spliced into outline_mm and each slot loop is listed in cutouts_mm,
    arcs as arc_steps chords."""
    native=lambda pts:[[x+100,y+50] for x,y in pts]
    out={'outline_mm':native(definition.outline)}
    slots=definition.slots
    if not slots:return out
    form=slots.get('form','full_round');r=float(slots['end_radius_mm']);items=slots['items']
    if any(i['kind']=='notch' for i in items):
        out['outline_mm']=native(segments_polyline(edge_segments(definition.outline,definition.corner_radius_mm,items,r,form),arc_steps))
    out['cutouts_mm']=[native(segments_polyline(slot_segments(i,r,form),arc_steps)) for i in items if i['kind']=='slot']
    return out


def _unit_between(p,q):
    n=math.dist(p,q);return ((q[0]-p[0])/n,(q[1]-p[1])/n)


def slot_findings(slots,outline,mounting_holes,keepouts,corner_radius=0.0):
    """Every failed slot check, as text (an empty list passes): full_round, straight length against cable width plus the
    margin; corner_fillet, recorded length against cable width plus the margin and end flat (width - 2 r) against the
    upper-tolerance cable thickness plus its margin; the
    item inside the outline with the minimum web to every outline edge (a notch: except the edge it opens onto, which
    must span it); the minimum web to every other item and to every mounting hole; and no keep-out met unless listed in
    keepout_exceptions (an exception that meets nothing is also reported). A notch needs an outline with sharp corners
    (corner_radius 0), since sync splices it into a sharp edge. On a rounded outline every cut-out also stays at least
    the fillet's tangent length + min_web from each corner vertex."""
    r=float(slots['end_radius_mm']);web=float(slots['min_web_mm']);margin=float(slots['straight_over_cable_mm'])
    form=slots.get('form','full_round')
    pts=[tuple(p) for p in outline];out=[];parts={}
    for item in slots['items']:
        i=item['id'];a=tuple(item['start']);b=tuple(item['end'])
        straight=math.dist(a,b);what='straight' if form=='full_round' else 'length'
        if straight<item['cable_width_mm']+margin-1e-9:out.append(f'{i}: {what} {straight:.4f} mm under cable width + {margin} mm ({item["cable_width_mm"]+margin:.4f} mm)')
        if form=='corner_fillet':
            thick=slots['cable_thickness_mm']+slots['cable_thickness_tolerance_mm'];need=thick+slots['end_flat_over_thickness_mm']
            flat=item['width_mm']-2*r
            if flat<need-1e-9:out.append(f'{i}: end flat {flat:.4f} mm under upper-tolerance cable thickness {thick:.4f} + {slots["end_flat_over_thickness_mm"]} mm ({need:.4f} mm)')
        skip=None
        if item['kind']=='notch' and corner_radius!=0:
            out.append(f'{i}: notch needs an outline with sharp corners (corner radius {corner_radius} mm)');continue
        try:
            if item['kind']=='notch':skip=notch_edge(item,r,pts,form)
            parts[i]=cutout_parts(item,r,pts,form)
        except ValueError as error:
            out.append(f'{i}: {error}');continue
        if not (point_in_polygon(a,pts) and point_in_polygon(b,pts)):out.append(f'{i}: core outside the outline')
        d=cutout_edge_distance(parts[i],pts,skip)
        if d<web-1e-9:out.append(f'{i}: web {d:.4f} mm to the outline')
        if corner_radius:
            # The fillet arc lies within its tangent length t of the sharp vertex, so a cut-out at least t + web from
            # the vertex keeps the web to the arc; the straight edges are measured above.
            for k,p in enumerate(pts):
                u=_unit_between(p,pts[k-1]);v=_unit_between(p,pts[(k+1)%len(pts)])
                t=corner_radius/math.tan(math.acos(max(-1.0,min(1.0,u[0]*v[0]+u[1]*v[1])))/2)
                dv=cutout_point_distance(parts[i],p)
                if dv<t+web-1e-9:out.append(f'{i}: {dv:.4f} mm from rounded corner {list(p)}, under tangent {t:.4f} + web {web} mm')
    ids=list(parts)
    for k,i in enumerate(ids):
        for j in ids[k+1:]:
            d=cutout_distance(parts[i],parts[j])
            if d<web-1e-9:out.append(f'{i}: web {d:.4f} mm to {j}')
    for i,ps in parts.items():
        for h in mounting_holes:
            d=cutout_point_distance(ps,tuple(h['center']))-h['diameter_mm']/2
            if d<web-1e-9:out.append(f"{i}: web {d:.4f} mm to mounting hole {h['id']}")
    for item in slots['items']:
        if item['id'] not in parts:continue
        ex=set(item.get('keepout_exceptions',[]));met=set()
        for k in keepouts:
            if cutout_polygon_distance(parts[item['id']],k['polygon'])<=1e-9:met.add(k['id'])
        for k in sorted(met-ex):out.append(f"{item['id']}: cuts keep-out {k}, not a listed exception")
        for k in sorted(ex-met):out.append(f"{item['id']}: listed exception {k} is not cut")
    return out


def load_lock(path: Path):
    data=json.loads(path.read_text())
    if data['schema_version']!=1 or data['frame']['kicad_translation_mm']!={'x':100.0,'y':50.0}:raise ValueError('unexpected placement lock frame')
    by_uid={p['uid']:p for p in data['placements']}
    if len(by_uid)!=len(data['placements']):raise ValueError('duplicate lockfile UID')
    return by_uid


def selected_hardware(definition: BoardDefinition, lock: dict, exceptions_path: Path | None = None, lock_path: Path | None = None):
    selected=[]
    for uid in definition.placement_uids:
        if uid not in lock:raise ValueError(f'unknown placement UID {uid}')
        selected.append(lock[uid])
    # DS-355, DS-365: recorded lock exceptions (design/grid/lock-exceptions.json) for this board only; the lock is not
    # edited. They apply before the domain check, so a domain exception (O -> P) is read as the carried domain.
    from scripts.pcbgen import lock_exceptions
    exceptions=lock_exceptions.for_board(definition.board_id,lock,exceptions_path or lock_exceptions.PATH,lock_path or lock_exceptions.LOCK)
    selected=lock_exceptions.apply(definition.board_id,selected,exceptions)
    for p in selected:
        if p['domain'] not in definition.domains:raise ValueError(f"{p['uid']}: domain not on board")
    return selected
