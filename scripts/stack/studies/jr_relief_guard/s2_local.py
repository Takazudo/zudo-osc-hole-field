"""JR pilot 3 stage 2 class 5: local connections (brief Revision 1, DS-312). Host python with shapely.

Usage: s2_local.py DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json
Edges: the open edges of the board (a minimum spanning tree over each net's islands in DUMP, by the shortest distance
between anchors: pad centres, track ends, via centres; the method of jr_pilot2/s3b_route.mst) whose two ends are SMD
pads on the same face, at most 5.0 mm apart (ASSUMED), on a net outside classes 1 to 4 (the nets of the FH12 numbered
lands, the M1 pair nets, the inverting-node nets, the M3 jack nets) and outside +12V, -12V and AGND. Shortest first,
ties by net name. Each is joined on that face with no via: the exact single-bend and two-bend candidates of s2_exact
first (s2_exact.link), then scripts/pcbgen/grid_router.route on that one layer (budget 200,000 expansions, ASSUMED);
a grid path with a via is refused. Width by net class (Default 0.20 mm; +5V 0.40, 0.30, 0.25, 0.20 mm). Every
clearance check adds 0.01 mm. An edge with no path on its face stays for class 6. Unvalidated draft tooling.
"""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exact as X  # noqa: E402
import s2_route as R  # noqa: E402

LOCAL_MM = 5.0
BUDGET = 200_000
MARGIN = 0.01


def item_xy(by, u):
    k, it = by[u]
    if k in ('pad', 'via'):
        return [(it['xy'][0] / 1e6, it['xy'][1] / 1e6)]
    return [(it['a'][0] / 1e6, it['a'][1] / 1e6), (it['b'][0] / 1e6, it['b'][1] / 1e6)]


def mst_ends(dump, by, net):
    """MST over the net's islands; each edge with its two end items (uuid) and their anchor points."""
    groups = dump['islands'].get(net, [])
    if len(groups) < 2:
        return []
    an = [[(xy, u) for u in g for xy in item_xy(by, u)] for g in groups]

    def dist(i, j):
        best = None
        for a, ua in an[i]:
            for b, ub in an[j]:
                d = math.dist(a, b)
                if best is None or d < best[0]:
                    best = (d, ua, ub)
        return best
    rest = list(range(1, len(groups)))
    best = {j: dist(0, j) for j in rest}
    out = []
    while rest:
        j = min(rest, key=lambda k: (best[k][0], k))
        d, ua, ub = best[j]
        out.append((round(d, 4), net, ua, ub))
        rest.remove(j)
        for k in rest:
            c = dist(j, k)
            if c[0] < best[k][0]:
                best[k] = c
    return out


def excluded_nets(dump, st0):
    i7 = st0['item7_critical_nets']
    fh12 = {p['net'] for p in dump['pads'] if X.is_fh12(p['ref']) and p['pad'].isdigit()}
    m1 = {p['net'] for p in i7['bypass_pairs_M1']['pairs']}
    m2 = {s['net'] for s in i7['inverting_nodes_M2']['pad_sets']}
    m3 = {n['net'] for n in i7['jack_pot_nets_M3']['nets']}
    return fh12 | m1 | m2 | m3 | {'+12V', '-12V', 'AGND'}


def main(dump_p, st0_p, prop_p, rec_p):
    t0 = time.process_time()
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    R.GRID_MARGIN = MARGIN
    by = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
          **{v['uuid']: ('via', v) for v in dump['vias']}}
    excl = excluded_nets(dump, st0)
    ex = X.Exact(dump, margin=MARGIN)
    edges, considered = [], 0
    for net in sorted(dump['islands']):
        for d, n, ua, ub in mst_ends(dump, by, net):
            considered += 1
            if net in excl or d > LOCAL_MM or by[ua][0] != 'pad' or by[ub][0] != 'pad':
                continue
            pa, pb = ex.pad_by[(by[ua][1]['ref'], by[ua][1]['pad'])], ex.pad_by[(by[ub][1]['ref'], by[ub][1]['pad'])]
            if pa['d'] or pb['d'] or pa['g'] is None or pb['g'] is None:
                continue
            fa, fb = X.face_layers(pa), X.face_layers(pb)
            if len(fa) != 1 or fa != fb:
                continue
            edges.append((d, net, pa, pb, fa[0]))
    edges.sort(key=lambda e: (e[0], e[1], e[2]['ref'], e[2]['pad'], e[3]['ref'], e[3]['pad']))
    rows, recs = [], []
    for k, (d, net, pa, pb, layer) in enumerate(edges):
        r = {'net': net, 'ends': [f"{pa['ref']}.{pa['pad']}", f"{pb['ref']}.{pb['pad']}"], 'face': layer, 'distance_mm': d}
        if R.joined(dump, net, pa['uuid'], pb['uuid']):
            r.update({'ok': True, 'method': 'already joined by an earlier edge of this class'})
            recs.append(r)
            continue
        widths = R.RAIL_WIDTHS if net == '+5V' else [0.2]
        cl = 0.25 if net == '+5V' else 0.2
        tag = f'jr-pilot3-s2-local:{k}:{net}'
        rr = []
        w, pts, shape = X.link(ex, pa, pb, layer, net, widths, rr)
        if w:
            R.commit(dump, ex, rr, tag, net)
            rows += rr
            r.update({'ok': True, 'method': f'exact, {shape}', 'width_mm': w, 'length_mm': R.path_len(rr)})
            recs.append(r)
            continue
        got = None
        for w in widths:
            job = {'id': f'l{k}', 'net': net, 'groups': [[pa['uuid']], [pb['uuid']]]}
            res, names = R.pseudo_batch(dump, [job], [layer], w, net == '+5V', cl, 0.7 if net == '+5V' else 0.6,
                                        extra=dict(max_expansions=BUDGET, plane_max_expansions=BUDGET))
            if res and all(x['path'] for x in res):
                g, _ = R.to_rows(res, names, f'{tag}:grid:w{w}')
                if not any(x['kind'] == 'via' for x in g):
                    got = (w, g)
                    break
        if got:
            w, g = got
            R.commit(dump, ex, g, tag, net)
            rows += g
            r.update({'ok': True, 'method': 'grid, one face', 'width_mm': w, 'length_mm': R.path_len(g)})
        else:
            r.update({'ok': False, 'cause': 'no path on its face', 'left_for': 'class 6'})
        recs.append(r)
    seen = set()
    for x in rows:
        assert x['uuid'] not in seen
        seen.add(x['uuid'])
        assert x['kind'] == 'segment' and x['layer'] in ('F.Cu', 'B.Cu') and x['width_nm'] >= 200000, x
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    sec = round(time.process_time() - t0, 3)
    rec = {'class': 'local', 'order': 5, 'rule': __doc__.split('\n\n', 2)[1].strip(), 'limit_mm': LOCAL_MM, 'limit': 'ASSUMED',
           'budget_expansions': BUDGET, 'open_edges_considered': considered, 'connections': len(recs),
           'completed': sum(x['ok'] for x in recs), 'open_by_cause': {'no path on its face': sum(not x['ok'] for x in recs)},
           'methods': {m: sum(x.get('method') == m for x in recs) for m in sorted({x.get('method') for x in recs if x['ok']})},
           'process_sec': sec, 'segments': len(rows), 'vias': 0, 'edges': recs}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('class', 'connections', 'completed', 'open_by_cause', 'process_sec', 'segments')}))


if __name__ == '__main__':
    main(*sys.argv[1:5])
