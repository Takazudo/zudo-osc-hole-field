#!/usr/bin/env python3
"""List the islands of one net after a native refill: each island's pads, vias and tracks (DS-319 rails row).

Runs inside the KiCad oracle (scripts/kicad/run.sh). Read-only; the board is never saved.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
import pcbnew

MM=1e6


def describe(item,names):
    if item.Type()==pcbnew.PCB_PAD_T:
        return f"pad {item.GetParentFootprint().GetReference()}.{item.GetNumber()} @({item.GetPosition().x/MM:.3f},{item.GetPosition().y/MM:.3f})"
    if item.Type()==pcbnew.PCB_VIA_T:
        return f"via @({item.GetPosition().x/MM:.3f},{item.GetPosition().y/MM:.3f})"
    return f"track {names.get(item.GetLayer(),item.GetLayer())} ({item.GetStart().x/MM:.3f},{item.GetStart().y/MM:.3f})-({item.GetEnd().x/MM:.3f},{item.GetEnd().y/MM:.3f})"


def main():
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('board',type=Path);p.add_argument('net');p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();board=pcbnew.LoadBoard(str(a.board))
    if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):raise ValueError('native refill failed')
    names={l:board.GetLayerName(l) for l in board.GetEnabledLayers().CuStack()}
    conn=board.GetConnectivity();conn.RecalculateRatsnest()
    seeds=[x for fp in board.GetFootprints() for x in fp.Pads() if x.GetNetname()==a.net]+[t for t in board.GetTracks() if t.GetNetname()==a.net]
    seen=set();islands=[]
    for item in seeds:
        uid=item.m_Uuid.AsString()
        if uid in seen:continue
        members=[m for m in conn.GetConnectedItems(item) if m.Type()!=pcbnew.PCB_ZONE_T]+[item]
        ids={m.m_Uuid.AsString() for m in members};seen|=ids
        islands.append(sorted({describe(m,names) for m in members}))
    islands.sort(key=lambda i:(-len(i),i))
    a.out.write_text(json.dumps({'board':str(a.board),'net':a.net,'islands':islands},indent=1)+'\n')
    print(f'{a.board}: {a.net} {len(islands)} islands; sizes {[len(i) for i in islands][:12]}')


if __name__=='__main__':main()
