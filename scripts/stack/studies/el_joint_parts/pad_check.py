"""EL joint parts task, stage 4: the independent pad check (brief C Revision 4, DS-297).

Written apart from the pin-table generator (variant_joint.py) and importing none of it. It reads only the saved
boards (place_joint.py --read outputs, from a fresh oracle) and stack-candidate.json. At each of the 48 relief-hole
centres, the socket pad (EL) and the stacker pad (P) of that column and row side must both carry pin_map[n-1], and
the socket must have its NPTH hole there. Three mutations of the read pad nets must each make the check fail: two
contacts swapped on one side, the table mirrored along the row, the two rows swapped.

Board nets are the generator's net tokens; TOKENS.json (board-net-tokens.json of the variant run) maps them back.

Usage: pad_check.py EL_READ.json P_READ.json TOKENS.json OUT.json"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
TOL = 0.01


def sites():
    out = []
    for q in json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']['pairs']:
        if q['id'].startswith('EL-P-E'):
            i = int(q['id'][-1])
            cx, cy = q['sites']['front']['center'][0] + OFF[0], q['sites']['front']['center'][1] + OFF[1]
            holes = [(h['pin'], h['center'][0] + OFF[0], h['center'][1] + OFF[1]) for h in q['relief_holes']]
            out.append({'id': q['id'], 'socket': f'J6{i:02d}01', 'stacker': f'J6{i:02d}02', 'centre': (cx, cy),
                        'holes': holes, 'pin_map': q['pin_map']})
    return sorted(out, key=lambda s: s['id'])


def side_pad(pads, hx, hy, cy):
    hits = [(num, v) for num, v in pads.items() if not v[3] and abs(v[0] - hx) < TOL and (v[1] - cy) * (hy - cy) > 0]
    return hits


def check(el, p, ss):
    rows, failures = [], []
    for s in ss:
        sp, tp = el['joint_pads'].get(s['socket']), p['joint_pads'].get(s['stacker'])
        if sp is None or tp is None:
            failures.append(f'{s["id"]}: socket or stacker missing on the board')
            continue
        for n, hx, hy in s['holes']:
            want = s['pin_map'][n - 1]
            a, b = side_pad(sp, hx, hy, s['centre'][1]), side_pad(tp, hx, hy, s['centre'][1])
            hole = [k for k, v in sp.items() if v[3] and abs(v[0] - hx) < TOL and abs(v[1] - hy) < TOL]
            ok = len(a) == 1 and len(b) == 1 and len(hole) == 1 and a[0][1][2] == want and b[0][1][2] == want
            rows.append({'site': s['id'], 'hole': n, 'net': want, 'socket_pad': a[0][0] if len(a) == 1 else None,
                         'socket_net': a[0][1][2] if len(a) == 1 else None, 'stacker_pad': b[0][0] if len(b) == 1 else None,
                         'stacker_net': b[0][1][2] if len(b) == 1 else None, 'npth_at_hole': len(hole) == 1, 'ok': ok})
            if not ok:
                failures.append(f'{s["id"]} hole {n}')
    return rows, failures


def remap(read, ref, fn):
    """Reassign the nets of one part's signal pads: pad at (column k, row r) takes the net of fn(k, r)."""
    pads = read['joint_pads'][ref]
    sig = {num: v for num, v in pads.items() if not v[3]}
    xs, ys = sorted({round(v[0], 3) for v in sig.values()}), sorted({round(v[1], 3) for v in sig.values()})
    at = {(xs.index(round(v[0], 3)), ys.index(round(v[1], 3))): num for num, v in sig.items()}
    nets = {k: sig[num][2] for k, num in at.items()}
    for k, num in at.items():
        pads[num][2] = nets[fn(k, len(xs), len(ys))]


def mutations(el, p, ss):
    s = ss[0]
    out = {}
    m = copy.deepcopy(el)
    pads = m['joint_pads'][s['socket']]
    a = side_pad(pads, s['holes'][0][1], s['holes'][0][2], s['centre'][1])[0][0]
    b = side_pad(pads, s['holes'][3][1], s['holes'][3][2], s['centre'][1])[0][0]
    pads[a][2], pads[b][2] = pads[b][2], pads[a][2]
    out['two contacts swapped on one side (EL socket, holes 1 and 4 of EL-P-E1)'] = (m, p)
    me, mp = copy.deepcopy(el), copy.deepcopy(p)
    for x in ss:
        remap(me, x['socket'], lambda k, nx, ny: (nx - 1 - k[0], k[1]))
        remap(mp, x['stacker'], lambda k, nx, ny: (nx - 1 - k[0], k[1]))
    out['table mirrored along the row (both halves)'] = (me, mp)
    me, mp = copy.deepcopy(el), copy.deepcopy(p)
    for x in ss:
        remap(me, x['socket'], lambda k, nx, ny: (k[0], ny - 1 - k[1]))
        remap(mp, x['stacker'], lambda k, nx, ny: (k[0], ny - 1 - k[1]))
    out['the two rows swapped (both halves)'] = (me, mp)
    return out


def main(el_path, p_path, tokens, out):
    el, p = json.loads(Path(el_path).read_text()), json.loads(Path(p_path).read_text())
    canon = json.loads(Path(tokens).read_text())
    for read in (el, p):
        for pads in read['joint_pads'].values():
            for v in pads.values():
                v[2] = canon.get(v[2], v[2])
    ss = sites()
    rows, failures = check(el, p, ss)
    muts = {}
    for name, (me, mp) in mutations(el, p, ss).items():
        _, f = check(me, mp, ss)
        muts[name] = {'fails': bool(f), 'failing_holes': len(f)}
    res = {'test': 'independent pad check, brief C stage 4 (DS-297)', 'holes': len(rows), 'pass': sum(r['ok'] for r in rows),
           'failures': failures, 'mutations': muts, 'rows': rows,
           'status': 'PASS' if not failures and len(rows) == 48 and all(m['fails'] for m in muts.values()) else 'FAIL'}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'pad check: {res["pass"]} of {res["holes"]} holes; mutations failing: '
          f'{sum(m["fails"] for m in muts.values())} of {len(muts)}; {res["status"]}')
    return 0 if res['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
