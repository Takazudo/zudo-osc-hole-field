"""JR pilot 2 result.json: every acceptance row of the brief (Revision 3, DS-309) from the stage records. Host python.

Usage: s3_result.py OUT.json
Reads the study's stage0.json, resume.json, prep.json, critical.json, prefan.json, branch-b.json and branch-a.json,
the preparation folder .circuit-cache/jr-pilot2-prep/ and its replay .circuit-cache/jr-pilot2-r2/, checks the inputs
again (s0_seed.py check) and the git status from the start commit, and diffs the copied scripts against pilot 1 at
cf0a3ed1. The result board is the branch board with the fewest open connections, then the fewest vias.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
REL = 'scripts/stack/studies/jr_pilot2/'
START = '84753730'
P1_COMMIT = 'cf0a3ed1'
PREP, R2 = '.circuit-cache/jr-pilot2-prep', '.circuit-cache/jr-pilot2-r2'
PY = '/home/user/venv312/bin/python'


def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    p = ROOT / p
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def critical_nets(st0):
    c = st0['item7_critical_nets']
    fam = {}
    for n in c['link_nets']['nets']:
        fam.setdefault(n['net'], set()).add('link (FH12)')
    for p in c['bypass_pairs_M1']['pairs']:
        fam.setdefault(p['net'], set()).add('M1')
    for s in c['inverting_nodes_M2']['pad_sets']:
        fam.setdefault(s['net'], set()).add('M2')
    for n in c['jack_pot_nets_M3']['nets']:
        fam.setdefault(n['net'], set()).add('M3')
    for n in c['rails']['nets']:
        fam.setdefault(n, set()).add('rail')
    for n in c['rails']['local_reference_nets']['nets']:
        fam.setdefault(n['net'], set()).add('reference')
    return {k: sorted(v) for k, v in fam.items()}


def scripts_diff():
    """Each pilot 2 script against the pilot 1 script of the same name at cf0a3ed1 (git diff --numstat)."""
    p1 = set(git('ls-tree', '--name-only', P1_COMMIT, 'scripts/stack/studies/jr_pilot/').split())
    out = {}
    for f in sorted(D.iterdir()):
        if f.suffix not in ('.py', '.sh'):
            continue
        src = f'scripts/stack/studies/jr_pilot/{f.name}'
        if src not in p1:
            out[f.name] = {'copied': False}
            continue
        ns = subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                            input=git('show', f'{P1_COMMIT}:{src}')).stdout.split()
        out[f.name] = {'copied': True, 'added_lines': int(ns[0]) if ns else 0, 'removed_lines': int(ns[1]) if ns else 0}
    return out


def method(name, sec, completed, k_edges, basis):
    fig = round(sec / completed, 3) if completed else None
    return {'branch': name, 'time_sec': sec, 'time_basis': basis, 'completed_connections': completed,
            'seconds_per_completed_connection': fig if fig is not None else 'not defined',
            'k_native_open_edges': k_edges, 'k_estimate_sec': round(fig * k_edges, 1) if fig is not None else 'not defined',
            'k_estimate_basis': 'figure times K native open edges, linear (ASSUMED)'}


def main(out):
    st0, resume, prep, crit, pre = (load(D / f) for f in ('stage0.json', 'resume.json', 'prep.json', 'critical.json', 'prefan.json'))
    bb, ba = load(D / 'branch-b.json'), load(D / 'branch-a.json')
    rows = {}
    # Inputs
    seed = subprocess.run([PY, str(D / 's0_seed.py'), 'check', '/dev/stdout'], cwd=ROOT, capture_output=True, text=True)
    changed = [l for l in git('diff', '--name-status', START, '--').splitlines() if not l.split('\t')[-1].startswith(REL)]
    status = [s for s in git('status', '--porcelain').splitlines() if not s[3:].startswith(REL)]
    rows['Inputs'] = row('PASS' if seed.returncode == 0 and resume['pass'] and not changed and not status else 'FAIL',
                         {'start_commit': START, 'resume_check': {k: resume[k] for k in ('pass',) if k in resume},
                          'inputs_check_now_exit': seed.returncode, 'tracked_changes_since_start_outside_study': changed,
                          'git_status_outside_study': status,
                          'commits_since_start': git('log', '--format=%h %s', f'{START}..HEAD').splitlines()})
    sd = scripts_diff()
    rows['Scripts'] = row('RECORDED', {'against': f'scripts/stack/studies/jr_pilot/ at {P1_COMMIT}', 'files': sd,
                                       'changes_beyond_paths_and_terms': 'listed in the README section on the scripts'})
    # branch boards
    boards = {'A': ba['board'] if ba else None, 'B': bb['board'] if bb else None}
    cand = [(k, v) for k, v in boards.items() if v and v.get('native_open_edges') is not None and v.get('figures')]
    res_k, res_b = min(cand, key=lambda kv: (kv[1]['native_open_edges'], kv[1]['figures']['vias'])) if cand else (None, None)
    poses = {k: v.get('poses') for k, v in boards.items() if v}
    moved = {k: p and (p['moved_rotated_or_flipped'] or p['missing'] or p['added'] or p['lock_changed']) for k, p in poses.items()}
    rows['Placement'] = row('PASS' if poses and all(p is not None for p in poses.values()) and not any(moved.values()) else 'FAIL',
                            {k: p and {kk: (len(vv) if isinstance(vv, list) else vv) for kk, vv in p.items()} for k, p in poses.items()})
    d1 = prep['drc_end_of_stage1']
    rows['Preparation'] = row('PASS' if not d1['rule_errors'] and not d1['schematic_parity_issues'] else 'FAIL',
                              {'record': 'prep.json', 'stage1_board_equal_on_resume': resume.get('stage1', {}).get('equal'),
                               'drc_end_of_stage1': {k: d1[k] for k in ('rule_errors', 'schematic_parity_issues')}})
    sc = crit['scope_complete']
    drc_ok = all(not v['rule_errors'] and not v['schematic_parity_issues'] for v in crit['drc_after_each_class'].values())
    rows['Critical nets, stage 2'] = row('PASS' if drc_ok and all(sc.values()) else 'FAIL',
                                         {'complete_by_class': sc, 'stop': not (drc_ok and sc.get('escapes') and sc.get('m1')),
                                          'note': 'an incomplete class 3 to 6 fails this row; the run continued through stage 2b and both branches (brief)', 'drc_after_each_class': {k: {kk: v[kk] for kk in ('rule_errors', 'schematic_parity_issues')}
                                                                                           for k, v in crit['drc_after_each_class'].items()},
                                          'by_class': crit['critical_copper'] if 'critical_copper' in crit else None,
                                          'taps_no_site': crit['class_records']['taps']['no_site'],
                                          'dist_open': crit['class_records']['dist']['open'],
                                          'm2_open': [n.get('net') for n in crit['scope']['m2']['open']],
                                          'm2_rung_counts': crit['class_records'].get('m2', {}).get('rung_counts')})
    rows['Against earlier runs'] = row('RECORDED', {'against_rev2_run': {c: {k: v[k] for k in ('equal', 'common', 'only_this_run', 'only_other')}
                                                                         for c, v in crit['against_rev2_run'].items()},
                                                    'against_pilot1': {c: {k: v[k] for k in ('equal', 'common', 'only_this_run', 'only_other')}
                                                                       for c, v in crit['against_pilot1'].items()}})
    rows['Against earlier runs']['status'] = 'PASS' if all(v['equal'] for v in crit['against_rev2_run'].values()) else 'DIFFERENCES LISTED'
    pd = pre['drc']
    rows['Pre-fan'] = row('PASS' if not pd['rule_errors'] and not pd['schematic_parity_issues'] and pre['critical_unchanged'] else 'FAIL',
                          {k: pre[k] for k in ('set_size', 'vias_placed', 'pins_not_placed', 'not_placed_by_reason', 'drc', 'critical_unchanged',
                                               'common_base') if k in pre})
    if bb:
        cls_ok = all(not v['rule_errors'] and not v['schematic_parity_issues'] for v in bb['after_each_class']['drc'].values()) and \
            all(v['missing'] == 0 and v['changed'] == 0 for v in bb['after_each_class']['critical_copper'].values())
        rows['Branch B'] = row('PASS' if cls_ok else 'FAIL', {'classes': {c: {k: v[k] for k in ('name', 'connections', 'completed', 'open_by_cause', 'process_sec',
                                                                                              'safety_stop_index', 'completed_connection_index', 'blocks', 'stage2_leftovers')}
                                                                          for c, v in bb['run']['classes'].items()},
                                                              'after_each_class': bb['after_each_class']})
    else:
        rows['Branch B'] = row('NOT RUN', 'no branch-b.json')
    if ba:
        rows['Branch A'] = row('RECORDED', {'attempts': [{k: r['attempt'].get(k) for k in ('dir', 'flags', 'threads', 'nproc', 'time_limit_sec', 'exit_code',
                                                                                          'wall_sec', 'queue_wait_sec', 'session', 'routing_pass_count', 'routing_pass_lines')}
                                                         | {'router_runtime_sec': r['attempt']['route_py'].get('router_runtime_sec'),
                                                            'sampled_peak_memory_mb': r['attempt']['route_py'].get('sampled_peak_memory_mb'),
                                                            'status': r['attempt']['route_py'].get('status'),
                                                            'critical_import': r.get('replay', {}).get('critical_import'), 'dsn_check': r.get('dsn_check')}
                                                         for r in ba['attempts']], 'branch_board': ba['branch_board']})
        bad = [r for r in ba['attempts'] if r.get('replay') and r['replay']['critical_import'] and
               (r['replay']['critical_import']['missing'] or r['replay']['critical_import']['changed'])]
        rows['Branch A']['status'] = 'FAIL' if bad else 'PASS'
    else:
        rows['Branch A'] = row('NOT RUN', 'no branch-a.json')
    rows['Completion'] = row('PASS' if res_b and res_b['native_open_edges'] == 0 else 'FAIL',
                             {k: v and {'native_open_edges': v.get('native_open_edges'), 'open_nets': v.get('open_nets'), 'dangling': v.get('dangling'),
                                        'open_list': v.get('open_by_net')} for k, v in boards.items()} | {'target': 0, 'result_branch': res_k})
    fam = critical_nets(st0)
    open_crit = {n: {'families': fam[n], 'open': e} for n, e in (res_b or {}).get('open_by_net', {}).items() if n in fam}
    rows['Critical nets, final'] = row('PASS' if res_b and not open_crit else 'FAIL',
                                       {'result_branch': res_k, 'critical_nets': len(fam), 'open': len(open_crit), 'open_list': open_crit,
                                        'diagnostic': 'M2 open pads: critical.json scope.m2 and class_records.m2.open_pad_diagnostic'})
    pl = {}
    for k, v in boards.items():
        f = v and v.get('figures')
        if not f:
            continue
        z = {(x['name'].split(':')[-2] if ':' in x['name'] else x['name'], x['layer']): x for x in f['zones']}
        agnd = [x for x in f['zones'] if 'agnd_plane' in x['name'] and x['layer'] == 'In1.Cu']
        p12 = [x for x in f['zones'] if '+12V_plane' in x['name'] and x['layer'] == 'In4.Cu']
        pl[k] = {'tracks_on_In1_In4': f['tracks_on_In1_In4'], 'agnd_plane_islands': [x['islands'] for x in agnd],
                 '+12V_plane_islands': [x['islands'] for x in p12], 'minus12v_In3_islands': f['minus12v_In3_islands'],
                 'islands_record': load(f"{v['dir']}/final/islands.json") and {kk: load(f"{v['dir']}/final/islands.json")[kk] for kk in ('count', 'needing_join')}}
    ok_pl = bool(pl) and all(p['tracks_on_In1_In4'] == 0 and p['agnd_plane_islands'] == [1] and p['+12V_plane_islands'] == [1]
                             and not (p['islands_record'] or {}).get('needing_join') for p in pl.values())
    rows['Planes'] = row('PASS' if ok_pl else 'FAIL', pl)
    forb = res_b and res_b['drc']['forbidden_types']
    rows['DRC, new copper'] = row('PASS' if res_b and not forb else 'FAIL',
                                  {k: v and v.get('drc') for k, v in boards.items()} | {'result_branch': res_k,
                                   'other_type_causes': {'track_dangling': 'stage 2 and 2b stubs and vias whose onward route the branch did not supply',
                                                         'via_dangling': 'stage 2b pre-fan vias and stage 2 class vias not reached by the branch',
                                                         'silk_*': 'footprint artwork (library), not copper', 'lib_footprint_*': 'library comparison',
                                                         'unconnected_items': 'the open connections of the Completion row'},
                                   'capped_counts': 'kicad-cli reports every item with --severity-all; no type is capped'})
    rows['Parity'] = row('PASS' if res_b and res_b['drc']['schematic_parity_issues'] == 0 else 'FAIL',
                         {k: v and v.get('drc', {}).get('schematic_parity_issues') for k, v in boards.items()})
    m1 = crit['class_records'].get('m1', {})
    rows['Figures'] = row('PASS' if all((v or {}).get('figures', {}) is None or v['figures']['segments_under_0_20_mm'] == 0 for v in boards.values()) else 'FAIL',
                          {'per_branch': {k: v and v.get('figures') and {kk: v['figures'][kk] for kk in ('vias', 'track_length_mm_by_layer', 'track_length_mm_by_class',
                                                                                                         'segments_under_0_20_mm')} for k, v in boards.items()},
                           'inverting_nodes': crit['class_records'].get('m2', {}).get('nodes'),
                           'crossings': crit['scope']['dist']['crossings'], 'crossings_per_node': crit['scope']['dist']['crossings_per_node'],
                           'm1_via_distances': m1.get('opposite_face')})
    k_edges = st0['item6_counts']['boards'][1]['native_unconnected_edges'] if len(st0['item6_counts']['boards']) > 1 else None
    meth = {}
    if bb:
        meth['B'] = method('B', bb['process_sec'], bb['board']['completed_connections'], k_edges, 'process time of branch B (s3b_route.py), queue waits apart')
    if ba:
        meth['A'] = method('A', ba['router_runtime_sec_sum'], ba['board']['completed_connections'], k_edges,
                           'router_runtime_sec summed over attempts, queue waits apart')
    rows['Method'] = row('RECORDED', meth)
    s2_rep = crit['replay_byte_identical'] and pre.get('replay_byte_identical')
    rows['Reproducibility'] = row('PASS' if s2_rep and bb and bb['reproducibility']['byte_identical'] else 'FAIL',
                                  {'stage2_byte_identical': crit['replay_byte_identical'], 'stage2b_byte_identical': pre.get('replay_byte_identical'),
                                   'stage2b_replay': pre.get('replay'), 'branch_b': bb and bb['reproducibility'],
                                   'branch_b_second_run_scope': bb and ('classes 1 and 2 only: the first run took more than 7,200 s'
                                                                        if bb['process_sec'] > 7200 else 'all classes'),
                                   'branch_a': 'replayed from each kept session (prepare, then route_kicad.py finish); no second router run'})
    req = {'stacked_pairs': {'taps_record': crit['class_records']['taps']['stacked_pairs'], 'dist_record': crit['class_records']['dist']['stacked_pairs']},
           'rung4_pads': crit['class_records'].get('m2', {}).get('rung4_pads'),
           'm2_over_10mm': crit['class_records'].get('m2', {}).get('placement_requests'),
           'pins_not_prefanned': pre.get('not_placed')}
    rows['Requests'] = row('RECORDED', req)
    gate = ('Inputs', 'Placement', 'Preparation', 'Parity')
    fails = [k for k in gate + ('Critical nets, stage 2',) if rows[k]['status'] == 'FAIL']
    rows['Exit'] = row('FAIL' if fails else 'PASS', {'failed_gate_rows': fails, 'stops': []})
    rows['Durable copy'] = row('RECORDED', {'folder': '/mnt/project-files/osc-fh12-variant/jr-pilot2/', 'hash_list': 'SHA256SUMS there, written after this record'})
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot2-routing-brief-20261201.md Revision 3 (DS-309)', 'status': 'UNVALIDATED DRAFT',
           'start_commit': START, 'result_branch': res_k, 'result_board': res_b and res_b['dir'], 'result_board_sha256': res_b and res_b.get('board_sha256'),
           'acceptance': rows,
           'not_run': ['electrical checks of the routed copper: current, voltage drop, return paths, crosstalk, stability, including the effect of vias '
                       'on inverting nodes and of distribution crossings over them',
                       'plane and stitching review beyond the island count',
                       "the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging",
                       'via-in-pad qualification at TP990013, TP990015 and TP990017 (load_terminal_transfer, #38, #65)',
                       'neck-down routing; the DS-299 trigger is met and only recorded', 'finishing by finish_routes.py on either branch',
                       'placement changes on JR: requests only', "#59 output-protection geometry; qualified 'M1 by via' sites",
                       'physical fit and any first article', 'JL, K, P and EL routing']}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
