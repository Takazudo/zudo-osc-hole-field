"""JR pilot 6 stage 2b: the swap pass on the board after class 9 (brief Revision 1, DS-317). Host python.

Usage: s2b_swap.py STAGE2_DIR STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json [MAX_TRIAL]

Queue: the open edges of the board after class 9 (the minimum spanning tree edges over each net's islands of dump-9, as
classes 7 and 9), inverting-node edges first (pilot 2 stage 0 item 7, M2 pad sets), then shortest, ties by net name.
Liftable: a whole class 7 or class 9 connection on a Default-class net that completed with copper (its copper_uuids in
rec-7-link.json and rec-9-rest.json). Classes 1 to 6 and 8, the planes and Rails and Ground copper are never lifted.
A connection rerouted by this pass stays liftable under its first name; an edge completed by this pass is not a class 7
or 9 connection and is not liftable (interpretation). A connection is lifted at most twice.
Candidates for an edge: the liftable connections of another net with copper inside the box of the edge's two nearest
anchors grown 5.0 mm (ASSUMED), nearest first (distance from their copper to the edge), ties by connection name, at most
6 (ASSUMED).
Trial: remove the candidate's copper; route the edge under the class 9 terms (s2_netroute.py: the same router call,
clearances, layers, plane via rule, the exact clearance check, budget 200,000 expansions per call, then the neck-down
retry for a Default-class net); if it completes, the lifted net's islands are recomputed by copper contact and every
piece the lift split off is joined again under the same terms (minimum spanning tree edges inside each split island).
The swap is kept only if the edge and every rejoin complete; otherwise the board state is restored exactly (the same
track, via and island lists). One pass; a second pass only if the first kept a swap. Safety stop: 14,400 s of process
time of this script; the trials completed so far are written. No decision reads a clock except the safety stop.
MAX_TRIAL replays to a recorded trial count (added after the record run, for its replay: with MAX_TRIAL the safety stop
is not applied and the pass ends at that count, so a run that the safety stop ended can be replayed exactly). Unvalidated draft tooling.
"""
import json
import math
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
MAX_CANDIDATES = 6   # ASSUMED (brief)
MAX_LIFTS = 2
SAFETY_SEC = 14_400


def seg_len_mm(c):
    return math.dist(c['start_nm'], c['end_nm']) / 1e6


def pt_seg(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def main(sdir, st0_p, prop_p, rec_p, max_trial=None):
    sdir = Path(sdir)
    max_trial = int(max_trial) if max_trial not in (None, '', 'none') else None
    dump = json.loads((sdir / 'dump-9.json').read_text())
    clr, clr_table = NR.class_clearance(ROOT / dump['board'])
    EX.install(GR, EX.net_clearance_nm(Path(ROOT / dump['board']).with_suffix('.kicad_pro')), 'swap', sdir / 'padshapes.json')
    st0 = json.loads(Path(st0_p).read_text())
    m2n = {s_['net'] for s_ in st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets']}
    dump['_by'] = {**{p['uuid']: ('pad', p) for p in dump['pads']}, **{t['uuid']: ('track', t) for t in dump['tracks']},
                   **{v['uuid']: ('via', v) for v in dump['vias']}}
    allowed = NR.SIGNAL_LAYERS
    default = clr('')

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
    state = {'stopped': None, 'trials': 0}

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

    def open_edges():
        es = [e for n in sorted(dump['islands']) for e in B.mst(dump, n)]
        es.sort(key=lambda e: (0 if e[1] in m2n else 1, e[0], e[1], e[2], e[3]))
        return es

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
        queue = [(d, net, list(dump['islands'][net][i]), list(dump['islands'][net][j])) for d, net, i, j in open_edges()]
        for d, net, qa, qb in queue:
            # the edge's ends now: the current islands holding its first-pass items (earlier swaps may have joined them)
            groups = dump['islands'].get(net, [])
            live = {t['uuid'] for t in dump['tracks']} | {v['uuid'] for v in dump['vias']} | {p_['uuid'] for p_ in dump['pads']}
            def holder(q):
                for k_, g in enumerate(groups):
                    if set(g) & (set(q) & live):
                        return k_
                return None
            i, j = holder(qa), holder(qb)
            if i is None or j is None or i == j:
                edges_rec.append({'pass': pno, 'net': net, 'length_mm': d, 'result': 'already joined by an earlier swap' if i == j and i is not None else 'ends changed'})
                continue
            ga, gb = list(groups[i]), list(groups[j])
            ends = [sorted(f"{dump['_by'][u][1]['ref']}.{dump['_by'][u][1]['pad']}" for u in g if dump['_by'][u][0] == 'pad')[:4] for g in (ga, gb)]
            er = {'pass': pno, 'net': net, 'length_mm': d, 'inverting_node': net in m2n, 'ends': ends, 'trials': []}
            edges_rec.append(er)
            a, b = nearest_pair(ga, gb)
            cands, skipped, box = candidates(net, a, b)
            er.update({'box_mm': box, 'candidates': cands, 'skipped_candidates': skipped})
            if not cands:
                er['result'] = 'no candidate'
                continue
            for cn in cands:
                if max_trial is None and (state['stopped'] is not None or time.process_time() - t0 > SAFETY_SEC):
                    state['stopped'] = state['stopped'] if state['stopped'] is not None else state['trials']
                    er['result'] = 'safety stop'
                    return kept
                if max_trial is not None and state['trials'] >= max_trial:
                    state['replay_end'] = True
                    er['result'] = 'replay trial count reached'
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
                e = join(net, ga, gb, f'jr-pilot6-swap:{tno}:edge')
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
                            jr = join(c['net'], pieces[pi], pieces[pj], f'jr-pilot6-swap:{tno}:rejoin:{k_}:{m}')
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
                sw = {'pass': pno, 'trial': tno, 'edge': {'net': net, 'ends': ends, 'length_mm': d, 'inverting_node': net in m2n,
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
                er['result'] = 'no swap kept'
        return kept

    open_before = len(open_edges())
    k1 = one_pass(1)
    k2 = one_pass(2) if k1 and state['stopped'] is None and not state.get('replay_end') else None
    open_after = len(open_edges())
    sec = round(time.process_time() - t0, 3)
    for c in rows:
        assert c['kind'] == 'via' or (c['layer'] in allowed and (c['width_nm'] >= 200000 or (c['width_nm'] == round(NR.NECK_W * 1e6) and clr(c['net']) == default))), c
    assert len({c['uuid'] for c in rows}) == len(rows)
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': sorted(removed), 'copper': rows}, indent=1) + '\n')
    rec = {'class': 'swap', 'stack': S.STACK, 'budget_expansions': BUDGET, 'budget': 'ASSUMED (brief)', 'grow_mm': GROW_MM,
           'max_candidates': MAX_CANDIDATES, 'grow_and_candidates': 'ASSUMED (brief)', 'max_lifts_per_connection': MAX_LIFTS,
           'clearance_mm': clr_table, 'safety_stop_sec': SAFETY_SEC, 'process_sec': sec, 'safety_stop_trial': state['stopped'],
           'replay_max_trial': max_trial, 'trials': state['trials'], 'liftable_connections': len(conns),
           'liftable_by_class': {k: sum(1 for c in conns.values() if c['class'] == k) for k in (7, 9)},
           'passes': {'1': {'swaps_kept': k1}, '2': {'swaps_kept': k2} if k2 is not None else 'not run (pass 1 kept no swap)' if not k1 else 'not run (safety stop)'},
           'open_edges_before': open_before, 'open_edges_after': open_after, 'swaps_kept': len(swaps),
           'removed_items': len(removed), 'segments': sum(c['kind'] == 'segment' for c in rows), 'vias': sum(c['kind'] == 'via' for c in rows),
           'swaps': swaps, 'edges': edges_rec,
           'exact_clearance': {'rejected_paths': len(EX.LOG), 'pads_on_polygon_fallback': EX.FALLBACK},
           'rule': __doc__.split('\n\n', 2)[2].split('Unvalidated')[0].strip()}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: rec[k] for k in ('trials', 'swaps_kept', 'open_edges_before', 'open_edges_after', 'process_sec', 'safety_stop_trial', 'removed_items')}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
