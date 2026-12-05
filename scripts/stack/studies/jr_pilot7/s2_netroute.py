"""JR pilot 3 stage 2 classes 7 (link nets) and 9 (remainder) with the study router (brief Revision 1, DS-312).
Host python.

Usage: s2_netroute.py link|rest DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json PRIOR_PROCESS_SEC [MAX_INDEX]

Connections and the router call are those of jr_pilot2/s3b_route.py (copied here as s3b_route.py; its mst, anchors and
layers_of are used unchanged): the edges of a minimum spanning tree over each net's islands by the shortest distance
between anchors; one call of scripts/pcbgen/grid_router.route per connection on that pair of clusters only, raster
bounded to their box plus 10 mm, a budget of 200,000 expansions per connection (ASSUMED). Widths and vias by net class.
Terms of this brief:
  link  the link nets (pilot 2 stage 0 item 7), shortest first, ties by net name, on F.Cu, In2.Cu, In3.Cu and B.Cu;
        In2.Cu is tried first: the router's layer cost is In2.Cu 1.0, In3.Cu 1.5, F.Cu and B.Cu 3.0 (the router's
        default is 1.0 for every inner and 3.0 for each outer layer).
  rest  every other open edge, in blocks: the regions instances in file order (pilot 2 stage 0 item 4 net membership),
        then nets in no region, shortest first within a block, ties by net name; F.Cu, In2.Cu, In3.Cu and B.Cu. A
        +12V, -12V or AGND cluster with no via or plated hole may take a plane via. Inverting nodes and rail edges left
        open by their classes are routed here with no rung limit and no plan keep-out and are reported apart. After the
        pass, one retry of every connection that ended on "budget", at 1,000,000 expansions, in the same order.
Every clearance adds 0.01 mm: the grid clearance is the routed net's net-class clearance in the project file plus
0.01 mm (Default 0.21, Rails and Ground 0.26), and rails and AGND copper on the board is grown 0.05 mm as pilot 2.
(Fix of 2026-12-01, authorised as a script correctness fix after the class 9 STOP: the first run used 0.21 mm for every
net, so a new rail track could pass an existing signal track at 0.20 mm against the 0.25 mm Rails clearance.) Causes: budget, no channel, no layer,
rule (the -12V In3.Cu fill guard), keep-out, safety stop, exact clearance (JR pilot 5 fix after its 6L class 9 STOP,
manager ruling: every router path is checked exactly against true pad shapes, tracks and vias at the net-class
clearance before it is accepted, s2_exactclr.py; a path that fails is not placed and its connection stays open). No decision reads a clock except the safety stop: when
PRIOR_PROCESS_SEC plus this process's time passes 14,400 s, the connections completed so far are written and the rest
are open with cause "safety stop"; the completed-connection index is recorded. MAX_INDEX replays to a recorded index.
Unvalidated draft tooling.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts.pcbgen import grid_router as GR  # noqa: E402
import s3b_route as B  # noqa: E402
import s2_route as R  # noqa: E402
import s2_exactclr as EX  # noqa: E402
import stack as S  # noqa: E402

BUDGET, RETRY_BUDGET = 200_000, 1_000_000
LINK_BUDGET = 1_000_000   # JR pilot 4 (DS-313): class 7 search budget (ASSUMED)
SAFETY_SEC = 14_400
MARGIN_ADD = 0.01
NECK_W, NECK_CL = 0.15, 0.15   # JR pilot 6: the rule file's neck-down track width and clearance (Default class, inside the areas)


def class_clearance(board_path):
    """Net name -> net-class clearance + 0.01 mm, from the project file beside the board (exact-name patterns)."""
    pro = json.loads(Path(board_path).with_suffix('.kicad_pro').read_text())['net_settings']
    cl = {c['name']: c['clearance'] for c in pro['classes']}
    pat = {x['pattern']: x['netclass'] for x in pro.get('netclass_patterns') or []}
    return lambda net: round(cl[pat.get(net, 'Default')] + MARGIN_ADD, 4), {n: round(cl[c] + MARGIN_ADD, 4) for n, c in pat.items()} | {'Default': round(cl['Default'] + MARGIN_ADD, 4)}
SIGNAL_LAYERS = list(S.SIGNAL_LAYERS)
LINK_COST = dict(S.LINK_COST)


def main(cls, dump_p, st0_p, prop_p, rec_p, prior, max_index=None):
    prior = float(prior)
    max_index = int(max_index) if max_index not in (None, '', 'none') else None
    dump = json.loads(Path(dump_p).read_text())
    clr, clr_table = class_clearance(ROOT / dump['board'])
    EX.install(GR, EX.net_clearance_nm(Path(ROOT / dump['board']).with_suffix('.kicad_pro')), cls, Path(dump_p).parent / 'padshapes.json')
    st0 = json.loads(Path(st0_p).read_text())
    i7 = st0['item7_critical_nets']
    link = {n['net'] for n in i7['link_nets']['nets']}
    m3 = {n['net'] for n in i7['jack_pot_nets_M3']['nets']}
    block_of = st0['item4_regions']['net_block']
    m2n = {s_['net'] for s_ in i7['inverting_nodes_M2']['pad_sets']}
    distn = {'+5V', '+12V', '-12V', 'AGND'} | {n['net'] for n in i7['rails']['local_reference_nets']['nets']}
    left_of = lambda n: 'M2' if n in m2n else ('distribution' if n in distn else ('link' if n in link else ('M3' if n in m3 else None)))
    inst = [r['instance'] for r in st0['item4_regions']['instances_in_file_order']]
    dump['_by'] = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
                   **{v['uuid']: ('via', v) for v in dump['vias']}}
    if os.environ.get('JR7_CLUSTERS'):
        # JR pilot 7 branch B (DS-331): class 9 on the refilled basis: islands are the clusters of the complete native
        # ratsnest after an in-memory refill (s6b_clusters.py of the same board), planes and fills counted as joined
        cl = json.loads(Path(os.environ['JR7_CLUSTERS']).read_text())
        assert cl['board_sha256'] == dump['board_sha256'], 'clusters and dump of different boards'
        dump['islands'] = {n: gs for n, cs in cl['clusters'].items()
                           for gs in [[g for g in ([u for u in c_['uuids'] if u in dump['_by']] for c_ in cs) if g]] if len(gs) > 1}
    if S.STACK == '6l' and cls in ('m12', 'rest'):
        # JR pilot 4 branch 6L: the In3.Cu fill is no connection; -12V islands by copper contact only
        dump['islands'] = R.recompute_islands(dump, '-12V')
    if cls == 'm12':
        assert S.STACK == '6l'
        # class 8 plan rule: -12V tracks keep clear of inverting-node copper outside the rail pads' own area grown 0.25 mm
        R.add_plan_keepouts(dump, [n_['g'] for n_ in R.node_copper(dump, st0)], 'inverting-node copper', R.RAILS + ('AGND',))
    nets = sorted(dump['islands'])
    sel = [n for n in nets if n in link] if cls == 'link' else (['-12V'] if '-12V' in nets else []) if cls == 'm12' else nets
    conns = [e for n in sel for e in B.mst(dump, n)]
    if cls == 'rest':
        rank = {b: k for k, b in enumerate(inst)}
        key = lambda e: (rank.get(block_of.get(e[1]), len(inst)), e[0], e[1], e[2], e[3])
    else:
        key = lambda e: (e[0], e[1], e[2], e[3])
    conns.sort(key=key)
    allowed = SIGNAL_LAYERS
    lcost = [LINK_COST[l] for l in dump['layers']] if cls == 'link' else None
    keep = {l: [k for k in dump['keepouts'] if k['tracks'] and l in k['layers']] for l in allowed}
    groups = {n: [list(g) for g in dump['islands'][n]] for n in sel}
    parent = {n: list(range(len(groups[n]))) for n in sel}

    def find(n, i):
        while parent[n][i] != i:
            parent[n][i] = parent[n][parent[n][i]]
            i = parent[n][i]
        return i
    members = {n: {i: set(g) for i, g in enumerate(groups[n])} for n in sel}
    rows = []
    t0 = time.process_time()
    state = {'stopped': None, 'index': 0}

    def attempt(idx, d, net, i, j, budget, tag, neck=False):
        ri, rj = find(net, i), find(net, j)
        if ri == rj:
            return {'ok': True, 'how': 'already joined', 'expansions': 0}
        ga, gb = sorted(members[net][ri]), sorted(members[net][rj])
        w, vd = B.width_via(net)
        la, lb = B.layers_of(dump, ga) & set(allowed), B.layers_of(dump, gb) & set(allowed)
        out = {'ends': [sorted(f"{dump['_by'][u][1]['ref']}.{dump['_by'][u][1]['pad']}" for u in g if dump['_by'][u][0] == 'pad')[:4] for g in (ga, gb)]}
        plane = B.PLANES.get(net)
        a_xy, b_xy = B.anchors(dump, ga), B.anchors(dump, gb)
        pts = a_xy + b_xy
        bx = (min(p[0] for p in pts) - B.MARGIN_MM, min(p[1] for p in pts) - B.MARGIN_MM, max(p[0] for p in pts) + B.MARGIN_MM, max(p[1] for p in pts) + B.MARGIN_MM)
        if (not la or not lb) and not (plane and cls == 'rest' and (la or lb)):
            out.update({'ok': False, 'cause': 'no layer', 'expansions': 0})
            return out
        diag = []
        sub = dict(dump)
        sub['islands'] = {net: [ga, gb]}
        planes = None
        if plane and cls == 'rest':
            hasv = lambda g: any(dump['_by'][u][0] == 'via' or (dump['_by'][u][0] == 'pad' and dump['_by'][u][1]['drill']) for u in g)
            if hasv(ga) or hasv(gb):
                lone = gb if hasv(ga) else ga
                if not hasv(lone):
                    sub['islands'] = {net: [lone]}
                    planes = {net: plane}
        res, _ = GR.route(sub, nets=[net], clearance=clr(net), rail_nets=[net] if w > 0.2 else [], rail_width=w, signal_width=w,
                          via_diameter=vd, signal_via_diameter=vd, via_drill=B.via_drill(vd), hole_clearance=0.26, edge_clearance=0.51,
                          max_expansions=budget, plane_max_expansions=budget, allowed_layers=allowed, planes=planes, grow=B.GROW,
                          window_mm=8.0, plane_window_mm=3.0, log=lambda m: None, diagnostics=diag, bounds_mm=bx, layer_cost=lcost,
                          fill_guards=S.FILL_GUARD if net != '-12V' else None,
                          **({'neck_width': NECK_W, 'neck_clearance': round(NECK_CL + MARGIN_ADD, 4)} if neck else {}))
        exp = sum(a.get('expanded', 0) for e in diag for a in e.get('attempts', []))
        good = [x for x in res if x['path']]
        if not good or len(good) != len(res):
            reason = diag[-1]['reason'] if diag else 'unknown'
            cause = EX.REASON if any(x.get('exact_clearance_rejected') for x in res) else B.CAUSE.get(reason, 'no channel')
            if cause == 'no channel' and all(any(B.GR_inside(k, xy) for k in keep[l] for xy in a_xy[:1]) for l in allowed):
                cause = 'keep-out'
            out.update({'ok': False, 'cause': cause, 'router_reason': reason, 'expansions': exp})
            return out
        cr, _ = GR.copper_rows(good, B.BOARD_ID, tag, via_diameter=vd, via_drill=B.via_drill(vd))
        rows.extend(cr)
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
        out['copper_uuids'] = [c['uuid'] for c in cr]
        if neck:
            out['neck_down'] = True
            out['length_at_0_15_mm'] = round(sum(math.dist(c['start_nm'], c['end_nm']) for c in cr
                                                  if c['kind'] == 'segment' and c['width_nm'] == round(NECK_W * 1e6)) / 1e6, 4)
        parent[net][ri] = rj
        members[net][rj] |= members[net][ri] | new
        out.update({'ok': True, 'expansions': exp, 'segments': sum(c['kind'] == 'segment' for c in cr), 'vias': sum(c['kind'] == 'via' for c in cr),
                    'how': 'plane via' if planes else 'link'})
        return out

    def run(seq, budget, label, base_idx=0):
        recs = []
        for n_, (d, net, i, j) in enumerate(seq):
            idx = base_idx + n_
            blk = (block_of.get(net) or 'no region') if cls == 'rest' else None
            r = {'index': idx, 'net': net, 'length_mm': d, 'pass': label, **({'block': blk} if blk else {}),
                 **({'left_by_class': left_of(net)} if left_of(net) and cls == 'rest' else {})}
            if max_index is not None and idx >= max_index:
                r.update({'ok': False, 'cause': 'replay index reached'})
                recs.append(r)
                continue
            if state['stopped'] is not None or prior + time.process_time() - t0 > SAFETY_SEC:
                if state['stopped'] is None:
                    state['stopped'] = idx
                r.update({'ok': False, 'cause': 'safety stop'})
                recs.append(r)
                continue
            r.update(attempt(idx, d, net, i, j, budget, f'jr-pilot7-b-{cls}:{label}:{idx}'))
            if not r['ok'] and cls in ('link', 'rest') and clr(net) == clr('') and r.get('cause') not in ('no layer', 'safety stop'):
                # JR pilot 6 (DS-317): a Default-class connection that failed under the normal terms is tried again under the
                # rule file's neck-down term (0.15 mm track and gap inside the 44 areas), same budget
                if prior + time.process_time() - t0 <= SAFETY_SEC:
                    n2 = attempt(idx, d, net, i, j, budget, f'jr-pilot7-{cls}-neck:{label}:{idx}', neck=True)
                    r['neck_down_try'] = {k_: n2.get(k_) for k_ in ('ok', 'cause', 'expansions')}
                    if n2['ok']:
                        r.update({k_: v_ for k_, v_ in n2.items()})
                        r['cause'] = None
            if r['ok']:
                state['index'] = idx + 1
            recs.append(r)
        return recs

    first = run(conns, LINK_BUDGET if cls == 'link' else BUDGET, 'first')
    retry_seq = [(x['length_mm'], x['net'], c[2], c[3]) for x, c in zip(first, conns) if not x['ok'] and x.get('cause') == 'budget'] if cls == 'rest' else []
    retry = run(retry_seq, RETRY_BUDGET, 'retry', base_idx=len(conns)) if retry_seq else []
    retried_ok = {(r['net'], r['length_mm']) for r in retry if r['ok']}
    final = []
    k = 0
    for x in first:
        if not x['ok'] and x.get('cause') == 'budget' and cls == 'rest':
            rr = retry[k]
            k += 1
            final.append({**x, 'retry': {kk: rr[kk] for kk in ('ok', 'cause', 'expansions', 'index', 'neck_down_try') if kk in rr}, 'ok': rr['ok'],
                          'cause': rr.get('cause') if not rr['ok'] else None,
                          **{kk: rr[kk] for kk in ('copper_uuids', 'neck_down', 'length_at_0_15_mm', 'segments', 'vias', 'how') if kk in rr}})
        else:
            final.append(x)
    sec = round(time.process_time() - t0, 3)
    for c in rows:
        assert c['kind'] == 'via' or (c['layer'] in allowed and (c['width_nm'] >= 200000 or (c['width_nm'] == round(NECK_W * 1e6) and clr(c['net']) == clr('')))), c
    seen = set()
    for c in rows:
        assert c['uuid'] not in seen
        seen.add(c['uuid'])
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    causes = sorted({x.get('cause') for x in final if not x['ok']}, key=str)
    blocks = []
    if cls == 'rest':
        for b in inst + ['no region']:
            xs = [x for x in final if x.get('block') == b]
            blocks.append({'block': b, 'connections': len(xs), 'completed': sum(x['ok'] for x in xs),
                           'open_by_cause': {c: sum(1 for x in xs if not x['ok'] and x['cause'] == c) for c in causes if any(not x['ok'] and x['cause'] == c for x in xs)}})
    R.drop_plan_keepouts(dump)
    rec = {'class': cls, 'stack': S.STACK, 'order': {'link': 7, 'm12': 8, 'rest': 9}[cls],
           'name': {'link': 'link nets', 'm12': '-12V routed as a net (branch 6L, first part of class 8)', 'rest': 'remainder'}[cls], 'layers': allowed,
           'layer_cost': LINK_COST if cls == 'link' else 'router default (inner 1.0, outer 3.0)', 'clearance_mm': clr_table,
           'budget_expansions': LINK_BUDGET if cls == 'link' else BUDGET, 'retry_budget_expansions': RETRY_BUDGET if cls == 'rest' else None, 'budget': 'ASSUMED',
           'safety_stop_sec': SAFETY_SEC, 'prior_process_sec': prior, 'process_sec': sec,
           'connections': len(final), 'completed': sum(x['ok'] for x in final),
           'open_by_cause': {c: sum(1 for x in final if not x['ok'] and x['cause'] == c) for c in causes},
           'retry': {'tried': len(retry), 'completed': sum(r['ok'] for r in retry)} if cls == 'rest' else None,
           'safety_stop_index': state['stopped'], 'completed_connection_index': state['index'] if state['stopped'] is not None else None,
           'replay_max_index': max_index, 'blocks': blocks,
           'left_by_class': {k_: {'connections': sum(1 for x in final if x.get('left_by_class') == k_), 'completed': sum(1 for x in final if x.get('left_by_class') == k_ and x['ok'])}
                             for k_ in ('M2', 'distribution', 'link', 'M3')} if cls == 'rest' else None,
           'neck_down': {'tried': sum(1 for x in final if 'neck_down_try' in x),
                         'completed': sum(1 for x in final if x.get('neck_down') and x['ok']),
                         'length_at_0_15_mm': round(sum(x.get('length_at_0_15_mm', 0) for x in final if x['ok']), 4)} if cls in ('link', 'rest') else None,
           'segments': sum(c['kind'] == 'segment' for c in rows), 'vias': sum(c['kind'] == 'via' for c in rows),
           'exact_clearance': {'rule': EX.__doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'rejected_paths': len(EX.LOG),
                               'rejections': EX.LOG, 'pads_on_polygon_fallback': EX.FALLBACK},
           'connections_list': final, 'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip()}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k_: rec[k_] for k_ in ('class', 'connections', 'completed', 'open_by_cause', 'retry', 'process_sec', 'safety_stop_index', 'segments', 'vias')}))


if __name__ == '__main__':
    main(*sys.argv[1:8])
