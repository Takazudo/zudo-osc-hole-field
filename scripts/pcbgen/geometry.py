"""Panel-frame outline geometry, including convex fillets and inner cut-outs (slots and notches)."""
from __future__ import annotations
import math

def staging_position(index):
    """Temporary panel-frame position, bounded for a full projected board."""
    if index < 0 or index >= 5000:
        raise ValueError('staging index outside supported board capacity')
    return 350+(index%50)*10, 10+(index//50)*10

def outline_segments(points, radius):
    """Return ('line', start, end) or ('arc', start, mid, end) segments."""
    if radius==0:return [('line',p,points[(i+1)%len(points)]) for i,p in enumerate(points)]
    n=len(points);cross=[]
    for i,p in enumerate(points):
        a=points[i-1];b=points[(i+1)%n]
        cross.append((p[0]-a[0])*(b[1]-p[1])-(p[1]-a[1])*(b[0]-p[0]))
    if any(abs(v)<1e-9 for v in cross) or any(v*cross[0]<0 for v in cross):raise ValueError('rounded outline must be strictly convex')
    corners=[]
    for i,p in enumerate(points):
        prev=points[i-1];nxt=points[(i+1)%n]
        vin=(prev[0]-p[0],prev[1]-p[1]);vout=(nxt[0]-p[0],nxt[1]-p[1])
        lin=math.hypot(*vin);lout=math.hypot(*vout)
        u=(vin[0]/lin,vin[1]/lin);v=(vout[0]/lout,vout[1]/lout)
        theta=math.acos(max(-1,min(1,u[0]*v[0]+u[1]*v[1])))
        d=radius/math.tan(theta/2)
        if d>=min(lin,lout)/2:raise ValueError('corner radius consumes an outline edge')
        bis=(u[0]+v[0],u[1]+v[1]);bl=math.hypot(*bis);bis=(bis[0]/bl,bis[1]/bl)
        start=(p[0]+u[0]*d,p[1]+u[1]*d);end=(p[0]+v[0]*d,p[1]+v[1]*d)
        m=radius*(1/math.sin(theta/2)-1);mid=(p[0]+bis[0]*m,p[1]+bis[1]*m)
        corners.append((start,mid,end))
    result=[]
    for i,(start,mid,end) in enumerate(corners):
        result.append(('arc',start,mid,end))
        result.append(('line',end,corners[(i+1)%n][0]))
    return result


# Inner cut-outs (DS-340): slots with full round ends, and notches opening onto an outline edge.
# A slot is the set of points within end_radius of its straight core [start, end]; a notch adds the rectangle between its
# core and the outline edge on its open side, so its two far corners keep the round radius.
OPEN_SIDES={'-x':(-1.0,0.0),'+x':(1.0,0.0),'-y':(0.0,-1.0),'+y':(0.0,1.0)}

def _sub(a,b):return (a[0]-b[0],a[1]-b[1])
def _dot(a,b):return a[0]*b[0]+a[1]*b[1]
def _cross(a,b):return a[0]*b[1]-a[1]*b[0]

def point_segment_distance(p,a,b):
    d=_sub(b,a);n=_dot(d,d)
    t=0.0 if n==0 else max(0.0,min(1.0,_dot(_sub(p,a),d)/n))
    return math.hypot(p[0]-a[0]-t*d[0],p[1]-a[1]-t*d[1])

def segments_intersect(a,b,c,d):
    d1=_cross(_sub(b,a),_sub(c,a));d2=_cross(_sub(b,a),_sub(d,a))
    d3=_cross(_sub(d,c),_sub(a,c));d4=_cross(_sub(d,c),_sub(b,c))
    return d1*d2<0 and d3*d4<0

def segment_distance(a,b,c,d):
    if segments_intersect(a,b,c,d):return 0.0
    return min(point_segment_distance(a,c,d),point_segment_distance(b,c,d),point_segment_distance(c,a,b),point_segment_distance(d,a,b))

def point_in_polygon(p,poly):
    inside=False
    for i,a in enumerate(poly):
        b=poly[(i+1)%len(poly)]
        if (a[1]>p[1])!=(b[1]>p[1]) and p[0]<a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):inside=not inside
    return inside

def _edges(poly):return [(p,poly[(i+1)%len(poly)]) for i,p in enumerate(poly)]

def cutout_parts(item,radius,outline):
    """Primitives of one cut-out: ('core',a,b,radius) and, for a notch, ('poly',points)."""
    a=tuple(item['start']);b=tuple(item['end'])
    parts=[('core',a,b,radius)]
    if item.get('kind')=='notch':
        o=OPEN_SIDES[item['open_side']];edge=notch_edge(item,radius,outline)
        u=_unit(_sub(b,a))
        reach=abs(_dot(_sub(edge[0],a),o))
        e1=(a[0]-u[0]*radius,a[1]-u[1]*radius);e2=(b[0]+u[0]*radius,b[1]+u[1]*radius)
        parts.append(('poly',[e1,e2,(e2[0]+o[0]*reach,e2[1]+o[1]*reach),(e1[0]+o[0]*reach,e1[1]+o[1]*reach)]))
    return parts

def _unit(v):
    n=math.hypot(*v)
    if n==0:raise ValueError('cut-out core has zero length')
    return (v[0]/n,v[1]/n)

def notch_edge(item,radius,outline):
    """The outline edge a notch opens onto: perpendicular to its open side, nearest the core on that side, spanning the
    notch's full length. Raises ValueError when there is none."""
    a=tuple(item['start']);b=tuple(item['end']);o=OPEN_SIDES[item['open_side']]
    u=_unit(_sub(b,a))
    if abs(_dot(u,o))>1e-9 or (abs(u[0])>1e-9 and abs(u[1])>1e-9):raise ValueError('notch core must be axis-aligned and parallel to its open edge')
    lo=min(_dot(a,u),_dot(b,u))-radius;hi=max(_dot(a,u),_dot(b,u))+radius
    best=None
    for p,q in _edges(outline):
        if abs(_dot(_sub(q,p),o))>1e-9:continue
        gap=_dot(_sub(p,a),o)
        if gap<=0:continue
        s0,s1=sorted((_dot(p,u),_dot(q,u)))
        if s0-1e-9<=lo and hi<=s1+1e-9 and (best is None or gap<best[0]):best=(gap,(p,q))
    if best is None:raise ValueError(f"notch {item.get('id')}: no outline edge on its open side spans it")
    return best[1]

def _prim_distance(x,y):
    if x[0]=='core' and y[0]=='core':return segment_distance(x[1],x[2],y[1],y[2])-x[3]-y[3]
    if x[0]=='poly' and y[0]=='core':x,y=y,x
    if x[0]=='core':
        pts=y[1]
        if point_in_polygon(x[1],pts) or point_in_polygon(x[2],pts):return -x[3]
        return min(segment_distance(x[1],x[2],p,q) for p,q in _edges(pts))-x[3]
    if any(point_in_polygon(p,y[1]) for p in x[1]) or any(point_in_polygon(p,x[1]) for p in y[1]):return 0.0
    return min(segment_distance(p,q,r,s) for p,q in _edges(x[1]) for r,s in _edges(y[1]))

def cutout_distance(parts_a,parts_b):
    return min(_prim_distance(x,y) for x in parts_a for y in parts_b)

def cutout_polygon_distance(parts,polygon):
    """Distance from a cut-out to a polygon; 0 or less when they overlap."""
    return min(_prim_distance(x,('poly',[tuple(p) for p in polygon])) for x in parts)

def cutout_point_distance(parts,point):
    out=[]
    for x in parts:
        if x[0]=='core':out.append(point_segment_distance(point,x[1],x[2])-x[3])
        else:out.append(0.0 if point_in_polygon(point,x[1]) else min(point_segment_distance(point,p,q) for p,q in _edges(x[1])))
    return min(out)

def cutout_edge_distance(parts,outline,skip=None):
    """Distance from a cut-out to the outline edges, except the edge `skip` a notch opens onto."""
    best=None
    for p,q in _edges(outline):
        if skip is not None and {p,q}=={tuple(skip[0]),tuple(skip[1])}:continue
        d=min(segment_distance(x[1],x[2],p,q)-x[3] if x[0]=='core' else min(segment_distance(r,s,p,q) for r,s in _edges(x[1])) for x in parts)
        best=d if best is None else min(best,d)
    return best

def _quarter(c,r,v0,v1):
    """Arc of radius r about c from c+r*v0 to c+r*v1 (v0, v1 orthogonal unit vectors)."""
    m=_unit((v0[0]+v1[0],v0[1]+v1[1]))
    return ('arc',(c[0]+r*v0[0],c[1]+r*v0[1]),(c[0]+r*m[0],c[1]+r*m[1]),(c[0]+r*v1[0],c[1]+r*v1[1]))

def slot_segments(item,radius):
    """One closed Edge.Cuts loop for a full-round slot: two straight sides and two half circles."""
    a=tuple(item['start']);b=tuple(item['end']);u=_unit(_sub(b,a));n=(-u[1],u[0])
    pa=(a[0]+n[0]*radius,a[1]+n[1]*radius);pb=(b[0]+n[0]*radius,b[1]+n[1]*radius)
    qb=(b[0]-n[0]*radius,b[1]-n[1]*radius);qa=(a[0]-n[0]*radius,a[1]-n[1]*radius)
    return [('line',pa,pb),('arc',pb,(b[0]+u[0]*radius,b[1]+u[1]*radius),qb),('line',qb,qa),('arc',qa,(a[0]-u[0]*radius,a[1]-u[1]*radius),pa)]

def edge_segments(points,radius,items=(),end_radius=0.0):
    """The outline loop with each notch spliced into the edge it opens onto; equal to outline_segments without notches."""
    notches=[i for i in items if i.get('kind')=='notch']
    if not notches:return outline_segments(points,radius)
    if radius!=0:raise ValueError('notches need an outline with sharp corners')
    pts=[tuple(p) for p in points];by_edge={}
    for item in notches:
        p,q=notch_edge(item,end_radius,pts)
        i=next(k for k,(r,s) in enumerate(_edges(pts)) if (r,s)==(p,q))
        by_edge.setdefault(i,[]).append(item)
    out=[]
    for i,(p,q) in enumerate(_edges(pts)):
        cur=p;w=_unit(_sub(q,p))
        for item in sorted(by_edge.get(i,[]),key=lambda it:min(_dot(tuple(it['start']),w),_dot(tuple(it['end']),w))):
            a=tuple(item['start']);b=tuple(item['end'])
            if _dot(a,w)>_dot(b,w):a,b=b,a
            o=OPEN_SIDES[item['open_side']];r=end_radius
            s1=(a[0]-w[0]*r,a[1]-w[1]*r);s2=(b[0]+w[0]*r,b[1]+w[1]*r)
            gap=_dot(_sub(p,a),o)
            e1=(s1[0]+o[0]*gap,s1[1]+o[1]*gap);e2=(s2[0]+o[0]*gap,s2[1]+o[1]*gap)
            far=(-o[0],-o[1])
            if cur!=e1:out.append(('line',cur,e1))
            out.append(('line',e1,s1))
            out.append(_quarter(a,r,(-w[0],-w[1]),far))
            out.append(('line',(a[0]+far[0]*r,a[1]+far[1]*r),(b[0]+far[0]*r,b[1]+far[1]*r)))
            out.append(_quarter(b,r,far,w))
            out.append(('line',s2,e2));cur=e2
        if cur!=q:out.append(('line',cur,q))
    return out
