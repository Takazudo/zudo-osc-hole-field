#!/usr/bin/env python3
"""Item-for-item copper identity of two KiCad boards: tracks, arcs and vias (DS-318 copper row).

Host Python, no KiCad. Each copper item is its whole top-level block with whitespace
normalized, so geometry, layer, width, net and UUID all take part. Zones are listed, not compared.
"""
from __future__ import annotations
import argparse,collections,hashlib,json,re
from pathlib import Path

KINDS=('segment','arc','via')


def top_blocks(text):
    out=[];depth=0;start=None;quoted=False;escape=False
    for i,c in enumerate(text):
        if quoted:
            if escape:escape=False
            elif c=='\\':escape=True
            elif c=='"':quoted=False
            continue
        if c=='"':quoted=True
        elif c=='(':
            depth+=1
            if depth==2:start=i
        elif c==')':
            if depth==2:out.append(text[start:i+1])
            depth-=1
    return out


def inventory(path):
    items=collections.Counter();per_layer=collections.Counter();zones=[]
    for block in top_blocks(Path(path).read_text()):
        kind=re.match(r'\((\w+)',block)[1]
        if kind in KINDS:
            items[(kind,' '.join(block.split()))]+=1
            layer=re.search(r'\(layers? ([^)]*)\)',block)[1].replace('"','')
            per_layer[f'{kind} {layer}']+=1
        elif kind=='zone':
            name=re.search(r'\(name "([^"]*)"\)',block);net=re.search(r'\(net "([^"]*)"\)',block)
            zones.append({'name':name[1] if name else None,'net':net[1] if net else None,
                          'layers':re.search(r'\(layers? ([^)]*)\)',block)[1].replace('"',''),'rule_area':'(keepout' in block})
    return items,per_layer,zones


def compare(before,after):
    a,la,za=inventory(before);b,lb,zb=inventory(after)
    digest=lambda c:hashlib.sha256('\n'.join(sorted(f'{n}\t{k[0]}\t{k[1]}' for k,n in c.items())).encode()).hexdigest()
    return {'before':str(before),'after':str(after),'identical':a==b,'items':sum(a.values()),
            'only_before':sum((a-b).values()),'only_after':sum((b-a).values()),
            'copper_digest_before':digest(a),'copper_digest_after':digest(b),
            'per_layer_before':dict(sorted(la.items())),'per_layer_after':dict(sorted(lb.items())),
            'zones_before':collections.Counter(f"{z['net']}|{z['layers']}|{'rule' if z['rule_area'] else 'pour'}" for z in za),
            'zones_after':collections.Counter(f"{z['net']}|{z['layers']}|{'rule' if z['rule_area'] else 'pour'}" for z in zb)}


def main():
    p=argparse.ArgumentParser(description=__doc__.splitlines()[0]);p.add_argument('before',type=Path);p.add_argument('after',type=Path);p.add_argument('--out',type=Path)
    a=p.parse_args();r=compare(a.before,a.after);text=json.dumps(r,indent=1,sort_keys=True)+'\n'
    if a.out:a.out.write_text(text)
    print(f"{a.after.name}: copper identical={r['identical']} ({r['items']} items; {r['only_before']} only before, {r['only_after']} only after)")


if __name__=='__main__':main()
