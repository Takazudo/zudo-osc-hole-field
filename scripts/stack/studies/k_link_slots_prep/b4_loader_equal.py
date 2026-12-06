"""K link slot preparation, step B4: every definition in design/boards loads to the same BoardDefinition with the loader
at the start commit 41d80b57 and with the working tree's loader (which adds the optional slots field, None for all of them).
Usage: python3 b4_loader_equal.py   (host python). Exit 1 on any difference. Unvalidated draft tooling.
"""
import sys,subprocess,glob,types
from pathlib import Path as _P
ROOT=_P(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from pathlib import Path
from scripts.pcbgen.definition import load_definition
src=subprocess.run(['git','-C',str(ROOT),'show','41d80b57:scripts/pcbgen/definition.py'],capture_output=True,text=True).stdout
m=types.ModuleType('olddef');sys.modules['olddef']=m;m.__file__=str(ROOT/'scripts/pcbgen/definition.py');exec(src,m.__dict__)
bad=0;n=0
for f in sorted(glob.glob(str(ROOT/'design/boards/*.json'))):
    p=Path(f)
    try: a=m.load_definition(p); ea=None
    except Exception as e: a=None; ea=repr(e)
    try: b=load_definition(p); eb=None
    except Exception as e: b=None; eb=repr(e)
    same=(ea==eb) and (a is None or (tuple(getattr(a,k) for k in a.__dataclass_fields__)==tuple(getattr(b,k) for k in a.__dataclass_fields__) and b.slots is None))
    n+=1;bad+=not same;print(p.name,'equal' if same else f'DIFF {ea} {eb}')
print('definitions',n,'different',bad)
sys.exit(1 if bad else 0)
