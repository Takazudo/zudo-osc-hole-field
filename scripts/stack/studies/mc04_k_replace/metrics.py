"""Checks C1, C3, C4, C6 (M1, M2), C7 and the C8 figures on the candidate K, from native extracts.

Usage: metrics.py BEFORE.json AFTER.json AREA_PLAN.json META.json OUT.json
"""
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

from shapely.geometry import Polygon, box

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import k_rows as K  # noqa: E402

RAILS = ('+12V', '-12V', '+5V')
GND = 'AGND'


def world(f):
    x, y = f['xy'][0] - K.TX, f['xy'][1] - K.TY
    a = f['angle']
    bb = K.rbbox(f['courtyard'], a) if f['courtyard'] else None
    pads = []
    for p in f['pads']:
        dx, dy = K.rot(p['xy'][0], p['xy'][1], a)
        pads.append((p['num'], p['net'], (x + dx, y + dy)))
    return ([x + bb[0], y + bb[1], x + bb[2], y + bb[3]] if bb else None), pads


def parse_net(path):
    """KiCad 10 netlist export (multi-line s-expressions): component refs and {ref: {pin: net name}}."""
    s = Path(path).read_text()
    comps = re.findall(r'\(comp\s+\(ref\s+"([^"]+)"\)', s)
    nodes = defaultdict(dict)
    start = s.find('(nets')
    for chunk in re.split(r'\n\s*\(net\s*\n', s[start:])[1:]:
        m = re.search(r'\(name\s+"([^"]*)"\)', chunk)
        for r, pin in re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', chunk):
            nodes[r][pin] = m.group(1)
    return comps, nodes


def partition_diff(board_fps, nodes, skip):
    """Connectivity parity by partition: pads grouped by board net vs by netlist net, names ignored
    (the board carries hashed net names). Returns pads whose group differs."""
    bnet, snet = {}, {}
    for f in board_fps:
        r = f['ref']
        if r.startswith('MH_') or r in skip:
            continue
        for p in f['pads']:
            if p['num'] and p['num'] in nodes.get(r, {}):
                bnet[(r, p['num'])] = p['net']
                snet[(r, p['num'])] = nodes[r][p['num']]
    fwd, back = defaultdict(set), defaultdict(set)
    for k in bnet:
        fwd[bnet[k]].add(snet[k])
        back[snet[k]].add(bnet[k])
    bad = [k for k in bnet if len(fwd[bnet[k]]) > 1 or len(back[snet[k]]) > 1 or not bnet[k]]
    unrouted = [k for k in nodes_pads(nodes, skip) if k not in bnet]
    return len(bnet), bad, unrouted


def nodes_pads(nodes, skip):
    return [(r, p) for r, d in nodes.items() if r not in skip for p in d]


def mst(points):
    n = len(points)
    if n < 2:
        return 0.0
    inn = [False] * n
    d = [math.inf] * n
    d[0] = 0.0
    tot = 0.0
    for _ in range(n):
        i = min((j for j in range(n) if not inn[j]), key=lambda j: d[j])
        inn[i] = True
        tot += d[i]
        xi, yi = points[i]
        for j in range(n):
            if not inn[j]:
                dd = math.hypot(points[j][0] - xi, points[j][1] - yi)
                if dd < d[j]:
                    d[j] = dd
    return tot


def ratsnest(fps, skip):
    nets = defaultdict(list)
    for f in fps:
        if f['ref'] in skip or f['ref'].startswith('MH_'):
            continue
        _, pads = world(f)
        for _, net, xy in pads:
            if net and not net.startswith('unconnected-'):
                nets[net].append(xy)
    out = {'signals_mm': 0.0, 'AGND_mm': 0.0, 'rails_mm': {r: 0.0 for r in RAILS}, 'signal_nets': 0}
    for net, pts in nets.items():
        L = mst(pts) if len(pts) < 2500 else 0.0
        if net == GND:
            out['AGND_mm'] = round(L, 1)
        elif net in RAILS:
            out['rails_mm'][net] = round(L, 1)
        else:
            out['signals_mm'] += L
            out['signal_nets'] += 1
    out['signals_mm'] = round(out['signals_mm'], 1)
    return out


def main(before_p, after_p, plan_p, meta_p, out_p):
    before = json.loads(Path(before_p).read_text())
    after = json.loads(Path(after_p).read_text())
    plan = json.loads(Path(plan_p).read_text())
    meta = json.loads(Path(meta_p).read_text())
    A = {f['ref']: f for f in after['footprints']}
    Bf = {f['ref']: f for f in before['footprints']}
    headers = {r for r, f in Bf.items() if f['fpid'].split(':')[-1].startswith('JST_GH')}
    service = {r for r in Bf if r.startswith('MH_K-SERVICE')}
    kpoly = Polygon(K.OUTLINE)
    cut = box(*K.CUT)
    res = {}
    # C1
    comps, nodes = parse_net(ROOT / 'schematic/boards/osc-core.net')
    expected = [c for c in comps if c not in headers]
    missing = [c for c in expected if c not in A]
    dup = [r for r in A if list(f['ref'] for f in after['footprints']).count(r) > 1] if len(A) != len(after['footprints']) else []
    outside = []
    W = {}
    for r, f in A.items():
        if r.startswith('MH_'):
            continue
        bb, pads = world(f)
        W[r] = (bb, pads, f['back'])
        g = box(*bb)
        if not kpoly.buffer(-K.EDGE + 1e-6, join_style=2).contains(g) or g.intersects(cut):
            outside.append(r)
    res['C1'] = {'expected_components': len(expected), 'on_board': sum(1 for c in expected if c in A), 'missing': missing,
                 'duplicates': dup, 'outside_outline_or_in_cut_out': outside,
                 'dropped_headers': sorted(headers), 'dropped_K_SERVICE_holes': sorted(service),
                 'extra_on_board': sorted(r for r in A if r not in comps and not r.startswith('MH_K-SUP')),
                 'pass': not missing and not dup and not outside}
    # C3
    hits = []
    for face in 'FB':
        for kind, rid, rb in plan['reservations'][face]:
            if kind == 'K_connector strip (channel)':
                continue
            g = box(*rb) if not kind.startswith('fixing') else box(*rb).centroid.buffer((rb[2] - rb[0]) / 2)
            for r, (bb, pads, back) in W.items():
                if (face == 'B') != back:
                    continue
                if box(*bb).intersects(g) and box(*bb).intersection(g).area > 1e-6:
                    hits.append({'ref': r, 'face': face, 'kind': kind, 'id': rid})
    by_design = [h for h in hits if h['kind'] == 'fixing keep-out' and h['id'].startswith('POWER-') and A[h['ref']]['fpid'].split(':')[-1].startswith('LoadWireTerminal')]
    strip_hits = []
    for kind, rid, rb in plan['reservations']['B']:
        if kind == 'K_connector strip (channel)':
            for r, (bb, pads, back) in W.items():
                if back and box(*bb).intersection(box(*rb)).area > 1e-6:
                    strip_hits.append({'ref': r, 'id': rid})
    other = [h for h in hits if h not in by_design]
    res['C3'] = {'hits': other, 'load_wire_terminals_at_their_own_power_post': by_design,
                 'k_connector_strip_entries': strip_hits, 'in_cut_out': [r for r in outside if box(*W[r][0]).intersects(cut)],
                 'pass': not other and not [r for r in outside if box(*W[r][0]).intersects(cut)]}
    # C4 parity (connectivity partition, names ignored)
    skip = set(headers)
    n_after, bad_after, miss_after = partition_diff(after['footprints'], nodes, skip)
    n_before, bad_before, miss_before = partition_diff(before['footprints'], nodes, skip)
    res['C4'] = {'netlist_components': len(comps), 'component_differences': sorted(set(comps) - set(A)),
                 'only_dropped_headers': sorted(set(comps) - set(A)) == sorted(headers),
                 'pads_compared': n_after, 'pad_partition_differences': [list(k) for k in bad_after[:50]],
                 'pad_partition_difference_count': len(bad_after), 'netlist_pads_absent_on_board': len(miss_after),
                 'todays_board': {'pads_compared': n_before, 'differences': len(bad_before), 'absent': len(miss_before)},
                 'rule': 'each board net maps to exactly one netlist net and back, over every pad of every non-header part',
                 'pass': sorted(set(comps) - set(A)) == sorted(headers) and not bad_after and not miss_after}
    # C6
    pads_of = {r: {n: (net, xy) for n, net, xy in W[r][1]} for r in W}
    m1 = []
    for cap, ic in meta['dec'].items():
        if cap not in W or ic not in W:
            continue
        cn = {net: xy for n, (net, xy) in pads_of[cap].items() if net and net != GND}
        best = None
        for net, xy in cn.items():
            for n, (inet, ixy) in pads_of[ic].items():
                if inet == net:
                    d = math.hypot(xy[0] - ixy[0], xy[1] - ixy[1])
                    if best is None or d < best[0]:
                        best = (d, net, n)
        same = W[cap][2] == W[ic][2]
        if best is None:
            m1.append({'cap': cap, 'ic': ic, 'met': False, 'reason': 'no shared supply net'})
        else:
            m1.append({'cap': cap, 'ic': ic, 'net': best[1], 'ic_pad': best[2], 'distance_mm': round(best[0], 3),
                       'same_face': same, 'met': best[0] <= 3.0 and same})
    m2 = []
    for amp, pins in meta['inv_pins'].items():
        if amp not in W:
            continue
        for ip in pins:
            net, ixy = pads_of[amp][ip]
            for r, pd in pads_of.items():
                if r == amp:
                    continue
                for n, (pn, xy) in pd.items():
                    if pn == net:
                        d = math.hypot(xy[0] - ixy[0], xy[1] - ixy[1])
                        same = W[r][2] == W[amp][2]
                        m2.append({'amp': amp, 'pin': ip, 'part': r, 'pad': n, 'distance_mm': round(d, 3),
                                   'same_face': same, 'met': d <= 5.0 and same})
    res['C6'] = {'M1': {'pairs': len(m1), 'met': sum(x['met'] for x in m1), 'unmet': [x for x in m1 if not x['met']]},
                 'M2': {'pads': len(m2), 'met': sum(x['met'] for x in m2), 'unmet': [x for x in m2 if not x['met']]}}
    # M1/M2 on today's board, for comparison
    WB = {r: world(f) + (f['back'],) for r, f in Bf.items() if not r.startswith('MH_') and f['courtyard']}
    pb = {r: {n: (net, xy) for n, net, xy in v[1]} for r, v in WB.items()}
    m1b = 0
    for cap, ic in meta['dec'].items():
        if cap in pb and ic in pb:
            ok = any(math.hypot(xy[0] - ixy[0], xy[1] - ixy[1]) <= 3.0 for net, xy in [(v[0], v[1]) for v in pb[cap].values() if v[0] and v[0] != GND]
                     for (inet, ixy) in pb[ic].values() if inet == net) and WB[cap][2] == WB[ic][2]
            m1b += ok
    m2b = 0
    for amp, pins in meta['inv_pins'].items():
        for ip in pins:
            net, ixy = pb[amp][ip]
            for r, pd in pb.items():
                if r != amp:
                    for n, (pn, xy) in pd.items():
                        if pn == net and math.hypot(xy[0] - ixy[0], xy[1] - ixy[1]) <= 5.0 and WB[r][2] == WB[amp][2]:
                            m2b += 1
    res['C6']['today'] = {'M1_met': m1b, 'M2_met': m2b}
    # C7
    res['C7'] = {'before': ratsnest(before['footprints'], headers), 'after': ratsnest(after['footprints'], headers),
                 'rule': 'sum over nets of the minimum spanning tree of pad centres; GH header pads left out on both sides; rails and AGND apart'}
    # C8 figures: PD20 distances
    pmap = K.protected_nets(after['footprints'])
    prot = set(pmap.values())
    ds97 = [r for r, f in A.items() if f['value'] in K.DS97]
    dmin_pkg = min((box(*W[r][0]).distance(cut), r) for r in ds97)
    dmin_net = min((cut.distance(box(xy[0], xy[1], xy[0], xy[1])), r, net) for r, (bb, pads, b) in W.items() for _, net, xy in pads if net in prot)
    res['PD20'] = {'goal_mm': K.PD_GOAL, 'nearest_ds97_package': {'ref': dmin_pkg[1], 'distance_mm': round(dmin_pkg[0], 2)},
                   'nearest_protected_net_pad': {'ref': dmin_net[1], 'net': dmin_net[2], 'distance_mm': round(dmin_net[0], 2)}}
    rows = json.loads((ROOT / 'scripts/stack/studies/mc04_s13_node_cap_budget/budget.json').read_text())['rows']
    tab = []
    netpads = defaultdict(list)
    for r, (bb, pads, b) in W.items():
        for _, net, xy in pads:
            netpads[net].append(xy)
    for row in rows:
        pts = netpads.get(pmap.get(row['net']), [])
        hp = (max(p[0] for p in pts) - min(p[0] for p in pts) + max(p[1] for p in pts) - min(p[1] for p in pts)) if pts else 0.0
        nv = row['c_paper']['n_via']
        c = 0.20 * 1.5 * hp + 0.5 * nv + 0.3 * len(pts)
        tab.append({'net': row['net'], 'amplifier': row['amplifier']['ref'], 'hpwl_mm': round(hp, 2), 'n_pad': len(pts), 'n_via_assumed': nv,
                    'C_est_pF': round(c, 2), 'C_paper_pF': row['c_paper']['c_paper_pF'], 'C_lim_pF': row['c_lim_pF'],
                    'grows': c > row['c_paper']['c_paper_pF'], 'over_C_lim': (row['c_lim_pF'] is not None and c > row['c_lim_pF'])})
    res['protected_nets'] = {'rows': tab, 'grow': sum(t['grows'] for t in tab), 'over_C_lim': sum(t['over_C_lim'] for t in tab),
                             'note': 'C_est of S13 Ruling 4 at the candidate poses; N_via taken from C_paper (no copper on the candidate); model evidence, ASSUMED terms'}
    # goals: displacement per function, faces per block, roles near pins
    disp = defaultdict(list)
    for r, (bb, pads, b) in W.items():
        if r in Bf and Bf[r]['courtyard']:
            bx, by = Bf[r]['xy'][0], Bf[r]['xy'][1]
            ax, ay = A[r]['xy']
            disp[Bf[r]['fields'].get('Block', '?')].append(math.hypot(ax - bx, ay - by))
    res['goals'] = {'mean_move_by_function_mm': {k: round(sum(v) / len(v), 1) for k, v in sorted(disp.items())}}
    roles = defaultdict(list)
    for r, f in A.items():
        role = f['fields'].get('Role', '')
        for key in ('R_W', 'C_W', 'R_FAIL', 'R_ISO'):
            if role.endswith(':' + key) and meta['owner'].get(r) in W:
                o = meta['owner'][r]
                d = min(math.hypot(xy[0] - oxy[0], xy[1] - oxy[1]) for _, net, xy in W[r][1] for _, (onet, oxy) in pads_of[o].items() if onet == net) \
                    if any(net == onet for _, net, _ in W[r][1] for _, (onet, _) in pads_of[o].items() if net) else None
                if d is not None:
                    roles[key].append(d)
    res['goals']['role_pad_to_owner_pin_mm'] = {k: {'count': len(v), 'max': round(max(v), 2), 'mean': round(sum(v) / len(v), 2),
                                                    'over_5mm': sum(1 for x in v if x > 5.0)} for k, v in roles.items()}
    # R5 / review item: C3 again, from link-gate.json and the re-site file directly (not from the placer's plan)
    from shapely.geometry import Point
    gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
    resite = json.loads((HERE / K.RESITE).read_text())
    rs_links = {e['id']: e['geometry'] for e in resite['links']}
    ind = {'B': [], 'F': []}
    for l in gate['links']:
        if not l.get('placed'):
            continue
        g = rs_links.get(l['id'], l['geometry'])
        kc = g['K_connector']
        lat = gate['parameters']['latch_margin_mm']
        ind['B'] += [('link slot', l['id'], box(*g['slot'])), ('link tail', l['id'], box(*g['K_tail'])),
                     ('link connector with latch margin', l['id'], box(kc[0] - lat, kc[1] - lat, kc[2] + lat, kc[3] + lat))]
        ind['F'] += [('link slot', l['id'], box(*g['slot']))]
    for e in resite['power_entry']:
        for face in 'FB':
            ind[face].append(('power entry (H7)', e['id'], box(*e['rect'])))
    moved_fix = {e['id']: e for e in resite['fixings']}
    for f in gate['fixings']['keepouts']:
        if f['id'] in moved_fix:
            e = moved_fix[f['id']]
            xy = e.get('new_K') or e.get('new')
        else:
            xy = f['K']
        if f['id'] == 'K-SUP-1':
            continue
        for face in 'FB':
            ind[face].append(('fixing keep-out', f['id'], Point(*xy).buffer(f['r_K'])))
    ih = []
    for face in 'FB':
        for kind, rid, g in ind[face]:
            for r, (bb, pads, back) in W.items():
                if (face == 'B') != back:
                    continue
                if box(*bb).intersection(g).area > 1e-6:
                    if kind == 'fixing keep-out' and rid.startswith('POWER-') and A[r]['fpid'].split(':')[-1].startswith('LoadWireTerminal'):
                        continue
                    ih.append({'ref': r, 'face': face, 'kind': kind, 'id': rid})
    res['C3']['independent'] = {'source': f'link-gate.json and {K.RESITE}', 'reservations': {f: len(v) for f, v in ind.items()},
                                'hits': ih, 'pass': not ih}
    # R5: geometric outside-area count (courtyard wholly inside the rectangle of its own function and face)
    rects = {(a['function'], a['face']): a.get('rect') for a in plan['functions']}
    # DS-266 (run 2h): hand-placed parts count (DS-264 (2)); only locked parts are left out
    fixed = {r for r, h in plan.get('how', {}).items() if (h.startswith('fixed (locked)') if K.RUN2H else h.startswith('fixed'))}
    geo = {'ics_outside': [], 'parts_outside': [], 'over_5mm': 0, 'face_kept_no_area': [], 'no_area_function': []}
    for r, (bb, pads, back) in W.items():
        bk = meta['block_of'].get(r)
        if bk is None or r in fixed:
            continue
        fn = meta['block_function'][bk][0]
        face = 'B' if back else 'F'
        R = rects.get((fn, face))
        if R is None:
            (geo['face_kept_no_area'] if (fn, 'B' if face == 'F' else 'F') in rects else geo['no_area_function']).append(r)
            continue
        inside = bb[0] >= R[0] - 1e-6 and bb[1] >= R[1] - 1e-6 and bb[2] <= R[2] + 1e-6 and bb[3] <= R[3] + 1e-6
        if not inside:
            (geo['ics_outside'] if r.startswith('U') else geo['parts_outside']).append(r)
            if r.startswith('U'):
                geo.setdefault('ic_depth', {})[r] = round(max(R[0] - bb[0], R[1] - bb[1], bb[2] - R[2], bb[3] - R[3]), 2)
            if box(*bb).distance(box(*R)) > 5.0:
                geo['over_5mm'] += 1
    res['outside_area_geometric'] = {'ics': len(geo['ics_outside']), 'parts_other_than_ics': len(geo['parts_outside']),
                                     'total': len(geo['ics_outside']) + len(geo['parts_outside']), 'more_than_5mm_away': geo['over_5mm'],
                                     'ic_refs': sorted(geo['ics_outside']), 'part_refs': sorted(geo['parts_outside']),
                                     'ic_depth_outside_mm': geo.get('ic_depth', {}),
                                     'face_kept_parts_without_area': len(geo['face_kept_no_area']),
                                     'parts_of_functions_without_area': len(geo['no_area_function']),
                                     'rule': 'courtyard (no clearance) wholly inside the plan rectangle of its own function on its own face; locked parts left out'
                                             + ('; hand-placed parts counted (DS-264 (2))' if K.RUN2H else '')}
    # R5 / finding 6: nets with pads on both faces, before and after
    def two_face(fps):
        faces = defaultdict(set)
        for f in fps:
            if f['ref'] in headers or f['ref'].startswith('MH_'):
                continue
            for p in f['pads']:
                if p['net'] and not p['net'].startswith('unconnected-'):
                    faces[p['net']].add(f['back'])
        return sum(1 for v in faces.values() if len(v) == 2), len(faces)
    tb, nb = two_face(before['footprints'])
    ta, na = two_face(after['footprints'])
    res['nets_on_both_faces'] = {'before': tb, 'after': ta, 'nets_before': nb, 'nets_after': na,
                                 'note': 'pad faces of SMD parts; through-hole pads reach both faces anyway and are counted on their part face'}
    # R6: M2 misses by class
    def cls(r):
        fp = A[r]['fpid'].split(':')[-1]
        if r.startswith('RV') or 'TC33' in fp or 'Trimmer' in fp or 'Potentiometer' in fp:
            return 'trimmers'
        if r.startswith('U'):
            return 'IC-to-IC pads'
        if r[0] in 'DQ':
            return 'diodes and transistors'
        if r[0] in 'RC' and '0603' in fp:
            return '0603 passives'
        return 'other'
    m2c = defaultdict(lambda: {'count': 0, 'other_face': 0, 'examples': []})
    for x in res['C6']['M2']['unmet']:
        c = cls(x['part'])
        m2c[c]['count'] += 1
        m2c[c]['other_face'] += 0 if x['same_face'] else 1
        if len(m2c[c]['examples']) < 8:
            m2c[c]['examples'].append(f"{x['part']}.{x['pad']} to {x['amp']}.{x['pin']} {x['distance_mm']} mm")
    res['C6']['M2']['unmet_by_class'] = dict(m2c)
    # M1 misses with what stands near each: parts other than the pair whose courtyard now comes within 3 mm of the IC pin
    # (the capacitors were placed first, so these came later; the limit at placement time is the geometry in 'limit')
    for x in res['C6']['M1']['unmet']:
        if 'ic_pad' not in x:
            continue
        ic = x['ic']
        ixy = pads_of[ic][x['ic_pad']][1]
        disc = Point(*ixy).buffer(3.0)
        near = []
        for r, (bb, pads, back) in W.items():
            if r in (ic, x['cap']) or back != W[ic][2]:
                continue
            if box(*bb).intersects(disc):
                own = meta['block_of'].get(r) == meta['block_of'].get(ic)
                near.append(f"{r} ({'own block' if own else 'block ' + str(meta['block_of'].get(r))})")
        x['blocked_by'] = near or ['no part within 3 mm of the pin']
        c = A[ic]['courtyard']
        if c:
            bbw = W[ic][0]
            x['pin_to_ic_courtyard_mm'] = round(min(ixy[0] - bbw[0], bbw[2] - ixy[0], ixy[1] - bbw[1], bbw[3] - ixy[1]), 3)
            # least reachable: pin to courtyard edge + 0.35 clearance + 0603 pad centre to its courtyard side (0.985)
            x['least_reachable_beside_pin_mm'] = round(x['pin_to_ic_courtyard_mm'] + 0.35 + 0.985, 3)
        x['face'] = 'same' if x['same_face'] else 'other face'
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'C1': res['C1']['pass'], 'C3': res['C3']['pass'], 'C3_hits': len(res['C3']['hits']), 'C4': res['C4']['pass'],
                      'M1': [res['C6']['M1']['met'], res['C6']['M1']['pairs']], 'M2': [res['C6']['M2']['met'], res['C6']['M2']['pads']],
                      'today': res['C6']['today'], 'C7': res['C7'], 'PD20': res['PD20'],
                      'prot_grow': res['protected_nets']['grow'], 'prot_over': res['protected_nets']['over_C_lim'],
                      'C3_independent': [res['C3']['independent']['pass'], len(res['C3']['independent']['hits'])],
                      'outside_area': {k: res['outside_area_geometric'][k] for k in ('ics', 'parts_other_than_ics', 'total', 'more_than_5mm_away')},
                      'nets_on_both_faces': res['nets_on_both_faces'],
                      'M2_by_class': {k: v['count'] for k, v in res['C6']['M2']['unmet_by_class'].items()}}, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:6])
