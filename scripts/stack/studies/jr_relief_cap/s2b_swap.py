"""JR pilot 6b: the swap pass on pilot 6's board after class 9 with its queue on the refilled basis (brief Revision 1,
DS-321). Copied from pilot 6's s2b_swap.py (DS-317); only the queue, the candidate limit, the per-edge outcome and the
replay range change. Host python.

Usage: s2b_swap.py STAGE2_DIR STAGE0.json CLUSTERS.json PILOT6_OPEN_EDGES.json OUT_PROPOSAL.json OUT_RECORD.json
       [MAX_EDGES|none] [CHECKPOINT_PROPOSAL.json]

Queue: the open edges of the complete native ratsnest after an in-memory refill, planes and fills counted as joined
(CLUSTERS.json from s6b_clusters.py on the starting board: the same minimum spanning tree edges as pilot 6's stage 3,
with the item UUIDs of each end's cluster). Each edge takes its sort ("no channel" or "no via site") from pilot 6's
open-edges-after-9.json, which it must equal edge for edge (net, length, both ends); a difference is a STOP (exit 3,
before any routing). Order: inverting-node edges first (pilot 2 stage 0 item 7, M2 pad sets), then "no channel"
edges, then "no via site" edges; each group shortest first, ties by net name.
Liftable: a whole class 7 or class 9 connection on a Default-class net that completed with copper (its copper_uuids in
rec-7-link.json and rec-9-rest.json). Classes 1 to 6 and 8, the planes and fills and Rails and Ground copper are never
lifted. A connection rerouted by this pass stays liftable under its first name; an edge completed by this pass is not a
class 7 or 9 connection and is not liftable (pilot 6's interpretation). A connection is lifted at most twice.
Candidates for an edge: the liftable connections of another net with copper inside the box of the edge's two nearest
anchors grown 5.0 mm (ASSUMED), nearest first (distance from their copper to the edge), ties by connection name, at most
8 (ASSUMED).
Trial: remove the candidate's copper; route the edge between its two refilled clusters under the class 9 terms
(s2_netroute.py: the same router call, clearances, layers, plane via rule, the exact clearance check, budget 200,000
expansions per call, then the neck-down retry for a Default-class net); if it completes, the lifted net's islands are
recomputed by copper contact (a Default net has no zone) and every piece the lift split off is joined again under the
same terms. The swap is kept only if the edge and every rejoin complete; otherwise the board state is restored exactly
and the next candidate is tried. A kept edge merges its two clusters. Outcome per queued edge: swap kept, no candidate,
edge never completed (no trial completed the edge), lifted connection could not be rerouted (some trial completed the
edge, none rejoined its lifted connection), already joined (by an earlier swap), safety stop, not reached.
One pass over the queue; a second pass over the queue edges still open if the first kept a swap; no third. Safety stop:
14,400 s of process time of this script; kept swaps stand, the queue index is recorded and the edges not reached are
listed. No decision reads a clock except the safety stop.
MAX_EDGES ends the first pass after that many queue entries, with no safety stop and no second pass (the replay of the
first queued edges). CHECKPOINT_PROPOSAL is written when the first pass reaches queue entry 50 (the proposal so far), for
that replay. Unvalidated draft tooling.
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
import s2_netroute as NR  # noqa: E402
import stack as S  # noqa: E402

BUDGET = 200_000
GROW_MM = 5.0        # ASSUMED (brief)
MAX_CANDIDATES = 8   # ASSUMED (brief DS-321)
REPLAY_EDGES = 50   # brief: the second run covers the first 50 queued edges when the first took over 3,600 s
MAX_LIFTS = 2
SAFETY_SEC = int(os.environ.get('JRC_SWAP_SAFETY_SEC', '14400'))  # C6: set from the 6 h budget by the runner


def seg_len_mm(c):
    return math.dist(c['start_nm'], c['end_nm']) / 1e6


def pt_seg(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def main(sdir, st0_p, clusters_p, p6_open_p, prop_p, rec_p, max_edges=None, ckpt_p=None):
    sdir = Path(sdir)
    max_edges = int(max_edges) if max_edges not in (None, '', 'none') else None
    dump = json.loads((sdir / 'dump-9.json').read_text())
    # the project file of the work folder (pilot 6 read the one beside dump['board'], a pilot 6 cache path)
    pro_board = sdir.resolve().parent / 'osc-jack-right.kicad_pcb'
    clr, clr_table = NR.class_clearance(pro_board)
    EX.install(GR, EX.net_clearance_nm(pro_board.with_suffix('.kicad_pro')), 'swap', sdir / 'padshapes.json')
    st0 = json.loads(Path(st0_p).read_text())
    m2n = {s_['net'] for s_ in st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets']}
    dump['_by'] = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
                   **{v['uuid']: ('via', v) for v in dump['vias']}}
    allowed = NR.SIGNAL_LAYERS
    default = clr('')

    # the queue on the refilled basis
    cl = json.loads(Path(clusters_p).read_text())
    assert cl['board_sha256'] == dump['board_sha256'], 'clusters and dump of different boards'
    unknown = sorted({u for cs in cl['clusters'].values() for c_ in cs for u in c_['uuids'] if u not in dump['_by']})
    dump['islands'] = {n: [[u for u in c_['uuids'] if u in dump['_by']] for c_ in cs] for n, cs in cl['clusters'].items()}
    p6 = json.loads(Path(p6_open_p).read_text())
    ekey = lambda e: (e['net'], e['length_mm'], e['a']['item'], tuple(e['a']['xy']), e['b']['item'], tuple(e['b']['xy']))
    sort_of = {}
    for e in p6['edges']:
        sort_of.setdefault(ekey(e), []).append(e['sort'])
    mine = [ekey(e) for e in cl['edges']]
    from collections import Counter
    only_here = sorted((Counter(mine) - Counter(ekey(e) for e in p6['edges'])).elements())
    only_p6 = sorted((Counter(ekey(e) for e in p6['edges']) - Counter(mine)).elements())
    rail_planes = {n for n in B.PLANES}
    plane_joined = [ekey(e) for e in cl['edges'] if e['net'] in rail_planes
                    and cl['clusters'][e['net']][e['cluster_a']]['via_or_hole'] and cl['clusters'][e['net']][e['cluster_b']]['via_or_hole']]
    queue_check = {'clusters_board_sha256': cl['board_sha256'], 'refilled_open_edges': len(cl['edges']), 'pilot6_open_edges': len(p6['edges']),
                   'only_here': [list(x) for x in only_here], 'only_in_pilot6': [list(x) for x in only_p6], 'equal': not only_here and not only_p6,
                   'queued_edges_with_both_clusters_on_the_plane': len(plane_joined), 'plane_joined_rows': [list(x) for x in plane_joined],
                   'plane_join_test': 'an edge of AGND, -12V or +12V whose two clusters both hold a via or plated hole (each plane is one area)',
                   'cluster_items_not_in_the_dump': len(unknown)}
    if not queue_check['equal']:
        Path(rec_p).write_text(json.dumps({'class': 'swap', 'queue_check': queue_check, 'status': 'STOP: queue differs from pilot 6'}, indent=1) + '\n')
        print('STOP: queue differs from pilot 6', len(only_here), len(only_p6))
        sys.exit(3)
    rank = {'no channel': 1, 'no via site': 2}
    queue0 = []
    for e in cl['edges']:
        srt = sort_of[ekey(e)][0]
        g = 0 if e['net'] in m2n else rank.get(srt, 3)
        queue0.append({'key': (g, e['length_mm'], e['net'], e['cluster_a'], e['cluster_b']), 'net': e['net'], 'length_mm': e['length_mm'], 'sort': srt,
                       'qa': list(dump['islands'][e['net']][e['cluster_a']]), 'qb': list(dump['islands'][e['net']][e['cluster_b']])})
    queue0.sort(key=lambda q: q['key'])
    for k_, q in enumerate(queue0):
        q['index'] = k_

    # liftable connections
    conns = {}
    for lab, f in (('7', 'rec-7-link.json'), ('9', 'rec-9-rest.json')):
        for x in json.loads((sdir / f).read_text())['connections_list']:
            if x['ok'] and x.get('copper_uuids') and clr(x['net']) == default:
                name = f"class {lab} #{x['index']} {x['net']}"
                cu = list(x['copper_uuids'])
                assert all(u in dump['_by'] for u in cu), name
                conns[name] = {'name': name, 'class': int(lab), 'net': x['net'], 'copper': cu, 'lifts': 0,
                               'neck_down': bool(x.get('neck_down'))}
    t_items = lambda cu: [dump['_by'][u] for u in cu]

    def summary(cu):
        segs = [it for k, it in t_items(cu) if k == 'track']
        return {'length_mm': round(sum(math.dist(t['a'], t['b']) for t in segs) / 1e6, 4),
                'vias': sum(1 for k, _ in t_items(cu) if k == 'via'), 'segments': len(segs)}

    rows, removed = [], set()   # proposal copper (net) and removed board UUIDs
    t0 = time.process_time()
    state = {'stopped': None, 'trials': 0, 'stop_index': None}

    def comps(net):
        isl = R.recompute_islands({'pads': dump['pads'], 'tracks': dump['tracks'], 'vias': dump['vias'], 'layers': dump['layers'],
                                   'islands': {}}, net)
        if net in isl:
            return [list(g) for g in isl[net]]
        return [sorted([p['uuid'] for p in dump['pads'] if p['net'] == net and p['poly']] +
                       [t['uuid'] for t in dump['tracks'] if t['net'] == net] + [v['uuid'] for v in dump['vias'] if v['net'] == net])]

    def route_pair(net, ga, gb, tag, neck):
        w, vd = B.width_via(net)
        la, lb = B.layers_of(dump, ga) & set(allowed), B.layers_of(dump, gb) & set(allowed)
        plane = B.PLANES.get(net)
        if (not la or not lb) and not (plane and (la or lb)):
            return {'ok': False, 'cause': 'no layer', 'expansions': 0}, None
        pts = B.anchors(dump, ga) + B.anchors(dump, gb)
        bx = (min(p[0] for p in pts) - B.MARGIN_MM, min(p[1] for p in pts) - B.MARGIN_MM, max(p[0] for p in pts) + B.MARGIN_MM, max(p[1] for p in pts) + B.MARGIN_MM)
        sub = dict(dump)
        sub['islands'] = {net: [ga, gb]}
        planes = None
        if plane:
            hasv = lambda g: any(dump['_by'][u][0] == 'via' or (dump['_by'][u][0] == 'pad' and dump['_by'][u][1]['drill']) for u in g)
            if hasv(ga) or hasv(gb):
                lone = gb if hasv(ga) else ga
                if not hasv(lone):
                    sub['islands'] = {net: [lone]}
                    planes = {net: plane}
        diag = []
        res, _ = GR.route(sub, nets=[net], clearance=clr(net), rail_nets=[net] if w > 0.2 else [], rail_width=w, signal_width=w,
                          via_diameter=vd, signal_via_diameter=vd, via_drill=0.3, hole_clearance=0.26, edge_clearance=0.51,
                          max_expansions=BUDGET, plane_max_expansions=BUDGET, allowed_layers=allowed, planes=planes, grow=B.GROW,
                          window_mm=8.0, plane_window_mm=3.0, log=lambda m: None, diagnostics=diag, bounds_mm=bx, layer_cost=None,
                          fill_guards=S.FILL_GUARD if net != '-12V' else None,
                          **({'neck_width': NR.NECK_W, 'neck_clearance': round(NR.NECK_CL + NR.MARGIN_ADD, 4)} if neck else {}))
        exp = sum(a.get('expanded', 0) for e in diag for a in e.get('attempts', []))
        good = [x for x in res if x['path']]
        if not good or len(good) != len(res):
            reason = diag[-1]['reason'] if diag else 'unknown'
            cause = EX.REASON if any(x.get('exact_clearance_rejected') for x in res) else B.CAUSE.get(reason, 'no channel')
            return {'ok': False, 'cause': cause, 'expansions': exp}, None
        cr, _ = GR.copper_rows(good, B.BOARD_ID, tag, via_diameter=vd, via_drill=0.3)
        return {'ok': True, 'expansions': exp, 'how': 'plane via' if planes else 'link'}, cr

    def place(cr):
        for c in cr:
            if c['kind'] == 'segment':
                t = {'uuid': c['uuid'], 'net': c['net'], 'a': c['start_nm'], 'b': c['end_nm'], 'width': c['width_nm'], 'layer': c['layer']}
                dump['tracks'].append(t)
                dump['_by'][t['uuid']] = ('track', t)
            else:
                v = {'uuid': c['uuid'], 'net': c['net'], 'xy': c['at_nm'], 'diameter': c['diameter_nm'], 'drill': c['drill_nm']}
                dump['vias'].append(v)
                dump['_by'][v['uuid']] = ('via', v)
        rows.extend(cr)

    def join(net, ga, gb, tag):
        """Class 9 terms: normal, then the neck-down retry for a Default-class net. Places copper on success."""
        r, cr = route_pair(net, ga, gb, tag, False)
        out = {'ok': r['ok'], 'cause': r.get('cause'), 'expansions': r['expansions']}
        if not r['ok'] and clr(net) == default and r.get('cause') != 'no layer':
            r2, cr2 = route_pair(net, ga, gb, tag + ':neck', True)
            out['neck_down_try'] = {'ok': r2['ok'], 'cause': r2.get('cause'), 'expansions': r2['expansions']}
            if r2['ok']:
                r, cr = r2, cr2
                out.update({'ok': True, 'cause': None, 'neck_down': True})
        if out['ok']:
            place(cr)
            out['copper_uuids'] = [c['uuid'] for c in cr]
            out['how'] = r.get('how')
            out['length_at_0_15_mm'] = round(sum(seg_len_mm(c) for c in cr if c['kind'] == 'segment' and c['width_nm'] == round(NR.NECK_W * 1e6)), 4)
        return out

    live_ids = lambda: {t['uuid'] for t in dump['tracks']} | {v['uuid'] for v in dump['vias']} | {p_['uuid'] for p_ in dump['pads']}

    def holders(q):
        groups = dump['islands'].get(q['net'], [])
        live = live_ids()

        def holder(items):
            for k_, g in enumerate(groups):
                if set(g) & (set(items) & live):
                    return k_
            return None
        return groups, holder(q['qa']), holder(q['qb'])

    def still_open():
        out = []
        for q in queue0:
            _, i, j = holders(q)
            if i is not None and j is not None and i != j:
                out.append(q)
        return out

    def nearest_pair(ga, gb):
        A, Bs = B.anchors(dump, ga), B.anchors(dump, gb)
        return min(((a, b) for a in A for b in Bs), key=lambda p: (math.dist(*p), p))

    def candidates(net, a, b):
        g = GROW_MM
        box = (min(a[0], b[0]) - g, min(a[1], b[1]) - g, max(a[0], b[0]) + g, max(a[1], b[1]) + g)
        out, skipped = [], []
        for c in conns.values():
            pts = []
            for k, it in t_items(c['copper']):
                if k == 'track':
                    p, q = (it['a'][0] / 1e6, it['a'][1] / 1e6), (it['b'][0] / 1e6, it['b'][1] / 1e6)
                    if max(p[0], q[0]) < box[0] or min(p[0], q[0]) > box[2] or max(p[1], q[1]) < box[1] or min(p[1], q[1]) > box[3]:
                        continue
                    # distance between segment p-q and segment a-b
                    d = min(pt_seg(p, a, b), pt_seg(q, a, b), pt_seg(a, p, q), pt_seg(b, p, q))
                else:
                    p = (it['xy'][0] / 1e6, it['xy'][1] / 1e6)
                    if not (box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]):
                        continue
                    d = pt_seg(p, a, b)
                pts.append(d)
            if not pts:
                continue
            if c['net'] == net:
                skipped.append({'connection': c['name'], 'why': 'same net as the edge'})
                continue
            if c['lifts'] >= MAX_LIFTS:
                skipped.append({'connection': c['name'], 'why': 'lifted twice'})
                continue
            out.append((round(min(pts), 4), c['name']))
        out.sort()
        return [n for _, n in out[:MAX_CANDIDATES]], skipped, [round(v, 4) for v in box]

    swaps, edges_rec = [], []

    def one_pass(pno):
        kept = 0
        queue = queue0 if pno == 1 else still_open()
        for pos, q in enumerate(queue):
            net, d = q['net'], q['length_mm']
            if pno == 1 and ckpt_p and pos == REPLAY_EDGES and not state.get('ckpt'):
                write_prop(ckpt_p)
                state['ckpt'] = pos
            if pno == 1 and max_edges is not None and pos >= max_edges:
                state['replay_end'] = True
                return kept
            if max_edges is None and (state['stopped'] is not None or time.process_time() - t0 > SAFETY_SEC):
                if state['stopped'] is None:
                    state['stopped'], state['stop_index'] = state['trials'], (pno, pos)
                for q2 in queue[pos:]:
                    edges_rec.append({'pass': pno, 'index': q2['index'], 'net': q2['net'], 'length_mm': q2['length_mm'], 'sort': q2['sort'], 'result': 'not reached'})
                return kept
            # the edge's ends now: the current clusters holding its queued items (earlier swaps may have joined them)
            groups, i, j = holders(q)
            if i is None or j is None or i == j:
                edges_rec.append({'pass': pno, 'index': q['index'], 'net': net, 'length_mm': d, 'sort': q['sort'],
                                  'result': 'already joined by an earlier swap' if i == j and i is not None else 'ends changed'})
                continue
            ga, gb = list(groups[i]), list(groups[j])
            ends = [sorted(f"{dump['_by'][u][1]['ref']}.{dump['_by'][u][1]['pad']}" for u in g if dump['_by'][u][0] == 'pad')[:4] for g in (ga, gb)]
            er = {'pass': pno, 'index': q['index'], 'net': net, 'length_mm': d, 'sort': q['sort'], 'inverting_node': net in m2n, 'ends': ends, 'trials': []}
            edges_rec.append(er)
            a, b = nearest_pair(ga, gb)
            cands, skipped, box = candidates(net, a, b)
            er.update({'box_mm': box, 'candidates': cands, 'skipped_candidates': skipped})
            if not cands:
                er['result'] = 'no candidate'
                continue
            for cn in cands:
                if max_edges is None and (state['stopped'] is not None or time.process_time() - t0 > SAFETY_SEC):
                    if state['stopped'] is None:
                        state['stopped'], state['stop_index'] = state['trials'], (pno, pos)
                    er['result'] = 'safety stop'
                    for q2 in queue[pos + 1:]:
                        edges_rec.append({'pass': pno, 'index': q2['index'], 'net': q2['net'], 'length_mm': q2['length_mm'], 'sort': q2['sort'], 'result': 'not reached'})
                    return kept
                c = conns[cn]
                tno = state['trials']
                state['trials'] += 1
                snap = (list(dump['tracks']), list(dump['vias']), {k: [list(g) for g in v] for k, v in dump['islands'].items()},
                        len(rows), set(removed))
                old = summary(c['copper'])
                before = comps(c['net'])
                gone = set(c['copper'])
                dump['tracks'] = [t for t in dump['tracks'] if t['uuid'] not in gone]
                dump['vias'] = [v for v in dump['vias'] if v['uuid'] not in gone]
                tr = {'trial': tno, 'lifted': cn, 'lifted_net': c['net']}
                e = join(net, ga, gb, f'jr-relief-cap-swap:{tno}:edge')
                tr['edge'] = {k: e.get(k) for k in ('ok', 'cause', 'expansions', 'neck_down_try', 'neck_down')}
                rejoins = []
                ok = e['ok']
                if ok:
                    after = comps(c['net'])
                    # pieces the lift split off: after-islands grouped by the before-island that holds them
                    home = {}
                    for k_, g in enumerate(before):
                        for u in g:
                            home[u] = k_
                    split = {}
                    for g in after:
                        hs = {home[u] for u in g if u in home}
                        assert len(hs) == 1, (cn, hs)
                        split.setdefault(hs.pop(), []).append(g)
                    for k_ in sorted(split):
                        pieces = split[k_]
                        if len(pieces) < 2:
                            continue
                        sub_d = {'islands': {c['net']: pieces}, '_by': dump['_by']}
                        for m, (dd, _, pi, pj) in enumerate(B.mst(sub_d, c['net'])):
                            jr = join(c['net'], pieces[pi], pieces[pj], f'jr-relief-cap-swap:{tno}:rejoin:{k_}:{m}')
                            rejoins.append({'length_mm': dd, **{k: jr.get(k) for k in ('ok', 'cause', 'expansions', 'neck_down_try', 'neck_down', 'copper_uuids', 'length_at_0_15_mm')}})
                            if not jr['ok']:
                                ok = False
                                break
                            # merge the joined pieces for the next tree edge
                            pieces[pj] = pieces[pi] + pieces[pj] + jr['copper_uuids']
                            pieces[pi] = pieces[pj]
                        if not ok:
                            break
                    if ok:
                        ok = len(comps(c['net'])) == len(before)
                        if not ok:
                            tr['note'] = 'rejoin did not restore the island count'
                tr['rejoins'] = [{k: v for k, v in r_.items() if k != 'copper_uuids'} for r_ in rejoins]
                tr['kept'] = ok
                er['trials'].append(tr)
                if not ok:
                    dump['tracks'], dump['vias'], dump['islands'] = snap[0], snap[1], snap[2]
                    del rows[snap[3]:]
                    removed.clear()
                    removed.update(snap[4])
                    continue
                own = {r_['uuid'] for r_ in rows}
                for u in gone:
                    if u in own:
                        rows[:] = [r_ for r_ in rows if r_['uuid'] != u]
                    else:
                        removed.add(u)
                new_cu = [u for r_ in rejoins for u in r_['copper_uuids']]
                c['copper'] = new_cu
                c['lifts'] += 1
                new = summary(new_cu)
                edge_cu = e['copper_uuids']
                # islands: the edge's net merged; the lifted net from copper contact
                gs = [g for k_, g in enumerate(groups) if k_ not in (i, j)] + [ga + gb + edge_cu]
                if len(gs) > 1:
                    dump['islands'][net] = gs
                else:
                    dump['islands'].pop(net, None)
                lg = comps(c['net'])
                if len(lg) > 1:
                    dump['islands'][c['net']] = lg
                else:
                    dump['islands'].pop(c['net'], None)
                rep_ = lambda g: next((u for u in g if dump['_by'][u][0] == 'pad'), g[0])
                sw = {'pass': pno, 'trial': tno, 'edge': {'index': q['index'], 'net': net, 'ends': ends, 'length_mm': d, 'inverting_node': net in m2n,
                                                           'a_uuid': rep_(ga), 'b_uuid': rep_(gb), 'sort': q['sort'],
                                                           'new': {**summary(edge_cu), 'neck_down': bool(e.get('neck_down')),
                                                                   'length_at_0_15_mm': e['length_at_0_15_mm'], 'how': e['how']}},
                      'lifted': {'connection': cn, 'net': c['net'], 'class': c['class'], 'lift_number': c['lifts'], 'old': old,
                                 'new': {**new, 'neck_down': any(r_.get('neck_down') for r_ in rejoins),
                                         'length_at_0_15_mm': round(sum(r_.get('length_at_0_15_mm') or 0 for r_ in rejoins), 4),
                                         'rejoins': len(rejoins)}}}
                swaps.append(sw)
                er['result'] = 'swap kept'
                kept += 1
                break
            else:
                er['result'] = ('lifted connection could not be rerouted' if any(t_['edge']['ok'] for t_ in er['trials'])
                                else 'edge never completed')
        return kept

    def write_prop(path):
        for c in rows:
            assert c['kind'] == 'via' or (c['layer'] in allowed and (c['width_nm'] >= 200000 or (c['width_nm'] == round(NR.NECK_W * 1e6) and clr(c['net']) == default))), c
        assert len({c['uuid'] for c in rows}) == len(rows)
        Path(path).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                          'removed_uuids': sorted(removed), 'copper': rows}, indent=1) + '\n')

    open_before = len(still_open())
    k1 = one_pass(1)
    k2 = one_pass(2) if k1 and state['stopped'] is None and not state.get('replay_end') else None
    open_after = len(still_open())
    sec = round(time.process_time() - t0, 3)
    write_prop(prop_p)
    rec = {'class': 'swap', 'stack': S.STACK, 'budget_expansions': BUDGET, 'budget': 'ASSUMED (brief)', 'grow_mm': GROW_MM,
           'max_candidates': MAX_CANDIDATES, 'grow_and_candidates': 'ASSUMED (brief)', 'max_lifts_per_connection': MAX_LIFTS,
           'clearance_mm': clr_table, 'safety_stop_sec': SAFETY_SEC, 'process_sec': sec, 'safety_stop_trial': state['stopped'],
           'safety_stop_queue_position': state['stop_index'], 'replay_max_edges': max_edges, 'checkpoint_at_queue_entry': state.get('ckpt'),
           'queue_check': queue_check, 'queue': [{k: q[k] for k in ('index', 'net', 'length_mm', 'sort')} | {'inverting_node': q['net'] in m2n} for q in queue0],
           'untried_at_the_safety_stop': sum(1 for e_ in edges_rec if e_.get('result') == 'not reached'),
           'outcomes': {r_: sum(1 for e_ in edges_rec if e_.get('result') == r_) for r_ in sorted({e_.get('result') for e_ in edges_rec}, key=str)},
           'trials': state['trials'], 'liftable_connections': len(conns),
           'liftable_by_class': {k: sum(1 for c in conns.values() if c['class'] == k) for k in (7, 9)},
           'passes': {'1': {'swaps_kept': k1}, '2': {'swaps_kept': k2} if k2 is not None else 'not run (replay range)' if state.get('replay_end')
                      else 'not run (pass 1 kept no swap)' if not k1 else 'not run (safety stop)'},
           'queue_edges_open_before': open_before, 'queue_edges_open_after': open_after, 'swaps_kept': len(swaps),
           'removed_items': len(removed), 'segments': sum(c['kind'] == 'segment' for c in rows), 'vias': sum(c['kind'] == 'via' for c in rows),
           'swaps': swaps, 'edges': edges_rec,
           'exact_clearance': {'rejected_paths': len(EX.LOG), 'pads_on_polygon_fallback': EX.FALLBACK},
           'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip()}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('trials', 'swaps_kept', 'queue_edges_open_before', 'queue_edges_open_after', 'process_sec', 'safety_stop_trial', 'untried_at_the_safety_stop', 'outcomes')}))


if __name__ == '__main__':
    main(*sys.argv[1:9])
