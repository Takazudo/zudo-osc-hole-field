"""Check the host solution independently and write the oracle move list. Host python; scratch only."""
import sys, json, pickle, math; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from plan import *
from pack import BASE, strict_for, fixed
mv = pickle.load(open(str(ROOT / '.circuit-cache/a11-t4') + '/solution.pkl', 'rb'))
st = dict(BASE); st.update(mv)
c = dict(st[CONN]); c['cy'] = {'B': box(*FIELD)}; st[CONN] = c
moves, rep = {}, {}
for r, q in sorted(mv.items()):
    b = BASE[r]; flip = q['side'] != b['side']
    bp = {p['pad'] + '#' + str(i): p['xy'] for i, p in enumerate(b['pads'])}
    qp = {p['pad'] + '#' + str(i): p['xy'] for i, p in enumerate(q['pads'])}
    best = None
    for rot in (0, 90, 180, 270):
        t = pose(b, 0, 0, flip, rot); dx, dy = q['xy'][0] - b['xy'][0], q['xy'][1] - b['xy'][1]
        t = moved(t, dx, dy)
        err = max(math.dist(p['xy'], qp[p['pad'] + '#' + str(i)]) for i, p in enumerate(t['pads']))
        if best is None or err < best[0]: best = (err, rot, dx, dy)
    assert best[0] < 1e-4, (r, best)
    moves[r] = {'flip': flip, 'rot': best[1], 'dx': round(best[2], 4), 'dy': round(best[3], 4)}
    rep[r] = {'instance': b['inst'], 'from': [round(v, 3) for v in b['xy']], 'to': [round(v, 3) for v in q['xy']], 'face': b['side'] + '->' + q['side'],
              'rot': best[1], 'move_mm': round(math.hypot(best[2], best[3]), 3), 'own_region': strict_for(r)}
# independent checks over the whole board
over = []
for s in 'FB':
    items = [(r, p['cy'][s]) for r, p in st.items() if p['cy'].get(s) is not None]
    tree = STRtree([g for _, g in items])
    for i, (r, g) in enumerate(items):
        if r not in mv and r != CONN: continue
        for j in tree.query(g.buffer(TOUCH)):
            if j != i and items[j][1].intersects(g.buffer(TOUCH)): over.append(sorted([r, items[j][0]]) + [s])
over = sorted({tuple(x) for x in over})
rows_bad = []
for row in ROWS:
    if row[1] in mv or row[3] in mv:
        d, same = row_dist(st, row); b, bs = row_dist(BASE, row)
        if (bs and not same) or d > max(row[4], b) + 1e-9: rows_bad.append(row)
region_bad = []
for r, q in mv.items():
    a = regions.get(BASE[r]['inst'], {}).get(q['side'])
    inside_own = a is not None and a.buffer(1e-6).contains(q['cy'][q['side']])
    union = unassigned[q['side']] if a is None else a.union(unassigned[q['side']])
    if not inside_own and (strict_for(r) or not union.buffer(1e-6).contains(q['cy'][q['side']])): region_bad.append(r)
infield = [r for r, p in st.items() if r != CONN and p['cy'].get('B') is not None and p['cy']['B'].intersects(box(*FIELD).buffer(TOUCH))]
tails = [(r, n) for r, q in mv.items() if q['side'] == 'B' for n, rr in link_rects if 'tail' in n and rr.intersects(q['cy']['B'].buffer(TOUCH))]
seven = {r: rep[r] for r in SEVEN}
rows_detail = [{'class': row[0], 'ic': row[1], 'pin': row[2], 'part': row[3], 'cap_mm': row[4], 'base_mm': round(row_dist(BASE, row)[0], 3),
                'after_mm': round(row_dist(st, row)[0], 3), 'same_face': row_dist(st, row)[1]} for row in ROWS if row[1] in mv or row[3] in mv]
out = {'moves': moves, 'absolute': {CONN: {'x': CONN_NEW[0] + 100, 'y': CONN_NEW[1] + 50, 'rot': 90.0, 'side': 'B.Cu'}},
       'report': rep, 'host_checks': {'courtyard_overlaps': over, 'rows_failed': rows_bad, 'region_failed': region_bad,
       'parts_left_in_field': infield, 'moved_parts_under_link_tails': tails}, 'rows': rows_detail}
json.dump(out, open(str(ROOT / '.circuit-cache/a11-t4') + '/moves.json', 'w'), indent=1)
print(json.dumps(out['host_checks'])); 
for r, v in rep.items(): print(r, v)
