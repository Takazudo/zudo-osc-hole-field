"""JR pilot 2 branch B: the study's router, one class at a time (brief Revision 3, DS-309). Host python.

Usage: s3b_route.py CLASS DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json PRIOR_PROCESS_SEC [MAX_INDEX]
CLASS: 1 link nets, 2 jack and pot (M3) remainders, 3 all other nets. DUMP: grid_dump.py of the current branch board.

Connections are the edges of a minimum spanning tree over each net's native clusters (dump islands, zone islands
included), by the shortest distance between their anchors (pad centres, track ends, via centres), so their count is
the native open-edge count. Order: classes 1 and 2 shortest first, ties by net name; class 3 in blocks, the board
definition's regions instances in file order (stage 0 item 4 net membership) and nets in no region last, shortest first
within a block, ties by net name. Each connection is one call of scripts/pcbgen/grid_router.route, unchanged, on that
pair of clusters only, with a raster bounded to their box plus 10 mm and a search budget of 200,000 grid expansions per
search window (ASSUMED); a connection that exhausts it is left open with cause "budget" and the branch goes on. Other
causes: "no layer" (an end has no copper on an allowed layer), "no channel" (the search ran out of cells), "rule" (the
fill guard of the -12V In3.Cu fill refused the path), "keep-out" (an end lies in a track keep-out on every allowed layer).
Layers: class 1 In2.Cu and In3.Cu only; classes 2 and 3 F.Cu, In2.Cu, In3.Cu and B.Cu. Widths and vias by net class
(Default 0.20 mm, 0.6/0.3; Rails 0.40 mm, 0.7/0.3; Ground 0.50 mm, 0.7/0.3); clearance 0.20 mm, rails and AGND grown
0.05 mm. A cluster of AGND, +12V or -12V with no via or plated hole may instead take a plane via (grid_router planes).
No decision reads a clock except the safety stop: when PRIOR_PROCESS_SEC plus this process's time passes 14,400 s, the
connections completed so far are written and the rest are open with cause "safety stop"; the completed-connection
index is recorded. MAX_INDEX replays to a recorded index. Open edges of an inverting node (M2) or of a distribution net
(+5V, +12V, -12V, the 16 reference nets) left by stage 2 are routed like any other connection, under no rung limit, and
are reported apart (stage2_leftovers). Unvalidated draft tooling.
"""
import json
import os
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import grid_router as GR  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402

BOARD_ID = 'osc-jack-right'
BUDGET = 200_000
SAFETY_SEC = 14_400
MARGIN_MM = 10.0
SIGNAL_LAYERS = list(S.SIGNAL_LAYERS)
INNER = list(S.INNER)
PLANES = dict(S.ROUTER_PLANES)
GROW = {'+12V': 0.05, '-12V': 0.05, '+5V': 0.05, 'AGND': 0.05}
CAUSE = {'expansion_limit': 'budget', 'search_exhausted': 'no channel', 'no_legal_via_site': 'no channel', 'unknown': 'no channel',
         'no_source_in_search_bounds': 'no layer', 'no_goal_in_search_bounds': 'no layer', 'fill_guard_disconnection': 'rule'}


# JR pilot 7 branch B (DS-331): JR7_SIGNAL_VIA="0.45/0.20" makes every new Default-class via 0.45 mm with a 0.20 mm hole;
# Rails and Ground vias and every track rule are unchanged. Unset: pilot 6's 0.6/0.3 mm.
SIGNAL_VIA = tuple(float(x) for x in os.environ.get('JR7_SIGNAL_VIA', '0.6/0.3').split('/'))


def width_via(net):
    if net == 'AGND':
        return 0.5, 0.7
    if net in ('+12V', '-12V', '+5V'):
        return 0.4, 0.7
    return 0.2, SIGNAL_VIA[0]


def via_drill(vd):
    return SIGNAL_VIA[1] if abs(vd - SIGNAL_VIA[0]) < 1e-9 else 0.3


def anchors(dump, uuids):
    by = dump['_by']
    out = []
    for u in uuids:
        k, it = by[u]
        if k == 'pad':
            out.append((it['xy'][0] / 1e6, it['xy'][1] / 1e6))
        elif k == 'via':
            out.append((it['xy'][0] / 1e6, it['xy'][1] / 1e6))
        else:
            out += [(it['a'][0] / 1e6, it['a'][1] / 1e6), (it['b'][0] / 1e6, it['b'][1] / 1e6)]
    return out


def mst(dump, net):
    groups = dump['islands'].get(net, [])
    if len(groups) < 2:
        return []
    an = [anchors(dump, g) for g in groups]

    def dist(i, j):
        return min(math.dist(a, b) for a in an[i] for b in an[j])
    inside, rest, best, edges = {0}, list(range(1, len(groups))), {}, []
    for j in rest:
        best[j] = (dist(0, j), 0)
    while rest:
        j = min(rest, key=lambda k: (best[k][0], k))
        d, i = best[j]
        edges.append((round(d, 4), net, i, j))
        rest.remove(j)
        for k in rest:
            dk = dist(j, k)
            if dk < best[k][0]:
                best[k] = (dk, j)
    return edges


def layers_of(dump, uuids):
    by = dump['_by']
    ls = set()
    for u in uuids:
        k, it = by[u]
        if k == 'pad':
            ls |= set(it['layers'])
        elif k == 'via':
            ls |= set(dump['layers'])
        else:
            ls.add(it['layer'])
    return ls


def main(cls, dump_p, st0_p, prop_p, rec_p, prior, max_index=None):
    cls, prior = int(cls), float(prior)
    max_index = int(max_index) if max_index not in (None, '', 'none') else None
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    i7 = st0['item7_critical_nets']
    link = {n['net'] for n in i7['link_nets']['nets']}
    m3 = {n['net'] for n in i7['jack_pot_nets_M3']['nets']}
    block_of = st0['item4_regions']['net_block']
    m2n = {s_['net'] for s_ in i7['inverting_nodes_M2']['pad_sets']}
    distn = {'+5V', '+12V', '-12V'} | {n['net'] for n in i7['rails']['local_reference_nets']['nets']}
    left_of = lambda n: 'M2' if n in m2n else ('distribution' if n in distn else None)
    inst = [r['instance'] for r in st0['item4_regions']['instances_in_file_order']]
    dump['_by'] = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
                   **{v['uuid']: ('via', v) for v in dump['vias']}}
    nets = sorted(dump['islands'])
    if cls == 1:
        sel = [n for n in nets if n in link]
    elif cls == 2:
        sel = [n for n in nets if n in m3 and n not in link]
    else:
        sel = [n for n in nets if n not in link and n not in m3]
    conns = [e for n in sel for e in mst(dump, n)]
    if cls == 3:
        rank = {b: k for k, b in enumerate(inst)}
        key = lambda e: (rank.get(block_of.get(e[1]), len(inst)), e[0], e[1], e[2], e[3])
    else:
        key = lambda e: (e[0], e[1], e[2], e[3])
    conns.sort(key=key)
    allowed = INNER if cls == 1 else SIGNAL_LAYERS
    keep = {l: [k for k in dump['keepouts'] if k['tracks'] and l in k['layers']] for l in allowed}
    groups = {n: [list(g) for g in dump['islands'][n]] for n in sel}
    parent = {n: list(range(len(groups[n]))) for n in sel}

    def find(n, i):
        while parent[n][i] != i:
            parent[n][i] = parent[n][parent[n][i]]
            i = parent[n][i]
        return i
    members = {n: {i: set(g) for i, g in enumerate(groups[n])} for n in sel}
    rows, recs = [], []
    t0 = time.process_time()
    stopped, index = None, 0
    for idx, (d, net, i, j) in enumerate(conns):
        blk = (block_of.get(net) or 'no region') if cls == 3 else None
        r = {'index': idx, 'net': net, 'length_mm': d, **({'block': blk} if blk else {}), **({'stage2_leftover': left_of(net)} if left_of(net) else {})}
        if max_index is not None and idx >= max_index:
            r.update({'ok': False, 'cause': 'replay index reached'})
            recs.append(r)
            continue
        if stopped is not None or prior + time.process_time() - t0 > SAFETY_SEC:
            if stopped is None:
                stopped = idx
            r.update({'ok': False, 'cause': 'safety stop'})
            recs.append(r)
            continue
        ri, rj = find(net, i), find(net, j)
        ga, gb = sorted(members[net][ri]), sorted(members[net][rj])
        w, vd = width_via(net)
        la, lb = layers_of(dump, ga) & set(allowed), layers_of(dump, gb) & set(allowed)
        r['ends'] = [sorted(f"{dump['_by'][u][1]['ref']}.{dump['_by'][u][1]['pad']}" for u in g if dump['_by'][u][0] == 'pad')[:4] for g in (ga, gb)]
        plane = PLANES.get(net)
        a_xy, b_xy = anchors(dump, ga), anchors(dump, gb)
        pts = a_xy + b_xy
        bx = (min(p[0] for p in pts) - MARGIN_MM, min(p[1] for p in pts) - MARGIN_MM, max(p[0] for p in pts) + MARGIN_MM, max(p[1] for p in pts) + MARGIN_MM)
        if not la or not lb:
            if plane and cls == 3 and (la or lb):
                pass   # the cluster without copper on a signal layer cannot be a plane-less end; handled as a plane fanout below
            else:
                r.update({'ok': False, 'cause': 'no layer', 'expansions': 0})
                recs.append(r)
                continue
        diag = []
        sub = dict(dump)
        sub['islands'] = {net: [ga, gb]}
        planes = None
        if plane and cls == 3:
            # A plane net cluster without a via or plated hole reaches its plane by one via instead of a pairwise link.
            hasv = lambda g: any(dump['_by'][u][0] == 'via' or (dump['_by'][u][0] == 'pad' and dump['_by'][u][1]['drill']) for u in g)
            if hasv(ga) or hasv(gb):
                lone = gb if hasv(ga) else ga
                if not hasv(lone):
                    sub['islands'] = {net: [lone]}
                    planes = {net: plane}
        res, _ = GR.route(sub, nets=[net], clearance=0.2, rail_nets=[net] if w > 0.2 else [], rail_width=w, signal_width=w,
                          via_diameter=vd, signal_via_diameter=vd, via_drill=via_drill(vd), hole_clearance=0.25, edge_clearance=0.5,
                          max_expansions=BUDGET, plane_max_expansions=BUDGET, allowed_layers=allowed, planes=planes, grow=GROW,
                          window_mm=8.0, plane_window_mm=3.0, log=lambda m: None, diagnostics=diag, bounds_mm=bx,
                          fill_guards=S.FILL_GUARD if net != '-12V' else None)
        exp = sum(a.get('expanded', 0) for e in diag for a in e.get('attempts', []))
        good = [x for x in res if x['path']]
        if not good or len(good) != len(res):
            reason = diag[-1]['reason'] if diag else 'unknown'
            cause = CAUSE.get(reason, 'no channel')
            if cause == 'no channel' and all(any(GR_inside(k, xy) for k in keep[l] for xy in a_xy[:1]) for l in allowed):
                cause = 'keep-out'
            r.update({'ok': False, 'cause': cause, 'router_reason': reason, 'expansions': exp})
            recs.append(r)
            continue
        cr, _ = GR.copper_rows(good, BOARD_ID, f'jr-pilot7-b:{cls}:{idx}', via_diameter=vd, via_drill=via_drill(vd))
        rows += cr
        for c in cr:
            if c['kind'] == 'segment':
                t = {'uuid': c['uuid'], 'net': c['net'], 'a': c['start_nm'], 'b': c['end_nm'], 'width': c['width_nm'], 'layer': c['layer']}
                dump['tracks'].append(t)
                dump['_by'][t['uuid']] = ('track', t)
            else:
                v = {'uuid': c['uuid'], 'net': c['net'], 'xy': c['at_nm'], 'diameter': c['diameter_nm'], 'drill': c['drill_nm']}
                dump['vias'].append(v)
                dump['_by'][v['uuid']] = ('via', v)
        new = {c['uuid'] for c in cr}
        parent[net][ri] = rj
        members[net][rj] |= members[net][ri] | new
        index = idx + 1
        r.update({'ok': True, 'expansions': exp, 'segments': sum(c['kind'] == 'segment' for c in cr), 'vias': sum(c['kind'] == 'via' for c in cr),
                  'how': 'plane via' if planes else 'link'})
        recs.append(r)
    sec = round(time.process_time() - t0, 3)
    for c in rows:
        assert c['kind'] == 'via' or (c['layer'] in allowed and c['width_nm'] >= 200000), c
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    causes = sorted({x.get('cause') for x in recs if not x['ok']})
    blocks = []
    if cls == 3:
        for b in inst + ['no region']:
            xs = [x for x in recs if x.get('block') == b]
            blocks.append({'block': b, 'connections': len(xs), 'completed': sum(x['ok'] for x in xs),
                           'open_by_cause': {c: sum(1 for x in xs if not x['ok'] and x['cause'] == c) for c in causes if any(not x['ok'] and x['cause'] == c for x in xs)}})
    rec = {'class': cls, 'name': {1: 'link nets', 2: 'jack and pot (M3) remainders', 3: 'all other nets'}[cls], 'layers': allowed,
           'budget_expansions': BUDGET, 'budget': 'ASSUMED', 'safety_stop_sec': SAFETY_SEC, 'prior_process_sec': prior, 'process_sec': sec,
           'connections': len(recs), 'completed': sum(x['ok'] for x in recs),
           'open_by_cause': {c: sum(1 for x in recs if not x['ok'] and x['cause'] == c) for c in causes},
           'safety_stop_index': stopped, 'completed_connection_index': index if stopped is not None else None, 'replay_max_index': max_index,
           'blocks': blocks,
           'stage2_leftovers': {k: {'connections': sum(1 for x in recs if x.get('stage2_leftover') == k), 'completed': sum(1 for x in recs if x.get('stage2_leftover') == k and x['ok'])}
                                for k in ('M2', 'distribution')},
           'segments': sum(c['kind'] == 'segment' for c in rows), 'vias': sum(c['kind'] == 'via' for c in rows),
           'connections_list': recs, 'rule': __doc__.split('\n\n', 2)[2].strip()}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('class', 'connections', 'completed', 'open_by_cause', 'process_sec', 'safety_stop_index', 'segments', 'vias')}))


def GR_inside(k, xy):
    from shapely.geometry import Point, Polygon
    return len(k['poly']) >= 3 and Polygon([(x / 1e6, y / 1e6) for x, y in k['poly']]).contains(Point(xy))


if __name__ == '__main__':
    main(*sys.argv[1:8])
