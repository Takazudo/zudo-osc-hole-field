"""List every B-face part whose courtyard touches a JL link tail, moved or not. Host python; scratch only.

Usage: under_tails.py base | under_tails.py solution  (solution reads solution.pkl from A11T4_WORK)
"""
import sys, json, pickle; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from plan import *
from pack import BASE
st = dict(BASE)
if sys.argv[1] == 'solution':
    st.update(pickle.load(open(str(WORK) + '/solution.pkl', 'rb')))
out = {}
for n, rr in link_rects:
    if 'tail' not in n: continue
    hit = sorted(r for r, p in st.items() if r != CONN and p['cy'].get('B') is not None and rr.intersects(p['cy']['B'].buffer(TOUCH)))
    if hit: out[n] = hit
print(json.dumps(out))
