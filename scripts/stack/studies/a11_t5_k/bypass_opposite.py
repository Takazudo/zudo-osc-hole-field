"""Addendum 11 T5 (DS-404 (1)): the bypass capacitors of the returned parts U2115 and U2316 on the opposite face.

Usage (repository root, A11T5_WORK = a scratch dir holding k-extract.json and k-zones.json of the synced K board):
  python3 bypass_opposite.py OUT_MOVES.json OUT_RECORD.json
Each IC stays at its fallback pose. A bypass capacitor (io-partition decouples_ref) whose C1 row is not met is tried on
the face opposite its IC: every pose (rotation 0, 90, 180, 270; 0.05 mm grid) whose pad on the shared supply net lies
within 3.0 mm in plane of the IC supply pad and whose courtyard passes the model's static, region (own instance or
unassigned area), courtyard, through-hole, link-gate and sleeve tests; the nearest is taken. A capacitor whose row is
already met stays. The supply joint is one via per capacitor (planning count; no copper is drawn). The C2 rows of the
ICs are reported, not changed. Scratch study; unvalidated draft.
"""
import json
import math
import sys

import model as M

CAP_MM = 3.0
ICS = ('U2115', 'U2316')


def supply_dist(st, u, c):
    ds = [(math.dist(a['xy'], b['xy']), a['net']) for a in st[c]['pads'] for b in st[u]['pads']
          if a['net'] == b['net'] and a['net'] and a['net'] not in M.GROUND]
    return min(ds) if ds else (float('inf'), None)


def grid(R, step=0.05):
    n = int(R / step)
    o = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1)]
    return sorted(o, key=lambda t: (t[0] ** 2 + t[1] ** 2, t))


def main(out_moves, out_rec):
    st = dict(M.parts)
    caps = {u: sorted(c for c, o in M.IO.items() if o.get('decouples_ref') == u and c in st) for u in ICS}
    board = M.Board(st)
    moves, rows = {}, []
    for u in ICS:
        U = st[u]
        for c in caps[u]:
            d0, net = supply_dist(st, u, c)
            row = {'part': u, 'cap': c, 'net': net, 'ic_face': U['side'] + '.Cu', 'before_mm': round(d0, 3),
                   'before_face': st[c]['side'] + '.Cu'}
            if d0 <= CAP_MM + 1e-9 and st[c]['side'] == U['side']:
                rows.append(dict(row, result='met on the same face; unchanged'))
                continue
            target = 'F' if U['side'] == 'B' else 'B'
            flip = st[c]['side'] != target
            spad = next(b for b in U['pads'] if b['net'] == net)
            board.rebuild({c})
            best = None
            for rot in (0, 90, 180, 270):
                base = M.pose(st[c], 0, 0, flip, rot)
                cpad = next(a for a in base['pads'] if a['net'] == net)
                # translate so that the capacitor's supply pad sits within CAP_MM of the IC supply pad
                ox, oy = spad['xy'][0] - cpad['xy'][0], spad['xy'][1] - cpad['xy'][1]
                for dx, dy in grid(CAP_MM):
                    if dx * dx + dy * dy > CAP_MM * CAP_MM:
                        continue
                    q = M.pose(st[c], round(ox + dx, 4), round(oy + dy, 4), flip, rot)
                    q['ref'] = c
                    d = supply_dist({u: U, c: q}, u, c)[0]
                    if d > CAP_MM + 1e-9 or (best and d >= best[0]):
                        continue
                    if board.why_not(q, strict=False) or M.gate_why(c, q):
                        continue
                    best = (d, q)
                    break
            if best is None:
                rows.append(dict(row, result='no legal pose on the opposite face within 3.0 mm; row open'))
                continue
            d, q = best
            st[c] = q
            board.st[c] = q
            board.rebuild(())
            moves[c] = {k: q['pose'][k] for k in ('dx', 'dy', 'flip', 'rot')}
            rows.append(dict(row, result='bypass on the opposite face', face=q['side'] + '.Cu', in_plane_mm=round(d, 3),
                             vias=1, pose=moves[c]))
    c2 = {}
    for u in ICS:
        for r in sorted(M.group_rows([u])):
            if r[0] == 'C2':
                dd, same = M.row_dist(st, r)
                c2.setdefault(u, []).append({'partner': r[3], 'pin': r[2], 'distance_mm': round(dd, 3), 'same_face': same,
                                             'met': dd <= 5.0 + 1e-9 and same})
    json.dump({'board': 'K', 'moves': moves, 'absolute': {}}, open(out_moves, 'w'), indent=1)
    open(out_moves, 'a').write('\n')
    json.dump({'decision': 'DS-404 (1)', 'rows': rows, 'c2_rows': c2}, open(out_rec, 'w'), indent=1)
    open(out_rec, 'a').write('\n')
    for r in rows:
        print(r)


if __name__ == '__main__':
    main(*sys.argv[1:3])
