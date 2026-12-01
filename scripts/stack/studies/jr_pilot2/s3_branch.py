"""JR pilot 2 branch records (brief Revision 3, DS-309): branch-b.json and branch-a.json from the branch folders. Host python.

Usage:
  s3_branch.py b PREP DIR REPLAY_DIR OUT.json
  s3_branch.py a PREP OUT.json ATTEMPT_DIR[:POST_DIR] ...   (POST_DIR is the replay of that attempt's session; omit it
                                                             when the attempt left no session)
A branch board's folder holds final/drc-summary.json, final/ratsnest.json, final/edges.json (complete native ratsnest
with the ends of each open connection), figures.json (s3_figures.py) and poses.json (s3_poses.py). The common base is
PREP/stage2b; with no session, branch A's board is its copy in .circuit-cache/jr-pilot2-a0/. Completed connections are the common base's native open edges minus the branch's. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
NO_SESSION_DIR = '.circuit-cache/jr-pilot2-a0'   # a copy of the common base with its final DRC, edges and figures
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')


def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    p = ROOT / p
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def board_view(d, common_edges):
    """The acceptance figures of one branch board folder."""
    drc, edges, figs, poses = (load(f'{d}/final/drc-summary.json'), load(f'{d}/final/edges.json'), load(f'{d}/figures.json'),
                               load(f'{d}/poses.json'))
    if drc is None or edges is None:
        return {'dir': d, 'missing': [f for f in ('final/drc-summary.json', 'final/edges.json') if load(f'{d}/{f}') is None]}
    pt = drc['per_type']
    by_net = {}
    for e in edges['edges']:
        by_net.setdefault(e['net'], []).append({'a': e['a'], 'b': e['b'], 'length_mm': e['length_mm']})
    return {'dir': d, 'board_sha256': sha(f'{d}/osc-jack-right.kicad_pcb'), 'native_open_edges': edges['native_unconnected_edges'],
            'completed_connections': common_edges - edges['native_unconnected_edges'], 'open_nets': len(by_net),
            'dangling': {'track_dangling': sum(v for k, v in pt.items() if k.startswith('track_dangling/')),
                         'via_dangling': sum(v for k, v in pt.items() if k.startswith('via_dangling/'))},
            'drc': {'rule_errors': drc['rule_errors'], 'schematic_parity_issues': drc['schematic_parity_issues'], 'per_type': pt,
                    'forbidden_types': {k: v for k, v in pt.items() if k.split('/')[0] in FORBIDDEN},
                    'fh12_clearance_items': len(drc['fh12_clearance_items'])},
            'figures': figs and {'vias': figs['copper']['vias'], 'track_length_mm_by_layer': figs['copper']['track_length_mm_by_layer'],
                                 'track_length_mm_by_class': figs['copper'].get('track_length_mm_by_class'),
                                 'segments_under_0_20_mm': len(figs['copper']['segments_under_0_20_mm']),
                                 'tracks_on_In1_In4': len(figs['copper']['tracks_on_In1_In4']),
                                 'zones': [{k: z[k] for k in ('name', 'net', 'layer', 'islands', 'largest_mm2')} for z in figs['zones']],
                                 'minus12v_In3_islands': next((z['island_list'] for z in figs['zones']
                                                               if z['net'] == '-12V' and z['layer'] == 'In3.Cu'), None)},
            'poses': poses and {k: poses[k] for k in ('footprints', 'moved_rotated_or_flipped', 'missing', 'added', 'uuid_changed', 'lock_changed')},
            'open_by_net': by_net}


def branch_b(prep, d, rep, out):
    common = load(f'{prep}/stage2b/edges-common.json')['native_unconnected_edges']
    run = load(f'{d}/branch-b-run.json')
    crit = {c: load(f'{d}/critical-b{c}.json') for c in ('1', '2', '3')}
    crit = {c: {k: v[k] for k in ('critical', 'present_unchanged')} | {'missing': len(v['missing_by_uuid']), 'changed': len(v['changed'])}
            for c, v in crit.items() if v}
    drcs = {c: load(f'{d}/drc-b{c}/drc-summary.json') for c in ('1', '2', '3')}
    drcs = {c: {k: v[k] for k in ('rule_errors', 'schematic_parity_issues')} for c, v in drcs.items() if v}
    view = board_view(d, common)
    recs = {c: load(f'{d}/rec-b{c}.json') for c in ('1', '2', '3')}
    cause = {}
    for r in filter(None, recs.values()):
        for x in r.get('connections_list', r.get('jobs', [])):
            if not x.get('ok'):
                cause.setdefault(x.get('net'), []).append(x.get('cause'))
    for n, es in view.get('open_by_net', {}).items():
        for e in es:
            e['cause'] = sorted(set(cause.get(n, []))) or ['not attempted or completed by another connection; see rec-b*.json']
    # reproducibility: every class record, proposal and board of the second run, byte for byte
    files = sorted({p.name for p in (ROOT / d).glob('prop-b*.json')} | {p.name for p in (ROOT / d).glob('board-after-b*.kicad_pcb')})
    rep_run = load(f'{rep}/branch-b-run.json') if rep else None
    repro = {f: {'first': sha(f'{d}/{f}'), 'second': sha(f'{rep}/{f}') if rep else None} for f in files}
    for v in repro.values():
        v['byte_identical'] = v['first'] is not None and v['first'] == v['second']
    compared = {f: v for f, v in repro.items() if v['second'] is not None}
    d1, d2 = load(f'{d}/final/drc-summary.json'), load(f'{rep}/final/drc-summary.json') if rep else None
    keys = ('schematic_parity_issues', 'per_type', 'unconnected_items', 'rule_errors')
    drc_same = d2 is not None and all(d1[k] == d2[k] for k in keys)
    res = {'branch': 'B', 'status': 'UNVALIDATED DRAFT', 'common_base_open_edges': common, 'run': run, 'process_sec': run['process_sec'],
           'after_each_class': {'drc': drcs, 'critical_copper': crit}, 'board': view,
           'reproducibility': {'second_run_dir': rep, 'second_run_classes': sorted(rep_run['classes']) if rep_run else None,
                               'files': repro, 'compared': len(compared),
                               'final_drc_equal': drc_same, 'final_drc_basis': 'parity, per-type counts (courtyard types among them), unconnected and error counts',
                               'byte_identical': bool(compared) and all(v['byte_identical'] for v in compared.values()) and drc_same}}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'open': view.get('native_open_edges'), 'completed': view.get('completed_connections'), 'process_sec': run['process_sec'],
                      'repro': res['reproducibility']['byte_identical']}))


def branch_a(prep, out, specs):
    common = load(f'{prep}/stage2b/edges-common.json')['native_unconnected_edges']
    attempts = []
    for s in specs:
        a_dir, _, post = s.partition(':')
        a = load(f'{a_dir}/attempt.json')
        dsn = load(f'{a_dir}-dsn/dsn-check.json') or load(f'{a_dir}/dsn-check.json')
        r = {'attempt': a, 'dsn_check': dsn and {k: dsn.get(k) for k in ('structure_keepouts', 'matched_by_group', 'unmatched', 'wire_keepouts',
                                                                          'image_keepouts', 'stop')}}
        if post:
            ci = load(f'{post}/critical-import.json')
            r['replay'] = {'dir': post, 'critical_import': ci and {k: ci[k] for k in ('critical', 'present_unchanged')}
                           | {'missing': len(ci['missing_by_uuid']), 'changed': len(ci['changed'])},
                           'board': board_view(post, common)}
        attempts.append(r)
    with_board = [r for r in attempts if 'replay' in r and r['replay']['board'].get('native_open_edges') is not None]
    best = min(with_board, key=lambda r: (r['replay']['board']['native_open_edges'], r['replay']['board']['figures']['vias'])) if with_board else None
    runtime = sum((r['attempt']['route_py'].get('router_runtime_sec') or 0) for r in attempts)
    res = {'branch': 'A', 'status': 'UNVALIDATED DRAFT', 'common_base_open_edges': common, 'attempts': attempts,
           'router_runtime_sec_sum': round(runtime, 3),
           'branch_board': best['replay']['dir'] if best else NO_SESSION_DIR,
           'branch_board_rule': 'the attempt with a session with the fewest open connections, then the fewest vias; none: the common base, routing nothing',
           'board': best['replay']['board'] if best else board_view(NO_SESSION_DIR, common) | {'note': 'no attempt produced a session: branch A '
                                                                                                   'routed nothing; its board is the common base'}}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'attempts': len(attempts), 'board': res['branch_board'], 'open': res['board'].get('native_open_edges'), 'runtime': runtime}))


if __name__ == '__main__':
    if sys.argv[1] == 'b':
        branch_b(*sys.argv[2:6])
    else:
        branch_a(sys.argv[2], sys.argv[3], sys.argv[4:])
