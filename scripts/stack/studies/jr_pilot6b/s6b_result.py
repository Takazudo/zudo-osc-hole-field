"""JR pilot 6b (DS-321): result.json, swaps.json and README.md from the run folders. Host python.

Usage: s6b_result.py   (repository root or anywhere; paths are fixed below)
Rows follow the brief's Acceptance table. Exit 1 when the Inputs, Queue, Swap pass, Copper or DRC and parity row fails.
Unvalidated draft tooling.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = ROOT / 'scripts/stack/studies/jr_pilot6b'
REL = 'scripts/stack/studies/jr_pilot6b/'
P6_REL = 'scripts/stack/studies/jr_pilot6/'
P6_COMMIT = '71cbaa31'
C = ROOT / '.circuit-cache'
START = C / 'jr-pilot6b-start'
SW = C / 'jr-pilot6b-swap'
S2 = SW / 'stage2'
LOGS = C / 'jr-pilot6b-logs'
BRIEF = 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot6b-swap-rerun-brief-20261204.md Revision 1 (DS-321)'
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
CAPPED = 199
NOT_RUN = [
    'any electrical check: current in a 0.15 mm track, crosstalk, return paths, stability',
    "the fabricator's review of 0.15 mm track and spacing at 2 oz copper",
    'part shifts and any placement change',
    'a smaller signal via; via in the pad for signal pins',
    'the eight-layer stackup itself; cost; no quote is requested',
    'finishing by finish_routes.py',
    'JL, K, P and EL routing',
]


def load(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else None


def sha(p):
    p = Path(p)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def net_class_of():
    pro = json.loads((START / 'osc-jack-right.kicad_pro').read_text())['net_settings']
    pat = {x['pattern']: x['netclass'] for x in pro.get('netclass_patterns') or []}
    return lambda n: pat.get(n, 'Default')


def scripts_diff():
    out = {}
    have = set(git('ls-tree', '--name-only', P6_COMMIT, P6_REL).split())
    for f in sorted(list(D.iterdir()) + list((D / 'wrappers').iterdir())):
        if f.suffix not in ('.py', '.sh'):
            continue
        name = f.name if f.parent == D else f'wrappers/{f.name}'
        src = f'{P6_REL}{name}'
        old = git('show', f'{P6_COMMIT}:{src}') if (f.parent == D and src in have) or f.parent != D else ''
        if not old:
            out[name] = {'copied': False, 'new': True}
            continue
        mapped = old.replace('jr-pilot6-', 'jr-pilot6b-').replace('jr_pilot6', 'jr_pilot6b').replace('jr_pilot6bb', 'jr_pilot6b')
        ns = lambda a: subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                                      input=a).stdout.split()
        raw, beyond = ns(old), ns(mapped)
        out[name] = {'copied': True, 'from': f'{src} at {P6_COMMIT}', 'added_lines': int(raw[0]) if raw else 0, 'removed_lines': int(raw[1]) if raw else 0,
                     'beyond_paths_added': int(beyond[0]) if beyond else 0, 'beyond_paths_removed': int(beyond[1]) if beyond else 0}
    return out


CHANGES_BEYOND_PATHS = {
    's2b_swap.py': [
        'queue: the refilled clusters and open edges of s6b_clusters.py (in place of the dump islands as saved), each edge taking its '
        "sort from pilot 6's open-edges-after-9.json, which it must equal edge for edge (STOP exit 3 otherwise); order inverting node, "
        '"no channel", "no via site", each shortest first, ties by net name',
        'MAX_CANDIDATES 6 -> 8 (brief DS-321)',
        "per queued edge: sort, trials and the outcome (swap kept; no candidate; edge never completed; lifted connection could not be "
        "rerouted; already joined by an earlier swap; safety stop; not reached); the edges not reached are listed",
        'the ends of a queued edge are the current clusters holding its queued items (pilot 6 re-derived the open edges per pass from the dump islands)',
        'replay range by queue entries (MAX_EDGES) in place of the trial count; a proposal checkpoint at queue entry 50',
        "the project file is the work folder's (pilot 6 read the one beside dump-9's board path, a pilot 6 cache path)",
        'record additions: queue, queue_check, outcomes, untried count, safety stop queue position, queue edges open before and after, '
        'and per kept swap the queue index, sort and one item of each end',
    ],
    's2b_run.sh': [
        'arguments: the base folder (the start folder), stage 0 and pilot 6 open edges paths, MAX_EDGES',
        'the refilled clusters before and after the pass (s6b_clusters.py through the oracle)',
        'open edges not raised on the refilled basis (pilot 6 counted the dump islands as saved) and the closure check of every kept swap',
    ],
    's3_run.sh': ['the pose reference board and the board and output names by argument (pilot 6 used its base folder)'],
    's3_sort.py': ['picture label JR pilot 6b'],
    'wrappers/swap.sh, run3.sh, repro.sh, durable.sh': ['rewritten for the 6b folders: the start folder as the only seed (checked before and after '
                                                       'each run by check-start.sh), one stage 3 run on the final board, the replay by queue '
                                                       'entries with its comparison (s6b_repro.py), the 6b durable layout'],
}


def length_vias(rows_by_net, cls):
    out = defaultdict(lambda: {'length_mm': 0.0, 'vias': 0, 'segments': 0})
    for net, kind, ln in rows_by_net:
        o = out[cls(net)]
        if kind == 'via':
            o['vias'] += 1
        else:
            o['segments'] += 1
            o['length_mm'] += ln
    return {k: {**v, 'length_mm': round(v['length_mm'], 4)} for k, v in sorted(out.items())}


def main():
    cls = net_class_of()
    rec = load(S2 / 'rec-s-swap.json')
    prop = load(S2 / 'prop-s-swap.json')
    chk = load(S2 / 'open-edges-swap-check.json')
    keep, keep79 = load(S2 / 'keep-s.json'), load(S2 / 'keep-s-79.json')
    drc = load(S2 / 'drc-s/drc-summary.json')
    fdrc = load(SW / 'stage3/final/drc-summary.json')
    oe = load(D / 'open-edges-final.json')
    p6oe = load(ROOT / P6_REL / 'open-edges-after-9.json')
    p6fin = load(ROOT / P6_REL / 'open-edges-final.json')
    poses = load(SW / 'stage3/poses.json')
    dang = load(SW / 'stage3/dangling.json')
    start_commit = (LOGS / 'start-commit').read_text().strip()
    attempts = load(D / 'attempts.json') or []

    # Inputs
    checks = (LOGS / 'inputs-check.log').read_text().splitlines() if (LOGS / 'inputs-check.log').exists() else []
    now = subprocess.run(['bash', str(D / 'wrappers/check-start.sh'), 'result'], cwd=ROOT, capture_output=True, text=True)
    status_out = [ln for ln in git('status', '--porcelain', '--untracked-files=all').splitlines() if not ln[3:].startswith(REL)]
    changed_since = [f for f in git('diff', '--name-only', start_commit, 'HEAD').splitlines() if not f.startswith(REL)]
    commits_since = [ln for ln in git('log', '--format=%h %s', f'{start_commit}..HEAD').splitlines()]
    lock = sha(ROOT / 'design/grid/placements.lock.json')
    # the campaign folder belongs to the manager (decision rows, briefs, reviews); a change there is listed, not a study change
    MGR = 'circuit/orchestration/campaigns/'
    study_outside = [ln for ln in status_out if not ln[3:].startswith(MGR)] + [f for f in changed_since if not f.startswith(MGR)]
    inputs_ok = (now.returncode == 0 and all(ln.endswith(f'lock={lock}') and 'ok=1' in ln for ln in checks) and not study_outside
                 and lock.startswith('297300b0') and lock.endswith('8dbe8'))
    inputs = row('PASS' if inputs_ok else 'FAIL', {
        'start_commit': start_commit[:8], 'regen_all': 'run at the start; no tracked file changed (regen.log)',
        'starting_board': {'path': '.circuit-cache/jr-pilot6b-start/stage2/board-after-9.kicad_pcb',
                           'sha256': sha(START / 'stage2/board-after-9.kicad_pcb'),
                           'pilot6_durable_hash_list': '/mnt/project-files/osc-fh12-variant/jr-pilot6/SHA256SUMS (8l/stage2/board-after-9.kicad_pcb)',
                           'seed_inputs_checked': 'seed-inputs.sha256 (every seeded file against that list)'},
        'start_folder_checks': checks + [now.stdout.strip()], 'lock_sha256': lock,
        'git_status_outside_study': status_out, 'tracked_changes_outside_study_since_start': changed_since,
        'commits_since_start': commits_since, 'changes_outside_study_not_in_the_manager_campaign_folder': study_outside,
        'manager_note': 'the commits since the start and the untracked review are the manager\'s, in ' + MGR + '; none touches design/, boards/, scripts/pcbgen/ or the lock',
        'project_files': {f: sha(START / f) for f in ('osc-jack-right.kicad_pro', 'osc-jack-right.kicad_dru', 'osc-jack-right.kicad_sch')},
        'project_files_from': ".circuit-cache/jr-pilot6-prep (this worktree's pilot 6 preparation folder, as pilot 6)"})

    # Queue
    qc = rec['queue_check']
    queue_ok = qc['equal'] and qc['queued_edges_with_both_clusters_on_the_plane'] == 0 and qc['refilled_open_edges'] == 293
    sorts = Counter(q['sort'] for q in rec['queue'])
    queue = row('PASS' if queue_ok else 'FAIL', {
        'refilled_open_edges': qc['refilled_open_edges'], 'pilot6_open_edges_after_9': qc['pilot6_open_edges'],
        'equal_edge_for_edge': qc['equal'], 'compared_on': 'net, length, both ends (item and position)',
        'queued_edges_on_a_net_the_planes_join': qc['queued_edges_with_both_clusters_on_the_plane'], 'plane_join_test': qc['plane_join_test'],
        'cluster_items_not_in_the_dump': qc['cluster_items_not_in_the_dump'],
        'by_sort': dict(sorts), 'inverting_node_edges': sum(q['inverting_node'] for q in rec['queue']),
        'by_net_class': dict(Counter(cls(q['net']) for q in rec['queue']))})

    # Swap pass
    tried = [e for e in rec['edges'] if e.get('trials')]
    by_cls = Counter(cls(s['edge']['net']) for s in rec['swaps'])
    lifted_cls = Counter(cls(s['lifted']['net']) for s in rec['swaps'])
    swap_ok = chk['not_raised'] and chk['every_kept_swap_closes_one_edge'] and chk['after_equals_before_minus_kept']
    swap = row('PASS' if swap_ok else 'FAIL', {
        'edges_tried': len(tried), 'edge_records': len(rec['edges']), 'trials': rec['trials'], 'swaps_kept': rec['swaps_kept'],
        'swaps_kept_by_edge_net_class': dict(by_cls), 'lifted_by_net_class': dict(lifted_cls),
        'swaps_kept_by_edge_sort': dict(Counter(s['edge']['sort'] for s in rec['swaps'])),
        'passes': rec['passes'], 'process_sec': rec['process_sec'], 'safety_stop_trial': rec['safety_stop_trial'],
        'safety_stop_queue_position': rec['safety_stop_queue_position'], 'outcomes': rec['outcomes'],
        'refilled_open_edges_before': chk['open_edges_before'], 'refilled_open_edges_after': chk['open_edges_after'],
        'not_raised': chk['not_raised'], 'every_kept_swap_closes_one_refilled_open_edge': chk['every_kept_swap_closes_one_edge'],
        'after_equals_before_minus_kept': chk['after_equals_before_minus_kept'],
        'liftable_connections': rec['liftable_connections'], 'liftable_by_class': rec['liftable_by_class'],
        'terms': {k: rec[k] for k in ('budget_expansions', 'grow_mm', 'max_candidates', 'max_lifts_per_connection', 'safety_stop_sec')},
        'exact_clearance': rec['exact_clearance']})

    # Copper
    dump9 = load(S2 / 'dump-9.json')
    by9 = {t['uuid']: (t['net'], 'segment', math.dist(t['a'], t['b']) / 1e6) for t in dump9['tracks']}
    by9.update({v['uuid']: (v['net'], 'via', 0.0) for v in dump9['vias']})
    removed = [by9[u] for u in prop['removed_uuids']]
    added = [(r['net'], r['kind'], math.dist(r['start_nm'], r['end_nm']) / 1e6 if r['kind'] == 'segment' else 0.0) for r in prop['copper']]
    copper_ok = keep['unchanged'] and keep79['unchanged']
    copper = row('PASS' if copper_ok else 'FAIL', {
        'classes_1_to_6_and_8': {k: keep[k] for k in ('proposals', 'items')} | {'missing': len(keep['missing']), 'changed': len(keep['changed'])},
        'classes_7_and_9_not_lifted': {'items': keep79['items'], 'missing': len(keep79['missing']), 'changed': len(keep79['changed'])},
        'added_by_net_class': length_vias(added, cls), 'removed_by_net_class': length_vias(removed, cls),
        'removed_items': len(prop['removed_uuids']), 'added_items': len(prop['copper'])})

    # DRC and parity
    def drc_view(s):
        if not s:
            return None
        forb = {k: n for k, n in s['per_type'].items() if k.split('/')[0] in FORBIDDEN}
        return {'rule_errors': s['rule_errors'], 'schematic_parity_issues': s['schematic_parity_issues'], 'rule_warnings': s['rule_warnings'],
                'unconnected_items': s['unconnected_items'], 'per_type': s['per_type'], 'forbidden_types': forb,
                'capped_at_199': sorted(k for k, n in s['per_type'].items() if n == CAPPED), 'fh12_clearance_items': len(s['fh12_clearance_items'])}
    dv, fv = drc_view(drc), drc_view(fdrc)
    drc_ok = all(v and not v['rule_errors'] and not v['schematic_parity_issues'] and not v['forbidden_types'] for v in (dv, fv))
    drcrow = row('PASS' if drc_ok else 'FAIL', {
        'after_the_swap_pass': dv, 'final_stage3': fv, 'forbidden_types_checked': list(FORBIDDEN),
        'capped_note': 'KiCad reports at most 199 items of a type; a count of 199 is a cap, not a total',
        'dangling_vias_uncapped': dang and dang['boards'][0]['dangling_vias'], 'vias_on_board': dang and dang['boards'][0]['vias'],
        'poses': poses and {k: (len(v) if isinstance(v, list) else v) for k, v in poses.items()}})

    # Completion
    comp = row('RECORDED', {
        'refilled_open_edges_after_the_pass': oe['open_edges'], 'sort_counts': oe['sort_counts'], 'by_region': oe['by_region'],
        'pilot6_after_class_9': p6oe['open_edges'], 'pilot6_after_its_swap_pass': p6fin['open_edges'],
        'pilot6_after_9_sort_counts': p6oe['sort_counts'], 'pilot6_final_sort_counts': p6fin['sort_counts'],
        'board_sha256': oe['board_sha256']})

    untried = row('RECORDED', {'safety_stop_reached': rec['safety_stop_trial'] is not None,
                               'edges_not_reached': rec['untried_at_the_safety_stop'],
                               'safety_stop_queue_position': rec['safety_stop_queue_position']})

    reps = sorted(LOGS.glob('repro-r*.json'))
    rp = load(reps[-1]) if reps else None
    repro = row(('PASS' if rp['identical'] else 'FAIL') if rp else 'NOT RUN', rp | {'record': reps[-1].name} if rp else
                {'reason': 'no second run record'})

    acceptance = {'Inputs': inputs, 'Queue': queue, 'Swap pass': swap, 'Copper': copper, 'DRC and parity': drcrow,
                  'Completion': comp, 'Untried': untried, 'Reproducibility': repro,
                  'Scripts': row('RECORDED', {'against': f'{P6_REL} at {P6_COMMIT}', 'mapping': 'jr-pilot6- -> jr-pilot6b-, jr_pilot6 -> jr_pilot6b',
                                              'scripts_pcbgen_edited': False, 'files': scripts_diff(),
                                              'changes_beyond_paths_and_terms': CHANGES_BEYOND_PATHS})}
    failed = [k for k in ('Inputs', 'Queue', 'Swap pass', 'Copper', 'DRC and parity') if acceptance[k]['status'] != 'PASS']
    acceptance['Exit'] = row('PASS' if not failed else 'FAIL', {'failed_rows': failed,
                                                                'note': 'open edges at the end are a result, not a failure'})
    acceptance['Durable copy'] = row('RECORDED', {'path': '/mnt/project-files/osc-fh12-variant/jr-pilot6b/',
                                                  'hash_list': 'SHA256SUMS there; tracked copy durable-files.sha256'})

    # swaps.json: every kept swap and a compact per-edge record
    edges_c = []
    for e in rec['edges']:
        x = {k: e.get(k) for k in ('pass', 'index', 'net', 'length_mm', 'sort', 'inverting_node', 'result')}
        x['net_class'] = cls(e['net'])
        x['trials'] = len(e.get('trials') or [])
        x['candidates'] = len(e.get('candidates') or [])
        x['edge_completed_in_a_trial'] = any(t['edge']['ok'] for t in e.get('trials') or [])
        x['edge_failure_causes'] = dict(Counter(t['edge'].get('cause') for t in e.get('trials') or [] if not t['edge']['ok']))
        edges_c.append(x)
    swaps_doc = {'status': 'UNVALIDATED DRAFT', 'brief': BRIEF, 'record': '.circuit-cache/jr-pilot6b-swap/stage2/rec-s-swap.json (durable copy swap/stage2/)',
                 'rule': rec['rule'], 'swaps': rec['swaps'], 'edges': edges_c}
    (D / 'swaps.json').write_text(json.dumps(swaps_doc, indent=1) + '\n')

    res = {'schema_version': 1, 'brief': BRIEF, 'status': 'UNVALIDATED DRAFT', 'start_commit': start_commit[:8],
           'result_board': {'path': '.circuit-cache/jr-pilot6b-swap/stage2/board-after-swap.kicad_pcb', 'sha256': sha(S2 / 'board-after-swap.kicad_pcb'),
                            'durable': '/mnt/project-files/osc-fh12-variant/jr-pilot6b/swap/stage2/board-after-swap.kicad_pcb'},
           'acceptance': acceptance, 'attempts': attempts, 'not_run': NOT_RUN}
    (D / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    readme(res, rec, edges_c)
    print(json.dumps({k: v['status'] for k, v in acceptance.items()}))
    sys.exit(1 if failed else 0)


def readme(res, rec, edges_c):
    a = res['acceptance']
    sp, q, cu, dr, co, un, rp = (a[k]['evidence'] for k in ('Swap pass', 'Queue', 'Copper', 'DRC and parity', 'Completion', 'Untried', 'Reproducibility'))
    oc = Counter(e['result'] for e in edges_c)
    first = [e for e in edges_c if e['pass'] == 1]
    L = []
    w = L.append
    w('# JR pilot 6b: swap pass rerun on the refilled basis (DS-321)\n')
    w(f"Brief: `{BRIEF.split(' Revision')[0].split('/')[-1]}`, Revision 1. Start commit `{res['start_commit']}`. Every board here is an "
      'unvalidated draft scratch study on the eight-layer copy; nothing is order-ready, validated or released.\n')
    w(f"## Refilled open edges went from {sp['refilled_open_edges_before']} to {sp['refilled_open_edges_after']} with {sp['swaps_kept']} swaps kept\n")
    w(f"Pilot 6 ended at {co['pilot6_after_its_swap_pass']} from {co['pilot6_after_class_9']}. Each kept swap closes one refilled open edge: "
      f"{sp['every_kept_swap_closes_one_refilled_open_edge']} (after = before - kept: {sp['after_equals_before_minus_kept']}).\n")
    w(f"## Queue equals pilot 6's {q['pilot6_open_edges_after_9']} open edges, none on a plane-joined net\n" if a['Queue']['status'] == 'PASS' else
      f"## Queue check FAILED\n")
    w(f"{q['refilled_open_edges']} edges, equal edge for edge ({q['compared_on']}); {q['inverting_node_edges']} inverting-node edges; "
      f"by sort {q['by_sort']}; by net class {q['by_net_class']}.\n")
    stop = 'reached' if un['safety_stop_reached'] else 'not reached'
    w(f"## {sp['trials']} trials on {sp['edges_tried']} edges in {sp['process_sec']:.0f} s of process time; safety stop {stop}\n")
    w(f"Passes: {json.dumps(sp['passes'])}. Edges not reached at the safety stop: {un['edges_not_reached']}. Kept by edge net class "
      f"{sp['swaps_kept_by_edge_net_class']}, by edge sort {sp['swaps_kept_by_edge_sort']}; lifted net class {sp['lifted_by_net_class']}.\n")
    ok = a['Copper']['status'] == 'PASS'
    w(f"## Classes 1 to 6 and 8 unchanged item for item ({cu['classes_1_to_6_and_8']['items']} items)\n" if ok else '## Copper row FAILED\n')
    w(f"Class 7 and 9 copper not lifted: {cu['classes_7_and_9_not_lifted']['items']} items, missing {cu['classes_7_and_9_not_lifted']['missing']}, "
      f"changed {cu['classes_7_and_9_not_lifted']['changed']}. Added by net class {json.dumps(cu['added_by_net_class'])}; removed "
      f"{json.dumps(cu['removed_by_net_class'])}.\n")
    f_ = dr['final_stage3']
    w(f"## DRC: {f_['rule_errors']} errors, {f_['schematic_parity_issues']} parity items, no forbidden type\n" if a['DRC and parity']['status'] == 'PASS'
      else '## DRC and parity row FAILED\n')
    w(f"Final refill DRC warnings {f_['rule_warnings']}; counts capped at 199: {', '.join(f_['capped_at_199']) or 'none'}. Uncapped dangling vias "
      f"{dr['dangling_vias_uncapped']} of {dr['vias_on_board']}. Footprint poses against the 8L copy: {json.dumps(dr['poses'])}.\n")
    w(f"## Final open edges: {co['refilled_open_edges_after_the_pass']} ({co['sort_counts']['no via site']} no via site, "
      f"{co['sort_counts']['no channel']} no channel)\n")
    w('Per region (open edges, no via site, no channel):\n')
    w('| Region | Open | No via site | No channel |\n| --- | --- | --- | --- |')
    for r_ in co['by_region']:
        w(f"| {r_['region']} | {r_['open_edges']} | {r_['no via site']} | {r_['no channel']} |")
    w('')
    if rp.get('identical') is not None:
        w(f"## Second run {'byte-identical' if rp['identical'] else 'DIFFERS'} over {rp['scope']}\n")
        w(f"Record: `{rp['record']}` in the durable logs.\n")
    else:
        w('## Reproducibility NOT RUN\n')
    w(f"## Scripts copied from pilot 6 at {P6_COMMIT}; changes beyond paths are listed in result.json\n")
    w('`s6b_clusters.py`, `s6b_repro.py`, `s6b_result.py` and the wrappers are new. `scripts/pcbgen/` is not edited.\n')
    if res['attempts']:
        w(f"## {len(res['attempts'])} attempts disclosed\n")
        for at in res['attempts']:
            w(f"- {at['what']}: {at['outcome']} ({at['cost']})")
        w('')
    w('## NOT RUN: ' + str(len(res['not_run'])) + ' items\n')
    for n in res['not_run']:
        w(f'- {n}')
    w('')
    w('## What the swap pass can and cannot close\n')
    w(f"Pass 1 records {len(first)} queued edges; outcomes over both passes: {dict(oc)}.\n")
    by_sort = defaultdict(Counter)
    for e in first:
        by_sort[e['sort']][e['result']] += 1
    w('| Sort | ' + ' | '.join(sorted(oc)) + ' |\n| --- |' + ' --- |' * len(oc))
    for s_ in sorted(by_sort):
        w(f'| {s_} | ' + ' | '.join(str(by_sort[s_][k]) for k in sorted(oc)) + ' |')
    w('')
    nc = [e for e in first if e['result'] == 'no candidate']
    nev = [e for e in first if e['result'] == 'edge never completed']
    lcr = [e for e in first if e['result'] == 'lifted connection could not be rerouted']
    causes = Counter()
    for e in nev:
        causes.update(e['edge_failure_causes'])
    w(f"- Closed: {sp['swaps_kept']} edges, where lifting one class 7 or 9 connection made room and that connection found another path.")
    w(f"- No candidate: {len(nc)} edges had no liftable class 7 or 9 Default-class copper of another net within 5.0 mm of the edge box; "
      'the swap pass cannot act on them.')
    w(f"- Edge never completed: {len(nev)} edges stayed open with every candidate lifted in turn; trial causes {dict(causes)}. "
      'Removing one connection did not open a path for them.')
    w(f"- Lifted connection could not be rerouted: {len(lcr)} edges completed in a trial, but the lifted connection then found no path, "
      'so the board was restored.')
    w(f"- Not reached: {un['edges_not_reached']} edges.\n")
    (D / 'README.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
