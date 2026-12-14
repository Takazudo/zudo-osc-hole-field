#!/usr/bin/env python3
"""Source-derived courtyard capacity proposal. Produces no KiCad board or fit pass."""
from __future__ import annotations
import argparse
from functools import lru_cache
from collections import Counter, defaultdict
import json
import copy
import math
import statistics
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.checks.partition35_json import dumps
from scripts.partition.model import JACK_BOARDS
from scripts.checks.connector_packing35 import board_for,pads
from scripts.checks.partition35_diagnostic import footprint_geometry
from scripts.pcbgen.netlist import TOKEN, parse, many, one
from scripts.pcbgen.bypass_supply_pins import source_bypass_binding
from scripts.checks.jack_locality import place_jack_locality,stable_sum,FACE_PENALTY_MM,GAP_MM,masks_for,nearest
from scripts.checks.core_locality import spread_module_homes
OUT=ROOT/'design/partition/floorplan-candidate.json'
PINS=ROOT/'design/partition/adopted-placement-pins.json'
RELOCATION=ROOT/'design/partition/k-block-relocation.json'
# Addendum 11 T2: the staged S3 (ghost) front-board rows of the last build(), kept out of its output; read by tests.
GHOST_ROWS=[]
EXCEPTIONS=ROOT/'design/partition/protection-locality-exceptions.json'
ACCEPTANCES=ROOT/'design/partition/locality-acceptances.json'
REFLOW_PINS=ROOT/'design/partition/reflow-pins.json'
FIXING_SITES=ROOT/'design/stack/fixings/fixing-sites.json'
RELEASE_ROUNDS=400
RELEASE_STEP_MM=1.5
WHOLE_MODULE_AFTER=4
WHOLE_BOARD_AFTER=8
CLUSTER_RADIUS_MM=24.0
CLUSTER_STEP_MM=0.5
GROWTH_DISTANCE_WEIGHT=0.1
EVICT_COST_MM=3.0
EVICT_MAX_AREA_MM2=15.0
# Phase 36: largest move of one pinned bypass capacitor that makes room for a protection diode, and
# how many single-capacitor poses are tried per face.
NUDGE_MAX_MM=2.0
NUDGE_TRIALS=40
# Phase 32 locality: S2b rail-clamp and bootstrap diodes never leave their slot by eviction, and an
# added one is placed within CLUSTER_RADIUS_MM of the pinned parts on its own input nets.
PROTECTION_DIODES=('BAV199,215','BAT54S,215')
# Phase 33: boards whose evicted passives are re-placed near their own slot. JL keeps the accepted
# d867e53e placement (locality placer for evicted parts). MC04-S5: the OPA4197IPWR swap clusters on JR
# evict D4309, D8333 and R8325, so JR also re-places evicted passives near their own slot (the
# locality placer had moved D4309, an E3 input diode, 44.8 mm and to the other face).
# MC04-S7 Revision 5: JL too, so passives displaced by the stage 7 headers and blocks stay near their slots.
EVICTED_LOCAL_BOARDS=('K','JR','JL')
# MC04-S6: an evicted diode on a jack board is re-placed nearest-legal-first within CLUSTER_RADIUS_MM of
# its slot (the 24 mm locality of design/partition/precision-tssop-retention.json), not by net-growth
# cost. D4309 has no legal pose within 21.27 mm under the floorplan's courtyard, hardware and gap model
# (it lands at 21.27 mm, 26.2 mm from U4346). K keeps its placement.
NEAREST_FIRST_EVICTED_BOARDS=('JL','JR')


def nearest_first(ref,board):
    """Evicted parts re-placed nearest-legal-first (distance from the slot) instead of by growth cost."""
    return board in NEAREST_FIRST_EVICTED_BOARDS and ref.startswith('D')


def ranked_offsets(offsets,cost,nearest=False):
    """Candidate offsets (each within CLUSTER_RADIUS_MM) with their ranking key: distance from the slot
    when nearest, else cost(dx,dy). Sorted ascending, ties by offset."""
    key=(lambda dx,dy:math.hypot(dx,dy)) if nearest else cost
    return sorted(((key(dx,dy),dx,dy) for dx,dy in offsets if math.hypot(dx,dy)<=CLUSTER_RADIUS_MM+1e-9))
BUCKET_MM=5.0
BYPASS_LIMIT_MM=json.loads((ROOT/'design/partition/bypass-placement-evidence.json').read_text())['proposal']['maximum_supply_pad_to_capacitor_rail_pad_mm']
SCALE=4


class Grid:
    """Conservative 0.25 mm occupancy cells, using bit rows for rectangle search."""
    def __init__(self,board,side,outline):
        self.scale=10 if board in JACK_BOARDS else SCALE
        self.board=board;self.side=side;self.width=318*self.scale;self.height=298*self.scale
        self.full=(1<<self.width)-1;self.rows=[0]*self.height
        def inside(x,y):
            # Rectangular source outlines with one orthogonal notch each.
            if board in JACK_BOARDS:
                xs=[p[0] for p in outline];return min(xs)+.30<=x<=max(xs)-.30 and 20.30<=y<=163.70
            if board=='P':return 1.30<=x<=316.70 and 176.30<=y<=291.70 and (x>=94.30 or y>=194.30)
            return 4.30<=x<=313.70 and 8.30<=y<=291.70 and (x<=257.70 or y<=245.70)
        for y in range(self.height):
            for x in range(self.width):
                if not inside(x/self.scale,y/self.scale):self.rows[y]|=1<<x
    def fill(self,b,gap=.35):
        SCALE=self.scale
        x0,y0,x1,y1=b;x0=max(0,math.floor((x0-gap)*SCALE));x1=min(self.width,math.ceil((x1+gap)*SCALE));y0=max(0,math.floor((y0-gap)*SCALE));y1=min(self.height,math.ceil((y1+gap)*SCALE));mask=((1<<(x1-x0))-1)<<x0
        for y in range(y0,y1):self.rows[y]|=mask
    def place(self,box):
        SCALE=self.scale
        if self.side=='B.Cu':box=[-box[2],box[1],-box[0],box[3]]
        for angle in (0,90):
            b=box if angle==0 else [-box[3],box[0],-box[1],box[2]]
            w=math.ceil((b[2]-b[0]+.35)*SCALE);h=math.ceil((b[3]-b[1]+.35)*SCALE)
            for y in range(self.height-h+1):
                available=self.full
                for row in self.rows[y:y+h]:available &= ~row
                n=w;shift=1
                while n>1:
                    step=min(shift,n-1);available &= available>>step;n-=step;shift*=2
                if not available:continue
                x=(available&-available).bit_length()-1
                self.fill([x/SCALE,y/SCALE,(x+w)/SCALE,(y+h)/SCALE],0)
                return {'x_mm':x/SCALE-b[0],'y_mm':y/SCALE-b[1],'rotation_deg':angle,'side':self.side,
                        'courtyard_mm':[x/SCALE,y/SCALE,x/SCALE+b[2]-b[0],y/SCALE+b[3]-b[1]]}
        return None


def transformed(box,p):
    angle=math.radians(p['rot_deg']);co,si=math.cos(angle),math.sin(angle)
    points=[(p['x_mm']+x*co-y*si,p['y_mm']+x*si+y*co) for x in (box[0],box[2]) for y in (box[1],box[3])]
    return [min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)]


def turn(point, angle):
    x,y=point
    for _ in range((angle%360)//90):x,y=-y,x
    return x,y


def oriented_box(box, side, angle):
    pts=[turn((-x if side=='B.Cu' else x,y),angle) for x in (box[0],box[2]) for y in (box[1],box[3])]
    return [min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts),max(y for x,y in pts)]


@lru_cache(maxsize=None)
def footprint_pads(footprint):
    tree,_=parse(TOKEN.findall((ROOT/'footprints/kicad/zudo-osc-hole-field.pretty'/(footprint.split(':')[1]+'.kicad_mod')).read_text()))
    return {p[1]:tuple(map(float,one(p,'at')[1:3])) for p in many(tree,'pad')}


@lru_cache(maxsize=None)
def through_hole(footprint):
    return 'thru_hole' in (ROOT/'footprints/kicad/zudo-osc-hole-field.pretty'/(footprint.split(':')[1]+'.kicad_mod')).read_text()


def bypass_cells(parent,caps,side,shapes,pin_nets,horizontal=False):
    """Rigid IC plus capacitors, each capacitor aligned to its actual supply pad."""
    icbox=oriented_box(shapes[parent['footprint']],side,0)
    ipads=footprint_pads(parent['footprint']);cells=[(parent,0,(0,0))]
    for cap in caps:
        # A local supply such as a regulated VEE also counts as the decoupled rail.
        cpin,rail,supply=source_bypass_binding(ROOT,parent,cap,pin_nets)
        sx,sy=ipads[supply];sx=-sx if side=='B.Cu' else sx
        cpads=footprint_pads(cap['footprint'])
        cx,cy=cpads[cpin];cx=-cx if side=='B.Cu' else cx
        angle=(180 if cx*sx>0 else 0) if horizontal else 90
        cx,cy=turn((cx,cy),angle)
        box=oriented_box(shapes[cap['footprint']],side,angle)
        x=icbox[2]+.35-box[0] if sx>0 else icbox[0]-.35-box[2]
        cells.append((cap,angle,(x,sy-cy)))
    return cells


def k_moved_ics():
    """ICs of the K block relocation (design/partition/k-block-relocation.json)."""
    return {b['ic'] for b in json.loads(RELOCATION.read_text())['blocks']} if RELOCATION.exists() else set()


def check_bypasses(parts,placements,pin_nets):
    errors=[]
    limit=json.loads((ROOT/'design/partition/bypass-placement-evidence.json').read_text())['proposal']['maximum_supply_pad_to_capacitor_rail_pad_mm']
    byref={p['ref']:p for p in placements};part_byref={p['ref']:p for p in parts};bypass=[]
    for p in parts:
        # MC04-S7: the bypass capacitors of the moved K blocks are held to the same limit on K
        if not p['decouples_ref'] or (board_for(p) not in JACK_BOARDS and p['decouples_ref'] not in k_moved_ics()):continue
        if p['ref'] not in byref or p['decouples_ref'] not in byref:continue
        c=byref[p['ref']];u=byref[p['decouples_ref']]
        cpin,rail,supply=source_bypass_binding(ROOT,part_byref[p['decouples_ref']],p,pin_nets)
        def point(ref,pin):
            item=byref[ref];part=part_byref[ref];x,y=footprint_pads(part['footprint'])[pin]
            x,y=turn((-x if item['side']=='B.Cu' else x,y),item['rotation_deg'])
            return [x+item['x_mm'],y+item['y_mm']]
        distance=math.dist(point(p['ref'],cpin),point(p['decouples_ref'],supply))
        if c['side']!=u['side'] or distance>limit:errors.append('bypass supply-pad proximity failed '+p['ref'])
        bypass.append({'capacitor':p['ref'],'IC':p['decouples_ref'],'rail':rail,'capacitor_pad':cpin,'IC_supply_pad':supply,'board':c['board'],'same_face':c['side']==u['side'],'supply_pad_centre_distance_mm':distance})
    return bypass,errors



def sleeve_keepouts(board,path=None):
    """MC04-S7 Revision 12: the keep-out circles ((x, y), r) on `board` of every active sleeve fixing (the ruled DS-74/76
    sleeves), read from the fixing list that fixings_check uses. A sleeve covers both faces of the boards it joins."""
    doc=json.loads((path or FIXING_SITES).read_text())
    return [(tuple(f['xy']),f['keepout_radius_mm'][board]) for f in doc['fixings']
            if f.get('active') and f['kind'].startswith('sleeve') and board in f['keepout_radius_mm']]


def occupy_keepout(grid,centre,r):
    """Mark every grid cell that a courtyard box would need to enter the open keep-out disk as occupied: a box with a
    free cell set then lies at distance >= r from the centre (fixings_check's in-keep-out rule is distance < r)."""
    cx,cy=centre;s=grid.scale
    for y in range(max(0,math.floor((cy-r)*s)),min(grid.height,math.ceil((cy+r)*s))):
        y0,y1=y/s,(y+1)/s
        dy=0.0 if y0<=cy<=y1 else min(abs(y0-cy),abs(y1-cy))
        if dy>=r:continue
        w=math.sqrt(r*r-dy*dy)
        grid.fill([cx-w,y0,cx+w,y1],0)


def keepout_entered(box,centre,r):
    """fixings_check's rule: a courtyard box at distance < r from the keep-out centre is inside the keep-out."""
    dx=max(box[0]-centre[0],0,centre[0]-box[2]);dy=max(box[1]-centre[1],0,centre[1]-box[3])
    return math.hypot(dx,dy)<r


def evicted_order(evicted,keepout_last):
    """MC04-S7 Revision 13: evicted parts in reference order, the parts displaced by a sleeve keep-out after all others."""
    last=set(keepout_last)
    return sorted(evicted,key=lambda ref:(ref in last,ref))


def grid_free(grid,b,gap=.35):
    x0,y0,x1,y1=b;s=grid.scale
    x0=math.floor((x0-gap)*s);x1=math.ceil((x1+gap)*s);y0=math.floor((y0-gap)*s);y1=math.ceil((y1+gap)*s)
    if x0<0 or y0<0 or x1>grid.width or y1>grid.height:return False
    mask=((1<<(x1-x0))-1)<<x0
    return not any(grid.rows[y]&mask for y in range(y0,y1))


def pad_point(footprint,pin,side,rotation,x,y):
    px,py=footprint_pads(footprint)[pin]
    px,py=turn((-px if side=='B.Cu' else px,py),rotation)
    return (px+x,py+y)


def apply_adopted_pins(board,free,grids,shapes,pin_nets,anchors,pin_rows,swapped_slots,reservations,extra,report,displaced=frozenset(),kept_clusters=None):
    """Decision E15 minimal-move reflow: pin unchanged packages on their pre-adoption slots. Each swapped IC
    moves as one rigid cluster with its bypass capacitors to the cheapest legal pose near its old slot,
    evicting the fewest small pinned passives; when nothing near fits, the nearest board-wide pose that only
    evicts small passives is used. Evicted packages join the added ones in the locality placer.

    MC04-S7 Revision 5: `displaced` pins (under a new GH header land or a K block pin) are re-placed from their own
    slots: an IC with its bypass capacitors as one rigid cluster, nearest legal pose first (local, then board-wide),
    and every other displaced package through the near-slot loop of the evicted passives."""
    rows=pin_rows.get(board,{})
    if not rows and not any(r['board']==board for r in swapped_slots.values()):return free,[]
    by_ref={p['ref']:p for p in free}
    gap=GAP_MM.get(board,.35)
    swapped=sorted(r for r,s in swapped_slots.items() if s['board']==board)
    members={ic:sorted((p for p in free if p['decouples_ref']==ic),key=lambda p:p['ref']) for ic in swapped}
    in_cluster={c['ref'] for cs in members.values() for c in cs}
    displaced=set(displaced)&set(rows)-in_cluster  # a swapped cluster capacitor moves with its swapped IC
    displaced_ics=sorted(r for r in displaced if r[:1]=='U')
    for ic in displaced_ics:members[ic]=sorted((p for p in free if p['decouples_ref']==ic and p['ref'] in displaced),key=lambda p:p['ref'])
    displaced_caps={c['ref'] for ic in displaced_ics for c in members[ic]}
    net_refs=defaultdict(set)
    for ref,nets in pin_nets.items():
        for n in nets.values():
            if n:net_refs[n].add(ref)
    boxes={}
    for ref,row in rows.items():
        part=by_ref.get(ref)
        if part is None or part['footprint']!=row['footprint']:raise ValueError('stale adopted placement pin '+ref)
        c=row['courtyard_mm'];dx,dy=reservations.get(ref,(0,0))
        boxes[ref]=[min(c[0],c[0]+dx),min(c[1],c[1]+dy),max(c[2],c[2]+dx),max(c[3],c[3]+dy)]
    tht={ref:through_hole(rows[ref]['footprint']) for ref in rows}
    faces=lambda ref:('F.Cu','B.Cu') if tht[ref] else (rows[ref]['side'],)
    released=set(extra)|in_cluster|displaced
    # Same spacing convention as the locality placer's occupancy masks: the courtyard gap on the
    # right/bottom edge only, so pins keep their original spacing instead of doubling it.
    def occupy_box(g,b):g.fill([b[0],b[1],b[2]+gap,b[3]+gap],0)
    def box_free(g,b):return grid_free(g,[b[0],b[1],b[2]+gap,b[3]+gap],0)
    def evictable(ref):
        # A capacitor of a pinned IC stays with that IC so its bypass loop is not broken.
        if ref in reservations or tht[ref] or ref[:1] in ('U','J'):return False
        if rows[ref].get('k_block_move'):return False  # MC04-S7: a K block pin is final (k_block_poses.py)
        if by_ref[ref]['mpn'] in PROTECTION_DIODES:return False
        if by_ref[ref]['decouples_ref'] in rows and by_ref[ref]['decouples_ref'] not in released:return False
        b=shapes[rows[ref]['footprint']]
        return (b[2]-b[0])*(b[3]-b[1])<=EVICT_MAX_AREA_MM2
    def buckets(b):
        return [(i,j) for i in range(int(b[0]//BUCKET_MM),int(b[2]//BUCKET_MM)+1) for j in range(int(b[1]//BUCKET_MM),int(b[3]//BUCKET_MM)+1)]
    index=defaultdict(set)
    for ref in rows:
        if ref in released:continue
        for face in faces(ref):
            for k in buckets(boxes[ref]):index[face,k].add(ref)
    def hits(face,b):
        e=[b[0]-gap,b[1]-gap,b[2]+gap,b[3]+gap];out=set()
        for k in buckets(e):
            for ref in index.get((face,k),()):
                if ref in released:continue
                c=boxes[ref]
                if c[0]<e[2] and e[0]<c[2] and c[1]<e[3] and e[1]<c[3]:out.add(ref)
        return out
    occ={}
    for side in ('F.Cu','B.Cu'):
        occ[side]=copy.copy(grids[board,side]);occ[side].rows=list(grids[board,side].rows)
    n=int(round(CLUSTER_RADIUS_MM/CLUSTER_STEP_MM));steps=[k*CLUSTER_STEP_MM for k in range(-n,n+1)]
    offsets=sorted(((dx,dy) for dx in steps for dy in steps if math.hypot(dx,dy)<=CLUSTER_RADIUS_MM),key=lambda d:(math.hypot(*d),d))
    def poses(part,side,thetas):
        for horizontal in (False,True):
            cells=bypass_cells(part,members[part['ref']],side,shapes,pin_nets,horizontal)
            for theta in thetas:
                yield theta,cells,[(cpart,*turn(p,theta),(angle+theta)%360,oriented_box(shapes[cpart['footprint']],side,(angle+theta)%360)) for cpart,angle,p in cells]
    placed_at={ref:(row['x_mm'],row['y_mm'],row['side']) for ref,row in rows.items()}
    def growth_cost(part,slot,baseline):
        # Phase 32: score a pose by the worst half-perimeter growth it causes on the part's own signal
        # nets (other members at their current slots), then by distance; baseline False = added part.
        nets=[n for n in set(pin_nets[part['ref']].values()) if n and n not in ('AGND','+12V','-12V','+5V')]
        mine={part['ref']}|{c['ref'] for c in members.get(part['ref'],())}
        groups=[]
        for n in nets:
            pts=[placed_at[r][:2] for r in net_refs[n] if r not in mine and r in placed_at and (r not in released or r in clusters)]
            if pts:
                xs=[x for x,_ in pts];ys=[y for _,y in pts]
                hp=lambda x,y,xs=xs,ys=ys:max(*xs,x)-min(*xs,x)+max(*ys,y)-min(*ys,y)
                groups.append((hp,hp(slot['x_mm'],slot['y_mm']) if baseline else max(xs)-min(xs)+max(ys)-min(ys)))
        def cost(cx,cy):
            g=max((hp(cx,cy)-base for hp,base in groups),default=0.0)
            return max(g,0.0)+GROWTH_DISTANCE_WEIGHT*math.hypot(cx-slot['x_mm'],cy-slot['y_mm'])
        return cost
    def local_pose(part,slot,baseline=True,evict=True,nearest=False):
        best=None;thetas=(slot['rotation_deg'],*(t for t in (0,90,180,270) if t!=slot['rotation_deg']))
        score=growth_cost(part,slot,baseline)
        ranked=ranked_offsets(offsets,lambda dx,dy:score(slot['x_mm']+dx,slot['y_mm']+dy),nearest)
        for side in (slot['side'],'B.Cu' if slot['side']=='F.Cu' else 'F.Cu'):
            penalty=0.0 if side==slot['side'] else FACE_PENALTY_MM
            shapes_side=[local for _,_,local in poses(part,side,thetas)]
            for s,dx,dy in ranked:
                d=s+penalty
                if best is not None and d>=best[0]:break
                cx,cy=slot['x_mm']+dx,slot['y_mm']+dy
                for local in shapes_side:
                    placed=[(cpart,x+cx,y+cy,rotation,[b[0]+x+cx,b[1]+y+cy,b[2]+x+cx,b[3]+y+cy]) for cpart,x,y,rotation,b in local]
                    if not all(box_free(occ[side],b) for *_,b in placed):continue
                    hit=set().union(*(hits(side,b) for *_,b in placed))
                    if not all(evictable(r) for r in hit) or hit and not evict:continue
                    cost=d+EVICT_COST_MM*len(hit)
                    if best is None or cost<best[0]:best=(cost,side,placed,hit)
        return best
    def pose_distance(best,ref,slot):
        return next(math.hypot(px-slot['x_mm'],py-slot['y_mm']) for cpart,px,py,_,_ in best[2] if cpart['ref']==ref)
    def wide_pose(part,slot,evict=True):
        # Board-wide nearest fit on a grid holding hardware, placed clusters and every non-evictable pin.
        best=None
        for side in (slot['side'],'B.Cu' if slot['side']=='F.Cu' else 'F.Cu'):
            g=copy.copy(occ[side]);g.rows=list(occ[side].rows)
            for ref in rows:
                if ref not in released and side in faces(ref) and (not evict or not evictable(ref)):occupy_box(g,boxes[ref])
            penalty=0.0 if side==slot['side'] else FACE_PENALTY_MM
            for theta,cells,_ in poses(part,side,(0,90,180,270)):
                local=[]
                for cpart,angle,(x,y) in cells:
                    b=oriented_box(shapes[cpart['footprint']],side,angle);local.append([b[0]+x,b[1]+y,b[2]+x,b[3]+y])
                envelope,masks=masks_for(local,g.scale,theta,oriented_box,gap)
                found=nearest(g,masks,(round((slot['x_mm']+envelope[0])*g.scale),round((slot['y_mm']+envelope[1])*g.scale)))
                if found is None:continue
                d,xx,yy=found;cost=d/g.scale+penalty
                if best is not None and cost>=best[0]:continue
                ox,oy=xx/g.scale-envelope[0],yy/g.scale-envelope[1];placed=[]
                for cpart,angle,p in cells:
                    x,y=turn(p,theta);x+=ox;y+=oy;rotation=(angle+theta)%360
                    b=oriented_box(shapes[cpart['footprint']],side,rotation);placed.append((cpart,x,y,rotation,[b[0]+x,b[1]+y,b[2]+x,b[3]+y]))
                hit=set().union(*(hits(side,b) for *_,b in placed))
                if all(evictable(r) for r in hit) and (evict or not hit):best=(cost,side,placed,hit)
        return best
    def supply_gap(cap,x,y,rotation,side,footprint):
        # Exact source supply pad; a same-net logic input is not a supply terminal.
        ic=by_ref[cap]['decouples_ref']
        if ic not in rows:return math.inf
        cpin,rail,supply=source_bypass_binding(ROOT,by_ref[ic],by_ref[cap],pin_nets)
        u=rows[ic]
        return math.dist(pad_point(footprint,cpin,side,rotation,x,y),pad_point(u['footprint'],supply,u['side'],u['rotation_deg'],u['x_mm'],u['y_mm']))
    def nudged_pose(part,slot):
        # Phase 36: a protection diode with no legal pose in its radius may take the pose of one pinned
        # bypass capacitor that moves at most NUDGE_MAX_MM, on its own face, without lengthening its supply loop.
        score=growth_cost(part,slot,False);thetas=(0,90,180,270)
        ranked=sorted((score(slot['x_mm']+dx,slot['y_mm']+dy),dx,dy) for dx,dy in offsets)
        for side in (slot['side'],'B.Cu' if slot['side']=='F.Cu' else 'F.Cu'):
            shapes_side=[local for _,_,local in poses(part,side,thetas)];tried=0
            for s,dx,dy in ranked:
                cx,cy=slot['x_mm']+dx,slot['y_mm']+dy
                for local in shapes_side:
                    placed=[(cpart,x+cx,y+cy,rotation,[b[0]+x+cx,b[1]+y+cy,b[2]+x+cx,b[3]+y+cy]) for cpart,x,y,rotation,b in local]
                    if not all(box_free(occ[side],b) for *_,b in placed):continue
                    hit=set().union(*(hits(side,b) for *_,b in placed))
                    if len(hit)!=1:continue
                    cap=next(iter(hit));ic=by_ref[cap]['decouples_ref']
                    if not ic or ic not in rows or ic in released or tht[cap] or cap in reservations or rows[cap]['side']!=side:continue
                    tried+=1
                    if tried>NUDGE_TRIALS:break
                    row=rows[cap];saved=list(occ[side].rows)
                    for *_,b in placed:occupy_box(occ[side],b)
                    released.add(cap);members[cap]=[]
                    found=local_pose(by_ref[cap],{'x_mm':row['x_mm'],'y_mm':row['y_mm'],'rotation_deg':row['rotation_deg'],'side':row['side']},evict=False)
                    occ[side].rows=saved
                    if found is not None:
                        _,cside,cplaced,_=found;c=cplaced[0];move=math.dist((c[1],c[2]),(row['x_mm'],row['y_mm']))
                        before=supply_gap(cap,row['x_mm'],row['y_mm'],row['rotation_deg'],row['side'],row['footprint'])
                        after=supply_gap(cap,c[1],c[2],c[3],cside,row['footprint'])
                        if cside==row['side'] and move<=NUDGE_MAX_MM and after<=max(before,BYPASS_LIMIT_MM):
                            return (s,side,placed,set()),{'diode':part['ref'],'capacitor':cap,'ic':ic,'move_mm':round(move,3),
                                                          'supply_gap_mm':[round(before,3),round(after,3)],'placed':cplaced}
                    released.discard(cap);members.pop(cap,None)
        return None,None
    clusters={};evicted=set();moves=[];wide=[];unplaced=[];nudges=[];kept_used=[]
    for ic in swapped:
        part=by_ref.get(ic)
        if part is None:raise ValueError('swapped slot without a free package '+ic)
        slot=swapped_slots[ic];best=None
        # MC04-S7 Revision 5: the cluster's pre-move pose (reflow-pins.json) when every cell is still free and it
        # evicts only evictable passives, as at that commit; otherwise the search from the swapped slot as before.
        kept=(kept_clusters or {}).get(ic)
        if kept and {r['ref'] for r in kept}=={ic}|{c['ref'] for c in members[ic]}:
            placed=[(by_ref[r['ref']],r['x_mm'],r['y_mm'],r['rotation_deg'],r['courtyard_mm']) for r in kept]
            side=kept[0]['side']
            hit=set().union(*(hits(side,b) for *_,b in placed))
            if all(r['side']==side for r in kept) and all(box_free(occ[side],b) for *_,b in placed) and all(evictable(r) for r in hit):
                best=(0.0,side,placed,hit);kept_used.append(ic)
        if best is None:best=local_pose(part,slot)
        if best is None:
            best=wide_pose(part,slot)
            if best is not None:wide.append(ic)
        if best is None:
            unplaced.append(ic);continue
        cost,side,placed,hit=best
        released|=hit;evicted|=hit
        for cpart,x,y,rotation,b in placed:
            for face in (('F.Cu','B.Cu') if through_hole(cpart['footprint']) else (side,)):occupy_box(occ[face],b)
            clusters[cpart['ref']]={'ref':cpart['ref'],'board':board,'fixed':False,'x_mm':x,'y_mm':y,'rotation_deg':rotation,
                                    'side':side,'courtyard_mm':b,'bypass_cluster':ic}
            placed_at[cpart['ref']]=(x,y,side)
        moves.append(math.dist((placed[0][1],placed[0][2]),(slot['x_mm'],slot['y_mm'])))
    displaced_moves={}
    for ic in displaced_ics:
        part=by_ref[ic];row=rows[ic]
        slot={'x_mm':row['x_mm'],'y_mm':row['y_mm'],'rotation_deg':row['rotation_deg'],'side':row['side']}
        found=[b for b in (local_pose(part,slot,nearest=True),wide_pose(part,slot)) if b]
        best=min(found,key=lambda b:pose_distance(b,ic,slot),default=None)
        if best is None:
            unplaced.append(ic);continue
        cost,side,placed,hit=best
        released|=hit;evicted|=hit
        for cpart,x,y,rotation,b in placed:
            for face in (('F.Cu','B.Cu') if through_hole(cpart['footprint']) else (side,)):occupy_box(occ[face],b)
            clusters[cpart['ref']]={'ref':cpart['ref'],'board':board,'fixed':False,'x_mm':x,'y_mm':y,'rotation_deg':rotation,
                                    'side':side,'courtyard_mm':b,'bypass_cluster':ic,'displaced_near_slot':True}
            placed_at[cpart['ref']]=(x,y,side)
        displaced_moves[ic]=round(pose_distance(best,ic,slot),3)
    evicted|=displaced-set(displaced_ics)-displaced_caps
    boots={};boot_far=[];far_bindings=report.setdefault('_protection_far',{})[board]={}  # reset on every release round
    added=sorted((p for p in free if p['ref'] not in rows and p['ref'] not in clusters and p['ref'] not in in_cluster
                  and p['mpn'] in PROTECTION_DIODES),key=lambda p:p['ref'])
    for part in added:
        nets={n for n in pin_nets[part['ref']].values() if n and n not in ('AGND','+12V','-12V','+5V')}
        near=sorted(ref for ref in placed_at if ref not in released or ref in clusters if nets & set(pin_nets[ref].values()))
        if not near:
            boot_far.append(part['ref']);far_bindings[part['ref']]={'mpn':part['mpn'],'nets':sorted(nets),'anchor_refs':[]};continue
        # Anchor on its amplifiers when any (for an S2b bootstrap diode, the amplifier it bootstraps, so the
        # diode adds no output-net length), else on one non-logic IC sharing most of its nets.
        ics=[ref for ref in near if ref[:1]=='U']
        most=max((len(nets & set(pin_nets[ref].values())) for ref in ics),default=0)
        top=[ref for ref in ics if len(nets & set(pin_nets[ref].values()))==most]
        amps=[ref for ref in ics if by_ref.get(ref,{}).get('mpn','').startswith('OPA')]
        diodes=(amps or ([min(top,key=lambda ref:(by_ref.get(ref,{}).get('mpn','').startswith('SN74'),ref))] if top else [])
                or [ref for ref in near if by_ref.get(ref,{}).get('mpn') in PROTECTION_DIODES] or near)
        x=statistics.median(placed_at[r][0] for r in diodes);y=statistics.median(placed_at[r][1] for r in diodes)
        side=Counter(placed_at[r][2] for r in diodes).most_common(1)[0][0]
        members[part['ref']]=[]
        slot={'x_mm':x,'y_mm':y,'rotation_deg':0,'side':side}
        best=None;nudge=None
        kept=(kept_clusters or {}).get('_protection_'+part['ref'])
        if kept:
            # MC04-S7 Revision 5: its pre-move pose when still free and evicting only evictable passives, as at that
            # commit (still bound when beyond the radius)
            k=kept[0];b=k['courtyard_mm'];hit=hits(k['side'],b)
            if box_free(occ[k['side']],b) and all(evictable(r) for r in hit):
                best=(0.0,k['side'],[(part,k['x_mm'],k['y_mm'],k['rotation_deg'],b)],hit);kept_used.append(part['ref'])
                if math.hypot(k['x_mm']-x,k['y_mm']-y)>CLUSTER_RADIUS_MM+1e-9:
                    boot_far.append(part['ref']);far_bindings[part['ref']]={'mpn':part['mpn'],'nets':sorted(nets),'anchor_refs':sorted(diodes)}
        if best is None:best=local_pose(part,slot,baseline=False)
        if best is None:best,nudge=nudged_pose(part,slot)
        if best is None:
            # Nothing legal within the radius: the nearest free board-wide pose, still recorded as beyond it.
            boot_far.append(part['ref']);far_bindings[part['ref']]={'mpn':part['mpn'],'nets':sorted(nets),'anchor_refs':sorted(diodes)}
            best=wide_pose(part,slot,evict=False)
            if best is None:continue
        cost,side,placed,hit=best
        released|=hit;evicted|=hit
        for cpart,px,py,rotation,b in placed:
            occupy_box(occ[side],b)
            boots[cpart['ref']]={'ref':cpart['ref'],'board':board,'fixed':False,'x_mm':px,'y_mm':py,'rotation_deg':rotation,
                                 'side':side,'courtyard_mm':b,'protection_locality':diodes[0]}
            placed_at[cpart['ref']]=(px,py,side)
        if nudge:
            for cpart,px,py,rotation,b in nudge['placed']:
                occupy_box(occ[side],b)
                boots[cpart['ref']]={'ref':cpart['ref'],'board':board,'fixed':False,'x_mm':px,'y_mm':py,'rotation_deg':rotation,
                                     'side':side,'courtyard_mm':b,'nudged_for':part['ref']}
                placed_at[cpart['ref']]=(px,py,side)
            nudges.append({k:v for k,v in nudge.items() if k!='placed'})
    clusters.update(boots)
    relocated={};far=[];capped_out=[];keepout_last=[]
    def evict_pass(order,relocated,far,capped_out):
        for ref in order:
            part=by_ref[ref];row=rows[ref];members[ref]=[]
            slot={'x_mm':row['x_mm'],'y_mm':row['y_mm'],'rotation_deg':row['rotation_deg'],'side':row['side']}
            kept=(kept_clusters or {}).get('_evicted_'+ref)
            if kept:
                # MC04-S7 Revision 5: its pre-move re-placed pose when that pose is still free and evicts nothing
                k=kept[0];b=k['courtyard_mm']
                if box_free(occ[k['side']],b) and not hits(k['side'],b):
                    occupy_box(occ[k['side']],b)
                    relocated[ref]={'ref':ref,'board':board,'fixed':False,'x_mm':k['x_mm'],'y_mm':k['y_mm'],'rotation_deg':k['rotation_deg'],
                                    'side':k['side'],'courtyard_mm':b,'evicted_near_slot':True}
                    placed_at[ref]=(k['x_mm'],k['y_mm'],k['side']);kept_used.append(ref);continue
            if nearest_first(ref,board):
                # Nearest legal pose: the 0.5 mm local search and the fine board-wide search, whichever
                # lands closer to the slot; a pose beyond the cap is kept and reported.
                found=[b for b in (local_pose(part,slot,evict=False,nearest=True),wide_pose(part,slot,evict=False)) if b]
                best=min(found,key=lambda b:pose_distance(b,ref,slot),default=None)
                if best is not None and pose_distance(best,ref,slot)>CLUSTER_RADIUS_MM+1e-9:capped_out.append(ref)
            else:
                best=local_pose(part,slot,evict=False) or wide_pose(part,slot,evict=False)
            if best is None:
                far.append(ref);continue
            _,side,placed,_=best
            for cpart,px,py,rotation,b in placed:
                occupy_box(occ[side],b)
                relocated[cpart['ref']]={'ref':cpart['ref'],'board':board,'fixed':False,'x_mm':px,'y_mm':py,'rotation_deg':rotation,
                                         'side':side,'courtyard_mm':b,'evicted_near_slot':True}
                placed_at[cpart['ref']]=(px,py,side)
    if board in EVICTED_LOCAL_BOARDS:
        # An evicted passive is re-placed near its own slot (least growth on its nets) without evicting
        # anything, instead of joining the board-wide locality placer.
        # MC04-S7 Revisions 12 and 13: an active sleeve keep-out is occupied for this loop, on both faces of its
        # boards, and the parts it displaces are placed after every other evicted part, so that they never take a
        # pose another evicted part would have taken. A trial pass without the keep-outs finds those parts: the
        # ones whose pose there enters a keep-out disk.
        keepouts=sleeve_keepouts(board)
        order=sorted(evicted)
        if keepouts:
            saved={side:list(occ[side].rows) for side in occ};saved_at=dict(placed_at);saved_kept=list(kept_used)
            trial={};evict_pass(order,trial,[],[])
            keepout_last=sorted(ref for ref,t in trial.items() if ref in evicted and any(keepout_entered(t['courtyard_mm'],c,r) for c,r in keepouts))
            for side in occ:occ[side].rows=saved[side]
            placed_at.clear();placed_at.update(saved_at);kept_used[:]=saved_kept
            for centre,r in keepouts:
                for side in ('F.Cu','B.Cu'):occupy_keepout(occ[side],centre,r)
            order=evicted_order(evicted,keepout_last)
        evict_pass(order,relocated,far,capped_out)
    clusters.update(relocated)
    pinned={}
    for ref,row in rows.items():
        if ref in released:continue
        for face in faces(ref):occupy_box(grids[board,face],boxes[ref])
        pinned[ref]={k:v for k,v in row.items() if k!='footprint'}
    for row in clusters.values():
        for face in (('F.Cu','B.Cu') if through_hole(by_ref[row['ref']]['footprint']) else (row['side'],)):occupy_box(grids[board,face],row['courtyard_mm'])
    out=[*pinned.values(),*clusters.values()]
    for row in out:
        for net in pin_nets[row['ref']].values():
            if net and net not in ('AGND','+12V','-12V','+5V'):anchors[net].append((row['x_mm'],row['y_mm']))
    report[board]={'pinned':len(pinned),'swapped_clusters':len(swapped),'cluster_capacitors':len(in_cluster),
                   'clusters_board_wide':wide,'clusters_to_locality':unplaced,
                   'cluster_move_mm':{'max':round(max(moves,default=0),3),'median':round(statistics.median(moves),3) if moves else 0},
                   'evicted':sorted(evicted),'protection_diodes_placed':len(boots),'protection_diodes_beyond_radius':boot_far,
                   **({'protection_diode_nudges':nudges} if nudges else {}),
                   'evicted_replaced_near_slot':len(relocated),'evicted_to_locality':far,
                   **({'displaced_cluster_move_mm':displaced_moves} if displaced_moves else {}),
                   **({'swapped_clusters_kept':len(kept_used)} if kept_used else {}),
                   **({'evicted_diodes_beyond_cap':capped_out} if capped_out else {}),
                   **({'placed_after_sleeve_keepouts':keepout_last} if keepout_last else {})}
    taken=set(pinned)|set(clusters)
    return [p for p in free if p['ref'] not in taken],out


def k_block_pin_errors(rows,connector,spec):
    """A K block pin (k_block_move) must overlap no other K pin, header land, service aperture or support on its face."""
    errors=[]
    tht=lambda r:through_hole(r['footprint'])
    def meet(a,b):return a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]
    blocked=[(h['side'],h['land_courtyard_mm'],h['id']) for h in connector['headers'] if h['board']=='K']
    blocked+=[(s,a['box_mm'],'service '+a['header_id']) for a in connector['K_service_apertures'] for s in ('F.Cu','B.Cu')]
    blocked+=[(s,[x-1.6,y-1.6,x+1.6,y+1.6],'support') for x,y in spec['supports_mm'] for s in ('F.Cu','B.Cu')]
    for ref,row in sorted(rows.items()):
        if not row.get('k_block_move'):continue
        c=row['courtyard_mm'];faces={'F.Cu','B.Cu'} if tht(row) else {row['side']}
        for other,o in rows.items():
            if other!=ref and (faces&({'F.Cu','B.Cu'} if tht(o) else {o['side']})) and meet(c,o['courtyard_mm']) and (other<ref or not o.get('k_block_move')):
                errors.append(f'K block pin {ref} overlaps {other}')
        for side,b,label in blocked:
            if side in faces and meet(c,b):errors.append(f'K block pin {ref} overlaps {label}')
    return errors


def locality_acceptances(placements,errors):
    """MC04-S7 Revision 2 item 3: packages accepted beyond the 24 mm locality rule, repeated in the floorplan report;
    an entry whose package is not on its named board is an error."""
    if not ACCEPTANCES.exists():return {'source':None,'acceptances':[]}
    allrows=json.loads(ACCEPTANCES.read_text())['acceptances'];board={p['ref']:p['board'] for p in placements}
    # MC04-S8 Revision 6: a superseded entry stays in the source for the record, not as an active acceptance
    rows=[r for r in allrows if r.get('state')!='SUPERSEDED'];old=[r['ref'] for r in allrows if r.get('state')=='SUPERSEDED']
    for r in rows:
        if board.get(r['ref'])!=r['board']:errors.append(f"locality acceptance {r['ref']}: not on {r['board']}")
    holes={h['id']:h for h in json.loads(FIXING_SITES.read_text())['access_holes']}
    placed={p['ref']:p for p in placements}
    for r in rows:
        if r.get('kind')=='access_hole_reseat':errors.extend(access_hole_reseat_errors(r,placed.get(r['ref']),holes))
    return {'source':'design/partition/locality-acceptances.json','acceptances':rows,'superseded':old}


def access_hole_reseat_errors(row,placement,holes):
    """DS-406 (1): an access_hole_reseat entry names an access hole of fixing-sites.json on its board; its pre-move
    courtyard (the placed courtyard shifted back to pre_move_pose) intersects that hole's placement keep-out; and every
    capped pair is met (new <= cap) or not grown (new <= base). Each failure is a floorplan error."""
    from scripts.checks.stage_optical35 import collar_distance
    ref=row['ref'];errors=[]
    hole=holes.get(row.get('access_hole'))
    if hole is None or hole['board']!=row['board']:
        return [f"access_hole_reseat {ref}: names no {row['board']} access hole of fixing-sites.json ({row.get('access_hole')})"]
    if placement is None or [placement['x_mm'],placement['y_mm'],placement['side']]!=row['pose'] or placement['rotation_deg']!=row['turn_deg']:
        errors.append(f'access_hole_reseat {ref}: recorded pose differs from the placed pose')
    else:
        dx,dy=row['pre_move_pose'][0]-placement['x_mm'],row['pre_move_pose'][1]-placement['y_mm']
        c=placement['courtyard_mm'];before=[c[0]+dx,c[1]+dy,c[2]+dx,c[3]+dy]
        if collar_distance(before,hole)>=0:
            errors.append(f"access_hole_reseat {ref}: pre-move courtyard does not intersect the {hole['id']} placement keep-out")
    pairs=row.get('capped_pairs') or []
    if not pairs:errors.append(f'access_hole_reseat {ref}: no capped pair recorded')
    for pair in pairs:
        if pair['new_mm']>pair['cap_mm'] and pair['new_mm']>pair['base_mm']:
            errors.append(f"access_hole_reseat {ref}: capped pair {pair['pad']}-{pair['to']} grew from {pair['base_mm']} to {pair['new_mm']} mm over its {pair['cap_mm']} mm cap")
    return errors


def header_conflicts(board,pin_rows,headers,parts=(),blocks=True,apertures=()):
    """Pinned packages on `board` whose pinned courtyard overlaps a GH header land on the same face (a through-hole
    package on either face), with the IC of a covered bypass capacitor and the pinned bypass capacitors of every
    released IC, so that an IC and its bypass move together. Overlap, not the placer gap: a pin keeps its original spacing to an existing header."""
    gap=0.0;out=set()
    lands=[(h['side'],h['land_courtyard_mm']) for h in headers if h['board']==board]
    # MC04-S7 Revision 9: a K service aperture is a hole through K, so it displaces pins on both faces
    lands+=[('both',a['box_mm']) for a in apertures] if board=='K' else []
    if blocks:
        # MC04-S7 Revision 5: a K block pin displaces the pins it overlaps the same way
        lands+=[(r['side'],r['courtyard_mm']) for r in pin_rows.get(board,{}).values() if r.get('k_block_move')]
    for ref,row in pin_rows.get(board,{}).items():
        if row.get('k_block_move'):continue
        c=row['courtyard_mm'];tht=through_hole(row['footprint'])
        for side,b in lands:
            if (tht or side in (row['side'],'both')) and c[0]<b[2]+gap and b[0]<c[2]+gap and c[1]<b[3]+gap and b[1]<c[3]+gap:
                out.add(ref);break
    owner={p['ref']:p['decouples_ref'] for p in parts if p.get('decouples_ref')}
    pinned=pin_rows.get(board,{})
    out|={owner[ref] for ref in out if owner.get(ref) in pinned}  # a covered bypass capacitor takes its IC along
    out|={ref for ref in pinned if owner.get(ref) in out}
    return out


def release_window(board,unit,count,pin_rows,swapped_slots,pin_nets,extra,instance_of):
    """Unpin packages around one that found no legal slot: a growing window first, then its whole module,
    then the whole board (the full locality reflow, which is known to fit)."""
    rows=pin_rows.get(board,{})
    if count>=WHOLE_BOARD_AFTER:return set(rows)-extra
    if count>=WHOLE_MODULE_AFTER:return {ref for ref in rows if instance_of[ref]==instance_of[unit]}-extra
    if unit in swapped_slots:c=swapped_slots[unit]['courtyard_mm']
    elif unit in rows:c=rows[unit]['courtyard_mm']
    else:
        nets={n for n in pin_nets[unit].values() if n and n not in ('AGND','+12V','-12V','+5V')}
        pts=[(r['x_mm'],r['y_mm']) for ref,r in rows.items() if nets & set(pin_nets[ref].values())]
        if not pts:raise ValueError('no pinned neighbour to release for '+unit)
        x=statistics.median(p[0] for p in pts);y=statistics.median(p[1] for p in pts);c=[x,y,x,y]
    r=RELEASE_STEP_MM*count
    window=[c[0]-r,c[1]-r,c[2]+r,c[3]+r]
    hit={ref for ref,row in rows.items() if ref not in extra and row['courtyard_mm'][0]<window[2] and window[0]<row['courtyard_mm'][2] and row['courtyard_mm'][1]<window[3] and window[1]<row['courtyard_mm'][3]}
    return hit


EXCEPTION_STATES=('PROVISIONAL','APPROVED')


def protection_exception_errors(exceptions,far,placed,by_ref,radius=CLUSTER_RADIUS_MM):
    """Errors unless every beyond-radius diode has exactly one exception matching its current binding.

    far: {board: {ref: {'mpn','nets','anchor_refs'}}} from the placer; placed/by_ref: final rows and packages.
    An exception binds MPN, nets, anchor refs and MPNs, anchor and diode poses within a tolerance and the
    centre distance; a stale record (diode now inside the radius or absent) is an error, not a silent pass.
    PROVISIONAL records pass the floorplan check but are not permanent approval; APPROVED needs a recorded approval.
    """
    errors=[];seen=set()
    beyond={(board,ref):row for board,rows in far.items() for ref,row in rows.items()}
    for e in exceptions:
        key=(e.get('board'),e.get('ref'));label=' '.join(map(str,key))
        if key in seen:errors.append('duplicate protection locality exception '+label);continue
        seen.add(key)
        if key not in beyond:errors.append('stale protection locality exception (diode not beyond radius) '+label);continue
        b=e.get('binding');state=e.get('adoption_state')
        if not isinstance(b,dict):errors.append('protection locality exception without binding '+label);continue
        if state not in EXCEPTION_STATES:errors.append('protection locality exception adoption state invalid '+label)
        elif state=='APPROVED' and not (isinstance(e.get('approval'),dict) and e['approval'].get('decision') and e['approval'].get('by')):
            errors.append('approved protection locality exception without a recorded approval '+label)
        actual=beyond[key];ref=key[1];row=placed.get(ref)
        anchors=[placed.get(a) for a in actual['anchor_refs']]
        checks={'mpn':(b.get('mpn'),by_ref.get(ref,{}).get('mpn')),'nets':(sorted(b.get('nets',[])),actual['nets']),
                'anchor_refs':(sorted(b.get('anchor_refs',[])),actual['anchor_refs']),
                'anchor_mpns':(sorted(b.get('anchor_mpns',[])),sorted(by_ref.get(a,{}).get('mpn') for a in actual['anchor_refs']))}
        for field,(want,got) in checks.items():
            if want!=got:errors.append(f'protection locality exception {label} {field} differs: recorded {want}, actual {got}')
        if row is None or row.get('board')!=key[0] or any(a is None for a in anchors) or not anchors:
            errors.append('protection locality exception '+label+' has no placed diode or anchor');continue
        tol=b.get('position_tolerance_mm');dtol=b.get('distance_tolerance_mm')
        if not (isinstance(tol,(int,float)) and 0<tol<=0.1 and isinstance(dtol,(int,float)) and 0<dtol<=0.1):
            errors.append('protection locality exception '+label+' tolerance missing or above 0.1 mm');continue
        centre=(statistics.median(a['x_mm'] for a in anchors),statistics.median(a['y_mm'] for a in anchors))
        diode=(row['x_mm'],row['y_mm'])
        for field,want,got in (('anchor_mm',b.get('anchor_mm'),centre),('placed_mm',b.get('placed_mm'),diode)):
            if not (isinstance(want,list) and len(want)==2 and math.dist(want,got)<=tol):
                errors.append(f'protection locality exception {label} {field} differs: recorded {want}, actual {[round(v,3) for v in got]}')
        if b.get('side')!=row.get('side'):errors.append(f"protection locality exception {label} side differs: recorded {b.get('side')}, actual {row.get('side')}")
        distance=math.dist(centre,diode)
        if not isinstance(b.get('distance_mm'),(int,float)) or abs(distance-b['distance_mm'])>dtol:
            errors.append(f"protection locality exception {label} distance differs: recorded {b.get('distance_mm')}, actual {distance:.3f}")
        if b.get('radius_mm')!=radius:errors.append(f"protection locality exception {label} radius differs: recorded {b.get('radius_mm')}, rule {radius}")
    for key in sorted(set(beyond)-seen):
        errors.append('protection diode beyond locality radius without a recorded exception '+' '.join(key))
    return errors


def build():
    GHOST_ROWS.clear()
    source=json.loads((ROOT/'design/partition/partition-input.json').read_text())
    io=json.loads((ROOT/'design/reports/io-partition.json').read_text());lock={p['uid']:p for p in json.loads((ROOT/'design/grid/placements.lock.json').read_text())['placements']}
    connector=json.loads((ROOT/'design/partition/connector-packing-candidate.json').read_text())
    parts=io['physical_packages'];shapes={};pin_nets=defaultdict(dict)
    for unit in io['package_units']:pin_nets[unit['ref']].update(unit['pins'])
    for p in parts:
        if p['footprint'] not in shapes:shapes[p['footprint']]=footprint_geometry(ROOT/'footprints/kicad/zudo-osc-hole-field.pretty'/(p['footprint'].split(':')[1]+'.kicad_mod'))['courtyard_bbox_mm']
    placements=[];errors=[];grids={};available={}
    adopted=json.loads(PINS.read_text()) if PINS.exists() else {'pins':[],'swapped_slots':[],'reservations':[]}
    pin_rows=defaultdict(dict)
    # MC04-S7: a part the K block relocation moves off its front board drops its old front-board pin; on K it is
    # placed like an added package (design/partition/k-block-relocation.json).
    relocation=json.loads(RELOCATION.read_text()) if RELOCATION.exists() else {'blocks':[]}
    moved={(b['from_board'],ref) for b in relocation['blocks'] for ref in b['members']}
    released_by_move=defaultdict(list)
    k_poses={ref:pose for b in relocation['blocks'] for ref,pose in b.get('k_poses',{}).items()}
    # Addendum 11 T2 (DS-387): a staged S3 part (a panel-tie block or a staged member) keeps its front-board pin,
    # reflow row and swapped slot until the T5 re-seat; its front board is placed with it present and its rows are
    # then dropped, so no part that stays on that board moves. On K it is placed like an added package.
    staged={(b['from_board'],ref) for b in relocation['blocks'] for ref in b['members']
            if b.get('panel_tie') or ref in b.get('staged_members',())}
    for row in adopted['pins']:
        if (row['board'],row['ref']) in moved:
            released_by_move[row['board']].append(row['ref'])
            if (row['board'],row['ref']) in staged:pin_rows[row['board']][row['ref']]=row
            pose=k_poses.get(row['ref'])
            if pose:
                rot=pose.get('rotation_deg',row['rotation_deg'])
                box=oriented_box(shapes[row['footprint']],pose['side'],rot)
                pin_rows['K'][row['ref']]={**{k:v for k,v in row.items() if k!='bypass_cluster'},'board':'K','x_mm':pose['x_mm'],'rotation_deg':rot,
                    'y_mm':pose['y_mm'],'side':pose['side'],'k_block_move':True,
                    'courtyard_mm':[round(box[0]+pose['x_mm'],4),round(box[1]+pose['y_mm'],4),round(box[2]+pose['x_mm'],4),round(box[3]+pose['y_mm'],4)]}
            continue
        pin_rows[row['board']][row['ref']]=row
    # MC04-S7 Revision 5 item 2: minimal reflow, the previously unpinned packages at their pre-move poses
    reflow_clusters=defaultdict(lambda:defaultdict(list))
    if REFLOW_PINS.exists():
        for row in json.loads(REFLOW_PINS.read_text())['pins']:
            if (row['board'],row['ref']) in moved-staged:continue
            if row.get('swapped_cluster'):reflow_clusters[row['board']][row['swapped_cluster']].append(row);continue
            if row.get('evicted_pose'):reflow_clusters[row['board']]['_evicted_'+row['ref']].append(row);continue
            if row.get('protection_pose'):reflow_clusters[row['board']]['_protection_'+row['ref']].append(row);continue
            if row['ref'] not in pin_rows[row['board']]:pin_rows[row['board']][row['ref']]=row
    staged_refs={ref for _,ref in staged}
    unmatched=sorted('%s:%s'%k for k in moved-staged if k[1] not in released_by_move[k[0]])
    if unmatched:raise ValueError('K block relocation names parts with no adopted pin on their front board: '+' '.join(unmatched))
    errors.extend(k_block_pin_errors(pin_rows['K'],connector,source['boards']['K']))
    swapped_slots={row['ref']:row for row in adopted['swapped_slots'] if (row['board'],row['ref']) not in moved-staged}
    reservations={row['ref']:row['delta_mm'] for row in adopted['reservations']}
    # Addendum 11 T4 (DS-393 (1)): a part with a retained pose keeps its locked floorplan row
    # (design/partition/floorplan-posed-lock.json); it is a fixed obstacle and leaves every pin, swapped slot,
    # reflow cluster and placer queue, so the step decides only for parts without a pose.
    from scripts.checks.floorplan_posed_lock import load as load_posed_lock
    posed=load_posed_lock(ROOT);footprint_of={p['ref']:p['footprint'] for p in parts}
    for board in list(pin_rows):pin_rows[board]={r:row for r,row in pin_rows[board].items() if r not in posed}
    swapped_slots={r:row for r,row in swapped_slots.items() if r not in posed}
    for board in list(reflow_clusters):
        for key in [k for k,rows in reflow_clusters[board].items() if k.removeprefix('_evicted_').removeprefix('_protection_') in posed or any(r['ref'] in posed for r in rows)]:
            del reflow_clusters[board][key]
    adopted_report={}
    for board in (*JACK_BOARDS,'P','K'):
        spec=source['boards'][board]
        for side in ('F.Cu','B.Cu'):
            g=Grid(board,side,spec['outline']);grids[board,side]=g
            for p in parts:
                if board_for(p)!=board or not p['panel_uid']:continue
                for _,box in pads(p,lock):g.fill(box)
                if side=='F.Cu':g.fill(transformed(shapes[p['footprint']],lock[p['panel_uid']]))
            for h in connector['headers']:
                if h['board']==board and h['side']==side:g.fill(h['land_courtyard_mm'])
            if board=='K':
                for aperture in connector['K_service_apertures']:g.fill(aperture['box_mm'])
            for h in spec['supports_mm']:
                x,y=h;g.fill([x-1.6,y-1.6,x+1.6,y+1.6])
            if board=='P':
                optical=json.loads((ROOT/'design/partition/stage-optical-input.json').read_text())['support']
                for x in optical['x_mm']:
                    for y in optical['y_mm']:
                        if y>=176:g.fill([x-1.6,y-1.6,x+1.6,y+1.6])
            for reserve in spec.get('reserves',[]):
                if side in reserve['sides']:g.fill(reserve['rect'])
            for row in posed.values():
                if row['board']==board and (row['side']==side or through_hole(footprint_of[row['ref']])):
                    b=row['courtyard_mm'];g.fill([b[0],b[1],b[2]+.35,b[3]+.35])
            available[board+' '+side]=sum(g.width-row.bit_count() for row in g.rows)/(g.scale*g.scale)
        ghosts={ref for b,ref in staged if b==board}
        placements.extend(dict(row) for row in posed.values() if row['board']==board)
        free=sorted([*(p for p in parts if board_for(p)==board and not p['panel_uid'] and p['ref'] not in posed),
                     *({**p,'regions':['jack',*p['regions'][1:]]} for p in parts if p['ref'] in ghosts)],key=lambda p:(-p['courtyard']['area_mm2'],p['ref']))
        def place_board(free,extra):
            if board in JACK_BOARDS:
                anchors=defaultdict(list)
                for p in parts:
                    if board_for(p)!=board or not p['panel_uid']:continue
                    point=lock[p['panel_uid']];angle=math.radians(point['rot_deg']);co,si=math.cos(angle),math.sin(angle)
                    for pin,(x,y) in footprint_pads(p['footprint']).items():
                        net=pin_nets[p['ref']].get(pin)
                        if net:anchors[net].append((point['x_mm']+x*co-y*si,point['y_mm']+x*si+y*co))
                for h in connector['headers']:
                    if h['board']==board:
                        for net in h['pin_map'].values():
                            if net not in (None,'NC'):anchors[net].append(tuple(h['center_mm']))
                free,rows=apply_adopted_pins(board,free,grids,shapes,pin_nets,anchors,pin_rows,swapped_slots,reservations,extra,adopted_report,displaced,reflow_clusters[board])
                homes=defaultdict(list)
                for p in parts:
                    if board_for(p)==board and p['panel_uid']:homes[p['instance']].append((lock[p['panel_uid']]['x_mm'],lock[p['panel_uid']]['y_mm']))
                instance_anchor={k:(stable_sum(x for x,_ in v)/len(v),stable_sum(y for _,y in v)/len(v)) for k,v in homes.items()}
                return rows+(place_jack_locality(board,free,grids,shapes,pin_nets,anchors,
                    lambda parent,caps,side,horizontal:bypass_cells(parent,caps,side,shapes,pin_nets,horizontal),turn,oriented_box,instance_anchor))
            if board=='K':
                # Core locality (#43): the core has no panel hardware, so its headers anchor
                # each net and each module is pulled toward the headers that carry its nets.
                anchors=defaultdict(list);net_instances=defaultdict(set);homes=defaultdict(list)
                for p in free:
                    for net in pin_nets[p['ref']].values():net_instances[net].add(p['instance'])
                for h in connector['headers']:
                    if h['board']!=board:continue
                    for net in h['pin_map'].values():
                        if net in (None,'NC'):continue
                        anchors[net].append(tuple(h['center_mm']))
                        if net not in ('AGND','+12V','-12V','+5V'):
                            for instance in net_instances[net]:homes[instance].append(h['center_mm'])
                free,rows=apply_adopted_pins(board,free,grids,shapes,pin_nets,anchors,pin_rows,swapped_slots,reservations,extra,adopted_report,displaced,reflow_clusters[board])
                homes={k:v for k,v in homes.items() if k in {p['instance'] for p in free}}
                instance_anchor={k:(stable_sum(x for x,_ in v)/len(v),stable_sum(y for _,y in v)/len(v)) for k,v in homes.items()}
                # Header homes crowd ~1300 packages into one corner; spread the module homes so each
                # module gets contiguous room, then legalize module by module (#43 congestion review).
                areas=defaultdict(float)
                for p in free:
                    b=shapes[p['footprint']];areas[p['instance']]+=(b[2]-b[0]+.35)*(b[3]-b[1]+.35)
                notch=[spec['outline'][3][0],spec['outline'][3][1],spec['outline'][2][0],spec['outline'][4][1]]
                instance_anchor=spread_module_homes(instance_anchor,areas,(4.3,8.3,313.7,291.7),holes=[notch],fill=.45)
                return rows+(place_jack_locality(board,free,grids,shapes,pin_nets,anchors,
                    lambda parent,caps,side,horizontal:bypass_cells(parent,caps,side,shapes,pin_nets,horizontal),turn,oriented_box,instance_anchor,
                    lambda part:through_hole(part['footprint']),module_order=True))

        if board in JACK_BOARDS or board=='K':
            base={side:list(grids[board,side].rows) for side in ('F.Cu','B.Cu')};failures=Counter()
            # MC04-S7 Revision 4: a pinned package whose courtyard a GH header land covers (same face, or any face
            # for a through-hole part) is released to the locality placer, like an evicted package.
            extra=set();displaced=header_conflicts(board,pin_rows,connector['headers'],parts,apertures=connector['K_service_apertures'])
            for _ in range(RELEASE_ROUNDS):
                for side in ('F.Cu','B.Cu'):grids[board,side].rows=list(base[side])
                try:
                    rows=place_board(free,extra);break
                except ValueError as exc:
                    if not str(exc).startswith('jack locality overflow '):raise
                    unit=str(exc).split()[-1];failures[unit]+=1
                    extra|=release_window(board,unit,failures[unit],pin_rows,swapped_slots,pin_nets,extra,{p['ref']:p['instance'] for p in parts})
            else:raise ValueError('adopted placement release rounds exhausted '+board)
            adopted_report.setdefault(board,{})  # DS-393: a board whose parts are all posed has no adopted pins left
            adopted_report[board]['release_rounds']=sum(failures.values());adopted_report[board]['window_released']=sorted(extra)
            if released_by_move.get(board):adopted_report[board]['released_by_k_block_move']=sorted(released_by_move[board])
            under_headers=header_conflicts(board,pin_rows,connector['headers'],parts,blocks=False,apertures=connector['K_service_apertures'])
            if under_headers:adopted_report[board]['displaced_by_gh_headers']=sorted(under_headers)
            if displaced-under_headers:adopted_report[board]['displaced_by_k_block_pins']=sorted(displaced-under_headers)
            placements.extend(row for row in rows if row['ref'] not in ghosts);GHOST_ROWS.extend(row for row in rows if row['ref'] in ghosts);free=[]
        for p in free:
            location=grids[board,'B.Cu'].place(shapes[p['footprint']])
            if location is None and board in JACK_BOARDS:location=grids[board,'F.Cu'].place(shapes[p['footprint']])
            if location is None:errors.append('courtyard first-fit overflow '+board+' '+p['ref']);continue
            placements.append({'ref':p['ref'],'board':board,'fixed':False,**location})
    optical=json.loads((ROOT/'design/partition/stage-optical-candidate.json').read_text())
    placements.extend({**p,'board':'EL','side':'F.Cu'} for p in optical['placement_proposal'])
    # DS-375: design/grid/lock-exceptions.json is the single source of the DS-355 rotation of SW201 and SW401 on P;
    # only its rot_deg rows are carried here, the lock file itself is unchanged.
    from scripts.pcbgen import lock_exceptions
    p_rot={e['uid']:e['value'] for e in lock_exceptions.for_board('osc-control',lock) if e['field']=='rot_deg'}
    for p in parts:
        if not p['panel_uid'] or board_for(p)=='EL':continue
        point=lock[p['panel_uid']]
        if board_for(p)=='P' and p['panel_uid'] in p_rot:point={**point,'rot_deg':p_rot[p['panel_uid']]}
        placements.append({'ref':p['ref'],'board':board_for(p),'fixed':True,'x_mm':point['x_mm'],'y_mm':point['y_mm'],'rotation_deg':point['rot_deg'],'side':'F.Cu','courtyard_mm':transformed(shapes[p['footprint']],point)})
    from scripts.checks.control_locality import apply_locality
    locality_source=json.loads((ROOT/'design/partition/control-locality.json').read_text())
    optical_source=json.loads((ROOT/'design/partition/stage-optical-input.json').read_text())
    placements,locality=apply_locality(placements,io,source,connector,lock,shapes,locality_source,optical_source)
    from scripts.checks.control_bypass_locality import apply_bypass_locality
    bypass_source=json.loads((ROOT/'design/partition/control-bypass-locality.json').read_text())
    placements,control_bypasses=apply_bypass_locality(placements,io,source,connector,lock,shapes,bypass_source,optical_source,locality_source)
    from scripts.checks.control_debounce_locality import apply_debounce_locality
    debounce_source=json.loads((ROOT/'design/partition/control-debounce-locality.json').read_text())
    placements,control_debounce=apply_debounce_locality(placements,io,source,connector,lock,shapes,debounce_source,optical_source)
    for row in placements:row['kicad_orientation_deg']=((180 if row['side']=='B.Cu' else 0)-row['rotation_deg'])%360
    from scripts.checks.routing_placement_translations import apply_translations
    placements=apply_translations(placements,source,json.loads((ROOT/'design/partition/routing-placement-translations.json').read_text()),headers=connector['headers'])
    # DS-393 (1): a later locality or translation pass never moves a posed part; its locked row is final.
    posed_overrides=sorted(row['ref'] for row in placements if row['ref'] in posed and row!=posed[row['ref']])
    placements=[dict(posed[row['ref']]) if row['ref'] in posed else row for row in placements]
    # DS-393 (1): the rows keep the order of the lock's source floorplan, so that holding the posed rows does not
    # reorder the candidate; a row it does not hold follows in placement order.
    from scripts.checks.floorplan_posed_lock import load_order
    order=load_order(ROOT)
    placements=sorted(placements,key=lambda row:order.get((row['board'],row['ref']),len(order)))
    if Counter(p['ref'] for p in placements)!=Counter(p['ref'] for p in parts):errors.append('package roster mismatch')
    bypass,bypass_errors=check_bypasses(parts,placements,pin_nets);errors.extend(bypass_errors)
    # A protection diode outside its locality radius needs a recorded exception bound to its exact
    # identity, nets, anchor and pose; the binding never carries over to a changed placement.
    far=adopted_report.pop('_protection_far',{})
    for board,r in adopted_report.items():
        if sorted(r.get('protection_diodes_beyond_radius',[]))!=sorted(far.get(board,{})):errors.append('protection diode binding bookkeeping mismatch '+board)
    # Addendum 11 T2: an S3 part sits at a staging pose on K until the T5 re-seat, so its protection diode's locality
    # is not judged yet; it is listed in the report instead (count pinned by test_partition35_floorplan)
    staged_far={b:sorted(r for r in rows if r in staged_refs) for b,rows in far.items()}
    far={b:{r:v for r,v in rows.items() if r not in staged_refs} for b,rows in far.items()}
    exceptions=json.loads(EXCEPTIONS.read_text())['exceptions']
    # DS-393 (1): a posed diode is not placed in T4, so its recorded binding stands for the placer's; the poses,
    # anchors and distance are still checked against the final (locked) rows.
    for e in exceptions:
        if e.get('ref') in posed and e.get('ref') not in far.get(e.get('board'),{}) and isinstance(e.get('binding'),dict):
            b=e['binding'];far.setdefault(e['board'],{})[e['ref']]={'mpn':b.get('mpn'),'nets':sorted(b.get('nets',[])),'anchor_refs':sorted(b.get('anchor_refs',[]))}
    errors.extend(protection_exception_errors(exceptions,far,
                                              {p['ref']:p for p in placements},{p['ref']:p for p in parts}))
    acceptances=locality_acceptances(placements,errors)
    return {'schema_version':1,'status':'FAIL' if errors else 'PASS - conservative courtyard capacity proposal only',
            'errors':errors,'control_slew_locality':{'source':'design/partition/control-locality.json','status':'SOURCE GEOMETRY ONLY; native/routed/physical checks required','groups':locality},'grid_mm_by_board':{b:(.1 if b in JACK_BOARDS else .25) for b in source['boards']},'courtyard_gap_mm':.35,'drawn_edge_margin_mm':.30,'native_cached_inflation_ceiling_mm':.05,'native_free_clearance_lower_bound_mm':.25,'placements':placements,
            'control_bypass_locality':{'source':'design/partition/control-bypass-locality.json',**control_bypasses},
            'control_debounce_locality':{'source':'design/partition/control-debounce-locality.json',**control_debounce},
            'bypass_proximity':{'status':'DERIVED geometry only; routed loop #38 NOT RUN','evidence':'design/partition/bypass-placement-evidence.json','project_pad_distance_limit_mm':json.loads((ROOT/'design/partition/bypass-placement-evidence.json').read_text())['proposal']['maximum_supply_pad_to_capacitor_rail_pad_mm'],'pairs':bypass,'maximum_supply_pad_distance_mm':max((r['supply_pad_centre_distance_mm'] for r in bypass),default=0)},
            'adopted_placement_pins':{'source':'design/partition/adopted-placement-pins.json','status':'Decision E15 minimal-move reflow; source geometry only','boards':adopted_report},
            'locality_acceptances':acceptances,
            'posed_lock':{'source':'design/partition/floorplan-posed-lock.json','rows':len(posed),'overridden_after_passes':posed_overrides},
            'staged_until_t5':{'source':'design/partition/k-block-relocation.json (panel_tie blocks and staged_members)',
                               'parts':len(staged_refs),'protection_diodes_beyond_radius':staged_far},
            'usable_grid_area_after_exclusions_mm2':available,
            'counts':{b:dict(Counter(p['side'] for p in placements if p['board']==b)) for b in source['boards']},
            'limits':['No PCB generated, routed, soldered or physically fitted.','First-fit failure is not an infeasibility proof; every reported successful footprint has its full courtyard.',
                      'J mixed-face local passive connections need vias, continuous inner AGND and actual loop/decoupling review under #38.',
                      'Source #59 unselected protection geometry remains reserved/conditional, not fictitious zero-area components.',
                      'Main board service slots and loom/support solids must be checked separately.']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--check',action='store_true');args=parser.parse_args();report=build();text=dumps(report)+'\n'
    if args.check:
        if not OUT.exists() or OUT.read_text()!=text:raise SystemExit('floorplan drift')
    else:OUT.write_text(text)
    print(report['status'],report['counts'])
    if report['errors']:raise SystemExit('\n'.join(report['errors']))

if __name__=='__main__':main()
