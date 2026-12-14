"""DS-269 per-board metrics from two oracle extracts (before, after), the same tool for the baseline and the candidate.
  C1  footprint count and references unchanged
  C2  own courtyard box test: rear and front courtyard boxes (bare outline) that overlap, before and after
  C4  pad-net parity: every pad of every footprint keeps its net
  M1  decoupling pairs on the board (io-partition decouples_ref): rail pad within 3.0 mm of the IC pad on that net, same face
  M2  amplifier inverting-input pads (k_rows AMP_PINS, followers left out): every other pad on the net within 5.0 mm, same face
  C7  ratsnest: sum of per-net minimum spanning trees over pad centres (signals; rails and ground apart)
  PV  pose verification: native pad positions of the moved parts against the placement model
Host python. Usage: metrics_front.py BOARD BEFORE.json AFTER.json POSES.json OUT.json"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402

OPA = ('OPA4196IDR', 'OPA4197IDR', 'OPA4197IPWR')
AMP_PINS = {m: {'inv': ['2', '6', '9', '13'], 'pairs': {'2': '1', '6': '7', '9': '8', '13': '14'}} for m in OPA}
AMP_PINS['LM13700M_NOPB'] = {'inv': ['4', '13'], 'pairs': {'4': '5', '13': '12'}}


def amp_key(mpn):
    """The AMP_PINS key of an io-partition MPN, or None. The io MPN writes '/' where the key has '_'
    (LM13700M/NOPB); before DS-401 the LM13700 key matched no part and its inverting nodes had no M2 rows."""
    m = (mpn or '').replace('/', '_')
    return next((a for a in AMP_PINS if m.startswith(a)), None)


def world(f):
    return {(p['num'], i): (p['net'], tuple(p['wxy'])) for i, p in enumerate(f['pads'])}


def mst(pts):
    if len(pts) < 2:
        return 0.0
    n = len(pts)
    inn = [False] * n
    d = [math.inf] * n
    d[0] = 0.0
    tot = 0.0
    for _ in range(n):
        u = min((i for i in range(n) if not inn[i]), key=lambda i: d[i])
        inn[u] = True
        tot += d[u]
        for v in range(n):
            if not inn[v]:
                w = math.dist(pts[u], pts[v])
                if w < d[v]:
                    d[v] = w
    return tot


def court_overlaps(fps):
    rs = []
    for f in fps:
        p = F.Part(f)
        if p.cy is None:
            continue
        r = F.grow(p.rect(), -F.LINE_HALF)
        rs.append(('B' if p.back else 'F', p.ref, r))
    out = []
    rs.sort(key=lambda t: t[2][0])
    for i, (fa, ra, a) in enumerate(rs):
        for fb, rb, b in rs[i + 1:]:
            if b[0] >= a[2]:
                break
            if fa == fb and F.hit(a, b):
                out.append(sorted([ra, rb]) + [fa])
    return sorted(out)


def measure(fps, io):
    by = {f['ref']: f for f in fps}
    pads = {r: [(p['num'], p['net'], tuple(p['wxy'])) for p in f['pads']] for r, f in by.items()}
    m1 = []
    for r in sorted(by):
        u = (io.get(r) or {}).get('decouples_ref')
        if not u or u not in by:
            continue
        best = None
        for n, net, xy in pads[r]:
            if not net or net in F.GROUND:
                continue
            for un, unet, uxy in pads[u]:
                if unet == net:
                    d = math.dist(xy, uxy)
                    if best is None or d < best[0]:
                        best = (d, net, un)
        same = by[r]['back'] == by[u]['back']
        m1.append({'cap': r, 'ic': u, 'distance_mm': None if best is None else round(best[0], 3),
                   'met': bool(best and best[0] <= 3.0 and same)})
    m2 = []
    net_pads = {}
    for r, ps in pads.items():
        for n, net, xy in ps:
            if net:
                net_pads.setdefault(net, []).append((r, n, xy))
    for u in sorted(by):
        mpn = (io.get(u) or {}).get('mpn') or ''
        k = amp_key(mpn)
        if not k:
            continue
        pn = {n: (net, xy) for n, net, xy in pads[u]}
        for ip in AMP_PINS[k]['inv']:
            if ip not in pn:
                continue
            net, ixy = pn[ip]
            op = AMP_PINS[k]['pairs'].get(ip)
            if not F.sig(net) or (op in pn and pn[op][0] == net):
                continue
            for r, n, xy in net_pads.get(net, []):
                if r == u:
                    continue
                d = math.dist(xy, ixy)
                m2.append({'amp': u, 'pin': ip, 'part': r, 'pad': n, 'distance_mm': round(d, 3),
                           'met': d <= 5.0 and by[r]['back'] == by[u]['back']})
    sig_mm = rail_mm = 0.0
    for net, lst in net_pads.items():
        if net.startswith('unconnected') or len(lst) < 2:
            continue
        L = mst([xy for _, _, xy in lst])
        if net in F.GROUND or net in F.RAILS:
            rail_mm += L
        else:
            sig_mm += L
    return m1, m2, round(sig_mm, 1), round(rail_mm, 1)


def main(board, before_p, after_p, poses_p, out_p):
    io = F.load_io()
    A = json.loads(Path(before_p).read_text())['footprints']
    B = json.loads(Path(after_p).read_text())['footprints']
    P = json.loads(Path(poses_p).read_text())['poses']
    ra, rb = sorted(f['ref'] for f in A), sorted(f['ref'] for f in B)
    pa = {(f['ref'], i): p['net'] for f in A for i, p in enumerate(f['pads'])}
    pb = {(f['ref'], i): p['net'] for f in B for i, p in enumerate(f['pads'])}
    parity = sorted([k[0], k[1], pa.get(k), pb.get(k)] for k in set(pa) | set(pb) if pa.get(k) != pb.get(k))
    m1a, m2a, sa, rla = measure(A, io)
    m1b, m2b, sb, rlb = measure(B, io)
    met2a = {(x['amp'], x['pin'], x['part'], x['pad']) for x in m2a if x['met']}
    met2b = {(x['amp'], x['pin'], x['part'], x['pad']) for x in m2b if x['met']}
    met1a = {x['cap'] for x in m1a if x['met']}
    met1b = {x['cap'] for x in m1b if x['met']}
    by_b = {f['ref']: f for f in B}
    worst, bad = 0.0, []
    for f in A:
        if f['ref'] not in P:
            continue
        p = F.Part(f)
        x, y, a = P[f['ref']]
        pred = p.pads((x - F.OFFSET[0], y - F.OFFSET[1], a))
        got = by_b[f['ref']]['pads']
        for (n, _, xy), q in zip(pred, got):
            d = math.dist((xy[0] + F.OFFSET[0], xy[1] + F.OFFSET[1]), q['wxy'])
            worst = max(worst, d)
            if d > 0.01:
                bad.append({'ref': f['ref'], 'pad': n, 'mm': round(d, 4)})
    ca, cb = court_overlaps(A), court_overlaps(B)
    res = {
        'board': board, 'rule': __doc__.split('Host')[0].strip(),
        'C1': {'before': len(A), 'after': len(B), 'refs_equal': ra == rb, 'pass': ra == rb},
        'C2_box_test': {'before': len(ca), 'after': len(cb), 'new_after': [x for x in cb if x not in ca], 'pass': not cb,
                        'pairs_after': cb[:50]},
        'C4_pad_net_parity': {'pads': len(pb), 'differences': len(parity), 'first': parity[:20], 'pass': not parity},
        'M1': {'pairs': len(m1a), 'before': len(met1a), 'after': len(met1b), 'lost': sorted(met1a - met1b),
               'gained': sorted(met1b - met1a), 'pass': len(met1b) >= len(met1a)},
        'M2': {'pads': len(m2a), 'before': len(met2a), 'after': len(met2b),
               'change_pct': round(100.0 * (len(met2b) - len(met2a)) / len(met2a), 2) if met2a else 0.0,
               'lost': [list(k) for k in sorted(met2a - met2b)], 'gained': [list(k) for k in sorted(met2b - met2a)],
               'pass': len(met2b) >= 0.98 * len(met2a)},
        'C7_ratsnest': {'signals_before_mm': sa, 'signals_after_mm': sb, 'signals_change_pct': round(100.0 * (sb - sa) / sa, 2) if sa else 0.0,
                        'rails_and_ground_before_mm': rla, 'rails_and_ground_after_mm': rlb, 'pass': sb <= 1.03 * sa},
        'pose_verify': {'moved': len(P), 'worst_mm': round(worst, 4), 'mismatches': len(bad), 'first': bad[:20], 'pass': not bad},
    }
    F.write(out_p, res)
    print(json.dumps({k: (v.get('pass') if isinstance(v, dict) else v) for k, v in res.items() if k not in ('rule',)}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
