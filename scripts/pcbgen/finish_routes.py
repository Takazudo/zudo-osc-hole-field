#!/usr/bin/env python3
"""Grid maze finishing pass for the few connections a heuristic router left open.

Run through scripts/kicad/run.sh after route.sh. Pads, footprints, holes,
keepouts and zones never move. Nets that still have more than one native
connectivity cluster get new tracks and vias. When no path exists, the pass may
rip up the tracks and vias of the fewest blocking nets and route those nets
again (bounded rounds). The caller must re-run full native DRC with schematic
parity (check.sh or route.sh) before keeping the result. Draft only.
"""
from __future__ import annotations
import argparse,heapq,json,math,os,subprocess,sys
from pathlib import Path
import pcbnew

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.pcbgen.definition import load_definition

GRID_MM=0.1
MARGIN_MM=0.03
VIA_COST=25.0
TURN_COST=0.4
RIP_COST=60.0
PROTECTED_RIP_COST=240.0
MAX_EXPANSIONS=4_000_000
LAYERS=(pcbnew.F_Cu,pcbnew.B_Cu)
DIRECTIONS=((1,0,1.0),(-1,0,1.0),(0,1,1.0),(0,-1,1.0),(1,1,math.sqrt(2)),(1,-1,math.sqrt(2)),(-1,1,math.sqrt(2)),(-1,-1,math.sqrt(2)))
BLOCKED=-1


def mm(value):return pcbnew.FromMM(value)
def point_seg(point):return pcbnew.SEG(point,point)


class Grid:
    def __init__(self,box,pitch):
        self.x0=box.GetLeft();self.y0=box.GetTop();self.pitch=mm(pitch)
        self.nx=box.GetWidth()//self.pitch+1;self.ny=box.GetHeight()//self.pitch+1
    def point(self,ix,iy):return pcbnew.VECTOR2I(self.x0+ix*self.pitch,self.y0+iy*self.pitch)
    def cells(self,bbox,inflate):
        left=max(0,(bbox.GetLeft()-inflate-self.x0)//self.pitch);right=min(self.nx-1,(bbox.GetRight()+inflate-self.x0)//self.pitch+1)
        top=max(0,(bbox.GetTop()-inflate-self.y0)//self.pitch);bottom=min(self.ny-1,(bbox.GetBottom()+inflate-self.y0)//self.pitch+1)
        for iy in range(top,bottom+1):
            for ix in range(left,right+1):yield ix,iy
    def index(self,ix,iy):return iy*self.nx+ix


def mark(layer_map,grid,shape,bbox,inflate,owner):
    for ix,iy in grid.cells(bbox,inflate):
        if shape.Collide(point_seg(grid.point(ix,iy)),inflate):
            k=grid.index(ix,iy);current=layer_map[k]
            if current==0:layer_map[k]=owner
            elif current!=owner:layer_map[k]=BLOCKED


def classes_for(definition):
    by_net={};default=None
    for spec in definition.routing['net_classes']:
        if spec['name']=='Default':default=spec
        for net in spec['nets']:by_net[net]=spec
    return by_net,default


def clusters(board):
    board.BuildConnectivity();connectivity=board.GetConnectivity();connectivity.RecalculateRatsnest()
    seeds=[p for fp in board.GetFootprints() for p in fp.Pads()]+list(board.GetTracks())
    seen=set();result={}
    for item in seeds:
        if item.GetNetCode()<=0 or item.m_Uuid.AsString() in seen:continue
        members=[m for m in connectivity.GetConnectedItems(item) if m.Type()!=pcbnew.PCB_ZONE_T]
        keys={m.m_Uuid.AsString() for m in members}|{item.m_Uuid.AsString()}
        seen.update(keys)
        group=[item]+[m for m in members if m.m_Uuid.AsString()!=item.m_Uuid.AsString()]
        result.setdefault(item.GetNetCode(),[]).append(group)
    return {net:groups for net,groups in result.items() if len(groups)>1}


def item_layers(item):
    return [layer for layer in LAYERS if item.IsOnLayer(layer)]


class Maps:
    """Per-layer hard (pads, holes, keepouts, edge) and soft (tracks, vias) owners."""
    def __init__(self,size):
        self.hard={layer:[0]*size for layer in LAYERS};self.soft={layer:[0]*size for layer in LAYERS}


class Finisher:
    def __init__(self,board,definition):
        # DS-403 (c): the maze uses every enabled copper layer (two on the octave adapters, four on EL), not F/B only;
        # a through via must clear all of them.
        global LAYERS
        LAYERS=tuple(board.GetEnabledLayers().CuStack())
        self.power={layer for layer in LAYERS if board.GetLayerType(layer)==pcbnew.LT_POWER}
        self.board=board;self.definition=definition
        settings=board.GetDesignSettings()
        self.hole_clearance=settings.m_HoleClearance;self.edge_clearance=settings.m_CopperEdgeClearance
        self.by_net,self.default=classes_for(definition)
        self.outline=board.GetBoardEdgesBoundingBox()
        self.grid=Grid(self.outline,GRID_MM)
        self.maps={};self.no_via={}
        self.nets=dict(board.GetNetsByNetcode())
        # Rails and ground keep their copper; only signal nets may be ripped up.
        self.protected={BLOCKED}|{board.FindNet(name).GetNetCode() for spec in definition.routing['net_classes'] if spec['name']!='Default' for name in spec['nets'] if board.FindNet(name)}
        self.areas=self.clearance_areas();self.deep={}

    def clearance_areas(self):
        """DS-394 (2) c: generated rule areas whose source entry declares an inside clearance (design/partition/
        neckdown-areas.json, e.g. el_socket_neckdown): (bounding box, clearance, net class). The board rule applies it
        only between two items of that class that the area encloses, so only those use it here."""
        source=json.loads((ROOT/'design/partition/neckdown-areas.json').read_text());bid=self.definition.board_id;found=[]
        for entry in source.values():
            if not isinstance(entry,dict) or 'inside_clearance_mm' not in entry or 'area_name' not in entry:continue
            name=entry['area_name'].replace('{board}',bid)
            for zone in self.board.Zones():
                if zone.GetIsRuleArea() and zone.GetZoneName()==name:
                    found.append((zone.GetBoundingBox(),mm(entry['inside_clearance_mm']),entry['netclass']))
        return found

    def enclosed_class(self,item):
        """The inside clearance that applies to item, or None: its net is in an area's class and the area holds its box."""
        if not self.areas or item.GetNetCode()<=0:return None
        cls=self.spec(self.name(item.GetNetCode()))['name'];bb=item.GetBoundingBox()
        for box,clearance,netclass in self.areas:
            if netclass==cls and box.GetLeft()<=bb.GetLeft() and bb.GetRight()<=box.GetRight() and box.GetTop()<=bb.GetTop() and bb.GetBottom()<=box.GetBottom():return clearance
        return None

    def deep_cells(self,half,netclass):
        """Cells far enough inside an area of netclass that a track between two of them is enclosed by it."""
        key=(half,netclass)
        if key in self.deep:return self.deep[key]
        g=self.grid;deep=bytearray(g.nx*g.ny);inset=half+g.pitch+mm(MARGIN_MM)
        for box,_,cls in self.areas:
            if cls!=netclass:continue
            for ix,iy in g.cells(box,0):
                p=g.point(ix,iy)
                if box.GetLeft()+inset<=p.x<=box.GetRight()-inset and box.GetTop()+inset<=p.y<=box.GetBottom()-inset:deep[g.index(ix,iy)]=1
        self.deep[key]=deep
        return deep

    def spec(self,netname):return self.by_net.get(netname,self.default)
    def name(self,net):return self.nets[net].GetNetname()

    def inflation(self,key,item):
        """Copper inflation of item in the maps for key=(half width, clearance, area): with area set, an enclosed item of
        the area's class uses the area's inside clearance."""
        half_width,clearance,area=key
        inside=self.enclosed_class(item) if area else None
        return half_width+(clearance if inside is None else min(clearance,inside))+mm(MARGIN_MM)

    def obstacle_maps(self,half_width,clearance,area=False,via=False):
        key=(half_width,clearance,area)
        if key+(via,) in self.maps:return self.maps[key+(via,)]
        if not via and self.power:
            # DS-403: a power (plane) layer takes no track; the track map is the via map with those layers blocked.
            maps=Maps(0);base=self.obstacle_maps(half_width,clearance,area,True)
            maps.soft=base.soft;maps.hard={layer:([BLOCKED]*len(cells) if layer in self.power else cells) for layer,cells in base.hard.items()}
            self.maps[key+(via,)]=maps
            return maps
        maps=Maps(self.grid.nx*self.grid.ny)
        hole_inflate=half_width+self.hole_clearance+mm(MARGIN_MM)
        for fp in self.board.GetFootprints():
            for pad in fp.Pads():
                inflate=self.inflation(key,pad)
                for layer in item_layers(pad):
                    mark(maps.hard[layer],self.grid,pad.GetEffectiveShape(layer),pad.GetBoundingBox(),inflate,pad.GetNetCode() or BLOCKED)
                if pad.HasHole():
                    # A plated hole blocks other nets; its own net's track may lie on the annulus (DS-392: without
                    # this, every copper cell of a through-hole pad was blocked and no path could end on it).
                    # Vias stay off every hole through no_via_cells.
                    hole=pad.GetEffectiveHoleShape();owner=pad.GetNetCode() if pad.GetAttribute()==pcbnew.PAD_ATTRIB_PTH and pad.GetNetCode() else BLOCKED
                    for layer in LAYERS:mark(maps.hard[layer],self.grid,hole,pad.GetBoundingBox(),hole_inflate,owner)
        for item in self.board.GetTracks():self.add_item(maps,item,self.inflation(key,item),hole_inflate)
        keepout=half_width+mm(MARGIN_MM)
        for zone in self.board.Zones():
            if not zone.GetIsRuleArea() or not zone.GetDoNotAllowTracks():continue
            outline=zone.Outline()
            for layer in LAYERS:
                if zone.IsOnLayer(layer):mark(maps.hard[layer],self.grid,outline,zone.GetBoundingBox(),keepout,BLOCKED)
        edge=half_width+self.edge_clearance+mm(MARGIN_MM)
        # Every Edge.Cuts shape, not only the outline's bounding box: a notched outline or an inner cut-out also bounds
        # copper (DS-394: O5 finisher tracks came 0.075 mm from an outline notch).
        for drawing in self.board.GetDrawings():
            if drawing.GetLayer()!=pcbnew.Edge_Cuts:continue
            for layer in LAYERS:mark(maps.hard[layer],self.grid,drawing.GetEffectiveShape(),drawing.GetBoundingBox(),edge,BLOCKED)
        g=self.grid
        xs=[ix for ix in range(g.nx) if g.x0+ix*g.pitch-self.outline.GetLeft()<edge or self.outline.GetRight()-(g.x0+ix*g.pitch)<edge]
        ys=[iy for iy in range(g.ny) if g.y0+iy*g.pitch-self.outline.GetTop()<edge or self.outline.GetBottom()-(g.y0+iy*g.pitch)<edge]
        for layer in LAYERS:
            for iy in range(g.ny):
                for ix in xs:maps.hard[layer][g.index(ix,iy)]=BLOCKED
            for iy in ys:
                for ix in range(g.nx):maps.hard[layer][g.index(ix,iy)]=BLOCKED
        self.maps[key+(via,)]=maps
        return maps

    def add_item(self,maps,item,inflate,hole_inflate):
        net=item.GetNetCode() or BLOCKED
        for layer in item_layers(item):
            mark(maps.soft[layer],self.grid,item.GetEffectiveShape(layer),item.GetBoundingBox(),inflate,net)
        if item.Type()==pcbnew.PCB_VIA_T:
            hole=pcbnew.SHAPE_CIRCLE(item.GetPosition(),item.GetDrillValue()//2)
            for layer in LAYERS:mark(maps.soft[layer],self.grid,hole,item.GetBoundingBox(),hole_inflate,net)

    def own_cells(self,group,layer):
        cells=set()
        for item in group:
            if not item.IsOnLayer(layer):continue
            shape=item.GetEffectiveShape(layer)
            for ix,iy in self.grid.cells(item.GetBoundingBox(),0):
                if shape.Collide(point_seg(self.grid.point(ix,iy)),0):cells.add((ix,iy))
        return cells

    def no_via_cells(self,radius):
        """Cells where a via pad would overlap any SMD pad, including its own net, or come within hole clearance of a hole."""
        if radius in self.no_via:return self.no_via[radius]
        blocked=self.no_via[radius]=set()
        for fp in self.board.GetFootprints():
            for pad in fp.Pads():
                if pad.HasHole():
                    hole=pad.GetEffectiveHoleShape();reach=radius+self.hole_clearance
                    for ix,iy in self.grid.cells(pad.GetBoundingBox(),reach):
                        if hole.Collide(point_seg(self.grid.point(ix,iy)),reach):blocked.add((ix,iy))
                    continue
                for layer in item_layers(pad):
                    shape=pad.GetEffectiveShape(layer)
                    for ix,iy in self.grid.cells(pad.GetBoundingBox(),radius):
                        if shape.Collide(point_seg(self.grid.point(ix,iy)),radius):blocked.add((ix,iy))
        return blocked

    def search(self,net,source,targets,rip):
        """A* over the enabled copper layers. With rip=True, other nets' tracks/vias are passable at a cost."""
        spec=self.spec(self.name(net))
        half=mm(spec['track_width_mm'])//2;clearance=mm(spec['clearance_mm'])
        via_radius=mm(spec['via_diameter_mm'])//2
        track=self.obstacle_maps(half,clearance);via=self.obstacle_maps(via_radius,clearance,via=True)
        # Inside a clearance area, a step between two deep cells is an enclosed track and uses the area maps.
        use_area=any(cls==spec['name'] for _,_,cls in self.areas)
        inner=self.obstacle_maps(half,clearance,True) if use_area else track
        deep=self.deep_cells(half,spec['name']) if use_area else bytearray(self.grid.nx*self.grid.ny)
        no_via=self.no_via_cells(via_radius+mm(0.05))
        grid=self.grid
        protected=self.protected
        def cost(maps,layer,k):
            hard=maps.hard[layer][k]
            if hard not in (0,net):return None
            soft=maps.soft[layer][k]
            if soft in (0,net):return 0.0
            if not rip:return None
            return PROTECTED_RIP_COST if soft in protected else RIP_COST
        target_set={(layer,ix,iy) for layer,cells in targets.items() for ix,iy in cells}
        if not target_set:return None
        tx=[c[1] for c in target_set];ty=[c[2] for c in target_set]
        box=(min(tx),max(tx),min(ty),max(ty))
        def h(ix,iy):
            dx=max(box[0]-ix,0,ix-box[1]);dy=max(box[2]-iy,0,iy-box[3])
            return max(dx,dy)+(math.sqrt(2)-1)*min(dx,dy)
        heap=[];best={};parent={}
        for layer,cells in source.items():
            for ix,iy in cells:
                node=(layer,ix,iy,0,0);best[node]=0.0;parent[node]=None
                heapq.heappush(heap,(h(ix,iy),0.0,node))
        found=None;expanded=0
        while heap:
            f,g,node=heapq.heappop(heap)
            if g>best.get(node,math.inf):continue
            layer,ix,iy,pdx,pdy=node
            if (layer,ix,iy) in target_set:found=node;break
            expanded+=1
            if expanded>MAX_EXPANSIONS:break
            moves=[];here=grid.index(ix,iy)
            for dx,dy,step in (() if layer in self.power else DIRECTIONS):
                nx,ny=ix+dx,iy+dy
                if not(0<=nx<grid.nx and 0<=ny<grid.ny):continue
                k=grid.index(nx,ny);enclosed=deep[here] and deep[k];maps=inner if enclosed else track
                if (layer,nx,ny) in target_set:
                    # A target cell lies on the net's own pad copper. Neighbouring pads' clearance may cover every
                    # cell of a fine-pitch pad, so it is entered like a source cell is left (DS-394: otherwise a path
                    # reached an FH12 pin only when that pin happened to be the source group).
                    moves.append(((layer,nx,ny,dx,dy),step));continue
                # Leaving the area: the start cell was checked at the inside clearance, so recheck it at the class one.
                if deep[here] and not deep[k] and cost(track,layer,here) is None:continue
                extra=cost(maps,layer,k)
                if extra is None:continue
                if dx and dy:
                    side=(cost(maps,layer,grid.index(ix+dx,iy)),cost(maps,layer,grid.index(ix,iy+dy)))
                    if None in side:continue
                    extra+=max(side)
                turn=TURN_COST if (pdx,pdy)!=(0,0) and (pdx,pdy)!=(dx,dy) else 0.0
                moves.append(((layer,nx,ny,dx,dy),step+extra+turn))
            if (ix,iy) not in no_via:
                k=grid.index(ix,iy);through=[cost(via,l,k) for l in LAYERS]
                if None not in through:
                    moves +=[((other,ix,iy,0,0),VIA_COST+sum(through)) for other in LAYERS if other!=layer]
            for nxt,step in moves:
                ng=g+step
                if ng<best.get(nxt,math.inf):
                    best[nxt]=ng;parent[nxt]=node
                    heapq.heappush(heap,(ng+h(nxt[1],nxt[2]),ng,nxt))
        if found is None:return None
        path=[];node=found
        while node is not None:path.append(node[:3]);node=parent[node]
        path.reverse()
        victims=set();items=set()
        if rip:
            for i,(layer,ix,iy) in enumerate(path):
                k=grid.index(ix,iy)
                via_step=i+1<len(path) and path[i+1][0]!=layer
                maps,reach=(via,via_radius) if via_step else (track,half)
                for l in (LAYERS if via_step else (layer,)):
                    if maps.soft[l][k] in (0,net):continue
                    point=point_seg(grid.point(ix,iy));gap=reach+clearance+mm(MARGIN_MM)
                    for item in self.board.GetTracks():
                        other=item.GetNetCode()
                        if other in (0,net) or not item.IsOnLayer(l) or not item.GetEffectiveShape(l).Collide(point,gap):continue
                        # Rail and ground copper loses only the crossed pieces; signal nets are rerouted whole.
                        if other in protected:items.add(item.m_Uuid.AsString())
                        else:victims.add(other)
        return path,spec,(victims,items),deep

    def commit(self,net,path,spec,deep=None):
        netinfo=self.nets[net]
        width=mm(spec['track_width_mm']);added=[]
        runs=[];current=[path[0]]
        for node in path[1:]:
            if node[0]!=current[-1][0]:
                runs.append(current);via=pcbnew.PCB_VIA(self.board);via.SetPosition(self.grid.point(node[1],node[2]))
                via.SetWidth(mm(spec['via_diameter_mm']));via.SetDrill(mm(spec['via_drill_mm']));via.SetNet(netinfo)
                self.board.Add(via);added.append(via);current=[node]
            else:current.append(node)
        runs.append(current)
        for run in runs:
            if len(run)<2:continue
            points=[run[0]]
            # A segment also ends where the path enters or leaves a clearance area, so inside segments stay enclosed.
            inside=(lambda n:deep[self.grid.index(n[1],n[2])]) if deep is not None else (lambda n:0)
            for a,b,c in zip(run,run[1:],run[2:]):
                if (b[1]-a[1],b[2]-a[2])!=(c[1]-b[1],c[2]-b[2]) or inside(a)!=inside(b) or inside(b)!=inside(c):points.append(b)
            points.append(run[-1])
            for a,b in zip(points,points[1:]):
                segment=pcbnew.PCB_TRACK(self.board);segment.SetStart(self.grid.point(a[1],a[2]));segment.SetEnd(self.grid.point(b[1],b[2]))
                segment.SetWidth(width);segment.SetLayer(a[0]);segment.SetNet(netinfo);self.board.Add(segment);added.append(segment)
        for key,maps in self.maps.items():
            hole_inflate=key[0]+self.hole_clearance+mm(MARGIN_MM)
            for item in added:self.add_item(maps,item,self.inflation(key[:3],item),hole_inflate)
        return added

    def rip_up(self,nets,items):
        removed=0
        for item in list(self.board.GetTracks()):
            if item.GetNetCode() in nets or item.m_Uuid.AsString() in items:self.board.Remove(item);removed+=1
        self.maps={}
        return removed

    def remove_dangling(self):
        """Remove track stubs and vias that end on no same-net copper; never changes connectivity."""
        poured={zone.GetNetCode() for zone in self.board.Zones() if not zone.GetIsRuleArea()}
        pads=[p for fp in self.board.GetFootprints() for p in fp.Pads()]
        alive=[item for item in self.board.GetTracks()]
        def links(item,point,layers):
            # KiCad joins copper by overlap, so a round track end or via pad counts, not only its centre.
            reach=item.GetWidth()//2 if item.Type()!=pcbnew.PCB_VIA_T else item.GetWidth(LAYERS[0])//2
            count=0
            for other in alive+pads:
                if other.GetNetCode()!=item.GetNetCode() or other.m_Uuid.AsString()==item.m_Uuid.AsString():continue
                box=other.GetBoundingBox();box.Inflate(reach)
                if not box.Contains(point):continue
                if any(other.IsOnLayer(layer) and other.GetEffectiveShape(layer).Collide(point_seg(point),reach) for layer in layers):count+=1
            return count
        stale=[]
        while True:
            found=[]
            for item in alive:
                if item.GetNetCode() in poured:continue
                if item.Type()==pcbnew.PCB_VIA_T:
                    if links(item,item.GetPosition(),LAYERS)<2:found.append(item)
                elif not links(item,item.GetStart(),(item.GetLayer(),)) or not links(item,item.GetEnd(),(item.GetLayer(),)):
                    found.append(item)
            if not found:break
            gone={item.m_Uuid.AsString() for item in found}
            alive=[item for item in alive if item.m_Uuid.AsString() not in gone];stale+=found
        # Remove only at the end: KiCad's SWIG wrappers are unreliable after removal.
        for item in stale:self.board.Remove(item)
        return len(stale)

    def plane_zones(self,net):
        """DS-403: the owned plane zones of net on inner copper only (EL In1.Cu AGND), from the definition."""
        name=self.name(net);outer={pcbnew.F_Cu,pcbnew.B_Cu}
        wanted={'pcbgen:'+self.definition.board_id+':pour:'+z['name']+':'+layer for z in self.definition.routing['zones']
                if z['net']==name for layer in z['layers']}
        return [z for z in self.board.Zones() if not z.GetIsRuleArea() and z.GetZoneName() in wanted
                and not set(z.GetLayerSet().CuStack())&outer]

    def plane_targets(self,zones,window,reach):
        """Grid cells inside the current fill of each plane zone, per layer, within reach of the window box (a
        whole-board scan of a plane with many clearance holes is far too slow)."""
        targets={}
        for zone in zones:
            for layer in zone.GetLayerSet().CuStack():
                fill=zone.GetFilledPolysList(layer);cells=targets.setdefault(layer,set())
                for ix,iy in self.grid.cells(window,reach):
                    if fill.Contains(self.grid.point(ix,iy)):cells.add((ix,iy))
        return targets

    def endpoints(self,groups,first=0):
        groups=sorted(groups,key=len,reverse=True);groups=[groups[first]]+groups[:first]+groups[first+1:]
        source={layer:self.own_cells(groups[0],layer) for layer in LAYERS}
        targets={layer:set().union(*(self.own_cells(g,layer) for g in groups[1:])) for layer in LAYERS}
        return source,targets


def finish_pass(board_path,board_id,max_rounds,may_rip,first=None,only=None):
    """Route what is reachable; stop after at most one rip-up and save the board. `only` limits the pass to those
    net names (DS-388: named nets first, the router takes the rest)."""
    board=pcbnew.LoadBoard(str(board_path));definition=load_definition(ROOT/'design/boards'/f'{board_id}.json')
    if definition.routing is None:raise ValueError('board definition has no routing block')
    finisher=Finisher(board,definition);log=[]
    for _ in range(max_rounds):
        open_nets=clusters(board)
        if only is not None:open_nets={n:g for n,g in open_nets.items() if finisher.name(n) in only}
        if not open_nets:break
        progress=False
        # The net that caused the latest rip-up is routed before its victims.
        for net in sorted(open_nets,key=lambda n:(finisher.name(n)!=first,finisher.name(n))):
            # DS-403: a net with an inner-layer plane first joins each smaller cluster to the plane's current fill
            # (one via, refilled at once), so an outer fill island holding only pads gets its stitch.
            planes=finisher.plane_zones(net)
            if planes:
                filler=pcbnew.ZONE_FILLER(board);filler.Fill(planes);tried=set()
                while True:
                    groups=clusters(board).get(net)
                    if not groups:break
                    pending=[g for g in sorted(groups,key=len,reverse=True)[1:] if min(i.m_Uuid.AsString() for i in g) not in tried]
                    if not pending:break
                    group=pending[0];tried.add(min(i.m_Uuid.AsString() for i in group))
                    source={layer:finisher.own_cells(group,layer) for layer in LAYERS}
                    window=group[0].GetBoundingBox()
                    for item in group[1:]:window.Merge(item.GetBoundingBox())
                    result=None
                    for reach in (2.0,6.0,20.0):
                        result=finisher.search(net,source,finisher.plane_targets(planes,window,mm(reach)),False)
                        if result is not None:break
                    if result is None and may_rip:
                        # A cluster ringed by other copper: rip the fewest blockers of a short stitch, as below.
                        candidate=finisher.search(net,source,finisher.plane_targets(planes,window,mm(2.0)),True)
                        if candidate is not None and any(candidate[2]):
                            victims,items=candidate[2]
                            log.append({'net':finisher.name(net),'status':'RIP UP FOR PLANE STITCH','victims':sorted(finisher.name(v) for v in victims),
                                        'removed_items':finisher.rip_up(victims,items)})
                            pcbnew.SaveBoard(str(board_path),board)
                            return {'log':log,'ripped':True,'first':finisher.name(net)}
                    if result is None:
                        log.append({'net':finisher.name(net),'status':'NO PLANE STITCH'});continue
                    path,spec,_,deep=result;added=finisher.commit(net,path,spec,deep);progress=True
                    filler.Fill(planes)
                    log.append({'net':finisher.name(net),'status':'PLANE STITCH','tracks':sum(i.Type()==pcbnew.PCB_TRACE_T for i in added),
                                'vias':sum(i.Type()==pcbnew.PCB_VIA_T for i in added)})
            while True:
                groups=clusters(board).get(net)
                if not groups:break
                source,targets=finisher.endpoints(groups)
                result=finisher.search(net,source,targets,False)
                # DS-394: a cluster that cannot be left (a fine-pitch pin of a wide class) must not stop the others
                # from joining each other, so each other cluster is tried as the source in turn.
                for alternative in range(1,len(groups) if result is None else 0):
                    source,targets=finisher.endpoints(groups,alternative)
                    result=finisher.search(net,source,targets,False)
                    if result is not None:break
                if result is None:source,targets=finisher.endpoints(groups)
                if result is None and may_rip:
                    candidate=finisher.search(net,source,targets,True)
                    if candidate is not None and any(candidate[2]):
                        victims,items=candidate[2]
                        log.append({'net':finisher.name(net),'status':'RIP UP','victims':sorted(finisher.name(v) for v in victims),
                                    'removed_items':finisher.rip_up(victims,items)})
                        # KiCad's SWIG wrappers are unreliable after removal; continue in a new process.
                        pcbnew.SaveBoard(str(board_path),board)
                        return {'log':log,'ripped':True,'first':finisher.name(net)}
                if result is None:
                    log.append({'net':finisher.name(net),'status':'NO PATH'});break
                path,spec,_,deep=result;added=finisher.commit(net,path,spec,deep);progress=True
                log.append({'net':finisher.name(net),'status':'ROUTED','tracks':sum(i.Type()==pcbnew.PCB_TRACE_T for i in added),
                            'vias':sum(i.Type()==pcbnew.PCB_VIA_T for i in added)})
        if not progress:break
    stubs=finisher.remove_dangling()
    pcbnew.SaveBoard(str(board_path),board)
    return {'log':log,'ripped':False,'removed_dangling_items':stubs}


def open_edges(board_path):
    board=pcbnew.LoadBoard(str(board_path));board.BuildConnectivity()
    connectivity=board.GetConnectivity();connectivity.RecalculateRatsnest()
    return {'remaining_native_unconnected':connectivity.GetUnconnectedCount(False)}


def main():
    global GRID_MM,MAX_EXPANSIONS
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('board_id');p.add_argument('--board',type=Path);p.add_argument('--report',type=Path)
    p.add_argument('--max-rounds',type=int,default=8);p.add_argument('--max-rips',type=int,default=12)
    p.add_argument('--nets',help='comma-separated net names; route only these (default: every open net)')
    p.add_argument('--max-expansions',type=int,default=MAX_EXPANSIONS,help='A* node expansions per search before it gives up (default 4,000,000); a large board needs more for a rip-up search')
    p.add_argument('--grid-mm',type=float,default=GRID_MM,help='maze grid pitch (default 0.1 mm); a finer pitch reaches pad centres off the 0.1 mm grid')
    p.add_argument('--single-pass',type=Path,help=argparse.SUPPRESS);p.add_argument('--may-rip',action='store_true',help=argparse.SUPPRESS);p.add_argument('--first',help=argparse.SUPPRESS);p.add_argument('--count-only',action='store_true',help=argparse.SUPPRESS)
    a=p.parse_args();board=a.board or ROOT/'boards'/a.board_id/f'{a.board_id}.kicad_pcb'
    if not 0.01<=a.grid_mm<=0.1:raise ValueError('grid pitch outside 0.01-0.1 mm')
    GRID_MM=a.grid_mm
    if not 100_000<=a.max_expansions<=100_000_000:raise ValueError('max expansions outside 1e5-1e8')
    MAX_EXPANSIONS=a.max_expansions
    if a.single_pass:
        only=set(a.nets.split(',')) if a.nets else None
        result=open_edges(board) if a.count_only else finish_pass(board,a.board_id,a.max_rounds,a.may_rip,a.first,only)
        a.single_pass.write_text(json.dumps(result))
        sys.stdout.flush();os._exit(0)  # skip SWIG teardown, which can crash after item removal
    log=[];rips=0;first=None;state=board.with_name(board.stem+'.finish-pass.json')
    while True:
        state.unlink(missing_ok=True)
        command=[sys.executable,__file__,a.board_id,'--board',str(board),'--max-rounds',str(a.max_rounds),'--single-pass',str(state),'--grid-mm',str(GRID_MM),'--max-expansions',str(MAX_EXPANSIONS)]
        if rips<a.max_rips:command.append('--may-rip')
        if first:command+=['--first',first]
        if a.nets:command+=['--nets',a.nets]
        subprocess.run(command,check=True)
        result=json.loads(state.read_text());log.extend(result['log'])
        if not result['ripped']:break
        rips+=1;first=result['first']
    stubs=result['removed_dangling_items']
    subprocess.run([sys.executable,__file__,a.board_id,'--board',str(board),'--single-pass',str(state),'--count-only'],check=True)
    result=json.loads(state.read_text())
    state.unlink(missing_ok=True)
    report={'schema_version':1,'board':str(board),'board_id':a.board_id,'status':'FINISHING PASS DRAFT; native DRC/parity must be re-run',
            'grid_mm':GRID_MM,'margin_mm':MARGIN_MM,'rip_up_rounds':rips,'routes':log,'remaining_native_unconnected':result['remaining_native_unconnected'],
            'removed_dangling_items':stubs,**({'nets':sorted(a.nets.split(','))} if a.nets else {})}
    report_path=a.report or board.parent/'reports'/'finish-routes.json'
    report_path.parent.mkdir(parents=True,exist_ok=True);report_path.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(f"{a.board_id}: finishing pass routed {sum(r['status']=='ROUTED' for r in log)} connections, {rips} rip-ups; "
          f"{report['remaining_native_unconnected']} native open edges remain")


if __name__=='__main__':main()
