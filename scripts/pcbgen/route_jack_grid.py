#!/usr/bin/env python3
"""Staged grid routing of a jack half or the core, on the layer roles of its board definition (#38, #43, DS-316).

Host driver: KiCad steps run through scripts/kicad/run.sh and routing runs on
the host (numerical-requirements.txt). Starting from the synced, placed and
plane-prepared board, each stage dumps the current candidate, proposes copper
with grid_router.py, applies it to a disposable copy two directories below the
repository root, and keeps only links that pass native DRC with schematic
parity and zone refill. A stage is adopted only when native open edges fall.
The adopted board is copied over boards/<id>/<id>.kicad_pcb at the end; every
stage writes a receipt under boards/<id>/reports/grid-routing/. Draft only:
electrical and physical qualification remain NOT RUN.
"""
from __future__ import annotations
import argparse,collections,hashlib,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scripts.pcbgen.grid_router import route,copper_rows,negotiate
from scripts.pcbgen.uuid_tools import stable_uuid
from scripts.pcbgen.copper_identity import unique_objects
from scripts.pcbgen.route_shards import area_plan,plan,region_key,region_nets,delta

PLANES={'+12V':'In4.Cu','-12V':'In3.Cu'}
FAILED=set()  # signal nets with an unroutable island in an earlier batch; retried by the escape stage
RRR_TRIED=set()  # nets already offered to a rip-up batch in the current round
# Rip-up rounds: once every open net has been offered, the next round re-offers them (earlier
# rounds changed the copper) with a larger rip-up budget; a round that adopts nothing ends them.
RRR_ROUND={'round':0,'adopted':False,'done':False}
REGIONS_TRIED=set()  # hotspot regions already renegotiated in this run (rounded box corners)
# With --max-minutes the run deadline replaces each negotiated stage's local slice budget (budget_s).
# Time a negotiated stage keeps after its last iteration for the fill guard, apply, native DRC and push.
FINALIZE_MARGIN_S=20*60
RUN={'deadline':None,'workers':None,'res':None,'iterations':None,'shard':None}  # --max-minutes/--workers/--res/--iterations/--shard overrides (CI routing)
# Rip-up probes on the jack halves need 5-20 victim nets (JL CI run 37580806638: all 109 skipped at 4),
# so later rounds rip more; every round runs even when the previous one adopted nothing.
RRR_BUDGETS=[{'rrr_max_rip':4,'window_mm':12.0},{'rrr_max_rip':8,'window_mm':16.0},{'rrr_max_rip':12,'window_mm':20.0},{'rrr_max_rip':20,'window_mm':24.0}]
# Six-layer defaults (owner stack #38): In3 carries signals as well as the -12V fill; In2 is preferred.
# main() replaces them in place from the board definition (layer_plan), so stage tables see the same objects.
SIGNAL_LAYERS=['F.Cu','In2.Cu','In3.Cu','B.Cu']
LAYER_COST=[3.0,1.0,1.0,1.5,1.0,3.0]
RAILS=['+12V','-12V','+5V']
# AGND is poured on both outer layers and planed on In1; a rail link may not separate AGND copper inside any of them.
AGND_POUR_LAYERS=['F.Cu','B.Cu','In1.Cu']
# Board setup min_hole_to_hole (each board's .kicad_pro). KiCad reports at most 199 warnings per type,
# so a board already above that cap cannot show a new hole warning reliably: new vias must never create one.
MIN_HOLE_TO_HOLE_NM=250_000
# The core is twice a jack half's area; a 0.05 mm six-layer negotiation raster would not fit in memory.
NEGOTIATE_RES={'osc-core':0.075}
# Fewer forked workers on the core keep its shared rasters within this machine's memory.
# Jack jobs run beside the core (heavy-guard --slots 2): each worker holds ~0.4 GB private.
NEGOTIATE_WORKERS={'osc-core':2,'osc-jack-left':2,'osc-jack-right':2}
# Core iterations plateau near 1000 conflicts by about 25; stop there and hand the rest to rip-up.
NEGOTIATE_ITERATIONS={'osc-core':30}
COMMON=dict(layers=SIGNAL_LAYERS)
# Each stage: router keyword arguments plus which nets it serves.
STAGES=[
    {'name':'terminal-arrays','terminal_arrays':True},
    {'name':'rail-fanout','nets':['+12V','-12V'],'planes':PLANES,'clearance':.25,'rail_width':.4},
    {'name':'rail-links','nets':RAILS,'clearance':.25,'rail_width':.4,'agnd_guard':True},
    {'name':'rail-escapes','nets':RAILS,'clearance':.25,'rail_width':.25,'res':.05,'window_mm':6,'agnd_guard':True},
    # AGND-aware analog tiers, routed before the general signal stages: the pitch-path SENSE and
    # 1V_BUFFER nets first, then every other SENSE/1V_BUFFER net, then the remaining precision op-amp nets.
    # Each tier guards the AGND pours on all three AGND layers; a tier with no open net is skipped.
    *({'name':name,'analog_tier':tier,'signals':True,'agnd_guard':True,'escape_halo_mm':.9,'clearance':.2,'signal_width':.2,
       'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}} for name,tier in (('analog-pitch',0),('analog-sense',1),('analog-precision',2))),
    # Negotiated (PathFinder) routing of every signal net on a 0.05 mm grid; leftovers go to the batches below.
    # A run stops after budget_s and saves its state, so each heavy-guard run stays short.
    {'name':'negotiate','negotiate':True,'agnd_guard':True,'res':.05,'iterations':60,'workers':4,'budget_s':5400,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}},
    # Second negotiated pass over what is still open, after the sequential stages.
    {'name':'negotiate-open','negotiate':True,'agnd_guard':True,'open_only':True,'halo_mm':1.5,'res':.05,'iterations':40,'workers':4,'budget_s':5400,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}},
    # Hotspot regions: rip all signal copper in a few clusters of stranded pins and renegotiate it.
    *({'name':f'region-{i:02d}','negotiate':True,'agnd_guard':True,'regions':True,'eps_mm':8,'margin_mm':3,'regions_per_stage':8,'res':.05,'iterations':40,'workers':4,'budget_s':5400,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}} for i in range(1,9)),
    # Short local nets first.
    {'name':'signals-local','signals':True,'agnd_guard':True,'max_span_mm':8,'escape_halo_mm':.9,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}},
    # Then the remaining open signal nets, shortest first, in checked and promoted batches
    # (the core needs more batches than a jack half; empty batches are skipped).
    *({'name':f'signals-{i:02d}','signals':True,'agnd_guard':True,'chunk':120,'escape_halo_mm':.9,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}} for i in range(1,41)),
    # Rip-up and reroute: probe each failed island with other signal copper as a cost,
    # rip the few nets in its way, route it, then reroute the ripped nets; all-or-nothing.
    *({'name':f'rrr-{i:02d}','signals':True,'agnd_guard':True,'chunk':80,'rrr_rounds':2,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']}} for i in range(1,25)),  # room for three re-offer rounds; unused batches are skipped
    {'name':'agnd-stitch-1','agnd_stitch':True},
    {'name':'signal-escapes','signals':True,'agnd_guard':True,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']},'res':.05,'window_mm':6},
    *({'name':f'repair-{i:02d}','repair':True,'agnd_guard':True,'clearance':.2,'signal_width':.2,'signal_via_diameter':.6,'grow':{n:.05 for n in [*RAILS,'AGND']},'res':.05,'window_mm':8} for i in range(1,9)),
    {'name':'agnd-stitch-2','agnd_stitch':True},
]


RUNNER=None  # an owning driver (OSC4 transaction.py) may install its own subprocess runner here; same contract as _default_run


def _default_run(*args):
    done=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if done.returncode:print(done.stdout[-3000:]);raise RuntimeError(f'{args[:4]} failed ({done.returncode})')
    return done.stdout


def run(*args):return (RUNNER or _default_run)(*args)


def rel(p):return str(Path(p).resolve().relative_to(ROOT))


def workspace_path(board_id,name):return ROOT/'.circuit-cache'/f'{board_id}-grid-{name}'


def workspace(board_id,name):
    """Candidate folder two levels below the root so ${KIPRJMOD}/../../ library paths resolve."""
    work=workspace_path(board_id,name)
    if work.exists():shutil.rmtree(work)
    work.mkdir(parents=True);src=ROOT/'boards'/board_id
    for name_ in ('fp-lib-table','sym-lib-table',f'{board_id}.kicad_pro',f'{board_id}.kicad_sch'):shutil.copyfile(src/name_,work/name_)
    # Custom DRC rules (neck-down areas) travel with the candidate so native checks apply them.
    if (src/f'{board_id}.kicad_dru').exists():shutil.copyfile(src/f'{board_id}.kicad_dru',work/f'{board_id}.kicad_dru')
    shutil.copytree(src/'sheets',work/'sheets')
    return work


class FillUnsettled(RuntimeError):
    """Zone refills kept changing the island counts, so the board has no settled open-edge count."""


def check(board,max_refills=6,stable=3):
    """Native DRC with zone refill, repeated until island memberships hold for `stable` passes.

    A single refill of a freshly edited board can leave the pours in a state the next
    refill changes (AGND islands 22 -> 28 on a neck-down candidate). Two equal passes were
    not enough either: a jack-right stage settled at 169 in-run, and a fresh check of the
    saved board gave 175, so adoption needs three equal passes.
    """
    drc=board.with_name('drc.json');dump=board.with_name('dump.json');seen=[]
    for _ in range(max_refills):
        run('bash','scripts/kicad/run.sh','kicad-cli','pcb','drc','--schematic-parity','--refill-zones','--save-board','--format','json','--severity-all','-o',rel(drc),rel(board))
        run('bash','scripts/kicad/run.sh','python3','scripts/pcbgen/grid_dump.py',rel(board),rel(dump))
        state=json.loads(dump.read_text());seen.append(connectivity_signature(state))
        print(f"  refill pass {len(seen)}: {state['open_edges']} open edges",flush=True)
        if len(seen)>=stable and all(x==seen[-1] for x in seen[-stable:]):break
    else:raise FillUnsettled(f"{rel(board)}: island memberships still changing after {max_refills} refills")
    return json.loads(drc.read_text()),state


def connectivity_signature(dump):
    """Compare all native islands, including padless copper, independent of enumeration."""
    return dump['open_edges'],{n:sorted(sorted(g) for g in groups) for n,groups in dump['islands'].items()}


def terminal_array(dump,board_id,definition):
    """Source load-terminal transfer arrays: rows x columns of through vias inside each terminal land."""
    spec=definition['routing']['load_terminal_transfer'];pitch=spec['array_pitch_mm']*1e6
    rows=[];n=spec['array_rows'];m=spec['array_columns']
    for p in dump['pads']:
        if not p['ref'].startswith('TP') or p['net'] not in spec['nets']:continue
        for i in range(n):
            for j in range(m):
                x=int(round(p['xy'][0]+(j-(m-1)/2)*pitch));y=int(round(p['xy'][1]+(i-(n-1)/2)*pitch))
                rows.append({'kind':'via','uuid':stable_uuid(board_id,'terminal-array',f"{p['ref']}:{i}:{j}"),'net':p['net'],'at_nm':[x,y],
                             'diameter_nm':int(round(spec['via_diameter_mm']*1e6)),'drill_nm':int(round(spec['via_drill_mm']*1e6)),'layers':['F.Cu','B.Cu'],'locked':False})
    return rows,[{'net':'terminal arrays','copper_uuids':[r['uuid'] for r in rows]}]


NET_TOKENS=ROOT/'design/reports/board-net-tokens.json'
# Pitch path: the oscillator sheets' expo-converter SENSE nodes and their 1 V reference buffer.
PITCH_SHEET=re.compile(r'^/O\d+/')
SENSE_NET=re.compile(r'(_SENSE|/1V_BUFFER)$')
# Precision op-amp packages (OPA4196/OPA4197 in TSSOP-14 or SOIC-14), identified by footprint value.
PRECISION_VALUE=re.compile(r'^OPA419[67]')


def analog_tiers(dump,board_text):
    """Open signal nets in AGND-aware routing order: [pitch SENSE/1V_BUFFER, other SENSE/1V_BUFFER, other precision op-amp nets].

    PCB net names are source-net tokens (scripts/schgen/project_boards.py net_token); the token
    report maps them back to schematic names so sheet and node names select the tiers.
    """
    names=json.loads(NET_TOKENS.read_text())
    refs=set();blocks=board_text.split('\n\t(footprint "')[1:]
    for b in blocks:
        ref=re.search(r'\(property "Reference" "([^"]+)"',b);val=re.search(r'\(property "Value" "([^"]+)"',b)
        if ref and val and PRECISION_VALUE.match(val.group(1)):refs.add(ref.group(1))
    open_nets={n for n,g in dump['islands'].items() if len(g)>1 and n not in (*RAILS,'AGND')}
    precision={p['net'] for p in dump['pads'] if p['ref'] in refs}&open_nets
    sense={n for n in open_nets if SENSE_NET.search(names.get(n,n))}
    pitch={n for n in sense if PITCH_SHEET.match(names.get(n,n))}
    return [sorted(pitch),sorted(sense-pitch),sorted(precision-sense)]


def signal_chunk(dump,chunk,min_span_mm=None,max_span_mm=None,skip=(),only=None):
    """Open signal nets, shortest pad span first; chunk limits the count, spans filter in mm, only keeps a shard's nets."""
    pads={p['uuid']:p['xy'] for p in dump['pads']}
    def span(net):
        pts=[pads[u] for g in dump['islands'][net] for u in g if u in pads]
        return (max(p[0] for p in pts)-min(p[0] for p in pts)+max(p[1] for p in pts)-min(p[1] for p in pts))/1e6 if pts else 0
    skip={*RAILS,'AGND',*skip}
    nets=sorted((n for n in dump['islands'] if n not in skip and (only is None or n in only)),key=lambda n:(span(n),n))
    if min_span_mm is not None:nets=[n for n in nets if span(n)>min_span_mm]
    if max_span_mm is not None:nets=[n for n in nets if span(n)<=max_span_mm]
    return nets[:chunk] if chunk else nets


def repair_batch(dump,radius_mm=1.2,limit=30,only=None):
    """Open signal nets plus the nearby foreign signal copper to cut; batches never share a net."""
    pads={p['uuid']:p for p in dump['pads']};used=set();targets=[];cut=set()
    r2=(radius_mm*1e6)**2
    def near(x,y,t):
        ax,ay=t['a'];bx,by=t['b'];dx,dy=bx-ax,by-ay;length=dx*dx+dy*dy or 1
        u=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/length));return (ax+u*dx-x)**2+(ay+u*dy-y)**2<=r2
    for net in signal_chunk(dump,None,only=only):
        groups=dump['islands'][net];main=max(range(len(groups)),key=lambda i:len(groups[i]))
        pts=[pads[u]['xy'] for i,g in enumerate(groups) if i!=main for u in g if u in pads]
        hits={t['uuid']:t['net'] for t in dump['tracks'] if t['net'] not in (*RAILS,'AGND',net) and any(near(x,y,t) for x,y in pts)}
        hits.update({v['uuid']:v['net'] for v in dump['vias'] if v['net'] not in (*RAILS,'AGND',net)
                     and any((v['xy'][0]-x)**2+(v['xy'][1]-y)**2<=r2 for x,y in pts)})
        nets=set(hits.values())
        if net in used or nets&used or net in {n for n in nets}:continue
        targets.append(net);cut|=set(hits);used|=nets|{net}
        if len(targets)>=limit:break
    return targets,cut


def repair_nets(dump,targets,cut):
    """Only the selected targets and nets whose local copper was actually cut."""
    groups=collections.defaultdict(list)
    for kind in ('tracks','vias'):
        for i in dump[kind]:groups[i['uuid']].append(i)
    # Refuse a cut naming two objects before the one-object-per-UUID view hides one of them.
    objects=unique_objects(groups,cut,'repair cut')
    if not set(cut)<=objects.keys():raise ValueError('repair cut contains unknown source copper')
    affected={objects[u]['net'] for u in cut}
    if affected&{*RAILS,'AGND'}:raise ValueError('local signal repair cannot cut supply/ground copper')
    return list(targets)+sorted(affected-set(targets))


def repair_layers(spec):
    """A local pilot may restrict signal layers, never add a reserved plane."""
    layers=spec.get('repair_layers',SIGNAL_LAYERS)
    if not layers or len(set(layers))!=len(layers) or not set(layers)<=set(SIGNAL_LAYERS):
        raise ValueError('repair_layers must be a nonempty subset of existing signal layers')
    return list(layers)


def repair_selection(dump,spec):
    """Use a source-pinned corridor cut, or the existing terminal-local selection."""
    if 'repair_source_uuids' not in spec:
        if 'repair_ground_pad_uuids' in spec:
            raise ValueError('ground corridor requires an explicit signal cut list')
        return repair_batch(dump,radius_mm=spec.get('repair_radius_mm',1.2),only=spec.get('repair_targets'))
    targets=list(spec.get('repair_targets',[]));cut=set(spec['repair_source_uuids'])
    ground=spec.get('repair_ground_pad_uuids')
    if 'repair_ground_pad_uuids' in spec:
        pads={p['uuid']:p for p in dump['pads']}
        if (targets!=['AGND'] or not ground or len(ground)>4 or len(set(ground))!=len(ground)
                or any(u not in pads or pads[u]['net']!='AGND' for u in ground)
                or 'AGND' not in dump['islands'] or len(cut)>12):
            raise ValueError('ground corridor requires AGND source pads and at most twelve signal cuts')
        if len(repair_nets(dump,targets,cut))>3:
            raise ValueError('ground corridor may affect at most two signal victim nets')
    elif not targets or any(n not in dump['islands'] or n in (*RAILS,'AGND') for n in targets):
        raise ValueError('explicit repair requires existing open signal targets')
    repair_nets(dump,targets,cut)  # Reject missing objects and supply/ground cuts before native application.
    return targets,cut


def repair_search_dump(dump,spec):
    """Limit ground source groups only in search; native acceptance keeps the full dump."""
    if 'repair_ground_pad_uuids' not in spec:return dump
    groups=dump['islands'].get('AGND',[])
    if not groups:return dump
    main=max(groups,key=len);sources=set(spec['repair_ground_pad_uuids'])
    selected=[main]+[g for g in groups if g is not main and sources.intersection(g)]
    return {**dump,'islands':{**dump['islands'],'AGND':selected}}


def repair_bounds(dump,spec,targets,cut):
    """Bound search allocation and entire cuts, never native connectivity scope."""
    bounds=spec.get('repair_bounds_mm')
    if 'repair_search_weight' in spec:
        weight=spec['repair_search_weight']
        if bounds is None or not np.isfinite(weight) or not 1<=weight<=2.5:
            raise ValueError('repair search weight requires bounded allocation and must be finite in [1,2.5]')
    if bounds is None:return None
    if 'repair_source_uuids' not in spec or len(targets)!=1 or not cut or len(cut)>12:
        raise ValueError('bounded repair requires one target and one to twelve explicit cuts')
    if len(repair_nets(dump,targets,cut))>3:
        raise ValueError('bounded repair may affect at most two signal victim nets')
    if len(bounds)!=4 or not all(np.isfinite(v) for v in bounds):
        raise ValueError('bounded repair requires four finite coordinates')
    x0,y0,x1,y1=map(float,bounds)
    if not (0<x1-x0<=50 and 0<y1-y0<=50):
        raise ValueError('bounded repair dimensions must be positive and at most50mm')
    def inside(xy,radius=0):
        x,y=np.asarray(xy)/1e6;r=radius/1e6
        return x0<=x-r and x+r<=x1 and y0<=y-r and y+r<=y1
    objects=collections.defaultdict(list)
    for kind in ('tracks','vias'):
        for obj in dump[kind]:objects[obj['uuid']].append(obj)
    selected=unique_objects(objects,cut,'bounded repair cut')
    for uid in cut:
        if uid not in selected:
            raise ValueError('bounded repair cut names no object: '+uid)
        obj=selected[uid]
        points=[obj['a'],obj['b']] if 'a' in obj else [obj['xy']]
        radius=obj.get('width',obj.get('diameter',0))/2
        if not all(inside(xy,radius) for xy in points):
            raise ValueError('bounded repair cut extends outside its search frame: '+uid)
    if not any(p['net'] in targets and inside(p['xy']) for p in dump['pads']):
        raise ValueError('bounded repair has no target pad in its search frame')
    return [x0,y0,x1,y1]


class StageRejected(RuntimeError):
    """A stage whose candidate keeps DRC errors that cannot be dropped: keep the previous board."""


def run_stage(board_id,current,spec,definition,log):
    """stage(), with an unrepairable candidate turned into a rejected receipt instead of an abort."""
    try:return stage(board_id,current,spec,definition,log)
    except (StageRejected,FillUnsettled) as e:
        before=json.loads(current.with_name('dump.json').read_text())['open_edges']
        log(f"{spec['name']}: rejected ({e}); keeping the previous board")
        return None,{'stage':spec['name'],'status':'REJECTED: '+str(e),'open_edges_before':before,'open_edges_after':before,'rejected':True}


def stitched(board_id,current,candidate,receipt,spec,definition,log):
    """Judge a signal candidate after AGND stitching when it closed signal edges but cut AGND pours.

    New signal copper at the AGND clearance splits surface pours, so a stage can close signal
    edges and still not lower the total; stitching the cut islands to the In1 plane decides it.
    Shards skip this: AGND is not a net a shard owns.
    """
    if RUN['shard'] or spec.get('agnd_stitch'):return candidate,receipt
    before=json.loads(current.with_name('dump.json').read_text())
    signal_before=before['open_edges']-(len(before['islands'].get('AGND',[None]))-1)
    signal_after=receipt['open_edges_after']-receipt['open_by_net_after'].get('AGND',0)
    if signal_after>=signal_before:return candidate,receipt
    joined,stitch=run_stage(board_id,candidate,{'name':spec['name']+'-stitch','agnd_stitch':True},definition,log)
    if joined is None or stitch['open_edges_after']>=receipt['open_edges_before']:return candidate,receipt
    log(f"{spec['name']}: signal edges {signal_before} -> {signal_after}; with AGND stitching {receipt['open_edges_before']} -> {stitch['open_edges_after']} open edges")
    return joined,{**receipt,'open_edges_after':stitch['open_edges_after'],'open_by_net_after':stitch['open_by_net_after'],
                   'agnd_stitch':{k:stitch[k] for k in ('links_added','links_dropped_for_drc','copper_rows')}}


def neck_kwargs(board_id):
    """Neck-down width/clearance for signal routing on boards listed in neckdown-areas.json."""
    path=ROOT/'design/partition/neckdown-areas.json'
    if not path.exists():return {}
    src=json.loads(path.read_text())
    if board_id not in src['boards']:return {}
    return {'neck_width':src['rule']['track_width_mm'],'neck_clearance':src['rule']['clearance_mm']}


def hotspot_regions(dump,eps_mm):
    """Clusters of stranded signal pins (every island but each net's largest), largest first.

    Single-link clustering at eps_mm; returns [(lo_xy_nm, hi_xy_nm, pad_count)].
    """
    pads={p['uuid']:p for p in dump['pads']};pts=[]
    for net,groups in sorted(dump['islands'].items()):
        if len(groups)<2 or net in (*RAILS,'AGND'):continue
        largest=max(groups,key=lambda g:sum(u in pads for u in g))
        pts+=[pads[u]['xy'] for g in groups if g is not largest for u in g if u in pads]
    if not pts:return []
    xy=np.array(pts,float);pairs=cKDTree(xy).query_pairs(eps_mm*1e6,output_type='ndarray')
    graph=coo_matrix((np.ones(len(pairs)),(pairs[:,0],pairs[:,1])),shape=(len(xy),len(xy)))
    _,label=connected_components(graph,directed=False)
    regions=[(xy[label==c].min(0),xy[label==c].max(0),int((label==c).sum())) for c in range(label.max()+1)]
    return sorted(regions,key=lambda r:(-r[2],tuple(r[0])))


def layer_plan(definition):
    """Rail planes, signal layers and per-layer router cost read from a board definition.

    Signal layers are the copper rows whose role names signals; outer layers cost 3.0, an inner
    signal layer that also carries a plane fill 1.5, every other inner layer 1.0 (the six-layer
    table above is what this gives for the six-layer definitions).
    """
    copper=[r for r in definition['stackup'] if r['layer'].endswith('.Cu')]
    signal=[r['layer'] for r in copper if 'signals' in r.get('role','')]
    zones={z['net']:z['layers'] for z in (definition.get('routing') or {}).get('zones',[])}
    if any(len(zones.get(n,()))!=1 for n in ('+12V','-12V')):raise ValueError(definition['board_id']+': one +12V and one -12V plane layer required')
    planes={'+12V':zones['+12V'][0],'-12V':zones['-12V'][0]}
    cost=[3.0 if r['layer'] in ('F.Cu','B.Cu') else 1.5 if 'fill' in r.get('role','') else 1.0 for r in copper]
    return {'planes':planes,'signal_layers':signal,'layer_cost':cost}


def use_definition(definition):
    """Point the module's layer tables at one board definition, in place."""
    plan=layer_plan(definition)
    PLANES.clear();PLANES.update(plan['planes']);SIGNAL_LAYERS[:]=plan['signal_layers'];LAYER_COST[:]=plan['layer_cost']
    return plan


def stage_fill_guards(spec,routes_agnd=False):
    """Plane fills a stage's new signal copper must not split; AGND pours too when the stage guards AGND.

    A repair that routes AGND itself never guards the AGND fill against its own net.
    """
    return {'-12V':PLANES['-12V'],**({'AGND':AGND_POUR_LAYERS} if spec.get('agnd_guard') and not routes_agnd else {})}


def stage(board_id,current,spec,definition,log):
    original=current
    repair_details=None
    dump=json.loads((current.with_name('dump.json')).read_text())
    if spec.get('terminal_arrays'):
        if 'load_terminal_transfer' not in definition['routing']:return None,None
        rows,links=terminal_array(dump,board_id,definition);removed=[]
    elif spec.get('repair'):
        # Phase A: cut foreign signal copper beside the failed pins; native islands then
        # describe exactly what each cut net must reconnect.
        layers=repair_layers(spec)
        targets,cut=repair_selection(dump,spec)
        if not targets:return None,None
        nets_to_repair=repair_nets(dump,targets,cut)
        bounds=repair_bounds(dump,spec,targets,cut)
        work=workspace(board_id,spec['name']+'-cut');cut_board=work/f'{board_id}.kicad_pcb';proposal=work/'proposal.json'
        proposal.write_text(json.dumps({'board_sha256':hashlib.sha256(current.read_bytes()).hexdigest(),'removed_uuids':sorted(cut),'copper':[]})+'\n')
        run('bash','scripts/kicad/run.sh','python3','scripts/pcbgen/grid_apply.py',rel(current),rel(proposal),'--output',rel(cut_board))
        _,dump=check(cut_board)
        repair_details={'targets':targets,'affected_nets':nets_to_repair,'removed_source_uuids':sorted(cut),
                        'cut_native_open_edges':dump['open_edges'],'routing_diagnostics':[]}
        # Keep padless fragments and native component identities: they remain
        # boundary anchors/obligations, rather than disappearing from the metric.
        kwargs={k:v for k,v in spec.items() if k in ('clearance','signal_width','signal_via_diameter','grow','res','window_mm','escape_halo_mm')}
        if bounds is not None:
            kwargs.update(bounds_mm=bounds,max_expansions=300000,weight=spec.get('repair_search_weight',1.0))
            repair_details['search_bounds_mm']=bounds
        rails=RAILS
        if 'repair_ground_pad_uuids' in spec:
            # Match existing AGND stitching dimensions; signal victims also get
            # the stricter ground clearance. Reserved signal layers stay forbidden.
            kwargs.update(clearance=max(.25,kwargs.get('clearance',.25)),rail_width=.3,via_diameter=.6)
            kwargs['grow']={**kwargs.get('grow',{}),'AGND':max(0,kwargs.get('grow',{}).get('AGND',0))}
            rails=[*RAILS,'AGND']
        results,removed=route(repair_search_dump(dump,spec),nets_to_repair,allowed_layers=layers,layer_cost=LAYER_COST,rail_nets=rails,
                              fill_guards=stage_fill_guards(spec,routes_agnd='repair_ground_pad_uuids' in spec),diagnostics=repair_details['routing_diagnostics'],log=log,**kwargs,**neck_kwargs(board_id))
        rows,links=copper_rows(results,board_id,'grid-'+spec['name'])
        current=cut_board;removed=[]
    elif spec.get('agnd_stitch'):
        # Every AGND island except the main network gets a via into the In1 ground plane.
        groups=dump['islands'].get('AGND',[])
        if len(groups)<2:return None,None
        main=max(range(len(groups)),key=lambda i:len(groups[i]))
        stitched={**dump,'islands':{'AGND':[g for i,g in enumerate(groups) if i!=main]}}
        results,removed=route(stitched,['AGND'],planes={'AGND':'In1.Cu'},allowed_layers=SIGNAL_LAYERS,layer_cost=LAYER_COST,rail_nets=RAILS,
                              log=log,clearance=.25,rail_width=.3,via_diameter=.6,res=.05)
        rows,links=copper_rows(results,board_id,'grid-'+spec['name'])
    elif spec.get('negotiate'):
        # PathFinder pass: rip the chosen signal nets and reroute them together.
        nets=sorted({p['net'] for p in dump['pads'] if p['net'] and p['net'] not in (*RAILS,'AGND')})
        nets=[n for n in nets if sum(1 for p in dump['pads'] if p['net']==n)>1]
        if spec.get('regions'):
            # Hotspot pass: every signal net with copper or a stranded pin in a few stuck regions.
            # A shard (--shard) takes its regions from the base-board plan and renegotiates only the nets it owns.
            pool=RUN['shard']['regions'] if RUN['shard'] else hotspot_regions(dump,spec['eps_mm'])
            regions=[r for r in pool if region_key(r) not in REGIONS_TRIED][:spec['regions_per_stage']]
            if not regions:return None,None
            REGIONS_TRIED.update(region_key(r) for r in regions)
            chosen=set().union(*(region_nets(dump,nets,r,spec['margin_mm']) for r in regions))
            if RUN['shard']:chosen&=set(RUN['shard']['nets'])
            nets=sorted(chosen);log(f"{spec['name']}: {len(regions)} regions ({[r[2] for r in regions]} stranded pins), {len(nets)} nets renegotiated")
        if spec.get('open_only'):
            # Second pass: only the open nets and the nets whose copper crowds their pads.
            open_nets={n for n in nets if len(dump['islands'].get(n,[]))>1}
            tree=cKDTree([p['xy'] for p in dump['pads'] if p['net'] in open_nets])
            near=lambda xy:tree.query(xy)[0]<=spec['halo_mm']*1e6
            crowding={i['net'] for i in dump['tracks'] if i['net'] in nets and (near(i['a']) or near(i['b']))}
            crowding|={i['net'] for i in dump['vias'] if i['net'] in nets and near(i['xy'])}
            nets=sorted(open_nets|crowding);log(f"{spec['name']}: {len(open_nets)} open nets, {len(nets)} nets renegotiated")
        results,removed=negotiate(dump,nets,res=RUN['res'] or NEGOTIATE_RES.get(board_id,spec['res']),layer_cost=LAYER_COST,clearance=spec['clearance'],width=spec['signal_width'],
                                  via_diameter=spec['signal_via_diameter'],allowed_layers=SIGNAL_LAYERS,grow=spec['grow'],
                                  iterations=RUN['iterations'] or NEGOTIATE_ITERATIONS.get(board_id,spec['iterations']),present=0.5,present_growth=1.8,history=0.5,workers=RUN['workers'] or NEGOTIATE_WORKERS.get(board_id,spec['workers']),
                                  fill_guards=stage_fill_guards(spec),log=log,deadline=(RUN['deadline']-FINALIZE_MARGIN_S if RUN['deadline'] else time.time()+spec['budget_s']),
                                  state_path=str(ROOT/'.circuit-cache'/f"{board_id}-{spec['name']}-{hashlib.sha256(current.read_bytes()).hexdigest()[:16]}.pkl"),**neck_kwargs(board_id))
        # Out of time: the negotiation state is saved; rerun this stage to continue it.
        if results is None:return None,'resume'
        if spec.get('open_only') or spec.get('regions'):
            # A net still in conflict keeps its old copper instead of losing it.
            kept={r['net'] for r in results if not r['path']}
            results=[r for r in results if r['path']]
            removed=[u for u in removed if not any(i['uuid']==u and i['net'] in kept for k in ('tracks','vias') for i in dump[k])]
        rows,links=copper_rows(results,board_id,'grid-'+spec['name'])
    elif spec.get('signal_fanout'):
        # Reserve a via escape for every pin of a long net before long routes can box it in.
        nets=signal_chunk(dump,None,min_span_mm=spec['signal_fanout'])
        kwargs={k:v for k,v in spec.items() if k in ('clearance','signal_width','signal_via_diameter','grow','res')}
        results,removed=route(dump,nets,planes={n:None for n in nets},allowed_layers=SIGNAL_LAYERS,rail_nets=RAILS,log=log,rail_width=spec['signal_width'],via_diameter=spec['signal_via_diameter'],**kwargs)
        rows,links=copper_rows(results,board_id,'grid-'+spec['name'])
    else:
        rrr=spec.get('rrr_rounds')
        if rrr and RRR_ROUND['done']:return None,None
        tier=analog_tiers(dump,current.read_text())[spec['analog_tier']] if 'analog_tier' in spec else None
        if tier is not None and RUN['shard']:tier=[n for n in tier if n in set(RUN['shard']['nets'])]
        chunk=lambda:tier if tier is not None else spec.get('nets') or signal_chunk(dump,spec.get('chunk'),max_span_mm=spec.get('max_span_mm'),
                                                      skip=RRR_TRIED if rrr else (FAILED if spec.get('chunk') else ()),
                                                      only=set(RUN['shard']['nets']) if RUN['shard'] else None)
        nets=chunk()
        if rrr and not nets:
            if RRR_ROUND['round']+1>=len(RRR_BUDGETS):RRR_ROUND['done']=True;return None,None
            RRR_ROUND.update(round=RRR_ROUND['round']+1,adopted=False);RRR_TRIED.clear();nets=chunk()
            log(f"{spec['name']}: rip-up round {RRR_ROUND['round']+1}, budget {RRR_BUDGETS[RRR_ROUND['round']]}")
        if not nets:return None,None
        if rrr:RRR_TRIED.update(nets)
        kwargs={k:v for k,v in spec.items() if k in ('planes','clearance','rail_width','signal_width','signal_via_diameter','grow','res','window_mm','full_board','max_expansions','escape_halo_mm','rrr_rounds')}
        if rrr:kwargs.update(RRR_BUDGETS[RRR_ROUND['round']])
        kwargs['fill_guards']=stage_fill_guards(spec)
        if RUN['shard']:kwargs['rip_only']=set(RUN['shard']['nets'])  # a shard rips only the nets it owns
        results,removed=route(dump,nets,allowed_layers=SIGNAL_LAYERS,layer_cost=LAYER_COST,rail_nets=RAILS,log=log,**kwargs,**neck_kwargs(board_id))
        rows,links=copper_rows(results,board_id,'grid-'+spec['name'])
        if spec.get('chunk') and not spec.get('rrr_rounds'):FAILED.update(r['net'] for r in results if not r['path'])
    spaced,rows,links,removed=drop_links(hole_spacing_culprits(rows,links,dump,removed),rows,links,removed,dump)
    if spaced:log(f"{spec['name']}: dropped {len(spaced)} links with a via below the hole-to-hole minimum")
    dropped=[];split_dropped=[]
    for attempt in range(8):
        work=workspace(board_id,spec['name']);proposal=work/'proposal.json';candidate=work/f'{board_id}.kicad_pcb'
        proposal.write_text(json.dumps({'board_sha256':hashlib.sha256(current.read_bytes()).hexdigest(),'removed_uuids':removed,'copper':rows})+'\n')
        run('bash','scripts/kicad/run.sh','python3','scripts/pcbgen/grid_apply.py',rel(current),rel(proposal),'--output',rel(candidate))
        drc,after=check(candidate)
        bad={i.get('uuid') for v in drc['violations'] if v['severity']=='error' for i in v['items']}
        if drc['schematic_parity']:raise RuntimeError('schematic parity findings after '+spec['name'])
        base=json.loads(original.with_name('dump.json').read_text())['islands']
        split=[n for n in PLANES if len(after['islands'].get(n,[None]))>len(base.get(n,[None]))]
        if split and not bad:
            # Signals sharing a plane's layer must not cut the plane apart. Cut AGND
            # surface-pour islands are rejoined later by the agnd-stitch stage.
            plane_layers={PLANES[n] for n in split}
            bad={r['uuid'] for r in rows if r['kind']=='segment' and r['layer'] in plane_layers}
            if not bad:
                # Through vias cross the plane layer too; without plane-layer track, drop the new vias.
                bad={r['uuid'] for r in rows if r['kind']=='via'}
            log(f"{spec['name']}: {split} split; dropping links with copper on {sorted(plane_layers)}")
            if not bad:raise StageRejected(f"{split} split without attributable copper")
        if not bad and spec.get('agnd_guard'):
            # The raster fill guard can miss a route that rings an AGND pour fragment; drop the
            # nearest new link to every AGND pad group the candidate disconnected and retry.
            near=split_culprits(split_pad_groups(json.loads(original.with_name('dump.json').read_text()),after),after,rows,links,nets={'AGND'})
            if near:
                culprits,rows,links,removed=drop_links(near,rows,links,removed,dump);split_dropped+=culprits
                log(f"{spec['name']}: dropped {len(culprits)} links next to {len(near)} disconnected AGND pad groups; retrying");continue
        if not bad:break
        culprits=[l for l in links if bad & set(l['copper_uuids'])]
        if not culprits:raise StageRejected("DRC errors not attributable to new copper")
        # A rerouted (ripped) net loses its whole new route and gets its old copper back.
        culprits,rows,links,removed=drop_links(culprits,rows,links,removed,dump);dropped+=culprits
        log(f"{spec['name']}: dropped {len(culprits)} links with DRC errors; retrying")
    else:raise StageRejected("DRC errors persist after dropping culprit links")
    # A candidate checked where it was built has read lower than the same file checked fresh
    # (jack-right AGND 21 vs 28), so adoption counts a copy checked in a new workspace.
    verify=workspace(board_id,spec['name']+'-verify')/candidate.name;shutil.copyfile(candidate,verify)
    drc_v,fresh=check(verify)
    if connectivity_signature(fresh)!=connectivity_signature(after):
        raise StageRejected('fresh copy connectivity differs from settled candidate')
    if any(v['severity']=='error' for v in drc_v['violations']) or drc_v['schematic_parity']:raise StageRejected("fresh copy has DRC errors or parity findings")
    candidate,after,drc=verify,fresh,drc_v
    before=json.loads(original.with_name('dump.json').read_text())['open_edges']
    receipt={'stage':spec['name'],'status':'NATIVE CHECKED DRAFT STAGE','open_edges_before':before,'open_edges_after':after['open_edges'],
             'links_added':len(links),'links_dropped_for_drc':len(dropped),'links_dropped_for_hole_spacing':len(spaced),'links_dropped_for_agnd_split':len(split_dropped),'copper_rows':len(rows),
             'ripped':len(removed)+(len(repair_details['removed_source_uuids']) if repair_details else 0),
             'drc_errors':0,'drc_warnings':sum(v['severity']=='warning' for v in drc['violations']),'parity':0,
             'open_by_net_after':{n:len(g)-1 for n,g in after['islands'].items()}}
    if repair_details:receipt['local_repair']=repair_details
    return candidate,receipt


def hole_spacing_culprits(rows,links,dump,removed=(),min_nm=MIN_HOLE_TO_HOLE_NM):
    """Links owning a new via whose drill edge is closer than min_nm to another drill (existing or new)."""
    gone=set(removed)
    holes=[(p['xy'],p['drill']) for p in dump.get('pads',[]) if p.get('drill')]+[(v['xy'],v['drill']) for v in dump.get('vias',[]) if v['uuid'] not in gone]
    new=[r for r in rows if r['kind']=='via']
    bad=set()
    if holes and new:
        tree=cKDTree([h[0] for h in holes]);widest=max(h[1] for h in holes)
        for r in new:
            for i in tree.query_ball_point(r['at_nm'],(r['drill_nm']+widest)/2+min_nm):
                if np.hypot(*np.subtract(holes[i][0],r['at_nm']))-(holes[i][1]+r['drill_nm'])/2<min_nm:bad.add(r['uuid']);break
    # Between new vias, the later row yields to the earlier one.
    for i,r in enumerate(new):
        if r['uuid'] in bad:continue
        for q in new[:i]:
            if q['uuid'] not in bad and np.hypot(*np.subtract(q['at_nm'],r['at_nm']))-(q['drill_nm']+r['drill_nm'])/2<min_nm:
                bad.add(r['uuid']);break
    return [l for l in links if bad & set(l['copper_uuids'])]


def split_culprits(splits,after,rows,links,nets,radius_mm=12.0):
    """For each split group of the named nets, the new link nearest its stranded pads (within radius_mm)."""
    pads={p['uuid']:np.array(p['xy'],float) for p in after['pads']}
    labels={n:{u:i for i,g in enumerate(after['islands'].get(n,[])) for u in g} for n in nets}
    owner={u:l for l in links for u in l['copper_uuids']};found=[]
    for s in splits:
        if s['net'] not in nets:continue
        lab=labels[s['net']];major=collections.Counter(lab.get(u) for u in s['previously_connected_pads']).most_common(1)[0][0]
        stranded=[pads[u] for u in s['previously_connected_pads'] if lab.get(u)!=major and u in pads]
        best=None
        for r in rows:
            if r['uuid'] not in owner:continue
            if r['kind']=='via':pts=[np.array(r['at_nm'],float)]
            else:
                a,b=np.array(r['start_nm'],float),np.array(r['end_nm'],float);pts=[a+(b-a)*t for t in np.linspace(0,1,5)]
            d=min(np.hypot(*(q-x)) for q in stranded for x in pts)
            if d<=radius_mm*1e6 and (best is None or d<best[0]):best=(d,owner[r['uuid']])
        if best and best[1] not in found:found.append(best[1])
    return found


def drop_links(culprits,rows,links,removed,dump):
    """Remove culprit links; a ripped net with a culprit loses its whole new route and keeps its old copper."""
    culprits=list(culprits)
    if removed:
        ripped_nets={i['net'] for k in ('tracks','vias') for i in dump[k] if i['uuid'] in set(removed)}
        back={l['net'] for l in culprits}&ripped_nets
        culprits+=[l for l in links if l['net'] in back and l not in culprits]
        removed=[u for u in removed if not any(i['uuid']==u and i['net'] in back for k in ('tracks','vias') for i in dump[k])]
    drop={u for l in culprits for u in l['copper_uuids']}
    return culprits,[r for r in rows if r['uuid'] not in drop],[l for l in links if l not in culprits],removed


def connected_pad_groups(dump):
    """Native pad memberships; absent open nets are fully connected, not absent."""
    pads={p['uuid']:p for p in dump['pads'] if p['net']}
    by_net=collections.defaultdict(list)
    for uid,p in pads.items():by_net[p['net']].append(uid)
    return {n:sorted(sorted(u for u in g if u in pads) for g in dump['islands'].get(n,[ids]))
            for n,ids in sorted(by_net.items())}


def split_pad_groups(before,after):
    old,new=connected_pad_groups(before),connected_pad_groups(after);bad=[]
    for net,groups in old.items():
        labels={u:i for i,g in enumerate(new.get(net,[])) for u in g}
        for g in groups:
            if any(u not in labels for u in g) or len({labels[u] for u in g if u in labels})>1:
                bad.append({'net':net,'previously_connected_pads':g})
    return bad


def warning_identities(drc):
    return sorted((v['type'],tuple(sorted(i.get('uuid','') for i in v.get('items',[]))))
                  for v in drc['violations'] if v['severity']=='warning')


def promotion_gate(before,after,before_drc,after_drc):
    splits=split_pad_groups(before,after)
    previous=set(warning_identities(before_drc))
    new_warnings=[w for w in warning_identities(after_drc) if w not in previous]
    native_errors=any(v['severity']=='error' for v in after_drc['violations']) or bool(after_drc.get('schematic_parity'))
    return {'adopted':after['open_edges']<before['open_edges'] and not splits and not new_warnings and not native_errors,
            'split_pad_groups':splits,'new_warning_identities':new_warnings,'native_errors':native_errors}


# complete_native_warnings.complete_reports() proof status; any other status is not complete evidence.
COMPLETE_EVIDENCE_STATUS='COMPLETE NATIVE HOLE OBSERVATIONS APPENDED; NO ORIGINAL FINDING REMOVED'
GATE_KEYS=('adopted','split_pad_groups','new_warning_identities','native_errors')


def warning_capped(before_drc,after_drc):
    from scripts.pcbgen.complete_native_warnings import capped_types
    return sorted(capped_types(before_drc)|capped_types(after_drc))


def verify_warning_proof(proof,before_sha,after_sha):
    """Complete evidence must be the auditor's proof for exactly these two boards."""
    if not isinstance(proof,dict):raise ValueError('complete native warning evidence missing')
    if proof.get('status')!=COMPLETE_EVIDENCE_STATUS:raise ValueError('complete native warning evidence status: '+str(proof.get('status')))
    if proof.get('before_source_sha256')!=before_sha or proof.get('after_source_sha256')!=after_sha:
        raise ValueError('complete native warning evidence source hash mismatch')
    if proof.get('new_hole_object_identities')!=[] or proof.get('new_silk_identities')!=[]:
        raise ValueError('complete native warning evidence reports new identities')


def sha_file(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def warning_complete_gate(before_board,after_board,before,after,before_drc,after_drc,evidence,
                          prerequisites=True,zone_batch_size=16,reviewed_removed_uuids=(),auditor=None,force=False,resume_from=None):
    """promotion_gate() on complete warning inputs; completion is mandatory whenever a report hit the cap.

    KiCad 10.0.6 lists at most 199 warnings per type and has no uncapped option, so a
    capped before or after report can hide a new warning identity. Such reports are
    completed from source-bound native fixtures (complete_native_warnings) and the
    unchanged promotion_gate() decides on the completed inputs. The raw verdict is kept.
    Missing, failed, unsupported or source-mismatched evidence rejects (fail closed),
    independent of any command-line option. force also completes uncapped reports, as
    route_shards --complete-native-warnings always did: appended native hole observations
    can then reconcile an identity listing difference on uncapped reports too.
    """
    gate=promotion_gate(before,after,before_drc,after_drc)
    capped=warning_capped(before_drc,after_drc)
    if not capped and not force:
        return {**gate,'complete_native_warning_evidence_status':'NOT REQUIRED: no warning type reached the native cap'}
    result={**gate,'capped_warning_types':capped,'raw_promotion_gate':{k:gate[k] for k in GATE_KEYS}}
    # Completed warnings cannot repair connectivity, native errors or a missing gain.
    if gate['split_pad_groups'] or gate['native_errors'] or after['open_edges']>=before['open_edges'] or not prerequisites:
        result.update(adopted=False,complete_native_warning_evidence_status='NOT RUN: native prerequisites failed')
        return result
    if auditor is None:
        from scripts.pcbgen.complete_native_warnings import audit_current_reports as auditor
    before_sha,after_sha=sha_file(before_board),sha_file(after_board)
    try:
        options={'zone_batch_size':zone_batch_size,**({'resume_from':resume_from} if resume_from is not None else {})}
        if reviewed_removed_uuids:
            from scripts.pcbgen.audit_added_mask import StageRemovals
            stage=isinstance(reviewed_removed_uuids,StageRemovals)
            options['reviewed_removed_uuids']=reviewed_removed_uuids if stage else list(reviewed_removed_uuids)
        complete_before,complete_after,proof=auditor(before_board,after_board,before_drc,after_drc,evidence,**options)
        verify_warning_proof(proof,before_sha,after_sha)
        if sha_file(before_board)!=before_sha or sha_file(after_board)!=after_sha:
            raise ValueError('board bytes changed during complete native warning audits')
    except Exception as error:  # any audit failure is missing evidence: reject, never adopt on the capped report
        result.update(adopted=False,rejection_reason='incomplete_native_warning_evidence',
                      native_warning_evidence_error=f'{type(error).__name__}: {error}',
                      complete_native_warning_evidence_status='REJECTED: incomplete native warning evidence')
        return result
    result['complete_native_warning_evidence']=proof
    if reviewed_removed_uuids:
        from scripts.pcbgen.audit_added_mask import removal_source
        result['copper_removal_scope']={'source':removal_source(reviewed_removed_uuids),'removed_objects':len(reviewed_removed_uuids)}
    result.update(promotion_gate(before,after,complete_before,complete_after))
    result['complete_native_warning_evidence_status']='COMPLETE: source-bound native evidence'
    return result


def enforce_warning_completeness(receipt,before_drc,after_drc,before_sha,after_sha):
    """Last check before any promotion: a capped adoption needs complete evidence for these exact bytes."""
    if not receipt.get('adopted') or not warning_capped(before_drc,after_drc):return receipt
    try:verify_warning_proof(receipt.get('complete_native_warning_evidence'),before_sha,after_sha)
    except ValueError as error:
        receipt.update(adopted=False,rejection_reason='incomplete_native_warning_evidence',native_warning_evidence_error=str(error),
                       complete_native_warning_evidence_status='REJECTED: incomplete native warning evidence')
    return receipt


def resume_evidence(board_id,name,current,candidate):
    """Keep an interrupted audit of these exact boards aside before its workspace is recreated."""
    prior=workspace_path(board_id,name);kept=prior.with_name(prior.name+'-resume')
    if (prior/'native-audits'/'added-copper-scope.json').exists():
        if kept.exists():shutil.rmtree(kept)
        prior.rename(kept)
    try:manifest=json.loads((kept/'native-audits'/'added-copper-scope.json').read_text())
    except (FileNotFoundError,ValueError):return None
    if manifest.get('before_sha256')!=sha_file(current) or manifest.get('after_sha256')!=sha_file(candidate):return None
    return kept/'native-audits'


def complete_gate(board_id,current,candidate,receipt,spec,zone_batch_size=16,auditor=None,force=False,resume=False):
    """Driver wrapper: gate the stage receipt with warning_complete_gate() on the stage's native reports.

    resume continues an interrupted audit of the same before/after bytes from its kept evidence.
    """
    before_drc=json.loads(current.with_name('drc.json').read_text());after_drc=json.loads(candidate.with_name('drc.json').read_text())
    before=json.loads(current.with_name('dump.json').read_text());after=json.loads(candidate.with_name('dump.json').read_text())
    capped=warning_capped(before_drc,after_drc);name=spec['name']+'-complete-warnings'
    resume_from=resume_evidence(board_id,name,current,candidate) if resume and (capped or force) else None
    evidence=workspace(board_id,name)/'native-audits' if capped or force else None
    # Rip-up stages (negotiate-open, region-*, rrr-*) remove copper; their own exact delta is the removal scope.
    from scripts.pcbgen.audit_added_mask import stage_removed_uuids
    removed=stage_removed_uuids(current.read_text(),candidate.read_text())
    receipt.update(warning_complete_gate(current,candidate,before,after,before_drc,after_drc,evidence,
                                         zone_batch_size=zone_batch_size,reviewed_removed_uuids=removed,auditor=auditor,force=force,resume_from=resume_from))
    if resume_from is not None:receipt['resumed_native_warning_evidence']=True
    return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('board_id',choices=('osc-jack-left','osc-jack-right','osc-core'))
    p.add_argument('--from-stage',default=STAGES[0]['name']);p.add_argument('--to-stage');p.add_argument('--promote',action='store_true')
    p.add_argument('--workers',type=int,help='negotiation workers for every negotiated stage (default: per-board table)')
    p.add_argument('--max-minutes',type=float,help='stop before starting a stage after this, and cap negotiation deadlines')
    # The local core caps (0.075 mm, 30 iterations) exist for an 11 GB host; a 16 GB CI runner can lift them.
    p.add_argument('--res',type=float,help='negotiation raster in mm for every negotiated stage (default: per-board table)')
    p.add_argument('--iterations',type=int,help='negotiation iteration cap for every negotiated stage (default: per-board table)')
    p.add_argument('--after-promote',help='shell command run after each promotion, with STAGE, OPEN_BEFORE and OPEN_AFTER set (CI pushes)')
    p.add_argument('--complete-native-warnings',action='store_true',help='also complete uncapped warning reports; capped reports always require complete evidence')
    p.add_argument('--native-zone-batch-size',type=int,default=16,choices=(1,4,16))
    p.add_argument('--resume-native-warnings',action='store_true',help='continue an interrupted complete-warning audit of the same before/after bytes')
    p.add_argument('--shard',help='I/N: route only shard I of N hotspot-region shards planned from the start board (region stages only)')
    a=p.parse_args()
    RUN.update(workers=a.workers,res=a.res,iterations=a.iterations,deadline=time.time()+a.max_minutes*60 if a.max_minutes else None)
    board=ROOT/'boards'/a.board_id/f'{a.board_id}.kicad_pcb';definition=json.loads((ROOT/'design/boards'/f'{a.board_id}.json').read_text())
    if definition['layers'] not in (6,8):raise ValueError('six- or eight-layer board definition required')
    use_definition(definition)
    reports=board.parent/'reports'/'grid-routing';reports.mkdir(parents=True,exist_ok=True)
    work=workspace(a.board_id,'start');current=work/board.name;shutil.copyfile(board,current);drc,start_dump=check(current)
    errors=collections.Counter(v['type'] for v in drc['violations'] if v['severity']=='error')
    # Stage gates attribute every DRC error to new copper, so the start board must be clean.
    if errors or drc['schematic_parity']:raise RuntimeError(f"start board not clean: {dict(errors)}, {len(drc['schematic_parity'])} parity")
    names=[s['name'] for s in STAGES]
    last=names.index(a.to_stage)+1 if a.to_stage else len(STAGES)
    if a.shard:
        index,count=map(int,a.shard.split('/'))
        chosen=STAGES[names.index(a.from_stage):last]
        regional=all(s.get('regions') for s in chosen)
        # Area shards own disjoint nets, so only stages that route and rip signal nets alone may run.
        signal_only=all(s.get('signals') and not s.get('nets') and not s.get('repair') for s in chosen)
        if not 0<=index<count or not (regional or signal_only):
            raise ValueError('--shard needs I/N with 0<=I<N and a stage range of only region stages or only signal/rrr stages')
        signal={p['net'] for p in start_dump['pads'] if p['net'] and p['net'] not in (*RAILS,'AGND')}
        signal={n for n in signal if sum(1 for p in start_dump['pads'] if p['net']==n)>1}
    if a.shard and signal_only:
        pads=collections.defaultdict(list)
        for p_ in start_dump['pads']:
            if p_['net'] in signal:pads[p_['net']].append(p_['xy'])
        points={n:(*np.mean(xy,axis=0),len(start_dump['islands'].get(n,[None]))-1) for n,xy in pads.items()}
        shards=[{'nets':nets_,'open_nets':[n for n in nets_ if points[n][2]],'open_edges':int(sum(points[n][2] for n in nets_))} for nets_ in area_plan(points,count)]
        RUN['shard']=shards[index]
        (work/'shard-plan.json').write_text(json.dumps(shards)+'\n')
        print(f"shard {index}/{count} (area): {len(RUN['shard']['open_nets'])} open nets, {RUN['shard']['open_edges']} open edges, "
              f"{len(RUN['shard']['nets'])} owned nets",flush=True)
    elif a.shard:
        spec=chosen[0]
        regions=hotspot_regions(start_dump,spec['eps_mm'])
        shards=plan(regions,[region_nets(start_dump,signal,r,spec['margin_mm']) for r in regions],count,margin=spec['margin_mm']*1e6)
        RUN['shard']=shards[index]
        (work/'shard-plan.json').write_text(json.dumps(shards)+'\n')
        print(f"shard {index}/{count}: {len(RUN['shard']['regions'])} of {len(regions)} regions, {len(RUN['shard']['nets'])} owned nets, "
              f"{RUN['shard']['stranded_pins']} stranded pins",flush=True)
    for spec in STAGES[names.index(a.from_stage):last]:
        if RUN['deadline'] and time.time()>RUN['deadline']:
            print(f"run time budget used; rerun --from-stage {spec['name']} to resume",flush=True);break
        candidate,receipt=run_stage(a.board_id,current,spec,definition,lambda m:print(m,flush=True))
        if receipt=='resume':print(f"{spec['name']}: time budget used; rerun --from-stage {spec['name']} to resume",flush=True);break
        if candidate is None and receipt:
            receipt['adopted']=False;(reports/f"{spec['name']}.json").write_text(json.dumps(receipt,indent=1,sort_keys=True)+'\n');continue
        if candidate is None:print(f"{spec['name']}: nothing to do",flush=True);continue
        if (receipt['open_edges_after']>=receipt['open_edges_before'] or
            split_pad_groups(json.loads(current.with_name('dump.json').read_text()),
                             json.loads(candidate.with_name('dump.json').read_text()))):
            candidate,receipt=stitched(a.board_id,current,candidate,receipt,spec,definition,lambda m:print(m,flush=True))
        # Count improvements can conceal disconnected feeds/returns on another net.
        # Check after the optional stitching transaction, so temporary AGND splits
        # may be repaired in the disposable candidate but never promoted.
        # Mandatory for every stage: capped reports are completed (or the stage rejected) regardless of options.
        receipt=complete_gate(a.board_id,current,candidate,receipt,spec,a.native_zone_batch_size,force=a.complete_native_warnings,resume=a.resume_native_warnings)
        receipt['input_board_sha256']=hashlib.sha256(current.read_bytes()).hexdigest()
        receipt['candidate_board_sha256']=hashlib.sha256(candidate.read_bytes()).hexdigest()
        receipt=enforce_warning_completeness(receipt,json.loads(current.with_name('drc.json').read_text()),
                                             json.loads(candidate.with_name('drc.json').read_text()),
                                             receipt['input_board_sha256'],receipt['candidate_board_sha256'])
        if not receipt['adopted'] and (receipt['split_pad_groups'] or receipt['new_warning_identities']) and 'rejection_reason' not in receipt:
            receipt['rejection_reason']='connected_pad_group_split' if receipt['split_pad_groups'] else 'new_native_warning'
        if not receipt['adopted'] and 'rejection_reason' in receipt:print(f"{spec['name']}: rejected: {receipt['rejection_reason']}",flush=True)
        if receipt['adopted']:
            # Retain a source replay against the canonical bytes that will be
            # replaced. Refill is intentionally repeated after replay.
            replay=delta((board if a.promote else current).read_text(),candidate.read_text())
            replay_path=reports/f"{spec['name']}-copper.json"
            replay_path.write_text(json.dumps(replay,sort_keys=True)+'\n')
            receipt['copper_replay']={'path':rel(replay_path),'sha256':hashlib.sha256(replay_path.read_bytes()).hexdigest(),
                                     'base_sha256':replay['base_sha256']}
        if spec.get('rrr_rounds') and receipt['adopted']:RRR_ROUND['adopted']=True
        (reports/f"{spec['name']}.json").write_text(json.dumps(receipt,indent=1,sort_keys=True)+'\n')
        print(f"{spec['name']}: {receipt['open_edges_before']} -> {receipt['open_edges_after']} open edges",flush=True)
        if receipt['adopted']:
            current=candidate
            # Promote every adopted stage so a later interruption keeps checked progress.
            if a.promote:shutil.copyfile(current,board);print('promoted',rel(board),flush=True)
            if a.promote and a.after_promote:
                env={**os.environ,'STAGE':spec['name'],'OPEN_BEFORE':str(receipt['open_edges_before']),'OPEN_AFTER':str(receipt['open_edges_after'])}
                done=subprocess.run(a.after_promote,shell=True,cwd=ROOT,env=env)
                if done.returncode:print(f"after-promote command failed ({done.returncode}); routing continues",flush=True)
    print('final candidate',rel(current))


if __name__=='__main__':main()
