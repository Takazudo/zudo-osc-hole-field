"""JR pilot 2 stage 2 scope checks per class on a native dump (brief Revision 3, DS-309). Host python with shapely.

Usage: s2_scope.py DUMP.json STAGE0.json STAGE2_DIR OUT.json CLASS [CLASS ...]
CLASS is one of escapes, m1, taps, m2, dist, m3. Connectivity is native (grid_dump: pcbnew connectivity of copper other than
zones, the board unfilled), so a plane counts only through a via or a through-hole pad on that net.
  escapes  every FH12 land escaped (record), every escape track and via present, no via overlaps a land, no segment
           wider than 0.25 mm at a land, straight part of at least 0.5 mm beyond the land end
  m1       each pair's cap pad and supply pad in one island, and that island holds a via or through-hole pad; for an
           opposite-face pair every link via within 2.0 mm of the supply pad
  taps     every +12V/-12V/AGND island holds a via or through-hole pad, apart from the deferred ones; no tap track
           overlaps inverting-node copper in plan view outside the rail pads' own area grown by 0.25 mm
  dist     every +12V/-12V island holds a via; +5V and the 16 local reference nets in one island; tap and distribution
           tracks over node copper only as crossings of a node track on another layer at 60 to 90 degrees (listed)
  m2       each inverting-node net in one island; track length and via count per node
  m3       each jack pad in one island with its first part's pad
Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union


def mm(v):
    return v / 1e6


def main(dump_p, st0_p, s2dir, out_p, *classes):
    d = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    s2 = Path(s2dir)
    crit = st0['item7_critical_nets']
    pads = {(p['ref'], p['pad']): p for p in d['pads']}
    vias = {v['uuid']: v for v in d['vias']}
    tracks = {t['uuid']: t for t in d['tracks']}
    th = {p['uuid'] for p in d['pads'] if p['drill'] and not p['npth']}

    def island_of(net, uuid):
        for g in d['islands'].get(net, []):
            if uuid in g:
                return set(g)
        return None   # net fully connected

    def same_island(net, a, b):
        g = island_of(net, a)
        return g is None or b in g

    def has_via(net, uuid):
        g = island_of(net, uuid)
        if g is None:
            return any(v['net'] == net for v in d['vias']) or any(p['net'] == net and p['uuid'] in th for p in d['pads'])
        return any(u in vias or u in th for u in g)

    out = {'dump': dump_p, 'board_sha256': d['board_sha256'], 'open_edges': d['open_edges']}
    if 'escapes' in classes:
        rec = json.loads((s2 / 'rec-1-escapes.json').read_text())
        prop = json.loads((s2 / 'prop-1-escapes.json').read_text())
        missing = [r['uuid'] for r in prop['copper'] if (r['uuid'] not in vias if r['kind'] == 'via' else r['uuid'] not in tracks)]
        lands = [Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0) for p in d['pads']
                 if p['ref'].startswith('J7') and len(p['ref']) == 7 and not p['pad'].startswith('MP') and p['poly']]
        land_u = unary_union(lands)
        via_in_land = [v['uuid'] for v in d['vias'] if Point(mm(v['xy'][0]), mm(v['xy'][1])).buffer(mm(v['diameter']) / 2).intersects(land_u)]
        wide = [r['uuid'] for r in prop['copper'] if r['kind'] == 'segment' and r['width_nm'] > 250000]
        short = [l for l in rec['lands'] if l['ok'] and l.get('straight_beyond_land_mm', 0) < 0.5 - 1e-9]
        out['escapes'] = {'lands': len(rec['lands']), 'escaped': sum(l['ok'] for l in rec['lands']), 'failed': rec['failed'],
                          'copper_rows': len(prop['copper']), 'copper_missing': missing, 'vias_overlapping_a_land': via_in_land,
                          'segments_wider_than_0_25': wide, 'straight_under_0_5': short,
                          'by_escape': {k: sum(l.get('escape') == k for l in rec['lands']) for k in sorted({l.get('escape') for l in rec['lands'] if l['ok']})}}
        want = st0['item6_counts']['fh12_link_contacts_jr']
        link_vias = sum(1 for l in rec['lands'] if l['kind'] == 'signal' and l.get('via'))
        out['escapes'].update({'link_stub_end_vias': link_vias, 'link_stub_end_vias_expected': want,
                               'stagger_min_axial_step_mm': rec.get('stagger', {}).get('min_axial_step_mm')})
        out['escapes']['complete'] = not (rec['failed'] or missing or via_in_land or wide or short) and link_vias == want
    if 'm1' in classes:
        rec = json.loads((s2 / 'rec-2-m1.json').read_text())
        rows = []
        for p in crit['bypass_pairs_M1']['pairs']:
            cp, ip = pads[(p['cap'], p['cap_pad'])], pads[(p['ic'], p['ic_pad'])]
            r = {'pair': f"{p['cap']}-{p['ic']}", 'net': p['net'], 'faces': p['faces'],
                 'linked': same_island(p['net'], cp['uuid'], ip['uuid']), 'plane_via': has_via(p['net'], cp['uuid'])}
            rr = next((x for x in rec['pairs'] if x['pair'] == r['pair']), {})
            r['link_width_mm'] = rr.get('link_width_mm')
            if p['faces'] == 'opposite':
                r['via_to_supply_pad_mm'] = rr.get('via_to_supply_pad_mm')
                r['via_within_2mm'] = rr.get('via_within_2mm', False)
            r['ok'] = r['linked'] and r['plane_via'] and (p['faces'] == 'same' or r['via_within_2mm'])
            rows.append(r)
        out['m1'] = {'pairs': len(rows), 'ok': sum(r['ok'] for r in rows), 'failed': [r for r in rows if not r['ok']],
                     'opposite_face': [r for r in rows if r['faces'] == 'opposite'],
                     'link_widths': {str(w): sum(r['link_width_mm'] == w for r in rows) for w in sorted({r['link_width_mm'] for r in rows}, key=str)}}
        out['m1']['complete'] = not out['m1']['failed']
    m2nets = {s_['net'] for s_ in crit['inverting_nodes_M2']['pad_sets']}
    node_items = [('pad', p['net'], f"{p['ref']}.{p['pad']}", p['layers'], Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0), None)
                  for p in d['pads'] if p['net'] in m2nets and p['poly']]
    node_items += [('track', t['net'], t['uuid'], [t['layer']], LineString([(mm(t['a'][0]), mm(t['a'][1])), (mm(t['b'][0]), mm(t['b'][1]))]).buffer(mm(t['width']) / 2),
                    (t['a'], t['b'])) for t in d['tracks'] if t['net'] in m2nets]
    node_items += [('via', v['net'], v['uuid'], ['all'], Point(mm(v['xy'][0]), mm(v['xy'][1])).buffer(mm(v['diameter']) / 2), None)
                   for v in d['vias'] if v['net'] in m2nets]
    from shapely.strtree import STRtree
    node_tree = STRtree([x[4] for x in node_items]) if node_items else None
    railpads = unary_union([Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0) for p in d['pads']
                            if p['net'] in ('+12V', '-12V', '+5V', 'AGND') and p['poly']]).buffer(0.25)   # AGND: the tapped pins

    def plan_check(uuids):
        """Tracks (by uuid, present on the board) against node copper in plan view: crossings of a node track on another
        layer at 60 to 90 degrees are listed; any other overlap outside the rail pads' area grown 0.25 mm is a violation."""
        cross, bad, exempt = [], [], 0
        for u in uuids:
            t = tracks.get(u)
            if t is None:
                continue
            g = LineString([(mm(t['a'][0]), mm(t['a'][1])), (mm(t['b'][0]), mm(t['b'][1]))]).buffer(mm(t['width']) / 2)
            for kind, net, name, layers, ng, ab in (node_items[k] for k in (node_tree.query(g) if node_tree is not None else [])):
                if not g.intersects(ng):
                    continue
                ov = g.intersection(ng)
                if ov.area < 1e-4:
                    continue
                if ov.difference(railpads).area < 1e-4:
                    exempt += 1
                    continue
                ang = None
                if kind == 'track' and t['layer'] not in layers:
                    u_ = (t['b'][0] - t['a'][0], t['b'][1] - t['a'][1]); v_ = (ab[1][0] - ab[0][0], ab[1][1] - ab[0][1])
                    lu, lv = math.hypot(*u_), math.hypot(*v_)
                    ang = math.degrees(math.acos(min(1.0, abs(u_[0] * v_[0] + u_[1] * v_[1]) / lu / lv))) if lu and lv else None
                it = {'track': u, 'net': t['net'], 'layer': t['layer'], 'node_net': net, 'node_item': kind, 'node_ref': name, 'node_layers': layers,
                      'angle_deg': None if ang is None else round(ang, 2)}
                (cross if ang is not None and 60 - 1e-6 <= ang <= 90 + 1e-6 else bad).append(it)
        return cross, bad, exempt
    if 'taps' in classes:
        rec = json.loads((s2 / 'rec-3-taps.json').read_text())
        prop = json.loads((s2 / 'prop-3-taps.json').read_text())
        deferred = {p_ for x in rec['deferred_to_class5'] for p_ in x['pins']}
        no_via = []
        for net in ('+12V', '-12V', 'AGND'):
            for g in d['islands'].get(net, []):
                if not any(u in vias or u in th for u in g):
                    pn = sorted(f"{p['ref']}.{p['pad']}" for p in d['pads'] if p['uuid'] in g)
                    no_via.append({'net': net, 'items': len(g), 'pads': pn, 'deferred': bool(pn) and all(x in deferred for x in pn)})
        cross, bad, exempt = plan_check([r['uuid'] for r in prop['copper'] if r['kind'] == 'segment'])
        out['taps'] = {'taps': sum(1 for t in rec['taps'] if not t.get('failed')), 'tap_counts': rec['tap_counts'],
                       'islands_without_via': no_via, 'deferred_pins': sorted(deferred), 'no_site': rec['no_site'],
                       'plan_violations': bad, 'plan_overlaps_inside_rail_pad_area': exempt, 'via_in_pad': rec['via_in_pad']}
        out['taps']['complete'] = not [x for x in no_via if not x['deferred']] and not bad
    if 'dist' in classes:
        rec = json.loads((s2 / 'rec-5-dist.json').read_text())
        no_via = []
        for net in ('+12V', '-12V', 'AGND'):
            for g in d['islands'].get(net, []):
                if not any(u in vias or u in th for u in g):
                    no_via.append({'net': net, 'items': len(g), 'pads': sorted(f"{p['ref']}.{p['pad']}" for p in d['pads'] if p['uuid'] in g)})
        refs = [n['net'] for n in crit['rails']['local_reference_nets']['nets']]
        open_refs = {n: len(d['islands'][n]) for n in refs if n in d['islands']}
        p5 = len(d['islands'].get('+5V', [])) or 1
        uu = [r['uuid'] for r in json.loads((s2 / 'prop-5-dist.json').read_text())['copper'] if r['kind'] == 'segment']
        cross, bad, exempt = plan_check(uu)
        tc, tb, _ = plan_check([r['uuid'] for r in json.loads((s2 / 'prop-3-taps.json').read_text())['copper'] if r['kind'] == 'segment'])
        per = {}
        for c in cross:
            per.setdefault(c['node_net'], []).append(c)
        out['dist'] = {'rail_and_agnd_islands_without_via': no_via, 'plus5v_islands': p5, 'local_reference_nets': len(refs),
                       'local_reference_nets_open': open_refs, 'crossings': cross, 'crossings_per_node': {k: len(v) for k, v in sorted(per.items())},
                       'plan_violations': bad, 'plan_overlaps_inside_rail_pad_area': exempt, 'record_open': rec['open'],
                       'record_open_cause': rec.get('open_cause'),
                       'tap_tracks_over_node_copper_after_m2': {'note': 'class 3 tap stubs under or over class 4 node tracks on another layer; the '
                                                                        'distribution rule does not cover taps; listed only', 'at_60_to_90': tc, 'other': tb}}
        out['dist']['complete'] = not ([x for x in no_via if x['net'] != 'AGND'] or p5 > 1 or open_refs or bad)
        out['dist']['agnd_islands_without_via_note'] = 'AGND islands without a via are class 3 tap failures (not in class 5); listed here'
    if 'm2' in classes:
        nodes = []
        for s in crit['inverting_nodes_M2']['pad_sets']:
            n = s['net']
            ln = sum(math.dist(t['a'], t['b']) / 1e6 for t in d['tracks'] if t['net'] == n)
            nodes.append({'net': n, 'amp': f"{s['amp']}.{s['pin']}", 'connected': n not in d['islands'],
                          'islands': len(d['islands'].get(n, [])) or 1, 'track_length_mm': round(ln, 3),
                          'vias': sum(v['net'] == n for v in d['vias'])})
        out['m2'] = {'nodes': len(nodes), 'connected': sum(x['connected'] for x in nodes), 'per_node': nodes,
                     'open': [x for x in nodes if not x['connected']]}
        out['m2']['complete'] = not out['m2']['open']
    if 'm3' in classes:
        rec = json.loads((s2 / 'rec-6-m3.json').read_text())
        metrics = json.loads((Path(__file__).resolve().parents[4] / st0['metrics_path']).read_text())
        rows_m = {r['net']: r for r in metrics['M3']['parts'] if r['met']}
        jobs = []
        for n in crit['jack_pot_nets_M3']['nets']:
            r = rows_m[n['net']]
            jp, pp = pads[(r['jack'], r['jack_pin'])], pads[(r['ref'], r['pad'])]
            jobs.append({'net': n['net'], 'jack': f"{r['jack']}.{r['jack_pin']}", 'first_part': f"{r['ref']}.{r['pad']}",
                         'connected': same_island(n['net'], jp['uuid'], pp['uuid'])})
        out['m3'] = {'nets': len(jobs), 'connected': sum(j['connected'] for j in jobs), 'per_net': jobs,
                     'open': [j for j in jobs if not j['connected']], 'record_failed': rec['failed']}
        out['m3']['complete'] = not out['m3']['open']
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({c: out[c].get('complete') for c in classes}), 'open_edges', d['open_edges'])


if __name__ == '__main__':
    main(*sys.argv[1:])
