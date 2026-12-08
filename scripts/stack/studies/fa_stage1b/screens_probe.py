import sys,json
sys.path.insert(0,'scripts/stack/geometry')
import links_gate as lg, links_gate_c6 as c6, stackgeom as sg
real=lg.open_finding_errors
col={}
def ofe(lid, screens, findings):
    col[lid]=[list(s) for s in screens]
    return []
lg.open_finding_errors=ofe
cap={}
def apply(doc, inp=None):
    cap['doc']=doc; raise SystemExit
c6.apply=apply
try: lg.generate()
except SystemExit: pass
inp=lg.load_inputs(); model=lg.cached_model(inp, lg.gate_sites(inp), lg.RECORD)
by={x['id']:x for x in cap['doc']['links']}
out={}
for lid,s in col.items():
    G=by[lid]['geometry']; f=by[lid]['front_board']
    pads={}
    for rect_name in ('front_connector','front_tail_first'):
        for _,(kind,g,label) in model.forb[(f,'B')].near(G[rect_name]):
            if kind=='rect' and label.startswith('panel hardware') and sg.inter(G[rect_name],g):
                pads.setdefault(rect_name,[]).append({'part':label.split()[-1],'pad':g})
    out[lid]={'screens':s,'errors':real(lid,[tuple(x) for x in s],lg.open_findings(inp['gopts'])),'rects':{k:G[k] for k in ('front_connector','front_tail_first')},'pads':pads}
json.dump(out,open(sys.argv[1],'w'),indent=1)
for k,v in out.items(): print(k, v['screens'], 'ERR' if v['errors'] else '')
