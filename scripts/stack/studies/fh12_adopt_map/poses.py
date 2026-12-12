import re,sys
def poses(p):
    out={};cur=None
    for line in open(p):
        m=re.match(r'^\t\(footprint "([^"]+)"',line)
        if m: cur={'layer':None,'at':None};continue
        if cur is not None:
            m=re.match(r'^\t\t\(layer "([^"]+)"\)',line)
            if m and cur['layer'] is None: cur['layer']=m.group(1)
            m=re.match(r'^\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)',line)
            if m and cur['at'] is None: cur['at']=(float(m.group(1)),float(m.group(2)),float(m.group(3) or 0))
            m=re.match(r'^\t\t\(property "Reference" "([^"]+)"',line)
            if m: out[m.group(1)]=cur;cur=None
    return out
a=poses(sys.argv[1]);b=poses(sys.argv[2])
c=set(a)&set(b)
moved=[r for r in c if a[r]['at']!=b[r]['at'] or a[r]['layer']!=b[r]['layer']]
face=[r for r in c if a[r]['layer']!=b[r]['layer']]
print(sys.argv[3],'common',len(c),'pose differs',len(moved),'face differs',len(face))
