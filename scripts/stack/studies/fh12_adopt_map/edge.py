import re,sys,hashlib
def edges(p):
    txt=open(p).read()
    items=re.findall(r'\n\t\((gr_(?:line|arc|rect|poly|circle)\b.*?)\n\t\)',txt,re.S)
    e=[re.sub(r'\(uuid "[^"]+"\)','',re.sub(r'\s+',' ',i)) for i in items if '"Edge.Cuts"' in i]
    return sorted(e)
a=edges(sys.argv[1]);b=edges(sys.argv[2])
print(sys.argv[3],'edge items tracked',len(a),'cand',len(b),'equal',a==b,'common',len(set(a)&set(b)))
