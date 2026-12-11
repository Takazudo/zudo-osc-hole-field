import re,sys,collections
def refs(p):
    out={};cur=None
    for line in open(p):
        m=re.match(r'^\t\(footprint "([^"]+)"',line)
        if m: cur=m.group(1);continue
        m=re.match(r'^\t\t\(property "Reference" "([^"]+)"',line)
        if m and cur: out[m.group(1)]=cur;cur=None
    return out
a=refs(sys.argv[1]);b=refs(sys.argv[2])
def pre(r): return re.match(r'[A-Z]+',r).group(0) if re.match(r'[A-Z]+',r) else r
ra=set(a)-set(b); rb=set(b)-set(a)
print(sys.argv[3],'tracked',len(a),'cand',len(b),'common',len(set(a)&set(b)))
print('  only tracked:',sorted(collections.Counter(a[r].split(':')[-1] for r in ra).items(),key=lambda x:-x[1])[:8])
print('  only cand:',sorted(collections.Counter(b[r].split(':')[-1] for r in rb).items(),key=lambda x:-x[1])[:8])
fpchg=[r for r in set(a)&set(b) if a[r]!=b[r]]
print('  same ref, other footprint:',len(fpchg),fpchg[:5])
