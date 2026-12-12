"""Gap from the first 4.0 mm of JL-K-JL-L07's front tail to the real pad copper of J408 and J409 (native pad shapes).

Usage (KiCad 10.0.6 oracle): bash scripts/kicad/run.sh python3 scripts/stack/studies/l07_pad_gap/measure.py BOARD RECT_JSON OFFSET_JSON
RECT_JSON is the front_tail_first rectangle in the stack frame; OFFSET_JSON is the native-frame offset (panel + (100, 50)).
Pads are polygonised with ERROR_OUTSIDE at 0.001 mm, so a reported gap is never larger than the true gap by more than 0.001 mm.
"""
import sys,json,math,pcbnew
board_path,rect_s,off=sys.argv[1],json.loads(sys.argv[2]),json.loads(sys.argv[3])
b=pcbnew.LoadBoard(board_path)
x0,y0,x1,y1=rect_s[0]+off[0],rect_s[1]+off[1],rect_s[2]+off[0],rect_s[3]+off[1]
def seg_d(p,a,c):
    ax,ay=a;bx,by=c;px,py=p;dx,dy=bx-ax,by-ay;L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L));return math.hypot(px-ax-t*dx,py-ay-t*dy)
def inside(p):return x0<p[0]<x1 and y0<p[1]<y1
R=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
out=[]
for fp in b.GetFootprints():
    ref=fp.GetReference()
    if ref not in ('J408','J409'):continue
    for layer in (pcbnew.B_Cu,pcbnew.F_Cu):
        for p in fp.Pads():
            if not p.IsOnLayer(layer):continue
            ps=pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(ps,layer,0,pcbnew.FromMM(0.001),pcbnew.ERROR_OUTSIDE)
            o=ps.Outline(0);pts=[(pcbnew.ToMM(o.CPoint(i).x),pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]
            pin=[q for q in pts if inside(q)]
            if pin:
                gap=-max(min(q[0]-x0,x1-q[0],q[1]-y0,y1-q[1]) for q in pin)
            else:
                edges=list(zip(pts,pts[1:]+pts[:1]))
                gap=min(min(seg_d(q,a,c) for a,c in zip(R,R[1:]+R[:1])) for q in pts)
                gap=min(gap,min(seg_d(r,a,c) for r in R for a,c in edges))
            out.append({'part':ref,'pad':p.GetNumber(),'layer':b.GetLayerName(layer),'shape':'circle' if p.GetShape(layer)==pcbnew.PAD_SHAPE_CIRCLE else 'rectangle' if p.GetShape(layer)==pcbnew.PAD_SHAPE_RECTANGLE else str(p.GetShape(layer)),
                        'size_mm':round(pcbnew.ToMM(p.GetSize(layer).x),4),'centre_board_mm':[round(pcbnew.ToMM(p.GetPosition().x),4),round(pcbnew.ToMM(p.GetPosition().y),4)],'gap_mm':round(gap,4)})
print(json.dumps({'tail_first_board_mm':[x0,y0,x1,y1],'pads':out}))
