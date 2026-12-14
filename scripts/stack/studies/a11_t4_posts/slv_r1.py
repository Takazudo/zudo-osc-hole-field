"""A11 T4 SLV-R1 hole re-seat (DS-385, DS-395 (1)): plan the JL moves for the parts under MH_JL-SLV-R1.

U8103 moves with the parts its T2 block ties to it (bypass C8117, C8118; no other part is one signal hop from it);
R8105 and R8106 (one hop from U8102, M5A) and D8223 (one hop from U8216, M5B) re-seat alone. Each mover is
searched on both faces inside its own instance region (strict), nearest translation first; the nearer passing face
is used. DS-339 rows (C1 bypass 3.0 mm, C2 inverting node 5.0 mm, same face) must hold. Host python with shapely,
panel frame (KiCad = panel + (100, 50)); the base is the JL board synced with the T4 step-2 poses and the sleeve hole.

  A11T4_EX=.circuit-cache/t4s3/jl-extract.json A11T4_ZONES=.circuit-cache/t4s3/jl-zones.json \
  A11T4_TAIL_KEEPOUT=1 A11T4_WORK=.circuit-cache/t4s3 uv run --with-requirements \
  scripts/pcbgen/numerical-requirements.txt python scripts/stack/studies/a11_t4_posts/slv_r1.py

Writes WORK/moves.json (oracle move list for apply.py) and WORK/plan.json. Unvalidated draft; scratch study.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'a11_t4_feasibility'))
from plan import *  # noqa: F401,F403,E402

GROUP = ['U8103', 'C8117', 'C8118']
SINGLES = ['R8105', 'R8106', 'D8223']
MOVERS = GROUP + SINGLES
HIT = ['U8103', 'C8117', 'R8105', 'R8106', 'D8223']   # the five parts of the 28 JL DRC rows (C8118 moves with its IC)
HOLE = 'MH_JL-SLV-R1'
RADIUS_MM = 80.0
RAILS = {'+12V', '-12V', '+5V', 'AGND', ''}


def hole_hits(st):
    """Parts whose courtyard meets the sleeve's collar rule area (COLLAR-JL-SLV-R1, both faces) or its drill disc."""
    h = next(x for x in EX['mounting_holes'] if x['id'] == 'JL-SLV-R1')
    disc = Point(h['center']).buffer(h['diameter_mm'] / 2 + 0.5)
    collar = {z['layers'][0][0]: Polygon(z['pts']).buffer(0) for z in ZONES if 'COLLAR-JL-SLV-R1' in z['name']}
    if set(collar) != {'F', 'B'}:
        raise SystemExit('STOP: collar rule areas of SLV-R1 on JL are %s' % sorted(collar))
    return sorted(r for r, p in st.items() if r != HOLE and any(
        g is not None and (g.intersects(disc) or g.intersects(collar[s])) for s, g in p['cy'].items()))


def signal_distances(st, ic):
    """Per signal net of `ic`: the smallest pad-centre distance from an ic pad to a pad of another part on that net."""
    out = {}
    for pd in st[ic]['pads']:
        n = pd['net']
        if n in RAILS or n.startswith('unconnected'):
            continue
        ds = [math.dist(pd['xy'], q['xy']) for r, p in st.items() if r != ic for q in p['pads'] if q['net'] == n]
        if ds:
            out[n] = round(min(ds), 3) if n not in out else min(out[n], round(min(ds), 3))
    return out


def main():
    base = dict(parts)
    hit0 = hole_hits(base)
    if hit0 != sorted(HIT):
        raise SystemExit('STOP: parts under %s are %s, not %s' % (HOLE, hit0, sorted(HIT)))
    B = Board(dict(base))
    plan, chosen = {}, {}
    for refs in [GROUP] + [[r] for r in SINGLES]:
        per_face = {}
        for fl in (False, True):
            best, piv = place_group(B, refs, True, R=RADIUS_MM, flips=(fl,), tails=True)
            if best is not None:
                qs = dict(zip(refs, best[4]))
                st2 = dict(B.st)
                st2.update(qs)
                if not rows_ok(st2, set(refs), base):
                    best = None
            per_face['flip' if fl else 'same face'] = None if best is None else {
                'distance_mm': round(best[0], 4), 'dx': best[2], 'dy': best[3], 'pivot_x': piv}
            if best is not None and (refs[0] not in chosen or best[0] < chosen[refs[0]][0]):
                chosen[refs[0]] = (best[0], fl, dict(zip(refs, best[4])))
        if refs[0] not in chosen:
            raise SystemExit('STOP (DS-395 (1)): %s has no position in its own instance region on either face' % refs)
        d, fl, qs = chosen[refs[0]]
        B.st = dict(B.st)
        B.st.update(qs)
        plan[refs[0]] = {'members': refs, 'instance': base[refs[0]]['inst'], 'faces': per_face,
                         'chosen': 'flip' if fl else 'same face', 'distance_mm': round(d, 4)}
    st = B.st
    rows = [{'class': row[0], 'ic': row[1], 'pin': row[2], 'part': row[3], 'cap_mm': row[4],
             'base_mm': round(row_dist(base, row)[0], 3), 'after_mm': round(row_dist(st, row)[0], 3),
             'same_face': row_dist(st, row)[1]}
            for row in ROWS if row[1] in MOVERS or row[3] in MOVERS]
    if any(r['after_mm'] > max(r['cap_mm'], r['base_mm']) + 1e-9 or not r['same_face'] for r in rows):
        raise SystemExit('STOP (DS-395 (1)): a DS-339 row breaks: %s' % rows)
    moves, rep = {}, {}
    for r in MOVERS:
        b, q = base[r], st[r]
        flip = q['side'] != b['side']
        qp = {p['pad'] + '#' + str(i): p['xy'] for i, p in enumerate(q['pads'])}
        best = None
        for rot in (0, 90, 180, 270):
            t = pose(b, 0, 0, flip, rot)
            dx, dy = q['xy'][0] - t['xy'][0], q['xy'][1] - t['xy'][1]
            t = moved(t, dx, dy)
            err = max(math.dist(p['xy'], qp[p['pad'] + '#' + str(i)]) for i, p in enumerate(t['pads']))
            if best is None or err < best[0]:
                best = (err, rot, dx, dy)
        assert best[0] < 1e-4, (r, best)
        moves[r] = {'flip': flip, 'rot': best[1], 'dx': round(best[2], 4), 'dy': round(best[3], 4)}
        rep[r] = {'instance': b['inst'], 'from': [round(v, 3) for v in b['xy']], 'to': [round(v, 3) for v in q['xy']],
                  'face': SIDE[b['side']] + ' -> ' + SIDE[q['side']], 'move_mm': round(math.dist(b['xy'], q['xy']), 3)}
    over = []
    for s in 'FB':
        items = [(r, p['cy'][s]) for r, p in st.items() if p['cy'].get(s) is not None]
        tree = STRtree([g for _, g in items])
        for i, (r, g) in enumerate(items):
            if r not in MOVERS:
                continue
            for j in tree.query(g.buffer(TOUCH)):
                if j != i and items[j][1].intersects(g.buffer(TOUCH)):
                    over.append(tuple(sorted([r, items[j][0]]) + [s]))
    out = {'moves': moves, 'absolute': {},
           'report': rep, 'plan': plan,
           'host_checks': {'courtyard_overlaps': sorted(set(over)), 'parts_under_hole_after': hole_hits(st),
                           'rows_failed': []},
           'rows': rows,
           'u8103_signal_nets_mm': {'before': signal_distances(base, 'U8103'), 'after': signal_distances(st, 'U8103')}}
    (WORK / 'moves.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'plan': plan, 'report': rep, 'host_checks': out['host_checks'], 'u8103': out['u8103_signal_nets_mm']}, indent=1))


if __name__ == '__main__':
    main()
