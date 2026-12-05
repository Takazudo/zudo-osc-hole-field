#!/usr/bin/env python3
"""DS-318/DS-319 stage 2 acceptance figures for JR, JL and K from the stage 2 receipts (host Python, no KiCad).

Reads the before/after boards, the before/after native DRC reports and the rails/planes and copper receipts,
and writes receipts/<board>-acceptance.json. Unvalidated draft tooling; it judges rows, it qualifies nothing.
"""
from __future__ import annotations
import collections,json,re,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
STUDY=Path(__file__).resolve().parent
WORK=ROOT/'.circuit-cache/el8-stage2'
sys.path.insert(0,str(STUDY))
from copper_identity import top_blocks  # noqa: E402

PLANE={'AGND':'In1.Cu','-12V':'In4.Cu','+12V':'In5.Cu'}
ORDER=['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','In5.Cu','In6.Cu','B.Cu']


def footprints(path):
    out={}
    for block in top_blocks(Path(path).read_text()):
        if not block.startswith('(footprint'):continue
        ref=re.search(r'\(property "Reference" "([^"]+)"',block)[1]
        at=re.search(r'\n\t\t\(at ([^)]*)\)',block)[1]
        side=re.search(r'\n\t\t\(layer "([^"]+)"\)',block)[1]
        out[ref]=(at,side)
    return out


def layer_table(path):
    head=Path(path).read_text()[:20000]
    return [n for _,n in re.findall(r'\((\d+) "([^"]+\.Cu)" (?:signal|power|mixed|jumper)',head)]


def drc(path):
    d=json.loads(Path(path).read_text())
    errors=collections.Counter(v['type'] for v in d.get('violations',[]) if v['severity']=='error')
    warnings=collections.Counter(v['type'] for v in d.get('violations',[]) if v['severity']=='warning')
    return {'errors_by_type':dict(sorted(errors.items())),'warnings':sum(warnings.values()),
            'unconnected_items':len(d.get('unconnected_items',[])),'parity':len(d.get('schematic_parity',[]))}


def main(board):
    r=STUDY/'receipts';before=WORK/board/'before'/f'{board}.kicad_pcb';after=ROOT/'boards'/board/f'{board}.kicad_pcb'
    fb,fa=footprints(before),footprints(after)
    moved=sorted(k for k in fb if fa.get(k)!=fb[k]);added=sorted(set(fa)-set(fb));removed=sorted(set(fb)-set(fa))
    # The before report comes from the whole base project folder (before_drc.sh); the bare board copy in WORK
    # lacks the hierarchical sheets, so its parity items are spurious.
    full=ROOT/'.circuit-cache/el8-before'/board/'drc.json'
    # K's before report is the native DRC of the step 1 repaired board in its own project folder (DS-320).
    if board=='osc-core':full=ROOT/'.circuit-cache/el8-stage3/k-repair-after-drc.json'
    db,da=drc(full if full.exists() else WORK/board/'before-drc.json'),drc(ROOT/'boards'/board/'reports/drc.json')
    new_errors={t:n-db['errors_by_type'].get(t,0) for t,n in da['errors_by_type'].items() if n>db['errors_by_type'].get(t,0)}
    rb,ra=(json.loads((r/f'{board}-{w}-rails.json').read_text()) for w in ('before','after'))
    copper=json.loads((r/f'{board}-copper.json').read_text())
    planes={}
    for net,layer in PLANE.items():
        rows=[p for p in ra['planes'] if p['net']==net and p['layer']==layer]
        planes[net]={'layer':layer,'zones':len(rows),'islands':sum(p['islands'] for p in rows),
                     'area_mm2':round(sum(p['area_mm2'] for p in rows),3),
                     'extra_islands':[q for p in rows for q in p['parts'][1:]]}
    stray_fill=[p for p in ra['planes'] if p['net']=='-12V' and p['layer']=='In3.Cu']
    outside=[v for v in ra['rail_vias'] if PLANE[v['net']] not in v['in_plane_layers']]
    rails_up={n:(rb['open_edges_rails'][n],ra['open_edges_rails'][n]) for n in PLANE if ra['open_edges_rails'][n]>rb['open_edges_rails'][n]}
    table=layer_table(after)
    result={'board':board,
        'placement':{'footprints':len(fb),'moved_rotated_or_flipped':moved,'added':added,'removed':removed,'pass':not(moved or added or removed)},
        'copper':{'identical':copper['identical'],'items':copper['items'],'per_layer_before':copper['per_layer_before'],'per_layer_after':copper['per_layer_after'],
                  'zones_before':copper['zones_before'],'zones_after':copper['zones_after'],'pass':copper['identical']},
        'layer_table':{'after':table,'before':layer_table(before),'pass':table==ORDER and not stray_fill},
        'rails':{'open_edges_before':rb['open_edges_rails'],'open_edges_after':ra['open_edges_rails'],'higher':rails_up,
                 'open_edges_total_before':rb['open_edges_total'],'open_edges_total_after':ra['open_edges_total'],
                 'rail_vias':len(ra['rail_vias']),'rail_vias_outside_their_plane':outside,'pass':not rails_up and not outside},
        'planes':{**planes,'minus12V_fill_on_In3':stray_fill,'pass':all(p['zones']==1 and p['islands']==1 for p in planes.values())},
        'drc':{'before':db,'after':da,'new_error_types_or_counts':new_errors,'parity_equal':db['parity']==da['parity']}}
    (r/f'{board}-acceptance.json').write_text(json.dumps(result,indent=1,sort_keys=True)+'\n')
    print(board,{k:result[k].get('pass') for k in ('placement','copper','layer_table','rails','planes')},
          'parity',db['parity'],'->',da['parity'],'new errors',new_errors)


if __name__=='__main__':
    for b in sys.argv[1:]:main(b)
