#!/usr/bin/env python3
"""Rail connectivity and plane areas of one board after a native zone refill (DS-318 stage 2).

Runs inside the KiCad oracle (scripts/kicad/run.sh). Read-only: the board is refilled in
memory and never saved. Writes one JSON receipt. Unvalidated draft tooling.
"""
from __future__ import annotations
import argparse,collections,hashlib,json
from pathlib import Path
import pcbnew

RAILS=('AGND','+12V','-12V')
MM=1e6


def islands(board):
    """Open pad/track islands per net, the same way grid_dump counts them (zones join items)."""
    conn=board.GetConnectivity();conn.RecalculateRatsnest()
    seeds=[p for fp in board.GetFootprints() for p in fp.Pads()]+list(board.GetTracks())
    seen=set();groups=collections.defaultdict(int)
    for item in seeds:
        uid=item.m_Uuid.AsString()
        if item.GetNetCode()<=0 or uid in seen:continue
        seen|={m.m_Uuid.AsString() for m in conn.GetConnectedItems(item) if m.Type()!=pcbnew.PCB_ZONE_T}|{uid}
        groups[item.GetNetname()]+=1
    return {net:n-1 for net,n in groups.items()},conn.GetUnconnectedCount(False)


def measure(path):
    board=pcbnew.LoadBoard(str(path))
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):raise ValueError('native refill failed')
    names={l:board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack()}
    open_by_net,total=islands(board)
    planes=[]
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() not in RAILS:continue
        for layer,name in names.items():
            if not z.IsOnLayer(layer):continue
            polys=z.GetFilledPolysList(layer)
            parts=[]
            for i in range(polys.OutlineCount()):
                box=polys.Outline(i).BBox()
                parts.append({'bounds_mm':[round(box.GetLeft()/MM,3),round(box.GetTop()/MM,3),round(box.GetRight()/MM,3),round(box.GetBottom()/MM,3)],
                              'area_mm2':round(polys.Outline(i).Area()/MM/MM,3)})
            planes.append({'zone':z.GetZoneName(),'net':z.GetNetname(),'layer':name,'islands':len(parts),
                           'area_mm2':round(sum(p['area_mm2'] for p in parts),3),'parts':sorted(parts,key=lambda p:-p['area_mm2'])})
    vias=[]
    for t in board.GetTracks():
        if t.Type()!=pcbnew.PCB_VIA_T or t.GetNetname() not in ('+12V','-12V'):continue
        hits=sorted({names[l] for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname()==t.GetNetname()
                     for l in names if z.IsOnLayer(l) and z.HitTestFilledArea(l,t.GetPosition())})
        vias.append({'uuid':t.m_Uuid.AsString(),'net':t.GetNetname(),'xy_mm':[t.GetPosition().x/MM,t.GetPosition().y/MM],'in_plane_layers':hits})
    return {'board':str(path),'board_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'copper_layers':list(names.values()),'open_edges_total':total,
            'open_edges_rails':{n:open_by_net.get(n,0) for n in RAILS},'planes':planes,'rail_vias':vias}


def main():
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('board',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=measure(a.board);a.out.write_text(json.dumps(r,indent=1,sort_keys=True)+'\n')
    print(f"{a.board}: {r['open_edges_total']} open edges; rails {r['open_edges_rails']}; {len(r['planes'])} rail zones")


if __name__=='__main__':main()
