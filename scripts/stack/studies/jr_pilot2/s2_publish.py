"""JR pilot 2 stage 2 record for the study directory: critical.json (brief Revision 3, DS-309). Host python.

Usage: s2_publish.py PREP_DIR REPLAY_DIR PILOT1_CRITICAL.json REV2_CRITICAL.json OUT_CRITICAL.json
Combines the cache's stage2/critical.json (every track and via with UUID, geometry, layer, width, net and class), the
per-class scope checks, the class records' summaries, the DRC gate after each class, the -12V In3.Cu islands after
classes 3 and 4, the replay comparison and the comparison with pilot 1's stage 2 copper (scripts/stack/studies/jr_pilot/
critical.json, by geometry: kind, net, layer, end points or centre, width or diameter) and with the stopped Revision 2
run (critical-rev2.json, classes 1 and 2). One item per line.
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

ORDERS = [(1, 'escapes'), (2, 'm1'), (3, 'taps'), (4, 'm2'), (5, 'dist'), (6, 'm3')]
LABELS = {'escapes': 'FH12 escapes', 'm1': 'Bypass (M1)', 'taps': 'Rail taps', 'm2': 'Inverting nodes (M2)', 'dist': 'Rail distribution',
          'm3': 'Jack and pot nets (M3)', 'join12': '-12V island joins'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def geo(it):
    if it['kind'] == 'segment':
        a, b = sorted([tuple(it['start_nm']), tuple(it['end_nm'])])
        return ('segment', it['net'], it['layer'], a, b, it['width_nm'])
    return ('via', it['net'], tuple(it['at_nm']), it['diameter_nm'])


def against(items2, items1, link_nets, classes, labels1=None):
    out = {}
    for c in classes:
        lab = LABELS[c]
        lab1 = (labels1 or {}).get(c, lab)
        g2 = collections.Counter(geo(i) for i in items2 if i['class'] == lab)
        g1 = collections.Counter(geo(i) for i in items1 if i['class'] == lab1)
        only2, only1 = g2 - g1, g1 - g2
        r = {'other_items': sum(g1.values()), 'this_run_items': sum(g2.values()), 'common': sum((g1 & g2).values()),
             'only_this_run': sum(only2.values()), 'only_other': sum(only1.values()), 'equal': not only1 and not only2}

        def group(cnt):
            k = collections.Counter()
            for g, n in cnt.items():
                net = g[1]
                fam = 'link net' if net in link_nets else ('AGND' if net == 'AGND' else (net if net in ('+12V', '-12V', '+5V') else 'other net'))
                k[f'{fam} {g[0]}' + (f' {g[2]}' if g[0] == 'segment' else '')] += n
            return dict(sorted(k.items()))
        r['only_this_run_by_kind'], r['only_other_by_kind'] = group(only2), group(only1)
        if r['only_this_run'] + r['only_other'] <= 40:
            r['differences'] = {'only_this_run': [list(map(lambda v: list(v) if isinstance(v, tuple) else v, g)) for g in sorted(only2, key=str)],
                                'only_other': [list(map(lambda v: list(v) if isinstance(v, tuple) else v, g)) for g in sorted(only1, key=str)]}
        out[c] = r
    return out


def main(prep, rep, p1_crit, rev2_crit, out):
    s2, r2 = Path(prep) / 'stage2', Path(rep) / 'stage2'
    st0 = json.loads((Path(__file__).resolve().parent / 'stage0.json').read_text())
    crit = json.loads((s2 / 'critical.json').read_text())
    scope = json.loads((s2 / 'scope-6-m3.json').read_text())
    drc = {}
    for d_ in sorted(s2.glob('drc-*/drc-summary.json')):
        d = json.loads(d_.read_text())
        drc[d_.parent.name] = {k: d[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')}
        drc[d_.parent.name]['fh12_clearance_items'] = len(d['fh12_clearance_items'])
    recs = {}
    for n, c in ORDERS:
        r = json.loads((s2 / f'rec-{n}-{c}.json').read_text())
        if c == 'escapes':
            recs[c] = {k: r[k] for k in ('failed', 'segments', 'vias', 'link_stub_end_vias', 'stub_end_pass', 'forced_inward', 'forced_inward_rule',
                                         'm1_corridors', 'stagger')}
            recs[c]['lands'] = len(r['lands'])
            recs[c]['by_escape'] = scope['escapes']['by_escape']
            recs[c]['agnd_joins'] = [{k: l.get(k) for k in ('ref', 'land', 'escape', 'width_mm', 'straight_beyond_land_mm', 'join_path')}
                                     for l in r['lands'] if 'joined' in str(l.get('escape'))]
        elif c == 'm1':
            recs[c] = {k: r[k] for k in ('segments', 'vias', 'link_failed', 'via_failed', 'link_widths', 'methods', 'via_methods')}
            recs[c]['opposite_face'] = [{k: p.get(k) for k in ('pair', 'link_width_mm', 'via_to_supply_pad_mm', 'via_within_2mm')} for p in r['opposite_face']]
            recs[c]['pairs'] = [{k: p.get(k) for k in ('pair', 'net', 'faces', 'link_method', 'link_width_mm', 'link_length_mm',
                                                          'plane_via_method', 'plane_via_width_mm', 'plane_via_track_mm')} for p in r['pairs']]
        elif c == 'taps':
            recs[c] = {k: r[k] for k in ('segments', 'vias', 'term', 'islands_without_via', 'tap_counts', 'no_site', 'deferred_to_class5',
                                         'stacked_pairs', 'via_in_pad', 'failed')}
        elif c == 'm2':
            recs[c] = {'segments': r['segments'], 'vias': r['vias'], 'term': r['term'], 'rung_counts': r['rung_counts'], 'rung4_pads': r['rung4_pads'],
                       'placement_requests': r['placement_requests'], 'failed': r['failed'], 'open_nodes': r['stop_list'],
                       'nodes': [{'amp_pin': nd['amp_pin'], 'net': nd['net'], 'complete': nd['complete'], 'farthest_pad_mm': nd['farthest_pad_mm'],
                                  'pads': [{k: x.get(k) for k in ('pad', 'distance_mm', 'face', 'pin_face', 'rung', 'ok', 'method', 'length_mm', 'vias',
                                                                  'layers', 'rung3_reason', 'rung4_reason')} for x in nd['pads']]} for nd in r['nodes']]}
            if (s2 / 'm2diag.json').exists():
                recs[c]['open_pad_diagnostic'] = json.loads((s2 / 'm2diag.json').read_text())
        elif c == 'dist':
            recs[c] = {k: r.get(k) for k in ('segments', 'vias', 'term', 'deferred_pins', 'open', 'crossings_per_node', 'crossings', 'violations_final',
                                             'stacked_pairs', 'failed')}
            recs[c]['rounds'] = [{k: x[k] for k in ('round', 'rows_kept', 'rows_removed', 'nets_removed', 'violations')} for x in r['rounds']]
        else:
            recs[c] = {'segments': r['segments'], 'vias': r['vias'], 'failed': r['failed'], 'jobs': r['jobs']}
    joins = {f.name: json.loads(f.read_text()) for f in sorted(s2.glob('rec-*j-join12.json'))}
    islands = {f.stem: json.loads(f.read_text()) for f in sorted(s2.glob('islands-*.json'))}
    islands = {k: {'count': v['count'], 'needing_join': v['needing_join'],
                   'islands': [{kk: vv for kk, vv in i.items() if kk != 'rings'} for i in v['islands']]} for k, v in islands.items()}
    files = ['board-stage2.kicad_pcb', 'critical.json'] + [p.name for p in sorted(s2.glob('prop-*.json'))]
    replay = {f: {'prep': sha(s2 / f), 'replay': sha(r2 / f) if (r2 / f).exists() else None} for f in files}
    for v in replay.values():
        v['byte_identical'] = v['prep'] == v['replay']
    link_nets = {l['net'] for cn in st0['item6_fh12']['connectors'] for l in cn['land_nets'] if l['kind'] == 'signal'}
    p1 = json.loads(Path(p1_crit).read_text())
    rv2 = json.loads(Path(rev2_crit).read_text())
    m2 = scope['m2']
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot2-routing-brief-20261201.md Revision 3 (DS-309)', 'status': 'UNVALIDATED DRAFT',
           'copy': f'{prep}/stage2/board-stage2.kicad_pcb', 'board_sha256': sha(s2 / 'board-stage2.kicad_pcb'),
           'rule_files_byte_equal_to_base': [sha(Path(prep) / 'osc-jack-right.kicad_dru'), sha(Path(prep) / 'osc-jack-right.kicad_pro')],
           'method': 'deterministic study scripts: s2_escapes.py (order 1), s2_route.py with s2_exact.py exact short paths first and '
                     'scripts/pcbgen/grid_router.py unchanged as fallback (orders 2 to 6), each class applied by grid_apply.py '
                     'through scripts/kicad/run.sh, then native DRC (s2_drc.sh) and the class scope check (s2_scope.py); after '
                     'classes 3, 4 and 5 the -12V In3.Cu islands (s2_islands.py) and their joins (s2_join12.py); after class 4 '
                     'the any-path diagnostic for open pads (s2_m2diag.py)',
           'scope_complete': {c: scope[c]['complete'] for _, c in ORDERS},
           'scope': {'escapes': scope['escapes'],
                     'm1': {k: scope['m1'][k] for k in ('pairs', 'ok', 'failed', 'opposite_face', 'link_widths', 'complete')},
                     'taps': json.loads((s2 / 'scope-3-taps.json').read_text())['taps'], 'dist': scope['dist'],
                     'm2': {'nodes': m2['nodes'], 'connected': m2['connected'], 'open': m2['open'], 'per_node': m2['per_node'], 'complete': m2['complete']},
                     'm3': scope['m3']},
           'minus12v_in3_islands': islands, 'minus12v_joins': joins,
           'drc_after_each_class': drc, 'class_records': recs, 'replay': replay,
           'replay_byte_identical': all(v['byte_identical'] for v in replay.values()),
           'against_rev2_run': against(crit['items'], rv2['items'], link_nets, ['escapes', 'm1']),
           'against_pilot1': against(crit['items'], p1['items'], link_nets, ['escapes', 'm1', 'm2', 'm3']),
           'critical_copper': {k: crit[k] for k in ('count', 'by_class', 'board_tracks', 'board_vias', 'min_width_nm', 'layers_used',
                                                    'not_in_board', 'changed_in_board', 'set_sha256')}}
    head = json.dumps(res, indent=1)
    items = ',\n'.join('  ' + json.dumps(i, sort_keys=True, separators=(',', ':')) for i in crit['items'])
    Path(out).write_text(head[:-2] + ',\n "items": [\n' + items + '\n ]\n}\n')
    json.loads(Path(out).read_text())
    print(json.dumps({'scope_complete': res['scope_complete'], 'replay_byte_identical': res['replay_byte_identical'], 'count': crit['count'],
                      'against_rev2_run': {c: {k: v[k] for k in ('equal', 'common', 'only_this_run', 'only_other')} for c, v in res['against_rev2_run'].items()},
                      'against_pilot1': {c: {k: v[k] for k in ('equal', 'common', 'only_this_run', 'only_other')} for c, v in res['against_pilot1'].items()}}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
