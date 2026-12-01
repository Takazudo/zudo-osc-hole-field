"""JR pilot stage 2 orders 2 to 5: critical nets by a deterministic grid route (brief Revision 3, DS-299). Host python.

Usage: s2_route.py CLASS DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json [PRIOR_RECORDS.json ...]
CLASS is one of m1, rails, m2, m3. DUMP is grid_dump.py of the current stage 2 board.

Each class calls scripts/pcbgen/grid_router.route unchanged (0.1 mm raster, conservative clearances) on a copy of
the dump. A pair job (M1 pair, M3 jack-to-first-part) relabels its own pads, and its own earlier copper, to a pseudo
net "NET#job", so it is routed pad to pad and treats every other copper of the same net as foreign. Routed copper
carries the real net. Signal tracks never use In1.Cu or In4.Cu; no neck-down area exists, so no track is narrower
than the width tried (never under 0.20 mm). Widths are tried widest first; a failed job is retried narrower.
  No rail track (M1 or rails) and no inverting-node (M2) copper cross in plan view on any layer, outside the area of
  the rail pads themselves (grown 0.25 mm; a stacked part on the other face can leave no choice there): routing-only
  keep-outs over the other side's copper enforce it and are dropped before the proposal is written.
  m1     each bypass pair: cap rail pad to IC supply pad on the pair's face (opposite-face pairs: F.Cu and B.Cu with a
         through via), then each pair's own plane via from the cap pad (+12V In4.Cu, -12V In3.Cu)
  rails  every +12V/-12V island without a via or through-hole pad: plane fanout via; +5V and the 16 local reference
         nets: every island joined (+5V at Rails width first, references at 0.20 mm Default width)
  m2     each inverting-node net joined on its pads' face; F.Cu and B.Cu with a via only where pads are on both faces
  m3     each jack net: jack tip pad to the first part's pad (metrics.py M3 row)
Every class first uses the exact short paths of s2_exact.py (single bend, then two-bend detours, exact clearances);
the grid router is the fallback for what they leave, on the same layers and widths.
Unvalidated draft tooling.
"""
import copy
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import grid_router as GR  # noqa: E402
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exact as X  # noqa: E402

BOARD_ID = 'osc-jack-right'
SIGNAL_LAYERS = ['F.Cu', 'In2.Cu', 'In3.Cu', 'B.Cu']
PLANE = {'+12V': 'In4.Cu', '-12V': 'In3.Cu'}
RAILS = ('+12V', '-12V', '+5V')
RAIL_WIDTHS = [0.4, 0.3, 0.25, 0.2]
# Brief Revision 2: a via in the pad only at these LoadWireTerminal_4x4mm pads (load_terminal_transfer, #38; NOT RUN #65).
TP_VIA_IN_PAD = ('TP990013', 'TP990015', 'TP990017')
M2_NEAR_MM, M2_REQUEST_MM = 5.0, 10.0
M2_MARGIN = 0.01   # extra clearance (mm) on every M2 check: see s2_exact.Exact
GROW = {'+12V': 0.05, '-12V': 0.05, '+5V': 0.05, 'AGND': 0.05}
COMMON = dict(res=0.1, via_drill=0.3, hole_clearance=0.25, edge_clearance=0.5, window_mm=8.0, plane_window_mm=3.0,
              max_expansions=2_000_000, plane_max_expansions=300_000)
WIDE = dict(window_mm=30.0, max_expansions=12_000_000, full_board=True)   # last grid try for long single-face nodes


def log_to(lines):
    return lambda m: lines.append(m)


def pads_of(dump):
    by = {}
    for p in dump['pads']:
        by[(p['ref'], p['pad'])] = by.get((p['ref'], p['pad']), []) + [p]
    return by


def pseudo_batch(dump, jobs, layers, width, rail, clearance, via_d, planes=False, log=None, extra=None):
    """jobs: [{'id','net','groups':[[uuid..],..],'own':[copper uuids]}]; returns (results with real nets, failures)."""
    d = copy.deepcopy(dump)
    names = {}
    uu = {}
    for j in jobs:
        pn = f"{j['net']}#{j['id']}"
        names[pn] = j
        for g in j['groups']:
            for u in g:
                uu[u] = pn
        for u in j.get('own', []):
            uu[u] = pn
    for k in ('pads', 'tracks', 'vias'):
        for it in d[k]:
            if it['uuid'] in uu:
                it['net'] = uu[it['uuid']]
    d['islands'] = {pn: [list(g) for g in j['groups']] for pn, j in names.items()}
    kw = dict(COMMON)
    kw.update(extra or {})
    res, _ = GR.route(d, nets=list(names), clearance=clearance, rail_nets=list(names) if rail else [], rail_width=width,
                      signal_width=width, via_diameter=via_d, signal_via_diameter=via_d, allowed_layers=layers,
                      planes={pn: PLANE[j['net']] for pn, j in names.items()} if planes else None,
                      grow=GROW, log=log or (lambda m: None), **kw)
    return res, names


def to_rows(results, names, tag):
    rows, links = GR.copper_rows(results, BOARD_ID, tag)
    for r in rows:
        r['net'] = r['net'].split('#')[0] if '#' in r['net'] else r['net']
    for l in links:
        l['job'] = l['net'].split('#')[1] if '#' in l['net'] else None
        l['net'] = l['net'].split('#')[0] if '#' in l['net'] else l['net']
    return rows, links


def add_rows_to_dump(dump, rows):
    for r in rows:
        if r['kind'] == 'segment':
            dump['tracks'].append({'uuid': r['uuid'], 'net': r['net'], 'a': r['start_nm'], 'b': r['end_nm'], 'width': r['width_nm'], 'layer': r['layer']})
        else:
            dump['vias'].append({'uuid': r['uuid'], 'net': r['net'], 'xy': r['at_nm'], 'diameter': r['diameter_nm'], 'drill': r['drill_nm']})


def staged_pairs(dump, jobs, layer_sets, widths, clearance, via_d, tag, rail, planes=False, logs=None):
    """Route pair jobs widest first; each width retries only the failures. Returns rows, per-job outcome."""
    all_rows, outcome = [], {}
    pending = list(jobs)
    for w in widths:
        if not pending:
            break
        groups = {}
        for j in pending:
            groups.setdefault(tuple(layer_sets(j)), []).append(j)
        nxt = []
        for layers, js in sorted(groups.items()):
            res, names = pseudo_batch(dump, js, list(layers), w, rail, clearance, via_d, planes, log_to(logs) if logs is not None else None)
            ok = {r['net'] for r in res if r['path']}
            bad = {r['net'] for r in res if not r['path']}
            good = [r for r in res if r['net'] not in bad]
            rows, links = to_rows(good, names, f'{tag}:w{w}')
            add_rows_to_dump(dump, rows)
            all_rows += rows
            for l in links:
                o = outcome.setdefault(l['job'], {'width_mm': w, 'copper_uuids': []})
                o['copper_uuids'] += l['copper_uuids']
            for pn, j in names.items():
                if pn in bad or pn not in ok:
                    nxt.append(j)
        pending = nxt
    for j in pending:
        outcome[j['id']] = {'width_mm': None, 'failed': True}
    return all_rows, outcome


def net_batch(dump, nets, layers, width, clearance, via_d, tag, rail_nets=(), planes=None, logs=None, wide=False):
    d = copy.deepcopy(dump)
    kw = dict(COMMON, **(WIDE if wide else {}))
    res, _ = GR.route(d, nets=nets, clearance=clearance, rail_nets=list(rail_nets), rail_width=width, signal_width=width,
                      via_diameter=via_d, signal_via_diameter=via_d, allowed_layers=layers, planes=planes, grow=GROW,
                      log=log_to(logs) if logs is not None else (lambda m: None), **kw)
    good = [r for r in res if r['path']]
    rows, links = to_rows(good, {}, tag)
    add_rows_to_dump(dump, rows)
    fails = [{'net': r['net'], 'island': r['island']} for r in res if not r['path']]
    return rows, links, fails


def face(p):
    return 'B.Cu' if 'B.Cu' in p['layers'] and 'F.Cu' not in p['layers'] else ('F.Cu' if 'F.Cu' in p['layers'] and 'B.Cu' not in p['layers'] else 'TH')


PSEUDO = 'jr-pilot-s2-plan-view'
ALL_CU = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']


def rail_pad_zone(dump):
    """Plan-view area of every rail pad grown by 0.25 mm: a rail track entering its own pad may lie over a part on the
    other face there (stacked placement leaves no choice), so that area is exempt from the crossing rule."""
    from shapely.geometry import Polygon as PG
    from shapely.ops import unary_union as UU
    return UU([PG(p['poly']).buffer(0) for p in dump['pads'] if p['net'] in RAILS and len(p['poly']) >= 3]).buffer(250000)


def add_plan_keepouts(dump, geoms_nm, what):
    """Routing-only keep-outs (tracks, every copper layer) so no rail track and inverting-node copper cross in plan
    view outside the rail pads' own area; removed again before the proposal is written. They never reach the board."""
    from shapely.ops import unary_union as UU
    g = UU(geoms_nm).difference(rail_pad_zone(dump))
    parts = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
    i = 0
    for q in parts:
        if q.geom_type != 'Polygon' or q.is_empty or q.area < 1e8:   # below 0.0001 mm2: a sliver no track could cross
            continue
        dump['keepouts'].append({'name': f'{PSEUDO}:{what}:{i}', 'layers': ALL_CU, 'tracks': True, 'vias': False,
                                 'poly': [[int(round(x)), int(round(y))] for x, y in q.exterior.coords[:-1]]})
        i += 1


def m2_pad_geoms(dump, st0):
    from shapely.geometry import Polygon as PG
    m2n = set(m2_nets(st0))
    return [PG(p['poly']).buffer(0) for p in dump['pads'] if p['net'] in m2n and len(p['poly']) >= 3]


def drop_plan_keepouts(dump):
    dump['keepouts'] = [k for k in dump['keepouts'] if not str(k.get('name', '')).startswith(PSEUDO)]


def m2_nets(st0):
    return sorted({s_['net'] for s_ in st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets']})


def with_uuids(rows, tag):
    for k, r in enumerate(rows):
        if 'uuid' not in r:
            r['uuid'] = stable_uuid(BOARD_ID, tag, f'{k}:' + json.dumps(r, sort_keys=True, separators=(',', ':')))
    return rows


def m1(dump, st0, logs):
    add_plan_keepouts(dump, m2_pad_geoms(dump, st0), 'inverting-node pad')
    try:
        return m1_inner(dump, st0, logs)
    finally:
        drop_plan_keepouts(dump)


def m1_inner(dump, st0, logs):
    """Exact short paths first (s2_exact), the grid router only for what they leave."""
    by = pads_of(dump)
    ex = X.Exact(dump)
    pairs = sorted(st0['item7_critical_nets']['bypass_pairs_M1']['pairs'], key=lambda p: (p['distance_mm'], p['cap'], p['ic']))
    jobs, rows_x, recs = [], [], {}
    for p in pairs:
        cp, ip = by[(p['cap'], p['cap_pad'])][0], by[(p['ic'], p['ic_pad'])][0]
        j = {'id': f"{p['cap']}-{p['ic']}", 'net': p['net'], 'groups': [[cp['uuid']], [ip['uuid']]], 'faces': (face(cp), face(ip)),
             'cap_uuid': cp['uuid'], 'ic_xy': ip['xy'], 'cap': ex.pad_by[(p['cap'], p['cap_pad'])], 'ic': ex.pad_by[(p['ic'], p['ic_pad'])]}
        jobs.append(j)
        rr = []
        r = {'pair': j['id'], 'net': p['net'], 'faces': 'same' if j['faces'][0] == j['faces'][1] else 'opposite'}
        if r['faces'] == 'same':
            w, pts, shape = X.link(ex, j['ic'], j['cap'], j['faces'][0], p['net'], RAIL_WIDTHS, rr)
            j['path'] = pts
            r.update({'link_ok': w is not None, 'link_width_mm': w, 'link_method': f'exact, {shape}' if w else None,
                      'link_length_mm': round(sum(math.dist(a, b) for a, b in zip(pts, pts[1:])), 3) if pts else None})
        else:
            got = None
            for w in RAIL_WIDTHS:
                for vc in X.via_sites(j['ic']['c'], 2.0):
                    if not ex.via_ok(vc, p['net'], 0.7):
                        continue
                    ca = X.candidates(j['ic']['c'], ex.out_axis(j['ic']), vc, (0.0, 0.0), stubs=(0.0, 0.3, 0.6))
                    a = next((c for c in ca if ex.track_ok(c, j['faces'][1], p['net'], w)), None)
                    if a is None:
                        continue
                    cb = X.candidates(j['cap']['c'], ex.out_axis(j['cap']), vc, (0.0, 0.0))
                    b = next((c for c in cb if ex.track_ok(c, j['faces'][0], p['net'], w)), None)
                    if b is None:
                        continue
                    got = (w, vc, a, b)
                    break
                if got:
                    break
            if got:
                w, vc, a, b = got
                ex.place_track(a, j['faces'][1], p['net'], w, rr)
                ex.place_via(vc, p['net'], 0.7, rr)
                ex.place_track(b, j['faces'][0], p['net'], w, rr)
                d = round(math.dist(vc, j['ic']['c']), 4)
                r.update({'link_ok': True, 'link_width_mm': w, 'link_method': 'exact', 'link_vias': 1, 'via_to_supply_pad_mm': [d],
                          'via_within_2mm': d <= 2.0})
            else:
                r.update({'link_ok': False, 'link_width_mm': None, 'link_method': None})
        with_uuids(rr, f"jr-pilot-s2-m1-link:{j['id']}")
        r['link_copper'] = [x['uuid'] for x in rr]
        rows_x += rr
        recs[j['id']] = r
    for j in jobs:
        rr = []
        w, vc, how = X.pad_via(ex, j['cap'], j['faces'][0], j['net'], RAIL_WIDTHS, 0.7, rr, own_path=j.get('path'))
        if vc is None:   # e.g. under the B.Cu via keep-outs: a longer track to the nearest legal site
            w, vc, how = X.pad_via(ex, j['cap'], j['faces'][0], j['net'], RAIL_WIDTHS, 0.7, rr, r_max=6.0)
        with_uuids(rr, f"jr-pilot-s2-m1-via:{j['id']}")
        recs[j['id']].update({'plane_via_ok': vc is not None, 'plane_via_width_mm': w, 'plane_via_method': f'exact, {how}' if vc else None,
                              'plane_via_track_mm': round(math.dist(vc, j['cap']['c']), 3) if vc else None, 'via_copper': [x['uuid'] for x in rr]})
        rows_x += rr
    add_rows_to_dump(dump, rows_x)
    # Grid fallback for whatever the exact candidates left.
    lay = lambda j: [j['faces'][0]] if j['faces'][0] == j['faces'][1] else ['F.Cu', 'B.Cu']
    ga = [j for j in jobs if not recs[j['id']]['link_ok']]
    rows_a, out_a = staged_pairs(dump, ga, lay, RAIL_WIDTHS, 0.25, 0.7, 'jr-pilot-s2-m1-link', True, logs=logs) if ga else ([], {})
    vias = {r['uuid']: r for r in rows_a if r['kind'] == 'via'}
    for j in ga:
        a, r = out_a.get(j['id'], {}), recs[j['id']]
        ok = not a.get('failed', False) and bool(a.get('copper_uuids'))
        r.update({'link_ok': ok, 'link_width_mm': a.get('width_mm'), 'link_method': 'grid' if ok else None, 'link_copper': a.get('copper_uuids', [])})
        if r['faces'] == 'opposite':
            vs = [vias[u] for u in a.get('copper_uuids', []) if u in vias]
            r['link_vias'] = len(vs)
            r['via_to_supply_pad_mm'] = [round(((v['at_nm'][0] - j['ic_xy'][0]) ** 2 + (v['at_nm'][1] - j['ic_xy'][1]) ** 2) ** 0.5 / 1e6, 4) for v in vs]
            r['via_within_2mm'] = bool(vs) and all(x <= 2.0 for x in r['via_to_supply_pad_mm'])
    gb = [{'id': j['id'], 'net': j['net'], 'groups': [[j['cap_uuid']]], 'own': recs[j['id']]['link_copper']} for j in jobs if not recs[j['id']]['plane_via_ok']]
    rows_b, out_b = staged_pairs(dump, gb, lambda j: SIGNAL_LAYERS, RAIL_WIDTHS, 0.25, 0.7, 'jr-pilot-s2-m1-via', True, planes=True, logs=logs) if gb else ([], {})
    for j in gb:
        b, r = out_b.get(j['id'], {}), recs[j['id']]
        ok = not b.get('failed', False) and bool(b.get('copper_uuids'))
        r.update({'plane_via_ok': ok, 'plane_via_width_mm': b.get('width_mm'), 'plane_via_method': 'grid' if ok else None, 'via_copper': b.get('copper_uuids', [])})
    out = [recs[j['id']] for j in jobs]
    return rows_x + rows_a + rows_b, {'pairs': out, 'link_failed': [r['pair'] for r in out if not r['link_ok']],
                                      'via_failed': [r['pair'] for r in out if not r['plane_via_ok']],
                                      'link_widths': {str(w): sum(r['link_width_mm'] == w for r in out) for w in RAIL_WIDTHS + [None]},
                                      'methods': {str(m): sum(r['link_method'] == m for r in out) for m in sorted({r['link_method'] for r in out}, key=str)},
                                      'via_methods': {str(m): sum(r['plane_via_method'] == m for r in out) for m in sorted({r['plane_via_method'] for r in out}, key=str)},
                                      'opposite_face': [r for r in out if r['faces'] == 'opposite']}


def grid_join(dump, nets, layers, widths, clearance, via_d, tag, rail, logs):
    """Grid fallback for nets the exact joins left open; widest first, islands recomputed between widths."""
    rows, rec = [], []
    for w in widths:
        open_nets = [n for n in nets if dump['islands'].get(n)]
        if not open_nets:
            break
        r, l, f = net_batch(dump, open_nets, layers, w, clearance, via_d, f'{tag}:w{w}', rail_nets=open_nets if rail else (), logs=logs)
        rows += r
        rec.append({'width_mm': w, 'nets': len(open_nets), 'links': len(l), 'failed': len(f)})
        for n in open_nets:
            dump['islands'] = recompute_islands(dump, n)
    return rows, rec


def fanout_then_grid(dump, nets, widths, clearance, vd, tag, rail, logs):
    """Last resort for nets still open: a via at every island that has none (a short track from a pad, or a via in a
    fenced pad; never at an FH12 land), then the grid router on the signal layers again."""
    ex = X.Exact(dump)
    vias = {v['uuid'] for v in dump['vias']}
    th = {p['uuid'] for p in dump['pads'] if p['drill'] and not p['npth']}
    rows, fans = [], []
    for n in nets:
        for i, g in enumerate(dump['islands'].get(n, [])):
            if any(u in vias or u in th for u in g):
                continue
            pads = sorted([p for p in ex.pads if p['uuid'] in g and p['g'] is not None and X.face_layers(p) and not X.is_fh12(p['ref'])],
                          key=lambda p: (p['ref'], p['pad']))
            # An FH12 land's island is its escape stub: the via goes from the stub's free end instead.
            lands = [p for p in ex.pads if p['uuid'] in g and X.is_fh12(p['ref'])]
            for t in (t for t in dump['tracks'] if t['uuid'] in g) if lands and not pads else ():
                ends = [(t['a'][0] / 1e6, t['a'][1] / 1e6), (t['b'][0] / 1e6, t['b'][1] / 1e6)]
                free = max(ends, key=lambda e: min(math.dist(e, q['c']) for q in lands))
                other = ends[1] if free == ends[0] else ends[0]
                L = math.dist(free, other) or 1.0
                u = ((free[0] - other[0]) / L, (free[1] - other[1]) / L)
                # stay in the stub's own lane (0.5 mm land pitch): lateral offset 0.25 mm or less, not back over the row
                lane = (lambda f, u: lambda v: abs((v[0] - f[0]) * u[1] - (v[1] - f[1]) * u[0]) <= 0.25 + 1e-9
                        and (v[0] - f[0]) * u[0] + (v[1] - f[1]) * u[1] >= -0.1)(free, u)
                pads.append({'ref': 'stub-end', 'pad': t['uuid'], 'c': free, 'g': None, 'layers': [t['layer']], 'lane': lane})
            rr = []
            for p in pads:
                w, vc, how = X.pad_via(ex, p, X.face_layers(p)[0], n, widths, vd, rr, in_pad_ok=p['g'] is not None and p['ref'] in TP_VIA_IN_PAD, site_filter=p.get('lane'),
                                        step=0.05 if p.get('lane') else 0.1)
                if vc:
                    fans.append({'net': n, 'pad': f"{p['ref']}.{p['pad']}", 'how': how, 'width_mm': w})
                    break
            with_uuids(rr, f'{tag}-fanout:{n}:{i}')
            rows += rr
    add_rows_to_dump(dump, rows)
    for n in nets:
        dump['islands'] = recompute_islands(dump, n)
    g, gr = grid_join(dump, nets, SIGNAL_LAYERS, widths, clearance, vd, f'{tag}-after-fanout', rail, logs)
    return rows + g, {'fanouts': fans, 'grid': gr, 'open': {n: len(dump['islands'][n]) for n in nets if dump['islands'].get(n)}}


def exact_join_nets(dump, nets, widths, vd, tag, layers_of=None):
    ex = X.Exact(dump)
    rows, per = [], {}
    for n in nets:
        rr = []
        links, left = X.join_exact(ex, dump, n, widths, vd, rr)
        with_uuids(rr, f'{tag}:{n}')
        rows += rr
        per[n] = {'links': links, 'islands_left_after_exact': left}
    add_rows_to_dump(dump, rows)
    for n in nets:
        dump['islands'] = recompute_islands(dump, n)
    return rows, per


def rails(dump, st0, logs):
    add_plan_keepouts(dump, m2_pad_geoms(dump, st0), 'inverting-node pad')
    try:
        return rails_inner(dump, st0, logs)
    finally:
        drop_plan_keepouts(dump)


def rails_inner(dump, st0, logs):
    vias = {v['uuid'] for v in dump['vias']}
    th = {p['uuid'] for p in dump['pads'] if p['drill'] and not p['npth']}
    ex = X.Exact(dump)
    rows, rec, jobs, skipped = [], {}, [], 0
    fan = []
    for net in ('+12V', '-12V'):
        for i, g in enumerate(dump['islands'].get(net, [])):
            if any(u in vias or u in th for u in g):
                skipped += 1
                continue
            pads = sorted([p for p in ex.pads if p['uuid'] in g and p['g'] is not None and X.face_layers(p)], key=lambda p: (p['ref'], p['pad']))
            rr, got = [], None
            for p in pads:
                w, vc, how = X.pad_via(ex, p, X.face_layers(p)[0], net, RAIL_WIDTHS, 0.7, rr)
                if vc is None:
                    w, vc, how = X.pad_via(ex, p, X.face_layers(p)[0], net, RAIL_WIDTHS, 0.7, rr, r_max=6.0, in_pad_ok=p['ref'] in TP_VIA_IN_PAD)
                if vc:
                    got = {'island': f'{net}-{i}', 'pad': f"{p['ref']}.{p['pad']}", 'width_mm': w, 'track_mm': round(math.dist(vc, p['c']), 3), 'how': how}
                    break
            with_uuids(rr, f'jr-pilot-s2-rails-plane:{net}-{i}')
            rows += rr
            fan.append(got or {'island': f'{net}-{i}', 'failed': True})
            if not got:
                jobs.append({'id': f'{net}-{i}', 'net': net, 'groups': [list(g)]})
    add_rows_to_dump(dump, rows)
    rg, out = staged_pairs(dump, jobs, lambda j: SIGNAL_LAYERS, RAIL_WIDTHS, 0.25, 0.7, 'jr-pilot-s2-rails-plane', True,
                           planes=True, logs=logs) if jobs else ([], {})
    rows += rg
    for j in jobs:
        f = next(x for x in fan if x['island'] == j['id'])
        if not out.get(j['id'], {}).get('failed') and out.get(j['id'], {}).get('copper_uuids'):
            f.update({'failed': False, 'how': 'grid', 'width_mm': out[j['id']]['width_mm']})
    rec.update({'plane_islands_with_via_already': skipped, 'plane_fanouts': fan,
                'plane_fanout_failures': [f['island'] for f in fan if f.get('failed')]})
    r5, per5 = exact_join_nets(dump, ['+5V'], RAIL_WIDTHS, 0.7, 'jr-pilot-s2-rails-5v')
    g5, gr5 = grid_join(dump, ['+5V'], SIGNAL_LAYERS, RAIL_WIDTHS, 0.25, 0.7, 'jr-pilot-s2-rails-5v-grid', True, logs)
    rows += r5 + g5
    f5, ff5 = fanout_then_grid(dump, ['+5V'], RAIL_WIDTHS, 0.25, 0.7, 'jr-pilot-s2-rails-5v', True, logs) if dump['islands'].get('+5V') else ([], None)
    rows += f5
    rec['plus5v'] = {'exact': per5['+5V'], 'grid': gr5, 'fanout_then_grid': ff5, 'islands_left': len(dump['islands'].get('+5V', [])) or 1}
    refs = [n['net'] for n in st0['item7_critical_nets']['rails']['local_reference_nets']['nets']]
    rr3, per3 = exact_join_nets(dump, refs, [0.2], 0.6, 'jr-pilot-s2-rails-ref')
    # The reference nets run from an FH12 land to a distant part: every island first gets its own via (the FH12 side
    # from its escape stub end), so no reference net's inner route takes another's only via site; then the grid.
    g3, gr3 = [], None
    rows += rr3
    open3 = [n for n in refs if dump['islands'].get(n)]
    f3, ff3 = fanout_then_grid(dump, open3, [0.2], 0.2, 0.6, 'jr-pilot-s2-rails-ref', False, logs) if open3 else ([], None)
    rows += f3
    rec['local_references'] = {'nets': len(refs), 'width_mm': 0.2, 'exact': per3, 'grid': gr3, 'fanout_then_grid': ff3,
                               'open': {n: len(dump['islands'][n]) for n in refs if dump['islands'].get(n)}}
    rec['failed'] = rec['plane_fanout_failures'] + (['+5V'] if dump['islands'].get('+5V') else []) + list(rec['local_references']['open'])
    rec['stacked_pairs'] = stacked_pairs(dump, st0)
    rec['via_in_pad'] = [f for f in fan if f and 'via in the pad' in str(f.get('how'))] + \
        [f for f in (ff5 or {}).get('fanouts', []) + (ff3 or {}).get('fanouts', []) if 'via in the pad' in str(f.get('how'))]
    return rows, rec


def stacked_pairs(dump, st0):
    """Rail pads whose plan area grown by 0.25 mm overlaps an inverting-node pad on the other face: placement requests."""
    from shapely.geometry import Polygon as PG
    m2n = set(m2_nets(st0))
    rp = [(p, PG(p['poly']).buffer(0)) for p in dump['pads'] if p['net'] in RAILS and len(p['poly']) >= 3 and face(p) != 'TH']
    mp = [(p, PG(p['poly']).buffer(0)) for p in dump['pads'] if p['net'] in m2n and len(p['poly']) >= 3 and face(p) != 'TH']
    out = []
    for a, ga in rp:
        z = ga.buffer(250000)
        for b, gb in mp:
            if face(a) != face(b) and z.intersects(gb):
                out.append({'rail_pad': f"{a['ref']}.{a['pad']}", 'rail_net': a['net'], 'rail_face': face(a),
                            'inverting_node_pad': f"{b['ref']}.{b['pad']}", 'node_net': b['net'], 'node_face': face(b),
                            'pads_overlap_in_plan': ga.intersects(gb), 'overlap_mm2_grown': round(z.intersection(gb).area / 1e12, 4),
                            'request': 'placement request: separate the rail pin and the inverting-node pad in plan view'})
    return sorted(out, key=lambda r: (r['rail_pad'], r['inverting_node_pad']))


def recompute_islands(dump, net):
    """Islands of one net by exact copper contact (pads, tracks and vias of the dump); other nets unchanged."""
    from shapely.geometry import LineString, Point, Polygon
    items = []
    for p in dump['pads']:
        if p['net'] == net and p['poly']:
            items.append((p['uuid'], set(p['layers']), Polygon(p['poly']).buffer(0)))
    for t in dump['tracks']:
        if t['net'] == net:
            items.append((t['uuid'], {t['layer']}, LineString([t['a'], t['b']]).buffer(t['width'] / 2)))
    for v in dump['vias']:
        if v['net'] == net:
            items.append((v['uuid'], set(dump['layers']), Point(v['xy']).buffer(v['diameter'] / 2)))
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i][1] & items[j][1] and items[i][2].intersects(items[j][2]):
                parent[find(i)] = find(j)
    groups = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), []).append(it[0])
    out = dict(dump['islands'])
    out[net] = [sorted(g) for g in groups.values()] if len(groups) > 1 else []
    if not out[net]:
        out.pop(net)
    return out


def m2(dump, st0, logs):
    from shapely.geometry import LineString as LS
    add_plan_keepouts(dump, [LS([t['a'], t['b']]).buffer(t['width'] / 2, quad_segs=4) for t in dump['tracks'] if t['net'] in RAILS], 'rail track')
    try:
        return m2_inner(dump, st0, logs)
    finally:
        drop_plan_keepouts(dump)


def ex_add(ex, rows):
    from shapely.geometry import LineString as LS, Point as PT
    for r in rows:
        if r['kind'] == 'segment':
            ex.add(LS([(r['start_nm'][0] / 1e6, r['start_nm'][1] / 1e6), (r['end_nm'][0] / 1e6, r['end_nm'][1] / 1e6)]).buffer(r['width_nm'] / 2e6),
                   r['net'], {r['layer']})
        else:
            c = (r['at_nm'][0] / 1e6, r['at_nm'][1] / 1e6)
            ex.add(PT(c).buffer(r['diameter_nm'] / 2e6), r['net'], set(X.CU), PT(c).buffer(r['drill_nm'] / 2e6))


def island_of(dump, net, uuid):
    for g in dump['islands'].get(net, []):
        if uuid in g:
            return set(g)
    return None   # the net is one island


def joined(dump, net, ua, ub):
    ia = island_of(dump, net, ua)
    return ia is None or ub in ia


def commit(dump, ex, rows, tag, net):
    with_uuids(rows, tag)
    ex_add(ex, rows)
    add_rows_to_dump(dump, rows)
    dump['islands'] = recompute_islands(dump, net)


def path_len(rows):
    return round(sum(math.dist(r['start_nm'], r['end_nm']) / 1e6 for r in rows if r['kind'] == 'segment'), 3)


def via_candidates(ex, pad, layer, net, r_max=3.0, k=12):
    """First k legal via sites near a pad, each with a straight 0.2 mm track from the pad centre on its layer (not placed)."""
    out = []
    for vc in X.via_sites(pad['c'], r_max, 0.1):
        if ex.via_ok(vc, net, 0.6) and ex.track_ok([pad['c'], vc], layer, net, 0.2):
            out.append(vc)
            if len(out) >= k:
                break
    return out


def track_rows(pts, layer, net, w=0.2):
    return [{'kind': 'segment', 'net': net, 'start_nm': [X.nm(a[0]), X.nm(a[1])], 'end_nm': [X.nm(b[0]), X.nm(b[1])], 'width_nm': X.nm(w),
             'layer': layer} for a, b in zip(pts, pts[1:])]


def via_row(c, net):
    return {'kind': 'via', 'net': net, 'at_nm': [X.nm(c[0]), X.nm(c[1])], 'diameter_nm': 600000, 'drill_nm': 300000,
            'layers': ['F.Cu', 'B.Cu'], 'locked': False}


def rung1(dump, ex, net, pad, pin, layer, others, tag, logs):
    rr = []
    for q in [pin] + others:
        w, pts, shape = X.link(ex, pad, q, layer, net, [0.2], rr)
        if w:
            commit(dump, ex, rr, tag, net)
            return {'method': f'exact, {shape}', 'to': f"{q['ref']}.{q['pad']}", 'rows': rr}
    job = {'id': f"{pad['ref']}.{pad['pad']}", 'net': net, 'groups': [[pad['uuid']], [pin['uuid']]]}
    d2 = copy.deepcopy(dump)
    res, names = pseudo_batch(d2, [job], [layer], 0.2, False, 0.2 + M2_MARGIN, 0.6, log=log_to(logs))
    if res and all(r['path'] for r in res):
        rows, _ = to_rows(res, names, f'{tag}:grid')
        if not any(r['kind'] == 'via' for r in rows):
            commit(dump, ex, rows, tag, net)
            return {'method': 'grid, one face', 'to': f"{pin['ref']}.{pin['pad']}", 'rows': rows}
    return None


def rung2(dump, ex, net, pad, pin, tag):
    lp, lq = X.face_layers(pad)[0], X.face_layers(pin)[0]
    for a, la, b, lb in ((pad, lp, pin, lq), (pin, lq, pad, lp)):
        for vc in X.via_sites(a['c'], 2.0):
            if not ex.via_ok(vc, net, 0.6):
                continue
            ca = next((c for c in X.candidates(a['c'], ex.out_axis(a), vc, (0.0, 0.0), stubs=(0.0, 0.3, 0.6)) if ex.track_ok(c, la, net, 0.2)), None)
            if ca is None:
                continue
            cb = next((c for c in X.candidates(b['c'], ex.out_axis(b), vc, (0.0, 0.0)) if ex.track_ok(c, lb, net, 0.2)), None)
            if cb is None:
                continue
            rows = track_rows(ca, la, net) + [via_row(vc, net)] + track_rows(cb, lb, net)
            commit(dump, ex, rows, tag, net)
            return {'method': 'exact, one via', 'via': [round(vc[0], 4), round(vc[1], 4)], 'rows': rows}
    return None


def rung3(dump, ex, net, pad, pin, tag, logs):
    lp, lq = X.face_layers(pad)[0], X.face_layers(pin)[0]
    sa, sb = via_candidates(ex, pad, lp, net), via_candidates(ex, pin, lq, net)
    pairs = sorted(((math.dist(a, b), a, b) for a in sa for b in sb if math.dist(a, b) >= 0.85), key=lambda x: (x[0], x[1], x[2]))[:24]
    for inner in ('In2.Cu', 'In3.Cu'):
        for _, a, b in pairs:
            for gen in (lambda: X.candidates(a, (0.0, 0.0), b, (0.0, 0.0), stubs=(0.0,)), lambda: X.lane_candidates(a, (0.0, 0.0), b, (0.0, 0.0), stubs=(0.0,))):
                c = next((c for c in gen() if ex.track_ok(c, inner, net, 0.2)), None)
                if c:
                    rows = track_rows([pad['c'], a], lp, net) + [via_row(a, net)] + track_rows(c, inner, net) + [via_row(b, net)] + track_rows([b, pin['c']], lq, net)
                    commit(dump, ex, rows, tag, net)
                    return {'method': f'exact, via pair, {inner}', 'inner_layer': inner, 'rows': rows}
    # grid fallback, pad to pin on the pad's face, one inner layer and the pin's face; kept only with at most two vias
    for inner in ('In2.Cu', 'In3.Cu'):
        job = {'id': 'r3', 'net': net, 'groups': [[pad['uuid']], [pin['uuid']]]}
        d2 = copy.deepcopy(dump)
        res, names = pseudo_batch(d2, [job], sorted({lp, inner, lq}), 0.2, False, 0.2 + M2_MARGIN, 0.6, log=log_to(logs),
                                  extra=dict(window_mm=40.0, max_expansions=6_000_000))
        if res and all(r['path'] for r in res):
            g, _ = to_rows(res, names, f'{tag}:grid3:{inner}')
            if sum(r['kind'] == 'via' for r in g) <= 2:
                commit(dump, ex, g, tag, net)
                return {'method': f'grid, pad to pin, {inner}', 'inner_layer': inner, 'rows': g}
    # grid fallback on one inner layer between the nearest via pair
    for inner in ('In2.Cu', 'In3.Cu'):
        for _, a, b in pairs[:4]:
            vr = with_uuids([via_row(a, net), via_row(b, net)], f'{tag}:vp:{inner}:{a}:{b}')
            d2 = copy.deepcopy(dump)
            add_rows_to_dump(d2, vr)
            job = {'id': 'vp', 'net': net, 'groups': [[vr[0]['uuid']], [vr[1]['uuid']]]}
            res, names = pseudo_batch(d2, [job], [inner], 0.2, False, 0.2 + M2_MARGIN, 0.6, log=log_to(logs))
            if res and all(r['path'] for r in res):
                g, _ = to_rows(res, names, f'{tag}:grid:{inner}')
                if any(r['kind'] == 'via' for r in g):
                    continue
                rows = track_rows([pad['c'], a], lp, net) + vr + g + track_rows([b, pin['c']], lq, net)
                commit(dump, ex, rows, tag, net)
                return {'method': f'grid, via pair, {inner}', 'inner_layer': inner, 'rows': rows}
    return None


def m2_inner(dump, st0, logs):
    """Brief Revision 2 term, per pad: distance is plan distance from pad centre to the inverting-input pin centre.
    Rung 1: within 5.0 mm on the pin's face, joined on that face with no via. Rung 2: within 5.0 mm on the opposite face,
    one via. Rung 3: beyond 5.0 mm, or a near pad with no path under rung 1 or 2: one via pair with the inner track on
    In2.Cu or In3.Cu. Exact candidates first, the grid router (one layer) as fallback. Pads nearest first."""
    ex = X.Exact(dump, margin=M2_MARGIN)
    sets = sorted(st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets'], key=lambda s: (s['amp'], s['pin']))
    rows, nodes = [], []
    for s in sets:
        net = s['net']
        pin = ex.pad_by[(s['amp'], s['pin'])]
        pf = X.face_layers(pin)[0]
        pads = sorted(((round(math.dist(ex.pad_by[(q['ref'], q['pad'])]['c'], pin['c']), 4), q['ref'], q['pad']) for q in s['pads']))
        per = []
        for d, ref, pn in pads:
            pad = ex.pad_by[(ref, pn)]
            faces = X.face_layers(pad)
            same = pf in faces
            r = {'pad': f'{ref}.{pn}', 'distance_mm': d, 'face': 'TH' if len(faces) == 2 else faces[0][0], 'pin_face': pf[0]}
            tag = f'jr-pilot2-s2-m2:{s["amp"]}.{s["pin"]}:{ref}.{pn}'
            if joined(dump, net, pad['uuid'], pin['uuid']):
                r.update({'rung': 0, 'method': 'already joined to the pin', 'length_mm': 0.0, 'vias': 0})
                per.append(r)
                continue
            got, why = None, None
            if d <= M2_NEAR_MM and same:
                others = [ex.pad_by[(q['ref'], q['pad'])] for q in s['pads'] if (q['ref'], q['pad']) != (ref, pn)
                          and pf in X.face_layers(ex.pad_by[(q['ref'], q['pad'])]) and joined(dump, net, ex.pad_by[(q['ref'], q['pad'])]['uuid'], pin['uuid'])]
                others.sort(key=lambda q: (math.dist(q['c'], pad['c']), q['ref'], q['pad']))
                got = rung1(dump, ex, net, pad, pin, pf, others[:4], tag, logs)
                r['rung'] = 1
                why = 'no path on the pin face under rung 1'
            elif d <= M2_NEAR_MM:
                got = rung2(dump, ex, net, pad, pin, tag)
                r['rung'] = 2
                why = 'no path with one via under rung 2'
            if got is None:
                r['rung3_reason'] = 'beyond 5.0 mm' if d > M2_NEAR_MM else why
                got = rung3(dump, ex, net, pad, pin, tag, logs)
                r['rung'] = 3
            if got is None:
                r.update({'ok': False})
            else:
                rows += got['rows']
                r.update({'ok': True, 'method': got['method'], 'length_mm': path_len(got['rows']), 'vias': sum(x['kind'] == 'via' for x in got['rows']),
                          'copper': [x['uuid'] for x in got['rows']]})
            per.append(r)
        done = not dump['islands'].get(net)
        nodes.append({'net': net, 'source_net': s['source_net'], 'amp_pin': f"{s['amp']}.{s['pin']}", 'pin_face': pf[0], 'complete': done,
                      'pads': per, 'farthest_pad_mm': max((x['distance_mm'] for x in per), default=0.0)})
    rec = {'term': m2_inner.__doc__.replace('\n', ' '), 'nodes': nodes,
           'rung_counts': {str(k): sum(1 for n in nodes for x in n['pads'] if x.get('rung') == k) for k in (0, 1, 2, 3)},
           'placement_requests': [{'net': n['net'], 'amp_pin': n['amp_pin'], 'pads_over_10mm': [{'pad': x['pad'], 'distance_mm': x['distance_mm'], 'face': x['face']}
                                                                                                 for x in n['pads'] if x['distance_mm'] > M2_REQUEST_MM]}
                                  for n in nodes if any(x['distance_mm'] > M2_REQUEST_MM for x in n['pads'])],
           'failed': [n['net'] for n in nodes if not n['complete']],
           'stop_list': [{'net': n['net'], 'amp_pin': n['amp_pin'], 'pads': [{'pad': x['pad'], 'distance_mm': x['distance_mm'], 'face': x['face']} for x in n['pads']]}
                         for n in nodes if not n['complete']]}
    return rows, rec


def m3(dump, st0, logs):
    by = pads_of(dump)
    ex = X.Exact(dump)
    m3n = st0['item7_critical_nets']['jack_pot_nets_M3']['nets']
    metrics = json.loads((ROOT / st0['metrics_path']).read_text())
    rows_m = {r['net']: r for r in metrics['M3']['parts'] if r['met']}
    jobs, rows, recs = [], [], []
    for n in m3n:
        r = rows_m[n['net']]
        jp, pp = ex.pad_by[(r['jack'], r['jack_pin'])], ex.pad_by[(r['ref'], r['pad'])]
        jid = f"{r['jack']}-{r['ref']}"
        rr, got = [], None
        for layer in [l for l in X.face_layers(jp) if l in X.face_layers(pp)]:
            w, pts, shape = X.link(ex, jp, pp, layer, n['net'], [0.2], rr)
            if w:
                got = {'job': jid, 'net': n['net'], 'method': f'exact, {shape}', 'layer': layer, 'width_mm': w,
                       'length_mm': round(sum(math.dist(a, b) for a, b in zip(pts, pts[1:])), 3)}
                break
        with_uuids(rr, f'jr-pilot-s2-m3:{jid}')
        rows += rr
        if got is None:
            jobs.append({'id': jid, 'net': n['net'], 'groups': [[jp['uuid']], [pp['uuid']]]})
            got = {'job': jid, 'net': n['net'], 'method': None}
        recs.append(got)
    add_rows_to_dump(dump, rows)
    rg, out = staged_pairs(dump, jobs, lambda j: SIGNAL_LAYERS, [0.2], 0.2, 0.6, 'jr-pilot-s2-m3', False, logs=logs) if jobs else ([], {})
    rows += rg
    for j in jobs:
        g = next(x for x in recs if x['job'] == j['id'])
        if not out.get(j['id'], {}).get('failed') and out.get(j['id'], {}).get('copper_uuids'):
            g.update({'method': 'grid', 'width_mm': 0.2})
    return rows, {'jobs': recs, 'failed': [x['job'] for x in recs if not x['method']]}


def main(cls, dump_p, st0_p, prop_p, rec_p):
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    logs = []
    rows, rec = {'m1': m1, 'rails': rails, 'm2': m2, 'm3': m3}[cls](dump, st0, logs)
    seen = set()
    for r in rows:
        assert r['uuid'] not in seen
        seen.add(r['uuid'])
        if r['kind'] == 'segment':
            assert r['layer'] not in ('In1.Cu', 'In4.Cu') and r['width_nm'] >= 200000, r
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    rec = {'class': cls, 'segments': sum(r['kind'] == 'segment' for r in rows), 'vias': sum(r['kind'] == 'via' for r in rows),
           'router': 'scripts/pcbgen/grid_router.route, unchanged', 'params': {**COMMON, 'grow': GROW, 'signal_layers': SIGNAL_LAYERS},
           **rec, 'log_tail': [l for l in logs if l.startswith('NOPATH')][:200]}
    Path(rec_p).write_text(json.dumps(rec, indent=1) + '\n')
    print(cls, 'segments', rec['segments'], 'vias', rec['vias'],
          {k: (len(v) if isinstance(v, list) else v) for k, v in rec.items() if k in ('link_failed', 'via_failed', 'failed', 'plane_fanout_failures')})


if __name__ == '__main__':
    main(*sys.argv[1:6])
