"""JR pilot 3 result (brief Revision 1, DS-312): route.json (per class) and result.json (every acceptance row). Host python.

Usage: s3_result.py ROUTE_JSON RESULT_JSON
Reads the study's stage0.json, prep.json and open-edges.json, the route folder .circuit-cache/jr-pilot3-route/ (stage2
class records, DRC, keep and island records; stage3 final checks), the second run .circuit-cache/jr-pilot3-r2/ with
its preparation .circuit-cache/jr-pilot3-r2-prep/, the heavy-guard logs in .circuit-cache/jr-pilot3-logs/, and pilot
2's records at 605351c0 through git show. It checks the inputs again (s0_seed.py check) and the git status from the
start commit, and diffs the copied scripts against pilot 2 at 605351c0. Unvalidated draft tooling.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
REL = 'scripts/stack/studies/jr_pilot3/'
START = '2cbe4b01'
P2 = '605351c0'
P2_REL = 'scripts/stack/studies/jr_pilot2/'
PREP, RT = '.circuit-cache/jr-pilot3-prep', '.circuit-cache/jr-pilot3-route'
R2P, R2 = '.circuit-cache/jr-pilot3-r2-prep', '.circuit-cache/jr-pilot3-r2'
LOGS = '.circuit-cache/jr-pilot3-logs'
PY = '/home/user/venv312/bin/python'
NAMES = ['escapes', 'm1', 'm2', 'm3', 'local', 'fanout', 'link', 'dist', 'rest']
TITLES = ['FH12 escapes', 'Bypass (M1)', 'Inverting nodes (M2)', 'Jack and pot nets (M3)', 'Local connections', 'Fan-out', 'Link nets',
          'Rail distribution', 'Remainder']
P2_CLASS = {'escapes': 'FH12 escapes', 'm1': 'Bypass (M1)'}
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
# Every change of the copied scripts beyond paths and terms (jr-pilot2 -> jr-pilot3 path and guard names). The diff is
# in the Scripts row; this list says what each change is.
CHANGES = [
    {'file': 's0_seed.py, s0_run.sh, s0_assemble.py, s1_record.py', 'what': 'rewritten for the pilot 3 inputs: the durable seed, the '
     'pins of the allocation and lock, pilot 2 records at 605351c0 and census.json at 26ceffbe; the netlist compared with pilot 2\'s '
     'without its date line and with the stage 0 source folder name mapped (jr-pilot3-s0 -> jr-pilot2-s0); the 14 known '
     'items_not_allowed as the allowance; pilot 2 stage 0 items 3, 4, 6 and 7 carried'},
    {'file': 's2_run.sh', 'what': 'rewritten: the nine classes of DS-312 in order, with after each class the DRC gate, the earlier-copper '
     'check (s2_keep.py), the completeness check of classes 1 and 2, the -12V island count and join, and the safety-stop break'},
    {'file': 's2_route.py', 'what': 'no rung 4 for M2 (a node left open goes to class 9); dist takes its deferred rail pins from the '
     'class 6 fan-out record (rail_pins_no_site) instead of the pilot 2 taps record; dist UUID tags renamed jr-pilot3-s2-dist; '
     'process_sec added to the record'},
    {'file': 's2_route.py, s3b_route.py', 'what': 'the UUID tags jr-pilot2-s2-m2, jr-pilot2-s2-taps and jr-pilot2-b are kept as in pilot 2 '
     '(not renamed), so equal copper has equal UUIDs; escapes, M1 and M3 tags (jr-pilot-s2-*) were never pilot-specific'},
    {'file': 's2_local.py, s2_fanout.py, s2_netroute.py, s2_keep.py', 'what': 'new: classes 5, 6, 7 and 9 and the earlier-copper check'},
    {'file': 's2_netroute.py', 'what': 'fix after the class 9 STOP (authorised by the coordinator as a script correctness fix, not a '
     'change of terms): the grid clearance is the routed net\'s net-class clearance plus 0.01 mm (Default 0.21, Rails and Ground 0.26) '
     'instead of 0.21 mm for every net. Only class 9 routed rail nets through this script (class 7 routed link nets only, all Default, '
     'whose clearance is unchanged), so stage 2 was resumed from class 9 on board-after-8; the second run checks class 7 under the '
     'fixed script. The STOP run\'s board is kept in the durable folder as stage2/board-at-stop-after-9.kicad_pcb and its error in stop.json; its class 9 proposal, record and DRC summary were replaced there by the resumed ones (the originals\' hashes are in durable-files.sha256 at 808c95d0).'},
    {'file': 's3_run.sh, s3_ends.py, s3_sort.py, s3_result.py, s3_kzones.py', 'what': 'new: stage 3 final checks, the sort of open edges, copper use, the zoned K recount (result review 2717f72b) and '
     'this record'},
]
TERMS = [
    {'term': 'classes 1 and 2 "as pilot 2, expected equal"', 'applied_as': 'pilot 2 scripts, margins and budgets unchanged (not the 0.01 mm '
     'added margin of classes 5 to 9), so the copper can be equal'},
    {'term': 'M3 "as pilot 2"', 'applied_as': 'pilot 2 s2_route.m3 unchanged'},
    {'term': 'M2 rungs 1 to 3', 'applied_as': 'pilot 2 rungs 1 to 3 unchanged (clearance margin of pilot 2 M2)'},
    {'term': 'every clearance check adds 0.01 mm (classes 5 to 9)', 'applied_as': 'grid clearance 0.21 mm, hole 0.26, edge 0.51; exact checks '
     'with a 0.01 mm margin'},
    {'term': 'link nets: In2.Cu tried first', 'applied_as': 'one search per connection with layer cost In2.Cu 1.0, In3.Cu 1.5, F.Cu and '
     'B.Cu 3.0'},
    {'term': 'rail distribution: any rail edge left by class 6', 'applied_as': 'the rail pins fan-out left with no site '
     '(rec-6-fanout.json rail_pins_no_site) are the deferred pins of the pilot 2 distribution class'},
    {'term': 'fan-out: a +12V, -12V or AGND pin gets a stub and class via', 'applied_as': 'one via per rail island; a pin whose island '
     'already has a via or plated hole is skipped'},
]


def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    p = ROOT / p
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def p2(name):
    return json.loads(git('show', f'{P2}:{P2_REL}{name}'))


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def guard_secs(log):
    p = ROOT / log
    if not p.exists():
        return None
    m = re.findall(r'heavy-guard: verdict=\S+ exit=\S+ secs=(\d+)', p.read_text(errors='replace'))
    return int(m[-1]) if m else None


def guard_wait(log):
    p = ROOT / log
    if not p.exists():
        return None
    m = re.findall(r'heavy-guard: still waiting \((\d+)s so far\)', p.read_text(errors='replace'))
    return {'last_logged_wait_sec': int(m[-1]) if m else 0, 'queued': 'heavy-guard: queued' in p.read_text(errors='replace')}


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
    have = set(git('ls-tree', '--name-only', P2, P2_REL).split())
    out = {}
    for f in sorted(D.iterdir()):
        if f.suffix not in ('.py', '.sh'):
            continue
        src = f'{P2_REL}{f.name}'
        if src not in have:
            out[f.name] = {'copied': False}
            continue
        old = git('show', f'{P2}:{src}')
        mapped = old.replace('jr-pilot2-', 'jr-pilot3-').replace('jr_pilot2', 'jr_pilot3').replace('JR pilot 2', 'JR pilot 3')
        ns = lambda a: subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                                      input=a).stdout.split()
        raw, beyond = ns(old), ns(mapped)
        out[f.name] = {'copied': True, 'added_lines': int(raw[0]) if raw else 0, 'removed_lines': int(raw[1]) if raw else 0,
                       'beyond_paths_added': int(beyond[0]) if beyond else 0, 'beyond_paths_removed': int(beyond[1]) if beyond else 0}
    return out


def geom_key(x):
    if x['kind'] == 'segment':
        return ('segment', x['net'], x['layer'], tuple(x['start_nm']), tuple(x['end_nm']), x['width_nm'])
    return ('via', x['net'], tuple(x['at_nm']), x['diameter_nm'], x['drill_nm'])


def compare_p2(cls, crit2):
    mine = load(f'{RT}/stage2/prop-{NAMES.index(cls) + 1}-{cls}.json')['copper']
    other = [x for x in crit2['items'] if x['class'] == P2_CLASS[cls]]
    a = {geom_key(x): x['uuid'] for x in mine}
    b = {geom_key(x): x['uuid'] for x in other}
    only_a, only_b = sorted(set(a) - set(b), key=str), sorted(set(b) - set(a), key=str)
    same_uuid = sum(a[k] == b[k] for k in set(a) & set(b))
    return {'this_run_items': len(a), 'pilot2_items': len(b), 'common_geometry': len(set(a) & set(b)), 'common_with_equal_uuid': same_uuid,
            'only_this_run': [list(map(str, k)) for k in only_a][:50], 'only_pilot2': [list(map(str, k)) for k in only_b][:50],
            'equal': not only_a and not only_b and same_uuid == len(a),
            'basis': 'kind, net, layer, end points or centre, width or diameter and drill of every track and via; UUIDs compared on the common set'}


def per(sec, completed, k_edges):
    fig = round(sec / completed, 3) if sec is not None and completed else None
    return {'time_sec': sec, 'completed_connections': completed, 'seconds_per_completed_connection': fig if fig is not None else 'not defined',
            'k_estimate_sec': round(fig * k_edges, 1) if fig is not None else 'not defined'}


def class_summary(n, c, rec):
    s = {'order': n, 'class': c, 'title': TITLES[n - 1], 'process_sec': rec.get('process_sec'), 'segments': rec.get('segments'), 'vias': rec.get('vias')}
    if c == 'escapes':
        s.update({'connections': len(rec['lands']), 'completed': sum(x['ok'] for x in rec['lands']), 'open_by_cause': {} if not rec['failed'] else
                  {'failed': len(rec['failed'])}, 'link_stub_end_vias': rec['link_stub_end_vias'],
                  'process_sec': 'not recorded by s2_escapes.py (pilot 2 script, unchanged); in the wall time'})
    elif c == 'm1':
        s.update({'connections': len(rec['pairs']), 'completed': len(rec['pairs']) - len(set(rec['link_failed']) | set(rec['via_failed'])),
                  'open_by_cause': {'link failed': len(rec['link_failed']), 'via failed': len(rec['via_failed'])}})
    elif c == 'm2':
        nodes = rec['nodes']
        pads = [x for nd in nodes for x in nd['pads']]
        s.update({'connections': len(nodes), 'completed': sum(nd['complete'] for nd in nodes), 'unit': 'inverting nodes',
                  'pads': len(pads), 'pads_joined': sum(bool(x.get('ok')) for x in pads), 'rung_counts': rec['rung_counts'],
                  'pads_by_rung_joined': {str(k): sum(1 for x in pads if x.get('rung') == k and x.get('ok')) for k in (1, 2, 3)},
                  'open_nodes': [{'net': nd['net'], 'amp_pin': nd['amp_pin'],
                                  'open_pads': [{k: x.get(k) for k in ('pad', 'distance_mm', 'face', 'rung', 'rung3_reason')} for x in nd['pads'] if not x.get('ok')]}
                                 for nd in nodes if not nd['complete']],
                  'open_by_cause': {'node left for class 9': sum(not nd['complete'] for nd in nodes)},
                  'per_pad': [{'node': nd['amp_pin'], **{k: x.get(k) for k in ('pad', 'distance_mm', 'face', 'rung', 'ok', 'method', 'length_mm', 'vias', 'layers')}}
                              for nd in nodes for x in nd['pads']]})
    elif c == 'm3':
        s.update({'connections': len(rec['jobs']), 'completed': len(rec['jobs']) - len(rec['failed']), 'open_by_cause': {'no path': len(rec['failed'])} if rec['failed'] else {},
                  'jobs': rec['jobs']})
    elif c == 'local':
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'methods', 'open_edges_considered', 'limit_mm', 'budget_expansions')})
    elif c == 'fanout':
        s.update({k: rec[k] for k in ('pins_at_open_edge_ends', 'parts', 'connections', 'completed', 'open_by_cause', 'skipped', 'sited_by_reach',
                                      'sited_cumulative', 'via_in_pad', 'one_pad_parts', 'by_target', 'not_sited_by_reason', 'rail_pins_no_site')})
    elif c == 'dist':
        s.update({'connections': None, 'deferred_pins': len(rec['deferred_pins']), 'failed': rec['failed'], 'open': rec['open'],
                  'open_cause': {k: v for k, v in rec['open_cause'].items() if k in rec['failed'] or any(k in f for f in rec['failed'])},
                  'crossings': rec['crossings'], 'crossings_per_node': rec['crossings_per_node'], 'violations_final': rec['violations_final'],
                  'rounds': len(rec['rounds']), 'completed': None,
                  'open_by_cause': {'open (see open and open_cause)': len(rec['failed'])},
                  'note': 'the class works by nets and islands, not one connection list; see open'})
    else:
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'retry', 'safety_stop_index', 'completed_connection_index',
                                      'layers', 'layer_cost', 'clearance_mm', 'budget_expansions', 'retry_budget_expansions', 'blocks', 'left_by_class')
                  if k in rec})
    return s


def main(route_out, result_out):
    st0, prep, oe = load(f'{REL}stage0.json'), load(f'{REL}prep.json'), load(f'{REL}open-edges.json')
    s2, s3 = f'{RT}/stage2', f'{RT}/stage3'
    ran = [(n, c) for n, c in enumerate(NAMES, 1) if load(f'{s2}/rec-{n}-{c}.json')]
    recs = {c: load(f'{s2}/rec-{n}-{c}.json') for n, c in ran}
    after = {}
    for n, c in ran:
        a = {}
        for lab in (str(n), f'{n}j'):
            drc = load(f'{s2}/drc-{lab}/drc-summary.json')
            if drc is None:
                continue
            keep = load(f'{s2}/keep-{lab}.json')
            isl = load(f'{s2}/islands-{lab}.json')
            a[lab] = {'drc': {k: drc[k] for k in ('rule_errors', 'schematic_parity_issues')},
                      'earlier_copper': keep and {k: keep[k] for k in ('items', 'missing', 'changed', 'unchanged')},
                      'minus12v_In3': isl and {'islands': isl['count'], 'main_fill_mm2': isl['islands'][0]['area_mm2'] if isl['islands'] else None,
                                               'needing_join': [{k: v for k, v in x.items() if k in ('area_mm2', 'bbox_mm')} for x in isl['needing_join']]}}
        jp = load(f'{s2}/rec-{n}j-join12.json')
        if jp:
            a['join12'] = jp
        after[c] = a
    classes = [class_summary(n, c, recs[c]) | {'after_class': after[c]} for n, c in ran]
    stop_file = ROOT / s2 / 'safety-stop-class'
    route = {'schema_version': 1, 'brief': 'mc04-jr-pilot3-routing-brief-20261201.md Revision 1 (DS-312)', 'status': 'UNVALIDATED DRAFT',
             'route_dir': RT, 'board_stage2_sha256': sha(f'{s2}/board-stage2.kicad_pcb'),
             'safety_stop_class': stop_file.read_text().strip() if stop_file.exists() else None,
             'process_sec_total': round(sum(x['process_sec'] for x in classes if isinstance(x['process_sec'], (int, float))), 3),
             'classes': classes}
    Path(route_out).write_text(json.dumps(route, indent=1) + '\n')

    rows = {}
    seed = subprocess.run([PY, str(D / 's0_seed.py'), 'check', '/dev/stdout'], cwd=ROOT, capture_output=True, text=True)
    own = git('log', '--format=%H', f'{START}..HEAD', '--', REL).split()
    changed = sorted({f'{c[:8]} {f}' for c in own for f in git('show', '--name-only', '--format=', c).split() if not f.startswith(REL)})
    others = [l for l in git('log', '--format=%h %s', f'{START}..HEAD').splitlines() if not any(c.startswith(l.split()[0]) for c in own)]
    status = [s for s in git('status', '--porcelain').splitlines() if not s[3:].startswith(REL)]
    lock = [x for x in git('diff', '--name-only', START, '--', 'design/grid/placements.lock.json').split()]
    rows['Inputs'] = row('PASS' if seed.returncode == 0 and st0['inputs_after'].get('all_equal', True) and not changed and not status and not lock else 'FAIL',
                         {'start_commit': START, 'inputs_check_now_exit': seed.returncode, 'lock_changed_since_start': lock,
                          'study_commits_changing_files_outside_study': changed, 'git_status_outside_study': status,
                          'study_commits_since_start': git('log', '--format=%h %s', f'{START}..HEAD', '--', REL).splitlines(),
                          'other_commits_since_start': others})
    rows['Scripts'] = row('RECORDED', {'against': f'{P2_REL} at {P2}', 'mapping': 'jr-pilot2- -> jr-pilot3-, jr_pilot2 -> jr_pilot3, JR pilot 2 -> JR pilot 3',
                                       'files': scripts_diff(), 'changes_beyond_paths_and_terms': CHANGES, 'term_applications': TERMS})
    poses = load(f'{s3}/poses.json')
    rows['Placement'] = row('PASS' if poses and not (poses['moved_rotated_or_flipped'] or poses['missing'] or poses['added'] or poses['lock_changed'] or poses['uuid_changed'])
                            else 'FAIL', poses and {k: (len(v) if isinstance(v, list) else v) for k, v in poses.items()})
    d1 = prep['drc']
    rows['Preparation'] = row('PASS' if prep['pass'] and prep['equal_to_pilot2'] and not d1['rule_errors'] and not d1['schematic_parity_issues'] else 'FAIL',
                              {'record': 'prep.json', 'board_sha256': prep['board_sha256'], 'equal_to_aaea92b8': prep['board_sha256'].startswith('aaea92b8'),
                               'drc': {k: d1[k] for k in ('rule_errors', 'schematic_parity_issues')}})
    crit2 = p2('critical.json')
    e, m1 = recs.get('escapes'), recs.get('m1')
    esc_ok = bool(e) and not e['failed'] and len(e['lands']) == 280 and e['link_stub_end_vias'] == 118
    m1_ok = bool(m1) and not m1['link_failed'] and not m1['via_failed'] and len(m1['pairs']) == 194
    cmp_ = {c: compare_p2(c, crit2) for c in ('escapes', 'm1') if c in recs}
    rows['Classes 1 and 2'] = row('PASS' if esc_ok and m1_ok else 'FAIL',
                                  {'escapes': {'lands': len(e['lands']) if e else None, 'ok': sum(x['ok'] for x in e['lands']) if e else None,
                                               'link_stub_end_vias': e and e['link_stub_end_vias']},
                                   'm1': {'pairs': len(m1['pairs']) if m1 else None, 'link_failed': m1 and m1['link_failed'], 'via_failed': m1 and m1['via_failed']},
                                   'against_pilot2_critical_json': cmp_,
                                   'equal_to_pilot2': all(v['equal'] for v in cmp_.values()) if cmp_ else None})
    gate_ok = all(v['drc']['rule_errors'] == 0 and v['drc']['schematic_parity_issues'] == 0 and (v['earlier_copper'] is None or v['earlier_copper']['unchanged'])
                  for a in after.values() for k, v in a.items() if k != 'join12')
    c39 = [x for x in classes if x['order'] >= 3]
    complete = {x['class']: (x['completed'] == x['connections'] if x['connections'] is not None else not x.get('failed')) for x in c39}
    rows['Classes 3 to 9'] = row('PASS' if gate_ok and len(ran) == 9 and all(complete.values()) else ('INCOMPLETE (a result)' if gate_ok else 'FAIL'),
                                 {'classes_run': [c for _, c in ran], 'complete_by_class': complete,
                                  'per_class': {x['class']: {k: v for k, v in x.items() if k not in ('per_pad', 'after_class', 'jobs')} for x in c39},
                                  'drc_and_earlier_copper_after_each_class': {c: {k: v for k, v in a.items() if k != 'join12'} for c, a in after.items()},
                                  'gate_after_every_class': gate_ok, 'route_record': 'route.json (per class, M2 rung per pad)'})
    edges, saved = load(f'{s3}/edges.json'), load(f'{s3}/ratsnest.json')
    e1 = load(f'{s3}/edges-stage1.json')
    figs = load(f'{s3}/figures.json')
    drc = load(f'{s3}/final/drc-summary.json')
    pt = drc['per_type'] if drc else {}
    rows['Completion'] = row('PASS' if edges and edges['native_unconnected_edges'] == 0 else 'FAIL',
                             {'target': 0, 'native_open_edges_refilled': edges and edges['native_unconnected_edges'],
                              'native_open_edges_as_saved': saved and saved['native_unconnected_edges'],
                              'open_nets': oe and oe['open_nets'], 'sort_counts': oe and oe['sort_counts'],
                              'dangling': {'track_dangling': sum(v for k, v in pt.items() if k.startswith('track_dangling/')),
                                           'via_dangling': sum(v for k, v in pt.items() if k.startswith('via_dangling/'))},
                              'list': 'open-edges.json (each edge with net, ends, place, region, cell, cause and sort)'})
    fam = critical_nets(st0)
    open_by_net = {}
    for x in (oe or {}).get('edges', []):
        open_by_net.setdefault(x['net'], []).append({k: x[k] for k in ('length_mm', 'sort', 'cause', 'region')})
    open_crit = {n: {'families': fam[n], 'open_edges': v} for n, v in sorted(open_by_net.items()) if n in fam}
    by_fam = {}
    for n, f in fam.items():
        for k in f:
            by_fam.setdefault(k, {'nets': 0, 'open': 0})
            by_fam[k]['nets'] += 1
            by_fam[k]['open'] += n in open_by_net
    rows['Critical nets'] = row('PASS' if oe and not open_crit else 'FAIL', {'critical_nets': len(fam), 'open': len(open_crit), 'by_family': by_fam,
                                                                             'open_list': open_crit})
    isl = load(f'{s3}/islands.json')
    agnd = [x for x in figs['zones'] if 'agnd_plane' in x['name'] and x['layer'] == 'In1.Cu'] if figs else []
    p12 = [x for x in figs['zones'] if '+12V_plane' in x['name'] and x['layer'] == 'In4.Cu'] if figs else []
    m12 = next((x for x in figs['zones'] if x['net'] == '-12V' and x['layer'] == 'In3.Cu'), None) if figs else None
    fill_after = {c: {k: v['minus12v_In3']['main_fill_mm2'] for k, v in a.items() if k != 'join12' and v.get('minus12v_In3')} for c, a in after.items()}
    pl = {'tracks_on_In1_In4': len(figs['copper']['tracks_on_In1_In4']) if figs else None, 'agnd_plane_islands': [x['islands'] for x in agnd],
          '+12V_plane_islands': [x['islands'] for x in p12], 'minus12v_In3_final': m12 and {'islands': m12['islands'], 'largest_mm2': m12['largest_mm2'],
                                                                                         'island_list': m12['island_list'][:20]},
          'minus12v_main_fill_after_each_class_mm2': fill_after, 'minus12v_main_fill_stage1_mm2': 18028.112,
          'unjoined_islands': isl and [{k: v for k, v in x.items() if k in ('area_mm2', 'bbox_mm')} for x in isl['needing_join']],
          'join_search_limits': 'an In3.Cu path within 8 mm and a via pair within 10 mm (s2_join12.py; ASSUMED, not terms of the brief)',
          'final_islands_record': isl and {'count': isl['count'], 'needing_join': [{k: v for k, v in x.items() if k in ('area_mm2', 'bbox_mm')} for x in isl['needing_join']]}}
    rows['Planes'] = row('PASS' if figs and pl['tracks_on_In1_In4'] == 0 and pl['agnd_plane_islands'] == [1] and pl['+12V_plane_islands'] == [1]
                         and isl and not isl['needing_join'] else 'FAIL', pl)
    forb = {k: v for k, v in pt.items() if k.split('/')[0] in FORBIDDEN}
    rows['DRC, new copper'] = row('PASS' if drc and not forb and drc['rule_errors'] == 0 else 'FAIL',
                                  {'final': drc and {k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
                                   'forbidden_types': forb, 'fh12_clearance_items': drc and len(drc['fh12_clearance_items']),
                                   'other_type_causes': {'track_dangling': 'one 0.10 mm -12V track on In2.Cu at (358.3, 148.5) mm from class 9; finish_routes.py not run',
                                                         'via_dangling': 'stub-end and fan-out vias whose onward route no class supplied',
                                                         'isolated_copper': 'zone fill fragments of the base (2 on the stage 1 board)',
                                                         'copper_sliver': 'one sliver on In2.Cu, first reported after class 3 (M2); warning severity; kicad-cli gives no item or position for it',
                                                         'silk_*': 'footprint artwork (library), not copper', 'text_height': 'footprint artwork (library)',
                                                         'unconnected_items': 'the open connections of the Completion row; the DRC JSON caps this list, the '
                                                                              'complete count is the native ratsnest'},
                                   'capped_counts': 'unconnected_items (kicad-cli DRC JSON); every other type is reported in full with --severity-all'})
    rows['Parity'] = row('PASS' if drc and drc['schematic_parity_issues'] == 0 else 'FAIL', {'final': drc and drc['schematic_parity_issues']})
    # against pilot 2
    bb2, pre2, res2 = p2('branch-b.json'), p2('prefan.json'), p2('result.json')
    f2 = res2['acceptance']['Figures']['evidence']['per_branch']['B']
    m2r = recs.get('m2')
    rows['Against pilot 2'] = row('RECORDED', {
        'basis': 'refilled (complete native ratsnest after an in-memory refill)',
        'm2_nodes_complete': {'this_run_class3': sum(nd['complete'] for nd in m2r['nodes']) if m2r else None,
                              'this_run_final': (56 - sum(1 for n in open_crit.values() if 'M2' in n['families'])) if oe else None,
                              'pilot2_stage2': 49, 'pilot2_after_branch_b': 53, 'of': 56},
        'fanout_sited': {'this_run': recs.get('fanout') and recs['fanout']['completed'], 'this_run_set': recs.get('fanout') and recs['fanout']['connections'],
                         'pilot2_prefan': pre2.get('vias_placed', 949), 'pilot2_set': pre2.get('set_size', 1395),
                         'note': 'different sets: pilot 2 pre-fanned every SMD pin at an open edge after its stage 2; pilot 3 fans the pins still at an open edge after classes 1 to 5'},
        'link_connections': {'this_run': recs.get('link') and [recs['link']['completed'], recs['link']['connections']], 'pilot2': [45, 177]},
        'open_edges': {'this_run': edges and edges['native_unconnected_edges'], 'pilot2': 458},
        'minus12v_main_fill_mm2': {'this_run': m12 and m12['largest_mm2'], 'pilot2': 6778.376},
        'vias': {'this_run': figs and figs['copper']['vias'], 'pilot2': f2['vias']},
        'track_length_mm_by_layer': {'this_run': figs and figs['copper']['track_length_mm_by_layer'], 'pilot2': f2['track_length_mm_by_layer']},
        'track_length_mm_by_class': {'this_run': figs and figs['copper']['track_length_mm_by_class'], 'pilot2': f2['track_length_mm_by_class']},
        'pilot2_records': f'{P2_REL}{{result,branch-b,prefan,critical}}.json at {P2}', 'pilot2_branch_b_process_sec': bb2['process_sec']})
    # method
    proc = route['process_sec_total']
    w_a, w_b = guard_secs(f'{LOGS}/s2-run1.log'), guard_secs(f'{LOGS}/s2-run1-resume9.log')
    wall2 = (w_a or 0) + (w_b or 0) if w_a else None   # the STOP run (classes 1 to 9 with the old class 9) plus the class 9 resume
    wall3 = guard_secs(f'{LOGS}/s3-run1.log')
    wall_first = (wall2 or 0) + (wall3 or 0) if wall2 else None
    wall = guard_secs(f'{LOGS}/repro.log')   # the second run: stages 1 to 3, all classes, no superseded class
    kz = load('.circuit-cache/jr-pilot3-k/out/k-edges-refill.json')
    ks = load('.circuit-cache/jr-pilot3-k/out/k-edges-saved.json')
    kk = {'as_saved': st0['item6_counts']['boards'][1]['native_unconnected_edges'], 'refilled': kz['native_unconnected_edges']}
    counting = {'refilled': {'stage1_open_edges': e1 and e1['native_unconnected_edges'], 'final': edges and edges['native_unconnected_edges']},
                'as_saved': {'stage1_open_edges': prep['native_open_edges_as_saved'], 'final': saved and saved['native_unconnected_edges']}}
    meth = {b: {**c, 'completed': (c['stage1_open_edges'] - c['final']) if c['final'] is not None and c['stage1_open_edges'] is not None else None,
                'k_native_open_edges': kk[b]} for b, c in counting.items()}
    for b, c in meth.items():
        c['by_time'] = {'process': per(proc, c['completed'], kk[b]), 'wall': per(wall, c['completed'], kk[b]),
                        'wall_first_run': per(wall_first, c['completed'], kk[b])}
    rows['Method'] = row('RECORDED', {'by_counting_basis': meth,
                                      'time_bases': {'process': 'time.process_time of the class scripts, classes 2 to 9 summed (s2_escapes.py, a pilot 2 '
                                                                'script, records none)',
                                                     'wall': 'heavy-guard run time of the second run (s1_run.sh, s2_run.sh with all nine classes and their apply, '
                                                             'DRC, keep and island steps, s3_run.sh), which has no superseded class; queue waits apart. '
                                                             'It includes stage 1 (about one minute)',
                                                     'wall_first_run': 'the first run to the class 9 STOP plus the class 9 resume plus s3_run.sh; it '
                                                                       'includes the superseded class 9 of the STOP run and excludes stage 1'},
                                      'wall_sec': {'second_run_stages_1_to_3': wall, 'first_run': {'stage2_to_stop': w_a, 'stage2_class9_resume': w_b, 'stage3': wall3, 'sum': wall_first}}, 'queue_wait_sec': {'stage2': guard_wait(f'{LOGS}/s2-run1.log'), 'stage2_resume': guard_wait(f'{LOGS}/s2-run1-resume9.log'),
                                                                                                          'stage3': guard_wait(f'{LOGS}/s3-run1.log')},
                                      'k_counts': {**kk, 'as_saved_source': 'stage0.json item6_counts (the durable mnta-osc-core board, which holds no zones); '
                                                                         f'recounted here on a fresh copy: {ks["native_unconnected_edges"]}',
                                                   'refilled_source': 'result review fix (2717f72b): a scratch copy .circuit-cache/jr-pilot3-k/ of the durable '
                                                                      'mnta-osc-core folder (checked against mount-agnd-boards.sha256), with the 4 zone '
                                                                      'specifications of design/boards/osc-core.json added as route_kicad.py prepare does '
                                                                      '(s3_kzones.py: apply_classes, ensure_zones; 5 zone layers), then s0_edges.py refill',
                                                   'refilled_board_sha256': kz['board_sha256'],
                                                   'correction': 'the earlier refilled count, 10,679, came from pilot 2, whose K copy had no zones, so a '
                                                                 'refill closed nothing; the earlier reason "the K copy has no routed copper" was wrong. '
                                                                 'Pilot 2\'s Method row carries the same limit (not changed here)'},
                                      'k_estimate_basis': 'figure times K native open edges on the same counting basis, linear (ASSUMED)'})
    # reproducibility
    s2b = load(f'{R2}/stage2/rec-9-rest.json') is not None
    files = sorted({p.name for p in (ROOT / s2).glob('prop-*.json')} | {p.name for p in (ROOT / s2).glob('board-after-*.kicad_pcb')} | {'board-stage2.kicad_pcb'})
    rep = {f: {'first': sha(f'{s2}/{f}'), 'second': sha(f'{R2}/stage2/{f}')} for f in files}
    for v in rep.values():
        v['byte_identical'] = v['first'] is not None and v['first'] == v['second']
    compared = {f: v for f, v in rep.items() if v['second'] is not None}
    rd = load(f'{R2}/stage3/final/drc-summary.json')
    keys = ('schematic_parity_issues', 'per_type', 'unconnected_items', 'rule_errors')
    drc_same = rd is not None and drc is not None and all(drc[k] == rd[k] for k in keys)
    stage1_same = sha(f'{R2P}/stage1/board-stage1.kicad_pcb') == prep['board_sha256']
    edges_same = load(f'{R2}/stage3/edges.json') is not None and [x for x in load(f'{R2}/stage3/edges.json')['edges']] == (edges or {}).get('edges')
    scope = 'classes 1 to 7 (first run router process time over 7,200 s)' if proc > 7200 else 'stages 1 to 3, all classes'
    full = s2b or proc > 7200
    repro_ok = stage1_same and bool(compared) and all(v['byte_identical'] for v in compared.values()) and (drc_same or proc > 7200) and (edges_same or proc > 7200)
    rows['Reproducibility'] = row('PASS' if repro_ok and full else 'FAIL',
                                  {'second_run': {'prep': R2P, 'route': R2}, 'scope': scope, 'stage1_board_equal': stage1_same, 'files': rep,
                                   'compared': len(compared), 'final_drc_equal': drc_same if proc <= 7200 else 'not compared (classes 1 to 7 only)',
                                   'final_open_edges_equal': edges_same if proc <= 7200 else 'not compared (classes 1 to 7 only)',
                                   'final_drc_basis': 'DS-287 terms: parity, per-type counts (courtyard types among them), unconnected and error counts',
                                   'wall_sec_second_run': guard_secs(f'{LOGS}/repro.log')})
    # requests
    fan = recs.get('fanout') or {}
    miss3 = [{'pin': x['pin'], 'net': x['net'], 'reason': x['reason'], 'reach_mm': x['reach_mm']} for x in fan.get('pins', []) if x.get('sited') is False]
    req = {'m2_pads_over_10mm': m2r and m2r['placement_requests'],
           'm2_nodes_left_for_class_9': m2r and [{'net': nd['net'], 'amp_pin': nd['amp_pin']} for nd in m2r['nodes'] if not nd['complete']],
           'stacked_pairs': recs.get('dist') and recs['dist'].get('stacked_pairs'),
           'stacked_pairs_note': 'rail pads whose grown plan area overlaps an inverting-node pad on the other face (dist record)',
           'pins_without_site_at_3mm': miss3,
           'open_edges_no_via_site': [{'net': x['net'], 'pins': [b['pin'] for b in x['bare_pins']], 'region': x['region'], 'cell': x['cell']}
                                      for x in (oe or {}).get('edges', []) if x['sort'] == 'no via site']}
    rows['Requests'] = row('RECORDED', req)
    gate = ('Inputs', 'Placement', 'Preparation', 'Classes 1 and 2', 'Parity')
    fails = [k for k in gate if rows[k]['status'] == 'FAIL']
    stops = [] if gate_ok else ['a class ended with a DRC error or parity item, or changed earlier copper']
    rows['Exit'] = row('FAIL' if fails or stops else 'PASS', {'failed_gate_rows': fails, 'stops': stops,
                                                              'note': 'an incomplete class or open edges at the end are a result, not an exit failure (brief)'})
    rows['Durable copy'] = row('RECORDED', {'folder': '/mnt/project-files/osc-fh12-variant/jr-pilot3/', 'hash_list': 'SHA256SUMS there; durable-files.sha256 here',
                                            'written': 'after this record'})
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot3-routing-brief-20261201.md Revision 1 (DS-312)', 'status': 'UNVALIDATED DRAFT',
           'start_commit': START, 'result_board': f'{s2}/board-stage2.kicad_pcb', 'result_board_sha256': sha(f'{s2}/board-stage2.kicad_pcb'),
           'acceptance': rows,
           'not_run': ['any electrical check of the routed copper: current, voltage drop, return paths, crosstalk, stability, including vias on '
                       'inverting nodes, crossings over them and link nets on the outer layers',
                       'plane and stitching review beyond the island and area figures',
                       "the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging",
                       'via-in-pad qualification at TP990013, TP990015 and TP990017 (load_terminal_transfer, #38; #65)',
                       'Freerouting; neck-down routing; finishing by finish_routes.py',
                       'placement changes on JR: requests only', "#59 output-protection geometry; qualified 'M1 by via' sites",
                       'physical fit and any first article', 'JL, K, P and EL routing']}
    Path(result_out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))
    return 1 if fails or stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
