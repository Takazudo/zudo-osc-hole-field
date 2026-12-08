"""DS-367 (1): three-way table of the 62 placed gate links: gate c6 fields, the d5bd128a slot record (k_link_slots_prep/records/s2/s2-slots.json) and the target K and front-board FH12 (pinned plain-Python extract, scripts/stack/geometry/kicad_extract.py; targets from design/partition/retained-placement-sources.json under /mnt/attach/project-files/osc-fh12-variant).
  python3 -I three_way_table.py OUT.json   (run from the repository root)
"""
import json,re,sys,hashlib
sys.path.insert(0,'scripts/stack/geometry')
import kicad_extract as ke
B='/mnt/attach/project-files/osc-fh12-variant/'
src=json.load(open('design/partition/retained-placement-sources.json'))['boards'] if 'boards' in json.load(open('design/partition/retained-placement-sources.json')) else None
def fh12(path):
    text=open(path).read()
    fps=ke.parse_board(path,(100,50))
    out={}
    for m in re.finditer(r'\n\t\(footprint "([^"]*FH12[^"]*)"(.*?)\n\t\)',text,re.S):
        ref=re.search(r'"Reference" "([^"]+)"',m.group(2)).group(1)
        links=set(re.findall(r'"((?:JL|JR|O|P|JL-P)-K-[\w.\-]+|O-K-O\d)"',m.group(2)))
        f=[x for x in fps if x['ref']==ref]
        if f: out[ref]={'links':sorted(links),'courtyard':f[0]['courtyard'],'side':f[0]['side']}
    return out, hashlib.sha256(open(path,'rb').read()).hexdigest()
def centre(r): return [round((r[0]+r[2])/2,4),round((r[1]+r[3])/2,4)]
tgt={}
for key,p in (('K','eight-layer/boards/v8-osc-core/osc-core.kicad_pcb'),('JL','eight-layer/boards/v8r2-osc-jack-left/osc-jack-left.kicad_pcb'),('JR','eight-layer/boards/v8r2-osc-jack-right/osc-jack-right.kicad_pcb'),('P','mount-agnd/boards/mnta-osc-control/osc-control.kicad_pcb')):
    tgt[key]=fh12(B+p)+(p,)
gate=json.load(open('design/stack/geometry/links/link-gate.json'))
slots={s['link']:s for s in json.load(open('scripts/stack/studies/k_link_slots_prep/records/s2/s2-slots.json'))['slots']}
rows=[]
for l in gate['links']:
    if not l.get('placed'): continue
    lid=l['id'];G=l['geometry'];fb=l['front_board']
    def find(board):
        m=[(r,v) for r,v in tgt[board][0].items() if any(x==lid or x.startswith(lid+'.') or lid.startswith(x) and False for x in v['links']) or lid in v['links']]
        return m
    k=find('K'); f=find(fb) if fb in tgt else []
    row={'link':lid,'front_board':fb,'gate':{'K_connector':G['K_connector'],'front_connector':G['front_connector'],'slot':G['slot']},
         'slot_record':slots.get(lid,{}).get('rect'),
         'target_K':[{'ref':r,'centre':centre(v['courtyard']),'courtyard':v['courtyard']} for r,v in k],
         'target_front':[{'ref':r,'centre':centre(v['courtyard']),'courtyard':v['courtyard']} for r,v in f]}
    dis=[]
    if row['slot_record']!=G['slot']: dis.append('slot record differs from gate slot')
    for name,gt,tl in (('K',G['K_connector'],row['target_K']),('front',G['front_connector'],row['target_front'])):
        if not tl: dis.append(f'no target {name} FH12 found'); continue
        c=centre(gt); d=min(((t['centre'][0]-c[0])**2+(t['centre'][1]-c[1])**2)**.5 for t in tl)
        row[f'{name}_centre_offset_mm']=round(d,4)
        if d>0.5: dis.append(f'target {name} FH12 centre {round(d,3)} mm from gate {name} field centre')
    row['disagreements']=dis; rows.append(row)
out={'targets':{k:{'path':v[2],'sha256':v[1],'fh12':len(v[0])} for k,v in tgt.items()},'links':len(rows),
     'with_disagreement':sum(1 for r in rows if r['disagreements']),'rows':rows}
json.dump(out,open(sys.argv[1],'w'),indent=1)
print(out['targets']); print(out['links'], out['with_disagreement'])
for r in rows:
    if r['disagreements']: print(r['link'], r['disagreements'], r.get('K_centre_offset_mm'), r.get('front_centre_offset_mm'))
