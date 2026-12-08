"""Scratch probe (FA step 5 STOP): run links_gate.generate() with partition boards.P outline set to the pre-step-5
body (mode body) or left as adopted (mode adopted), in memory; print whether the doc equals the DA-03 c6 source and
write the links to OUT.json.
  python3 -I step5-gate-probe.py body|adopted OUT.json
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
import stackgeom as sg
import links_gate as lg
import links_gate_c6 as c6
BODY = [[1, 194], [94, 194], [94, 176], [317, 176], [317, 292], [1, 292]]
mode = sys.argv[1]
def patch(part):
    for b in part['boards']:
        if b['board_key'] == 'P' and mode in ('body', 'body_el'):
            b['outline'] = BODY
    return part
orig_raw = sg.load_raw
def load_raw(root=sg.ROOT):
    raw = orig_raw(root); patch(raw['partition']); return raw
sg.load_raw = load_raw
orig_li = lg.load_inputs
def load_inputs(root=sg.ROOT):
    inp = orig_li(root); patch(inp['partition']); return inp
lg.load_inputs = load_inputs
orig_apply = c6.apply
def apply(doc, inp=None):
    print('geometry', c6.geometry_digest(doc) == c6.SOURCE_GEOMETRY_SHA256,
          'signal', c6.signal_digest(doc) == c6.SOURCE_SIGNAL_SHA256,
          'positions', c6.digest([x['positions'] for x in doc['links']]) == c6.SOURCE_POSITIONS_SHA256, flush=True)
    json.dump(doc['links'], open(sys.argv[2], 'w'))
    raise SystemExit(0)
c6.apply = apply
lg.generate()
