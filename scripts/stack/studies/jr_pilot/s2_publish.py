"""JR pilot stage 2 record for the study directory: critical.json (brief Revision 3, DS-299). Host python.

Usage: s2_publish.py PREP_DIR REPLAY_DIR OUT_CRITICAL.json
Combines the cache's stage2/critical.json (every track and via with UUID, geometry, layer, width, net and class), the
per-class scope checks, the class records' summaries, the DRC gate after each class and the replay comparison.
One item per line so the file diffs by item.
"""
import hashlib
import json
import sys
from pathlib import Path

ORDERS = [(1, 'escapes'), (2, 'm1'), (3, 'rails'), (4, 'm2'), (5, 'm3')]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(prep, rep, out):
    s2, r2 = Path(prep) / 'stage2', Path(rep) / 'stage2'
    crit = json.loads((s2 / 'critical.json').read_text())
    scope = json.loads((s2 / 'scope-5-m3.json').read_text())
    drc = {}
    for n, c in ORDERS:
        d = json.loads((s2 / f'drc-{n}' / 'drc-summary.json').read_text())
        drc[f'{n} {c}'] = {k: d[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')}
        drc[f'{n} {c}']['fh12_clearance_items'] = len(d['fh12_clearance_items'])
    recs = {}
    for n, c in ORDERS:
        r = json.loads(next(s2.glob(f'rec-{n}-*.json')).read_text())
        if c == 'escapes':
            recs[c] = {'lands': len(r['lands']), 'failed': r['failed'], 'segments': r['segments'], 'vias': r['vias'],
                       'by_escape': scope['escapes']['by_escape']}
        elif c == 'm1':
            recs[c] = {k: r[k] for k in ('segments', 'vias', 'link_failed', 'via_failed', 'link_widths', 'methods', 'via_methods')}
            recs[c]['opposite_face'] = [{k: p.get(k) for k in ('pair', 'link_width_mm', 'via_to_supply_pad_mm', 'via_within_2mm')} for p in r['opposite_face']]
            recs[c]['pairs'] = [{k: p.get(k) for k in ('pair', 'net', 'faces', 'link_method', 'link_width_mm', 'link_length_mm',
                                                          'plane_via_method', 'plane_via_width_mm', 'plane_via_track_mm')} for p in r['pairs']]
        elif c == 'rails':
            recs[c] = {'segments': r['segments'], 'vias': r['vias'], 'plane_islands_with_via_already': r['plane_islands_with_via_already'],
                       'plane_fanouts': r['plane_fanouts'], 'plane_fanout_failures': r['plane_fanout_failures'],
                       'plus5v': {'islands_left': r['plus5v']['islands_left'], 'exact_links': len(r['plus5v']['exact']['links']),
                                  'grid': r['plus5v']['grid'], 'fanout_then_grid': r['plus5v']['fanout_then_grid']},
                       'local_references': {'nets': r['local_references']['nets'], 'width_mm': 0.2, 'open': r['local_references']['open'],
                                            'fanout_then_grid_grid': (r['local_references']['fanout_then_grid'] or {}).get('grid')},
                       'failed': r['failed']}
        elif c == 'm2':
            recs[c] = {'segments': r['segments'], 'vias': r['vias'], 'failed': r['failed'],
                       'grid_batches': [{k: b[k] for k in ('layers', 'nets', 'links')} | {'failed': len(b['failed']), 'wide': 'search' in b}
                                        for b in r['grid_batches']]}
        else:
            recs[c] = {'segments': r['segments'], 'vias': r['vias'], 'failed': r['failed'], 'jobs': r['jobs']}
    files = ['board-stage2.kicad_pcb', 'critical.json'] + [p.name for p in sorted(s2.glob('prop-*.json'))]
    replay = {f: {'prep': sha(s2 / f), 'replay': sha(r2 / f) if (r2 / f).exists() else None} for f in files}
    for v in replay.values():
        v['byte_identical'] = v['prep'] == v['replay']
    m2 = scope['m2']
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot-routing-brief-20261201.md Revision 3 (DS-299)', 'status': 'UNVALIDATED DRAFT',
           'copy': f'{prep}/stage2/board-stage2.kicad_pcb', 'board_sha256': sha(s2 / 'board-stage2.kicad_pcb'),
           'rule_files_byte_equal_to_rule_copy': [sha(Path(prep) / 'osc-jack-right.kicad_dru'), sha(Path(prep) / 'osc-jack-right.kicad_pro')],
           'method': 'deterministic study scripts: s2_escapes.py (order 1), s2_route.py with s2_exact.py exact short paths first and '
                     'scripts/pcbgen/grid_router.py unchanged as fallback (orders 2 to 5), each class applied by grid_apply.py '
                     'through scripts/kicad/run.sh, then native DRC (s2_drc.sh) and the class scope check (s2_scope.py)',
           'scope_complete': {c: scope[c]['complete'] for _, c in ORDERS},
           'scope': {'escapes': {k: v for k, v in scope['escapes'].items()},
                     'm1': {k: scope['m1'][k] for k in ('pairs', 'ok', 'failed', 'opposite_face', 'link_widths', 'complete')},
                     'rails': scope['rails'],
                     'm2': {'nodes': m2['nodes'], 'connected': m2['connected'], 'open': m2['open'], 'per_node': m2['per_node'], 'complete': m2['complete']},
                     'm3': scope['m3']},
           'drc_after_each_class': drc, 'class_records': recs, 'replay': replay,
           'replay_byte_identical': all(v['byte_identical'] for v in replay.values()),
           'critical_copper': {k: crit[k] for k in ('count', 'by_class', 'board_tracks', 'board_vias', 'min_width_nm', 'layers_used',
                                                    'not_in_board', 'changed_in_board', 'set_sha256')}}
    head = json.dumps(res, indent=1)
    items = ',\n'.join('  ' + json.dumps(i, sort_keys=True, separators=(',', ':')) for i in crit['items'])
    Path(out).write_text(head[:-2] + ',\n "items": [\n' + items + '\n ]\n}\n')
    json.loads(Path(out).read_text())
    print(json.dumps({'scope_complete': res['scope_complete'], 'replay_byte_identical': res['replay_byte_identical'],
                      'count': crit['count']}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
