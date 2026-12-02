"""JR pilot 4 result (brief Revision 1, DS-313): route-6l.json, route-8l.json (per class) and result.json (every acceptance
row, the comparison of pilot 3, 6L and 8L). Host python.

Usage: s3_result.py STUDY_DIR   (writes STUDY_DIR/route-6l.json, route-8l.json and result.json)
Reads the study's stage0.json, prep.json, open-edges-<b>.json and copper-use-<b>.json; the branch folders
.circuit-cache/jr-pilot4-6l/ and -8l/ (stage2 class records, DRC, keep, island, via-in-pad and equality records; stage3
final checks); the 8L copy .circuit-cache/jr-pilot4-prep/s8/; the replays .circuit-cache/jr-pilot4-r2/s8/ (same folder depth as prep/s8) and
.circuit-cache/jr-pilot4-r1/; the heavy-guard logs in .circuit-cache/jr-pilot4-logs/; and pilot 3's records at ab15af28
through git show. It checks the inputs again (s0_seed.py check) and the git status from the start commit, and diffs
the copied scripts against pilot 3 at ab15af28. Unvalidated draft tooling.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
REL = 'scripts/stack/studies/jr_pilot4/'
START = '5efa19c6'
P3 = 'ab15af28'
P3_REL = 'scripts/stack/studies/jr_pilot3/'
PREP = '.circuit-cache/jr-pilot4-prep'
BR = {'6l': '.circuit-cache/jr-pilot4-6l', '8l': '.circuit-cache/jr-pilot4-8l'}
S8 = f'{PREP}/s8'
R1S8, R1 = '.circuit-cache/jr-pilot4-r2/s8', '.circuit-cache/jr-pilot4-r1'
LOGS = '.circuit-cache/jr-pilot4-logs'
DURABLE = '/mnt/project-files/osc-fh12-variant/jr-pilot4/'
PY = '/home/user/venv312/bin/python'
NAMES = ['escapes', 'm1', 'm2', 'm3', 'local', 'fanout', 'link', 'dist', 'rest']
TITLES = {'escapes': 'FH12 escapes', 'm1': 'Bypass (M1)', 'm2': 'Inverting nodes (M2)', 'm3': 'Jack and pot nets (M3)', 'local': 'Local connections',
          'fanout': 'Fan-out', 'link': 'Link nets', 'm12': '-12V as a net (6L, class 8 first part)', 'dist': 'Rail distribution', 'rest': 'Remainder'}
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
CHANGES = [
    {'file': 's0_seed.py, s0_run.sh, s0_assemble.py, s1_record.py', 'what': 'inputs of pilot 4: pilot 3 records at ab15af28 and pilot 2 '
     'stage 0 and prep at 605351c0 as pins; the stage 0 source folder mapped jr-pilot4-s0 -> jr-pilot2-s0 for the netlist comparison; '
     'brief strings DS-313'},
    {'file': 'stack.py', 'what': 'new: the layer roles of the branch (6l, 8l). Host scripts read JR4_STACK; the oracle scripts take '
     'the branch from the board\'s copper layer count, since scripts/kicad/run.sh passes no environment'},
    {'file': 's2_exact.py, s2_escapes.py, s2_route.py, s3b_route.py, s2_netroute.py, s2_fanout.py, s3_sort.py, s3_figures.py, s2_islands.py, '
     's3_pictures.sh', 'what': 'the layer lists, plane layers, rung 3 inner layers, link layer costs, fan-out targets and picture '
     'layers from stack.py instead of literals; on 6L every value equals pilot 3\'s for classes 1 to 6'},
    {'file': 's2_netroute.py', 'what': 'class 7 budget 1,000,000 (LINK_BUDGET); a new mode m12 (6L class 8 first part: -12V only, '
     'shortest connection first, Rails width and clearance, layers F.Cu, In2.Cu, In3.Cu, B.Cu, -12V islands by copper contact without '
     'the In3.Cu fill, inverting-node copper as a plan keep-out as in class 8); on 6L classes m12 and rest take -12V islands by copper '
     'contact only; the -12V fill guard is not passed (FILL_GUARD None)'},
    {'file': 's2_route.py', 'what': 'on 6L the distribution class (dist) leaves -12V out of its taps, its rail islands and its deferred '
     'pins (routed as a net in 8a); on 8L dist is unchanged with -12V tapping the In4.Cu plane'},
    {'file': 's3b_route.py', 'what': 'PLANES from ROUTER_PLANES: on 6L -12V has no plane in classes 7 to 9; on 8L -12V In4.Cu and +12V '
     'In5.Cu'},
    {'file': 's2_islands.py', 'what': 'the -12V layer of the branch (In3.Cu on 6L, In4.Cu on 8L) and a plane list (zone, net, layer, '
     'islands, area) for the plane layers and the -12V layer'},
    {'file': 's2_run.sh', 'what': 'branch from JR4_STACK and start board from JR4_START_BOARD; no island join (s2_join12.py is kept but '
     'not called); class 8a (s2_netroute.py m12) before dist on 6L with its own gate, keep and island steps; after class 6 the '
     'via-in-pad count (s2_vip.py) and on 6L the hash comparison with pilot 3\'s board after class 6'},
    {'file': 's3_run.sh, s3_sort.py', 'what': 's3_m12.py on 6L; the 8a record among the classes the sort reads'},
    {'file': 's2_vip.py, s8_make.py, s8_run.sh, s3_m12.py, s3_result.py', 'what': 'new: via-in-pad count, the 8L copy and its checks, '
     '-12V completion without the fill, this record'},
    {'file': 's8_make.py (correction during the run)', 'what': 'the first 8L copy refilled every zone and saved the fill; the stage 1 '
     'board is saved unfilled, so the router started 8L from 1,711 native open edges instead of 2,810 (fan-out set 1,282 instead of '
     '2,128): a difference of fill state, not of stackup. That run was stopped in class 7, kept as '
     '.circuit-cache/jr-pilot4-8l-superseded-filled/ (logs s8-superseded-filled.log, s2-8l-superseded-filled-stopped-in-class7.log), '
     'and the copy remade unfilled (step 7) with a gate that its saved native open edges equal the stage 1 board\'s; 8L stage 2 '
     'then ran again in fresh folders. Three earlier attempts of s8_make.py stopped at once on script errors (wxString sort, no '
     'stackup descriptor binding, ZONE.Duplicate argument) and wrote no board; their logs are s8-attempt1..3-script-error.log'},
    {'file': 'all copied scripts', 'what': 'UUID tags (jr-pilot3-*, jr-pilot2-*, jr-pilot-*) kept as in pilot 3 so classes 1 to 6 '
     'are byte-equal on 6L'},
]
TERMS = [
    {'term': '6L class 8: -12V routed as a net first, then +5V and the references as before', 'applied_as': 'class 8 runs in two parts '
     'on one gate each: 8a (s2_netroute.py m12, every -12V island joined by Rails tracks on F.Cu, In2.Cu, In3.Cu, B.Cu, shortest '
     'connection first, budget 200,000) and 8 (dist without -12V)'},
    {'term': '6L: the In3.Cu fill stays and nothing depends on it', 'applied_as': 'the fill zone stays on the board; no router class '
     'treats it as a plane or a connection from class 7 on; no fill guard protects it; its islands and area are recorded'},
    {'term': '-12V completion on a ratsnest with the In3.Cu fill removed', 'applied_as': 's3_m12.py: the zone removed from a scratch copy, '
     'the rest refilled, native clusters'},
    {'term': '8L: a -12V pin\'s via lands in In4.Cu and a +12V pin\'s in In5.Cu', 'applied_as': 'stack.py PLANE and ROUTER_PLANES; fan-out '
     'targets In4.Cu plane and In5.Cu plane'},
    {'term': '8L: link nets In2.Cu, then In3.Cu, then In6.Cu, then the outer layers', 'applied_as': 'one search per connection with layer '
     'cost In2.Cu 1.0, In3.Cu 1.5, In6.Cu 2.0, F.Cu and B.Cu 3.0 (pilot 3\'s method)'},
    {'term': 'via-in-pad count', 'applied_as': 'a class via (Default 0.6/0.3, Rails and Ground 0.7/0.3 mm) centred on the pad, on the '
     'board after class 6, under the exact clearances with a 0.01 mm margin on every copper layer; the pin\'s own pad is exempt'},
    {'term': 'link class budget 1,000,000 (ASSUMED)', 'applied_as': 'first pass of class 7 only. On 6L class 7 also differs from pilot 3 in a '
     'second way: the -12V fill guard and the -12V plane are off from class 7 (branch rule that nothing depends on the In3.Cu fill), so '
     'link copper may cut the fill; the In3.Cu fill was in 15 islands after class 7 (pilot 3: 1). The link gain (83 -> 139) is not the '
     'budget\'s alone (result review finding 2)'},
]
NOT_RUN = [
    'any electrical check of the routed copper: current and voltage drop of -12V on tracks, return paths, crosstalk, stability, vias on '
    'inverting nodes',
    'the eight-layer stackup itself: dielectric thicknesses, board thickness, via aspect ratio, cost, and whether the fabricator offers it at '
    '2 oz; no quote requested',
    'via-in-pad placement and its qualification; the count is geometry only',
    "the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging",
    'Freerouting; neck-down routing; finishing by finish_routes.py',
    'placement changes on JR: requests only',
    "#59 output-protection geometry; qualified 'M1 by via' sites",
    'physical fit and any first article',
    'JL, K, P and EL routing',
]


def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    p = ROOT / p
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def p3(name):
    return json.loads(git('show', f'{P3}:{P3_REL}{name}'))


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def guard_secs(log):
    p = ROOT / log
    if not p.exists():
        return None
    m = re.findall(r'heavy-guard: verdict=\S+ exit=\S+ secs=(\d+)', p.read_text(errors='replace'))
    return int(m[-1]) if m else None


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
    have = set(git('ls-tree', '--name-only', P3, P3_REL).split())
    out = {}
    for f in sorted(D.iterdir()):
        if f.suffix not in ('.py', '.sh'):
            continue
        src = f'{P3_REL}{f.name}'
        if src not in have:
            out[f.name] = {'copied': False}
            continue
        old = git('show', f'{P3}:{src}')
        mapped = old.replace('.circuit-cache/jr-pilot3-', '.circuit-cache/jr-pilot4-').replace('jr_pilot3', 'jr_pilot4')
        ns = lambda a: subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                                      input=a).stdout.split()
        raw, beyond = ns(old), ns(mapped)
        out[f.name] = {'copied': True, 'added_lines': int(raw[0]) if raw else 0, 'removed_lines': int(raw[1]) if raw else 0,
                       'beyond_paths_added': int(beyond[0]) if beyond else 0, 'beyond_paths_removed': int(beyond[1]) if beyond else 0}
    return out


def class_summary(lab, c, rec):
    s = {'label': lab, 'class': c, 'title': TITLES[c], 'process_sec': rec.get('process_sec'), 'segments': rec.get('segments'), 'vias': rec.get('vias')}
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
                  'open_by_cause': {'node left for class 9': sum(not nd['complete'] for nd in nodes)},
                  'per_pad': [{'node': nd['amp_pin'], **{k: x.get(k) for k in ('pad', 'distance_mm', 'face', 'rung', 'ok', 'method', 'length_mm', 'vias', 'layers')}}
                              for nd in nodes for x in nd['pads']]})
    elif c == 'm3':
        s.update({'connections': len(rec['jobs']), 'completed': len(rec['jobs']) - len(rec['failed']), 'open_by_cause': {'no path': len(rec['failed'])} if rec['failed'] else {}})
    elif c == 'local':
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'methods', 'limit_mm', 'budget_expansions')})
    elif c == 'fanout':
        s.update({k: rec[k] for k in ('pins_at_open_edge_ends', 'connections', 'completed', 'open_by_cause', 'skipped', 'sited_cumulative',
                                      'via_in_pad', 'by_target', 'not_sited_by_reason', 'rail_pins_no_site')})
    elif c == 'dist':
        s.update({'connections': None, 'completed': None, 'deferred_pins': len(rec['deferred_pins']), 'failed': rec['failed'], 'open': rec['open'],
                  'crossings': rec['crossings'], 'violations_final': rec['violations_final'], 'rounds': len(rec['rounds']),
                  'open_by_cause': {'open (see open)': len(rec['failed'])}, 'note': 'the class works by nets and islands, not one connection list'})
    else:
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'retry', 'safety_stop_index', 'completed_connection_index',
                                      'layers', 'layer_cost', 'clearance_mm', 'budget_expansions', 'retry_budget_expansions', 'left_by_class') if k in rec})
    return s


def branch(b, st0):
    rt = BR[b]
    s2, s3 = f'{rt}/stage2', f'{rt}/stage3'
    labels = []
    for n, c in enumerate(NAMES, 1):
        if c == 'dist' and load(f'{s2}/rec-{n}a-m12.json'):
            labels.append((f'{n}a', 'm12'))
        if load(f'{s2}/rec-{n}-{c}.json'):
            labels.append((str(n), c))
    recs = {c: load(f'{s2}/rec-{lab}-{c}.json') for lab, c in labels}
    after = {}
    for lab, c in labels:
        drc = load(f'{s2}/drc-{lab}/drc-summary.json')
        keep = load(f'{s2}/keep-{lab}.json')
        isl = load(f'{s2}/islands-{lab}.json')
        after[lab] = {'drc': drc and {k: drc[k] for k in ('rule_errors', 'schematic_parity_issues')},
                      'earlier_copper': keep and {k: keep[k] for k in ('items', 'missing', 'changed', 'unchanged')},
                      'planes': isl and [{k: p[k] for k in ('net', 'layer', 'islands', 'area_mm2', 'largest_mm2')} for p in isl['planes']]}
    classes = [class_summary(lab, c, recs[c]) | {'after_class': after[lab]} for lab, c in labels]
    i0 = load(f'{s2}/islands-0.json')
    stop_file = ROOT / s2 / 'safety-stop-class'
    route = {'schema_version': 1, 'brief': 'mc04-jr-pilot4-stackup-brief-20261202.md Revision 1 (DS-313)', 'status': 'UNVALIDATED DRAFT',
             'branch': b, 'route_dir': rt, 'board_stage2_sha256': sha(f'{s2}/board-stage2.kicad_pcb'),
             'safety_stop_class': stop_file.read_text().strip() if stop_file.exists() else None,
             'process_sec_total': round(sum(x['process_sec'] for x in classes if isinstance(x['process_sec'], (int, float))), 3),
             'planes_before_class_1': i0 and [{k: p[k] for k in ('net', 'layer', 'islands', 'area_mm2', 'largest_mm2')} for p in i0['planes']],
             'classes': classes}
    return {'b': b, 'rt': rt, 's2': s2, 's3': s3, 'labels': labels, 'recs': recs, 'after': after, 'classes': classes, 'route': route,
            'oe': load(f'{REL}open-edges-{b}.json'), 'cu': load(f'{REL}copper-use-{b}.json'), 'edges': load(f'{s3}/edges.json'),
            'saved': load(f'{s3}/ratsnest.json'), 'figs': load(f'{s3}/figures.json'), 'drc': load(f'{s3}/final/drc-summary.json'),
            'poses': load(f'{s3}/poses.json'), 'isl': load(f'{s3}/islands.json'), 'vip': load(f'{s2}/vip-6.json'), 'm12': load(f'{s3}/m12.json')}


def m2_final(x, fam):
    oe = x['oe']
    if not oe:
        return None
    open_m2 = {e['net'] for e in oe['edges'] if 'M2' in fam.get(e['net'], [])}
    return 56 - len(open_m2)


def wall(b):
    a, c = guard_secs(f'{LOGS}/s2-{b}.log'), guard_secs(f'{LOGS}/s3-{b}.log')
    extra = sum(guard_secs(f'{LOGS}/{f.name}') or 0 for f in sorted((ROOT / LOGS).glob(f's2-{b}-resume*.log')))
    s8 = guard_secs(f'{LOGS}/s8.log') if b == '8l' else 0
    return {'stage2': a, 'stage2_resumes': extra, 'stage3': c, '8l_copy': s8 if b == '8l' else None,
            'total': (a or 0) + extra + (c or 0) + (s8 or 0) if a else None}


def main(study):
    st0, prep = load(f'{REL}stage0.json'), load(f'{REL}prep.json')
    fam = critical_nets(st0)
    X = {b: branch(b, st0) for b in BR}
    for b, x in X.items():
        (Path(study) / f'route-{b}.json').write_text(json.dumps(x['route'], indent=1) + '\n')
    rows = {}
    seed = subprocess.run([PY, str(D / 's0_seed.py'), 'check', '/dev/stdout'], cwd=ROOT, capture_output=True, text=True)
    own = git('log', '--format=%H', f'{START}..HEAD', '--', REL).split()
    changed = sorted({f'{c[:8]} {f}' for c in own for f in git('show', '--name-only', '--format=', c).split() if not f.startswith(REL)})
    status = [s for s in git('status', '--porcelain').splitlines() if not s[3:].startswith(REL)]
    lock = git('diff', '--name-only', START, '--', 'design/grid/placements.lock.json').split()
    lock_sha = sha('design/grid/placements.lock.json')
    rows['Inputs'] = row('PASS' if seed.returncode == 0 and st0['inputs_after'].get('all_equal', True) and not changed and not status and not lock
                         and lock_sha.startswith('297300b0') else 'FAIL',
                         {'start_commit': START, 'inputs_check_now_exit': seed.returncode, 'lock_sha256': lock_sha, 'lock_changed_since_start': lock,
                          'study_commits_changing_files_outside_study': changed, 'git_status_outside_study': status,
                          'study_commits_since_start': git('log', '--format=%h %s', f'{START}..HEAD', '--', REL).splitlines()})
    mk = load(f'{S8}/s8-make.json')
    rows['Scripts'] = row('RECORDED', {'against': f'{P3_REL} at {P3}', 'mapping': '.circuit-cache/jr-pilot3- -> .circuit-cache/jr-pilot4-, jr_pilot3 -> jr_pilot4',
                                       'files': scripts_diff(), 'changes_beyond_paths_and_terms': CHANGES, 'term_applications': TERMS,
                                       '8l_transform_steps': mk and mk['steps'], '8l_transform_script': 's8_make.py (docstring lists the steps)',
                                       'wrappers': {'folder': 'wrappers/ (tracked copies of the run wrappers and probes, result review finding 7)', 'invocations': INVOCATIONS}})
    pl = {}
    for b, x in X.items():
        p = x['poses']
        pl[b] = {'ok': bool(p) and not (p['moved_rotated_or_flipped'] or p['missing'] or p['added'] or p['lock_changed'] or p['uuid_changed']),
                 'counts': p and {k: (len(v) if isinstance(v, list) else v) for k, v in p.items()}}
    rows['Placement'] = row('PASS' if all(v['ok'] for v in pl.values()) else 'FAIL', pl)
    d1 = prep['drc']
    rows['Preparation'] = row('PASS' if prep['pass'] and prep['board_sha256'].startswith('aaea92b8') and not d1['rule_errors'] and not d1['schematic_parity_issues'] else 'FAIL',
                              {'record': 'prep.json', 'board_sha256': prep['board_sha256'], 'drc': {k: d1[k] for k in ('rule_errors', 'schematic_parity_issues')}})
    eq = load(f'{BR["6l"]}/stage2/equality-6.json')
    rows['6L equality'] = row('PASS' if eq and eq['equal'] else 'FAIL', eq or 'not reached')
    ck = load(f'{S8}/s8-check.json')
    rows['8L copy'] = row('PASS' if mk and ck and mk['verdict'] == 'PASS' and ck['verdict'] == 'PASS' else 'FAIL',
                          {'layers': mk and mk['layers_after'], 'zones_after': mk and mk['zones_after'], 'no_signal_areas': mk and mk['no_signal_areas_after'],
                           'unchanged': mk and mk['unchanged'], 'check': ck, 'dielectrics': mk and mk['dielectrics'], 'board_sha256': sha(f'{S8}/osc-jack-right.kicad_pcb')})
    cls_rows, m12_rows, comp_rows, vip_rows, plane_rows, drc_rows, par_rows, req_rows = {}, {}, {}, {}, {}, {}, {}, {}
    gate_all = {}
    for b, x in X.items():
        recs, after = x['recs'], x['after']
        gate_ok = bool(after) and all(v['drc'] and v['drc']['rule_errors'] == 0 and v['drc']['schematic_parity_issues'] == 0
                                      and (v['earlier_copper'] is None or v['earlier_copper']['unchanged']) for v in after.values())
        gate_all[b] = gate_ok
        e, m1 = recs.get('escapes'), recs.get('m1')
        esc_ok = bool(e) and not e['failed'] and len(e['lands']) == 280 and e['link_stub_end_vias'] == 118
        m1_ok = bool(m1) and not m1['link_failed'] and not m1['via_failed'] and len(m1['pairs']) == 194
        m2 = recs.get('m2')
        incomplete = [c['label'] for c in x['classes'] if c['class'] not in ('escapes', 'm1') and
                      ((c.get('connections') is not None and c.get('completed') != c.get('connections')) or (c['class'] == 'dist' and c.get('failed')))]
        cls_rows[b] = {'status': 'FAIL' if not (gate_ok and esc_ok and m1_ok and len(x['labels']) >= 9) else
                       ('PASS' if not incomplete else 'GATES PASS; classes incomplete (a result): ' + ', '.join(incomplete)),
                       'escapes': [sum(t['ok'] for t in e['lands']), len(e['lands'])] if e else None,
                       'm1': [m1 and len(m1['pairs']) - len(set(m1['link_failed']) | set(m1['via_failed'])), m1 and len(m1['pairs'])],
                       'm2_nodes_class3': [m2 and sum(nd['complete'] for nd in m2['nodes']), 56],
                       'fanout_sited': [recs.get('fanout') and recs['fanout']['completed'], recs.get('fanout') and recs['fanout']['connections']],
                       'link': [recs.get('link') and recs['link']['completed'], recs.get('link') and recs['link']['connections']],
                       'per_class': [{k: v for k, v in c.items() if k not in ('per_pad', 'after_class')} for c in x['classes']],
                       'gate_after_every_class': gate_ok, 'after_class': after}
        if b == '6l':
            m = x['m12']
            r8a = recs.get('m12')
            m12_rows[b] = {'status': 'PASS' if m and m['minus12v_open_edges'] == 0 else ('OPEN (a result)' if m else 'NOT RUN'),
                           'minus12v_open_edges_without_fill': m and m['minus12v_open_edges'], 'target': 0,
                           'track_length_mm': m and m['minus12v_track_length_mm'], 'track_length_total_mm': m and m['minus12v_track_length_total_mm'],
                           'vias': m and m['minus12v_vias'], 'in3_fill_as_routed': m and m['in3_fill_as_routed'],
                           'class_8a': r8a and {k: r8a[k] for k in ('connections', 'completed', 'open_by_cause', 'process_sec', 'segments', 'vias')},
                           'open_edges': m and m['edges']}
        else:
            f = x['figs']
            fan = recs.get('fanout') or {}
            planes = [z for z in (f or {}).get('zones', []) if z['net'] == '-12V' and z['layer'] == 'In4.Cu']
            dist = recs.get('dist') or {}
            n_open = sum(1 for e_ in (x['oe'] or {}).get('edges', []) if e_['net'] == '-12V')
            m12_rows[b] = {'status': (f'one area (term met); {n_open} -12V edges open' if planes and planes[0]['islands'] == 1 else 'FAIL'),
                           'term': 'brief: -12V plane one area, pins with no tap listed (no 0-edge target for 8L)',
                           'minus12v_plane_In4': planes and {k: planes[0][k] for k in ('islands', 'largest_mm2')},
                           'pins_with_no_tap': {'fanout_no_site': [p_['pin'] for p_ in fan.get('pins', []) if p_.get('net') == '-12V' and p_.get('sited') is False],
                                                'dist_open_islands': sorted({o if isinstance(o, str) else json.dumps(o) for o in dist.get('failed', []) if '-12V' in json.dumps(o)})},
                           'open_minus12v_edges_final': sum(1 for e_ in (x['oe'] or {}).get('edges', []) if e_['net'] == '-12V')}
        oe, edges, saved, drc = x['oe'], x['edges'], x['saved'], x['drc']
        pt = drc['per_type'] if drc else {}
        comp_rows[b] = {'status': 'PASS' if edges and edges['native_unconnected_edges'] == 0 else 'OPEN (a result)',
                        'native_open_edges_refilled': edges and edges['native_unconnected_edges'], 'native_open_edges_as_saved': saved and saved['native_unconnected_edges'],
                        'open_nets': oe and oe['open_nets'], 'sort_counts': oe and oe['sort_counts'], 'causes_by_sort': oe and oe['causes_by_sort'],
                        'dangling': {'track_dangling': sum(v for k, v in pt.items() if k.startswith('track_dangling/')),
                                     'via_dangling': sum(v for k, v in pt.items() if k.startswith('via_dangling/'))},
                        'list': f'open-edges-{b}.json (each edge with net, ends, place, region, cell, cause and sort)'}
        v = x['vip']
        served = {r['pin'] for r in (v or {}).get('pins', []) if r['pad_centred_via_legal']}
        nvs = [e_ for e_ in (oe or {}).get('edges', []) if e_['sort'] == 'no via site']
        both = [e_ for e_ in nvs if e_['bare_pins'] and all(p_['pin'] in served for p_ in e_['bare_pins'])]
        vip_rows[b] = {'status': 'RECORDED' if v else 'NOT RUN', 'pins_without_site': v and v['pins_without_site'],
                       'pad_centred_via_legal': v and v['pad_centred_via_legal'], 'legal_and_disk_wholly_inside_pad': v and v['legal_and_disk_wholly_inside_pad'],
                       'blocked_by': v and v['blocked_by'], 'no_via_site_edges': len(nvs), 'no_via_site_edges_all_bare_ends_served': len(both),
                       'basis': 'board after class 6; an edge counts when every bare SMD pin at its ends would get a legal pad-centred via; geometry only',
                       'record': f'{BR[b]}/stage2/vip-6.json (durable copy)'}
        f = x['figs']
        pls = S_roles(b)['PLANE_LAYERS']
        on_planes = [t for t in (f or {}).get('copper', {}).get('tracks_on_plane_layers', (f or {}).get('copper', {}).get('tracks_on_In1_In4', []))]
        zones = [{k: z[k] for k in ('name', 'net', 'layer', 'islands', 'largest_mm2')} for z in (f or {}).get('zones', [])]
        want = {'6l': [('AGND', 'In1.Cu'), ('+12V', 'In4.Cu')], '8l': [('AGND', 'In1.Cu'), ('-12V', 'In4.Cu'), ('+12V', 'In5.Cu')]}[b]
        one = all(any(z['net'] == n and z['layer'] == l and z['islands'] == 1 for z in zones) for n, l in want)
        plane_rows[b] = {'status': 'PASS' if f and not on_planes and one else 'FAIL', 'plane_layers': pls, 'signal_tracks_on_plane_layers': len(on_planes),
                         'planes_one_area': one, 'final_zones': zones,
                         'after_each_class': {lab: a['planes'] for lab, a in after.items()}, 'before_class_1': x['route']['planes_before_class_1']}
        forb = {k: n for k, n in pt.items() if k.split('/')[0] in FORBIDDEN}
        drc_rows[b] = {'status': 'PASS' if drc and not forb and drc['rule_errors'] == 0 else 'FAIL',
                       'final': drc and {k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
                       'forbidden_types': forb, 'fh12_clearance_items': drc and len(drc['fh12_clearance_items']),
                       'other_type_causes': {'track_dangling': 'track ends whose onward route no class supplied; finish_routes.py not run',
                                             'via_dangling': 'stub-end and fan-out vias whose onward route no class supplied',
                                             'isolated_copper': 'zone fill fragments (2 on the stage 1 board)',
                                             'copper_sliver': 'zone fill slivers next to routed copper; warning severity',
                                             'silk_*': 'footprint artwork (library), not copper', 'text_height': 'footprint artwork (library)',
                                             'unconnected_items': 'the open connections of the Completion row',
                                             'lib_footprint_issues (8L copy check only)': 'the copy check runs in .circuit-cache/jr-pilot4-prep/s8/, '
                                             'one folder deeper than the project, so fp-lib-table\'s ${KIPRJMOD}/../../footprints path does not '
                                             'resolve; warning severity; absent in the route folders'},
                       'capped_counts': {'rule': 'kicad-cli DRC reports at most 199 items per type; a count of 199 is a floor (result review finding 1)',
                                         'capped_types': sorted(k for k, n in pt.items() if n == 199),
                                         'unconnected_items': 'capped in the DRC JSON; the complete count is the native ratsnest (Completion row)',
                                         'via_dangling_uncapped': DANG.get(x['route']['board_stage2_sha256']),
                                         'via_dangling_source': 'dangling-vias.json (s3_dangling.py: native TestTrackEndpointDangling on the refilled board; '
                                                                'checked equal to the DRC count under the cap, 118 = 118)',
                                         'silk_over_copper, silk_overlap': 'at least 199 (capped); footprint artwork, already 199 on the stage 1 board; not counted further'}}
        par_rows[b] = drc and drc['schematic_parity_issues']
        fanr, m2r = recs.get('fanout') or {}, recs.get('m2')
        req_rows[b] = {'m2_pads_over_10mm': m2r and m2r['placement_requests'],
                       'pins_without_site': [{'pin': p_['pin'], 'net': p_['net'], 'reason': p_['reason']} for p_ in fanr.get('pins', []) if p_.get('sited') is False],
                       'regions_holding_open_edges': oe and oe['by_region']}
    rows['Classes, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in cls_rows.items()), cls_rows)
    rows['-12V, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in m12_rows.items()), m12_rows)
    rows['Completion, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in comp_rows.items()), comp_rows)
    rows['Via in pad, per branch'] = row('RECORDED', vip_rows)
    rows['Planes'] = row('PASS' if all(r['status'] == 'PASS' for r in plane_rows.values()) else 'FAIL', plane_rows)
    rows['DRC, new copper'] = row('PASS' if all(r['status'] == 'PASS' for r in drc_rows.values()) else 'FAIL', drc_rows)
    rows['Parity'] = row('PASS' if all(v == 0 for v in par_rows.values()) else 'FAIL', par_rows)
    # comparison, refilled basis
    r3, cu3, oe3, rt3 = p3('result.json'), p3('copper-use.json'), p3('open-edges.json'), p3('route.json')
    a3 = r3['acceptance']
    ap2 = a3['Against pilot 2']['evidence']
    comp = {'pilot3': {'open_edges': oe3['open_edges'], 'sort': oe3['sort_counts'], 'm2_nodes': {'class3': ap2['m2_nodes_complete']['this_run_class3'],
                                                                                             'final': ap2['m2_nodes_complete']['this_run_final'], 'of': 56},
                       'link': ap2['link_connections']['this_run'], 'fanout': [ap2['fanout_sited']['this_run'], ap2['fanout_sited']['this_run_set']],
                       'vias': ap2['vias']['this_run'], 'track_length_mm_by_layer': ap2['track_length_mm_by_layer']['this_run'],
                       'copper_use': {l: {'peak': v['max'], 'mean': v['mean']} for l, v in cu3['layers'].items()},
                       'router_process_sec': rt3['process_sec_total'],
                       'wall_sec': a3['Method']['evidence']['wall_sec']['second_run_stages_1_to_3'],
                       'wall_basis': 'pilot 3 second run, stages 1 to 3 (heavy-guard)'}}
    for b, x in X.items():
        f = x['figs'] or {}
        comp[b] = {'open_edges': x['edges'] and x['edges']['native_unconnected_edges'], 'sort': x['oe'] and x['oe']['sort_counts'],
                   'm2_nodes': {'class3': cls_rows[b]['m2_nodes_class3'][0], 'final': m2_final(x, fam), 'of': 56},
                   'link': cls_rows[b]['link'], 'fanout': cls_rows[b]['fanout_sited'], 'vias': f.get('copper', {}).get('vias'),
                   'track_length_mm_by_layer': f.get('copper', {}).get('track_length_mm_by_layer'),
                   'copper_use': x['cu'] and {l: {'peak': v['max'], 'mean': v['mean']} for l, v in x['cu']['layers'].items()},
                   'router_process_sec': x['route']['process_sec_total'], 'wall_sec': wall(b)['total'], 'wall_parts_sec': wall(b),
                   'wall_basis': 'heavy-guard run time of this branch: stage 2 (with any resume), stage 3' + (' and the 8L copy' if b == '8l' else '') +
                                 '; stage 1 (36 s, shared) not included; the superseded 8L attempt not included'}
    m6 = m12_rows.get('6l') or {}
    sup = SUPERSEDED()
    rows['Comparison'] = row('RECORDED', {'basis': 'refilled (complete native ratsnest after an in-memory refill)', 'table': comp,
                                          'notes': {'6l_minus12v': f"6L, with the In3.Cu fill removed: {m6.get('minus12v_open_edges_without_fill')} -12V edges; the 446 on "
                                                                   f"the refilled basis counts {sum(1 for e_ in (X['6l']['oe'] or {}).get('edges', []) if e_['net'] == '-12V')}, "
                                                                   'since the refill still lets the In3.Cu fill join -12V',
                                                    'superseded_8l_attempt_excluded': sup},
                                          'pilot3_records': f'{P3_REL}{{result,route,open-edges,copper-use}}.json at {P3}'})
    # reproducibility: the 8L transform and classes 1 to 6 on 8L
    t1, t2 = sha(f'{S8}/osc-jack-right.kicad_pcb'), sha(f'{R1S8}/osc-jack-right.kicad_pcb')
    files = sorted({f'prop-{n}-{c}.json' for n, c in enumerate(NAMES[:6], 1)} | {f'board-after-{n}.kicad_pcb' for n in range(1, 7)})
    rep = {f: {'first': sha(f'{BR["8l"]}/stage2/{f}'), 'second': sha(f'{R1}/stage2/{f}')} for f in files}
    for v in rep.values():
        v['byte_identical'] = v['first'] is not None and v['first'] == v['second']
    keys = ('schematic_parity_issues', 'per_type', 'unconnected_items', 'rule_errors')
    da, db = load(f'{BR["8l"]}/stage2/drc-6/drc-summary.json'), load(f'{R1}/stage2/drc-6/drc-summary.json')
    drc_same = bool(da and db) and all(da[k] == db[k] for k in keys)
    ok = t1 is not None and t1 == t2 and all(v['byte_identical'] for v in rep.values()) and drc_same
    rows['Reproducibility'] = row('PASS' if ok else 'FAIL', {'8l_transform': {'first': t1, 'second': t2, 'byte_identical': t1 is not None and t1 == t2,
                                                                               'second_folder': R1S8},
                                                             'classes_1_to_6_on_8l': {'second_folder': R1, 'files': rep, 'drc_after_class_6_equal': drc_same,
                                                                                      'drc_basis': 'DS-287 terms: parity, per-type counts, unconnected and error counts'},
                                                             '6l': 'the 6L equality row stands for 6L (brief)'})
    rows['Requests'] = row('RECORDED', req_rows)
    gate = ('Inputs', 'Placement', 'Preparation', '6L equality', '8L copy', 'Parity')
    fails = [k for k in gate if rows[k]['status'] == 'FAIL']
    stops = [f'{b}: a class ended with a DRC error or parity item, or changed earlier copper' for b, g in gate_all.items() if not g]
    stops += [f'{b}: escapes or M1 incomplete, or a class missing' for b, r in cls_rows.items() if r['status'] == 'FAIL']
    rows['Exit'] = row('FAIL' if fails or stops else 'PASS', {'failed_gate_rows': fails, 'stops': stops,
                                                              'note': 'an incomplete branch or open edges at the end are a result (brief)'})
    rows['Durable copy'] = row('RECORDED', {'folder': DURABLE, 'hash_list': 'SHA256SUMS there; durable-files.sha256 here', 'written': 'after this record'})
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot4-stackup-brief-20261202.md Revision 1 (DS-313)', 'status': 'UNVALIDATED DRAFT',
           'start_commit': START, 'result_boards': {b: {'path': f'{x["s2"]}/board-stage2.kicad_pcb', 'sha256': x['route']['board_stage2_sha256']} for b, x in X.items()},
           'acceptance': rows, 'not_run': NOT_RUN}
    (Path(study) / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))
    return 1 if fails or stops else 0


DANG = {r['board_sha256']: r['dangling_vias'] for r in (json.loads((D / 'dangling-vias.json').read_text())['boards']
                                                       if (D / 'dangling-vias.json').exists() else [])}
INVOCATIONS = [
    {'step': 'stage 0 and 1', 'command': 'heavy-guard.sh -- s0_run.sh 5efa19c6, then s1_run.sh .circuit-cache/jr-pilot4-base .circuit-cache/jr-pilot4-prep',
     'env': 'PYTHONDONTWRITEBYTECODE=1', 'note': 'an inline guarded command; the exact line and its HEAVY_GUARD_MAX_RUN were not kept (log s01.log)'},
    {'step': '6L stage 2', 'wrapper': 'wrappers/run6l.sh', 'env': 'JR4_STACK=6l HEAVY_GUARD_MAX_RUN=18000 (14,400 + 3,600)',
     'command': 's2_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-6l'},
    {'step': 'stage 3', 'wrapper': 'wrappers/run3.sh <6l|8l>', 'env': 'JR4_STACK=<branch> HEAVY_GUARD_MAX_RUN=7200',
     'command': 's3_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-<branch>'},
    {'step': '8L copy', 'wrapper': 'wrappers/run8.sh .circuit-cache/jr-pilot4-prep/s8', 'env': 'HEAVY_GUARD_MAX_RUN=7200',
     'command': 's8_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-prep/s8'},
    {'step': '8L stage 2', 'wrapper': 'wrappers/run8l.sh .circuit-cache/jr-pilot4-8l', 'env': 'JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000 '
     'JR4_START_BOARD=.circuit-cache/jr-pilot4-prep/s8/osc-jack-right.kicad_pcb', 'command': 's2_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-8l 9'},
    {'step': 'reproducibility', 'wrapper': 'wrappers/repro.sh', 'env': 'HEAVY_GUARD_MAX_RUN=18000; JR4_STACK=8l '
     'JR4_START_BOARD=.circuit-cache/jr-pilot4-r2/s8/osc-jack-right.kicad_pcb for s2_run.sh',
     'command': 's8_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-r2/s8, then s2_run.sh .circuit-cache/jr-pilot4-prep .circuit-cache/jr-pilot4-r1 6'},
    {'step': 'sort and copper use', 'env': 'JR4_STACK=<branch>', 'command': 's3_sort.py .circuit-cache/jr-pilot4-<b> stage0.json open-edges-<b>.json '
     'pictures/<b>/jr-pilot4-<b>-open-edges.svgz copper-use-<b>.json (host python, no guard)'},
    {'step': 'dangling vias', 'command': 'scripts/kicad/run.sh python3 s3_dangling.py dangling-vias.json <boards> (no guard)'},
    {'step': 'durable copy', 'wrapper': 'wrappers/durable.sh'},
    {'note': 'every wrapper also sets PYTHONDONTWRITEBYTECODE=1 and runs from /home/user/wt-a'},
]


def SUPERSEDED():
    sup = '.circuit-cache/jr-pilot4-8l-superseded-filled/route/stage2'
    proc = 0.0
    for f in sorted((ROOT / sup).glob('rec-*.json')):
        p_ = json.loads(f.read_text()).get('process_sec')
        proc += p_ if isinstance(p_, (int, float)) else 0
    return {'filled_copy_wall_sec': guard_secs(f'{LOGS}/s8-superseded-filled.log'),
            'stage2_wall_sec': guard_secs(f'{LOGS}/s2-8l-superseded-filled-stopped-in-class7.log'),
            'stage2_end': 'killed in class 7 (heavy-guard exit 143)',
            'stage2_router_process_sec_classes_2_to_6': round(proc, 3),
            'class_7_process_sec': 'not recorded (killed before its record)',
            'script_error_attempts': '3, each about 1 to 2 s, no board written',
            'excluded_from': 'the 8L wall and router process time in the table'}


def S_roles(b):
    sys.path.insert(0, str(D))
    import stack
    return stack.roles(b)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
