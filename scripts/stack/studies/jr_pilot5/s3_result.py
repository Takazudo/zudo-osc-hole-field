"""JR pilot 5 result (brief Revision 1, DS-315): route-6l.json, route-8l.json, fanout-6l.json, fanout-8l.json (per class
and per pin of class 6) and result.json (every acceptance row; the comparison of pilot 4 and pilot 5 on 6L and 8L).
Host python.

Usage: s3_result.py STUDY_DIR
Reads the study's stage0.json, prep.json, open-edges-<b>.json and copper-use-<b>.json; the branch folders
.circuit-cache/jr-pilot5-6l/ and -8l/ (stage2 class records, DRC, keep, island, joins and equality records; stage3 final
checks); the 8L copy .circuit-cache/jr-pilot5-prep/s8/; the class 6 replays .circuit-cache/jr-pilot5-r6l/ and -r8l/; the
heavy-guard logs in .circuit-cache/jr-pilot5-logs/; pilot 4's records at ac4c326b and the relief analysis at c01732d1
through git show. It checks the inputs again (s0_seed.py check) and the git status from the start commit, and diffs
the copied scripts against pilot 4 at ac4c326b and the relief analysis at c01732d1. Unvalidated draft tooling.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
REL = 'scripts/stack/studies/jr_pilot5/'
START = '5439411b'
P4, P4_REL = 'ac4c326b', 'scripts/stack/studies/jr_pilot4/'
RA, RA_REL = 'c01732d1', 'scripts/stack/studies/jr_relief_analysis/'
PREP = '.circuit-cache/jr-pilot5-prep'
BR = {'6l': '.circuit-cache/jr-pilot5-6l', '8l': '.circuit-cache/jr-pilot5-8l'}
REP = {'6l': '.circuit-cache/jr-pilot5-r6l', '8l': '.circuit-cache/jr-pilot5-r8l'}
S8 = f'{PREP}/s8'
LOGS = '.circuit-cache/jr-pilot5-logs'
DURABLE = '/mnt/project-files/osc-fh12-variant/jr-pilot5/'
PY = '/home/user/venv312/bin/python'
RAIL = ('+12V', '-12V', 'AGND')
NAMES = ['escapes', 'm1', 'm2', 'm3', 'local', 'fanout', 'link', 'dist', 'rest']
TITLES = {'escapes': 'FH12 escapes', 'm1': 'Bypass (M1)', 'm2': 'Inverting nodes (M2)', 'm3': 'Jack and pot nets (M3)', 'local': 'Local connections',
          'fanout': 'Fan-out', 'link': 'Link nets', 'm12': '-12V as a net (6L, class 8 first part)', 'dist': 'Rail distribution', 'rest': 'Remainder'}
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
CAUSE_ORDER = ('own part, share 1.0', 'own part, share below 1.0', 'earlier copper', "another part's pad (opposite face)",
               "another part's pad (same face)", 'keep-out', 'inverting-node copper', 'hole', 'FH12 land row', 'board edge',
               'outside the -12V target')
CHANGES = [
    {'file': 's0_seed.py, s0_run.sh, s0_assemble.py, s1_record.py, s0_extras.py', 'what': 'inputs of pilot 5: pilot 4 records at ac4c326b, '
     'the relief analysis records at c01732d1 and pilot 2 stage 0 and prep at 605351c0 as pins; brief strings DS-315; new s0_extras.py '
     '(oracle, read only): the 44 neck-down areas and what they allow, the share-1.0 pins inside them, and the exposed-pad list that '
     'rung d uses; s0_assemble.py carries them into stage0.json'},
    {'file': 's2_fanout.py', 'what': 'the term of this brief: rungs b (necked stub), c (same-face join) and d (via in an exposed pad) for '
     '+12V, -12V and AGND pins after rung a, which is pilot 4\'s search unchanged; rail islands united by the rung c joins '
     '(union-find over the dump\'s islands); the cause of every pin with no legal rung from the relief analysis\'s cause script '
     '(fanout_trace.ring and cause_rows, relief_geom.LEx kept in step); per-pin rung, width, length and via in the record'},
    {'file': 's2_islands.py', 'what': 'adds the AGND surface fill islands on F.Cu and B.Cu (rings, AGND vias and plated holes inside) '
     'to its record, for rung c; nothing else changes'},
    {'file': 's2_run.sh', 'what': 'after class 5 the board is compared with pilot 4\'s by its hash in pilot 4\'s durable list (a STOP '
     'if it differs) instead of pilot 3\'s board after class 6; after class 6 the native join check (s2_joins.py, new)'},
    {'file': 's2_exactclr.py, s2_padshapes.py, s2_netroute.py, s2_route.py, s2_run.sh, s2_exactclr_test.py',
     'what': 'correctness fix authorised by the manager after the 6L class 9 STOP (see exact_clearance_fix in this row): every '
     'grid-router path of classes 7, 8, 8a and 9 is checked exactly before it is accepted; classes 1 to 6 are unchanged'},
    {'file': 's3_run.sh', 'what': 'adds s3_dangling.py (pilot 4\'s uncapped dangling-via count, added there after its review) to stage 3'},
    {'file': 's3_sort.py', 'what': 'picture label "JR pilot 5"'},
    {'file': 'fanout_trace.py, relief_geom.py', 'what': 'copied from the relief analysis at c01732d1 unchanged; s2_fanout.py imports '
     'ring, cause_rows and labels_of and LEx from them'},
    {'file': 's3_result.py, readme.py, s2_joins.py, wrappers/', 'what': 'new for pilot 5: this record, the README, the native join check '
     'and the run wrappers'},
    {'file': 'all copied scripts', 'what': 'UUID tags (jr-pilot3-*, jr-pilot2-*, jr-pilot-*) kept so classes 1 to 5 are byte-equal to '
     'pilot 4; JR4_STACK and JR4_START_BOARD keep their names'},
]
TERMS = [
    {'term': 'rung b: the stub as wide as the pad measured across the stub\'s direction, capped at class width, never under 0.20 mm',
     'applied_as': 'width across = the pad polygon\'s extent perpendicular to the stub direction; the direction is pilot 4\'s out_axis '
                   '(the pad\'s long axis away from its part\'s other pads; a near-square pad points straight away from them); a '
                   'one-pad part (no part centre) tries both ends of its long axis'},
    {'term': 'rung b: at most 1.5 mm long', 'applied_as': 'the neck measured from the pad centre, where the track starts, to its end; '
                   'neck ends from the pad edge + 0.05 mm in 0.05 mm steps'},
    {'term': 'rung b: a second segment at class width may follow the neck to reach a site within the 3.0 mm reach',
     'applied_as': 'directions as rung a around the neck direction without 180 degrees, 0.05 mm steps; the via centre within 1.0, then '
                   '2.0, then 3.0 mm of the point where the neck leaves the pad (rung a\'s reach is the via distance beyond the pad '
                   'edge); a via at the neck end first'},
    {'term': 'rung b: the neck leaves along the pad\'s long axis, away from its part\'s centre (brief Revision 1)',
     'applied_as': 'a pad within 0.01 mm of the centre of its part\'s other pads (the 43 TMUX7412FRRPR exposed pads 17) has no away '
                   'direction, so it gets no neck; rung d covers exactly those pads. Decided after the first 6L record run, whose rung b '
                   'sent a neck out of U7403.17 in a direction taken from rounding noise (attempts.json, superseded, with its cost). '
                   'The brief\'s STOP for a term that cannot be applied without changing its meaning was not invoked: the term is '
                   'applied unchanged to every pad that has an away direction, and for a pad with none the brief itself supplies the '
                   'route, rung d, so no meaning changes'},
    {'term': 'rung c: a track at the rung a or b width, at most 1.5 mm, to copper of the same net on the pin\'s face',
     'applied_as': 'a straight track from the pad centre to the nearest point of the target (a pad shrunk by 0.02 mm, a track\'s '
                   'centreline, a via disk shrunk by 0.05 mm, the AGND surface fill island shrunk by 0.05 mm as filled after class '
                   '5), so the end lies inside the target; class width first, then the rung b width; targets already connected '
                   'first, then by length; copper of this class counts'},
    {'term': 'rung c: the pin counts as sited only if the copper it joins is connected to its plane or tree at the end of the class',
     'applied_as': 'the joined island holds a via or plated hole at the end of the class (pilot 4\'s served rule), or is an AGND surface '
                   'fill island that holds an AGND via or plated hole; the native check after the class (s2_joins.py) is recorded '
                   'beside it'},
    {'term': 'rung d: one Ground-class via inside the exposed pad, at least 0.25 mm inside its edge',
     'applied_as': 'the via disk inside the pad shrunk by 0.25 mm, nearest the pad centre first (0.1 mm grid within 2.0 mm); '
                   'exposed pads: TMUX7412FRRPR pad 17 (footprint TI_RRP0016A, 43 pads); no footprint marks a heat-sink pad property or an EP pad'},
    {'term': 'no added margin where the geometry is exact (a straight stub collinear with its pad); elsewhere 0.01 mm',
     'applied_as': 'the sides of a neck or join that runs along a pad edge direction and is no wider than the pad, tested with no '
                   'margin (Exact\'s -1e-6 tolerance); its end cap and every via keep the 0.01 mm margin'},
    {'term': 'a pin with no legal rung is listed with its cause, by the analysis\'s cause script',
     'applied_as': 'pilot 4\'s 3.0 mm ring (rung a geometry) at the time the pin is handled, every obstacle named, main cause = '
                   'largest share; computed when rungs a and b fail, so rung c and d pins carry it too'},
]
NOT_RUN = [
    'any electrical check: current in a necked ground stub, ground impedance at the switches and amplifiers, voltage drop, return '
    'paths, crosstalk, stability',
    'thermal effect and solder wicking of a via in an exposed pad; via-in-pad qualification',
    'a smaller signal via, and the via annular ring at 2 oz; the capture gives a ring row for PTH only',
    'part shifts from the relief analysis; any placement change',
    'the eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz; no quote requested',
    "the fabricator's review; the 0.20 mm mask web at the FH12 lands; solder bridging",
    'Freerouting; neck-down rule areas (recorded only); finishing by finish_routes.py',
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


def at(commit, rel, name):
    return json.loads(git('show', f'{commit}:{rel}{name}'))


def row(status, evidence):
    return {'status': status, 'evidence': evidence}


def guard_secs_all(log):
    p = ROOT / log
    if not p.exists():
        return []
    return [int(x) for x in re.findall(r'heavy-guard: verdict=\S+ exit=\S+ secs=(\d+)', p.read_text(errors='replace'))]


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
    out = {}
    have4 = set(git('ls-tree', '--name-only', P4, P4_REL).split())
    havea = set(git('ls-tree', '--name-only', RA, RA_REL).split())
    for f in sorted(list(D.iterdir()) + list((D / 'wrappers').iterdir())):
        if f.suffix not in ('.py', '.sh'):
            continue
        name = f.name if f.parent == D else f'wrappers/{f.name}'
        if f.parent == D and f'{P4_REL}{f.name}' in have4:
            src, commit = f'{P4_REL}{f.name}', P4
            old = git('show', f'{commit}:{src}')
            mapped = old.replace('.circuit-cache/jr-pilot4-', '.circuit-cache/jr-pilot5-').replace('jr_pilot4', 'jr_pilot5')
        elif f.parent == D and f'{RA_REL}{f.name}' in havea:
            src, commit = f'{RA_REL}{f.name}', RA
            old = git('show', f'{commit}:{src}')
            mapped = old
        else:
            out[name] = {'copied': False}
            continue
        ns = lambda a: subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                                      input=a).stdout.split()
        raw, beyond = ns(old), ns(mapped)
        out[name] = {'copied': True, 'from': f'{src} at {commit}', 'added_lines': int(raw[0]) if raw else 0, 'removed_lines': int(raw[1]) if raw else 0,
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
        s.update({'connections': len(nodes), 'completed': sum(nd['complete'] for nd in nodes), 'unit': 'inverting nodes',
                  'rung_counts': rec['rung_counts'], 'open_by_cause': {'node left for class 9': sum(not nd['complete'] for nd in nodes)}})
    elif c == 'm3':
        s.update({'connections': len(rec['jobs']), 'completed': len(rec['jobs']) - len(rec['failed']), 'open_by_cause': {'no path': len(rec['failed'])} if rec['failed'] else {}})
    elif c == 'local':
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'methods', 'limit_mm', 'budget_expansions')})
    elif c == 'fanout':
        s.update({k: rec[k] for k in ('pins_at_open_edge_ends', 'connections', 'completed', 'open_by_cause', 'skipped', 'rail_and_ground', 'signal',
                                      'sited_cumulative', 'via_in_pad', 'by_target', 'not_sited_by_reason', 'rail_pins_no_site',
                                      'cause_record_process_sec')})
    elif c == 'dist':
        s.update({'connections': None, 'completed': None, 'deferred_pins': len(rec['deferred_pins']), 'failed': rec['failed'], 'open': rec['open'],
                  'crossings': rec['crossings'], 'violations_final': rec['violations_final'], 'rounds': len(rec['rounds']),
                  'open_by_cause': {'open (see open)': len(rec['failed'])}, 'note': 'the class works by nets and islands, not one connection list'})
    else:
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'retry', 'safety_stop_index', 'completed_connection_index',
                                      'layers', 'layer_cost', 'clearance_mm', 'budget_expansions', 'retry_budget_expansions', 'left_by_class') if k in rec})
    return s


def cause_label(c):
    m = c['main_cause']
    if m['own_part']:
        return 'own part, share 1.0' if m['share'] == 1.0 else 'own part, share below 1.0'
    return {'same-face pad': "another part's pad (same face)", 'opposite-face pad': "another part's pad (opposite face)"}.get(m['kind'], m['kind'])


def klass(net):
    return 'Ground' if net == 'AGND' else 'Rails' if net in RAIL else 'Signal'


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
    route = {'schema_version': 1, 'brief': 'mc04-jr-pilot5-ground-fanout-brief-20261202.md Revision 1 (DS-315)', 'status': 'UNVALIDATED DRAFT',
             'branch': b, 'route_dir': rt, 'board_stage2_sha256': sha(f'{s2}/board-stage2.kicad_pcb'),
             'board_after_5_sha256': sha(f'{s2}/board-after-5.kicad_pcb'), 'board_after_6_sha256': sha(f'{s2}/board-after-6.kicad_pcb'),
             'safety_stop_class': stop_file.read_text().strip() if stop_file.exists() else None,
             'process_sec_total': round(sum(x['process_sec'] for x in classes if isinstance(x['process_sec'], (int, float))), 3),
             'planes_before_class_1': i0 and [{k: p[k] for k in ('net', 'layer', 'islands', 'area_mm2', 'largest_mm2')} for p in i0['planes']],
             'classes': classes}
    return {'b': b, 'rt': rt, 's2': s2, 's3': s3, 'labels': labels, 'recs': recs, 'after': after, 'classes': classes, 'route': route,
            'oe': load(f'{REL}open-edges-{b}.json'), 'cu': load(f'{REL}copper-use-{b}.json'), 'edges': load(f'{s3}/edges.json'),
            'saved': load(f'{s3}/ratsnest.json'), 'figs': load(f'{s3}/figures.json'), 'drc': load(f'{s3}/final/drc-summary.json'),
            'poses': load(f'{s3}/poses.json'), 'isl': load(f'{s3}/islands.json'), 'm12': load(f'{s3}/m12.json'),
            'joins': load(f'{s2}/joins-6.json'), 'eq5': load(f'{s2}/equality-5.json'), 'dang': load(f'{s3}/dangling.json'),
            'drc6': load(f'{s2}/drc-6/drc-summary.json')}


def m2_final(x, fam):
    oe = x['oe']
    if not oe:
        return None
    return 56 - len({e['net'] for e in oe['edges'] if 'M2' in fam.get(e['net'], [])})


def fanout_record(b, x, st0, p4_pins):
    """fanout-<b>.json: rungs, the 190 pins, unsited by cause and class, signal pins against pilot 4."""
    rec = x['recs'].get('fanout')
    if not rec:
        return None
    pins = rec['pins']
    by = {r['pin']: r for r in pins}
    rails = [r for r in pins if r['net'] in RAIL]
    handled = [r for r in rails if 'skipped' not in r]
    out = {'schema_version': 1, 'branch': b, 'status': 'UNVALIDATED DRAFT', 'rule': rec['rule']}
    out['rail_and_ground'] = {
        'pins_at_open_edge_ends': len(rails), 'skipped_island_already_served': len(rails) - len(handled), 'handled': len(handled),
        'sited_by_rung': {r: sum(1 for p in handled if p['sited'] and p['rung'] == r) for r in 'abcd'},
        'rung_a_via_in_pad_TP': sum(1 for p in handled if p['sited'] and p.get('how') == 'via in the pad'),
        'rung_c_joined_not_connected': [p['pin'] for p in handled if p['rung'] == 'c' and not p['sited']],
        'no_legal_rung': sum(1 for p in handled if p['rung'] is None),
        'by_class': {k: {'handled': sum(1 for p in handled if klass(p['net']) == k),
                         **{f'rung {r}': sum(1 for p in handled if klass(p['net']) == k and p['sited'] and p['rung'] == r) for r in 'abcd'},
                         'unsited': sum(1 for p in handled if klass(p['net']) == k and not p['sited'])} for k in ('Ground', 'Rails')}}
    geo = {'necks': [], 'second_segments': [], 'joins': [], 'ep_vias': []}
    for p in handled:
        if p.get('rung') == 'b':
            geo['necks'].append({'pin': p['pin'], 'width_mm': p['width_mm'], 'length_mm': p['neck_length_mm'],
                                 'beyond_pad_edge_mm': p['neck_beyond_pad_edge_mm'], 'sides_exact': p['neck_sides_exact']})
            if p['second_segment']:
                geo['second_segments'].append({'pin': p['pin'], **p['second_segment']})
        if p.get('rung') == 'c':
            geo['joins'].append({'pin': p['pin'], 'width_mm': p['width_mm'], 'length_mm': p['length_mm'], **p['join']})
        if p.get('rung') == 'd':
            geo['ep_vias'].append({'pin': p['pin'], 'offset_mm': p['via_offset_from_pad_centre_mm'], 'disk_inside_edge_mm': p['via_disk_inside_pad_edge_mm']})
    ep = {e['pad'] for e in st0['exposed_pads']['pads']}
    widths = [g['width_mm'] for g in geo['necks']] + [g['width_mm'] for g in geo['joins']] + [g['width_mm'] for g in geo['second_segments']]
    out['neck_geometry'] = {
        'segments_under_0.20_mm': sum(1 for w in widths if w < 0.20 - 1e-9),
        'necks_over_1.5_mm': sum(1 for g in geo['necks'] if g['length_mm'] > 1.5 + 1e-9),
        'joins_over_1.5_mm': sum(1 for g in geo['joins'] if g['length_mm'] > 1.5 + 1e-9),
        'rung_d_vias_not_in_an_exposed_pad': sum(1 for g in geo['ep_vias'] if g['pin'] not in ep),
        'rung_d_vias_less_than_0.25_mm_inside': sum(1 for g in geo['ep_vias'] if g['disk_inside_edge_mm'] < 0.25 - 1e-6),
        'neck_widths_mm': dict(sorted({str(w): sum(1 for g in geo['necks'] if g['width_mm'] == w) for w in {g['width_mm'] for g in geo['necks']}}.items())),
        'neck_length_max_mm': max((g['length_mm'] for g in geo['necks']), default=None),
        'join_length_max_mm': max((g['length_mm'] for g in geo['joins']), default=None),
        'join_targets': {k: sum(1 for g in geo['joins'] if g['kind'] == k) for k in sorted({g['kind'] for g in geo['joins']})},
        'items': geo}
    s1 = st0['pilot5_recorded_not_used']['share1_pins_in_neckdown_areas'][b]
    outcome = []
    for r in s1['rows']:
        p = by.get(r['pin'])
        if p is None:
            o = 'not in the fan-out set (no longer ends an open edge)'
        elif 'skipped' in p:
            o = 'skipped: its island already holds a via or plated hole'
        elif p['sited']:
            o = f"sited, rung {p['rung']}"
        elif p['rung'] == 'c':
            o = 'rung c join, joined copper not connected'
        else:
            o = f"no legal rung; cause {cause_label(p['cause'])}"
        outcome.append({'pin': r['pin'], 'outcome': o, 'rung': p and p.get('rung'), 'width_mm': p and p.get('width_mm'), 'length_mm': p and p.get('length_mm'),
                        'via': p and p.get('via'), 'in_neckdown_area': bool(r['areas'])})
    summary = {}
    for o in outcome:
        summary[o['outcome']] = summary.get(o['outcome'], 0) + 1
    out['share1_pins_of_the_analysis'] = {'pins': len(outcome), 'by_outcome': dict(sorted(summary.items(), key=lambda kv: -kv[1])), 'rows': outcome}
    uns = [p for p in pins if 'skipped' not in p and not p['sited']]
    table = {}
    for p in uns:
        lab = cause_label(p['cause']) if p.get('cause') else 'no cause record'
        table.setdefault(lab, {'Ground': 0, 'Rails': 0, 'Signal': 0})[klass(p['net'])] += 1
    out['unsited'] = {'pins': len(uns), 'by_class': {k: sum(1 for p in uns if klass(p['net']) == k) for k in ('Ground', 'Rails', 'Signal')},
                      'by_cause_and_class': {k: table[k] for k in sorted(table, key=lambda k: (CAUSE_ORDER.index(k) if k in CAUSE_ORDER else 99, k))},
                      'rows': [{'pin': p['pin'], 'net': p['net'], 'class': klass(p['net']), 'rung_tried_last': 'c (not connected)' if p['rung'] == 'c' else 'none legal',
                                'cause': cause_label(p['cause']) if p.get('cause') else None,
                                'main_cause': p.get('cause') and p['cause']['main_cause'],
                                'next_cause': p.get('cause') and p['cause']['main_cause_apart_from_own_part']} for p in uns]}
    sig5 = {p['pin']: p for p in pins if p['net'] not in RAIL}
    sig4 = {p['pin']: p for p in p4_pins if p['net'] not in RAIL}
    diffs = []
    for n in sorted(set(sig5) | set(sig4)):
        a, c = sig4.get(n), sig5.get(n)
        ka = None if a is None else ('skipped' if 'skipped' in a else a['sited'] and (tuple(a['via']), a.get('reach_mm')))
        kc = None if c is None else ('skipped' if 'skipped' in c else c['sited'] and (tuple(c['via']), c.get('reach_mm')))
        if ka != kc:
            diffs.append({'pin': n, 'pilot4': a and ('skipped' if 'skipped' in a else {'sited': a['sited'], 'via': a.get('via'), 'reach_mm': a.get('reach_mm')}),
                          'pilot5': c and ('skipped' if 'skipped' in c else {'sited': c['sited'], 'via': c.get('via'), 'reach_mm': c.get('reach_mm'),
                                                                               'top_obstacles': c.get('cause', {}).get('top_obstacles') if not c['sited'] else None})})
    out['signal_pins'] = {'pilot5': {'pins': sum(1 for p in sig5.values() if 'skipped' not in p), 'sited': sum(1 for p in sig5.values() if p.get('sited'))},
                          'pilot4': {'pins': sum(1 for p in sig4.values() if 'skipped' not in p), 'sited': sum(1 for p in sig4.values() if p.get('sited'))},
                          'differences': diffs,
                          'explanation': 'a signal pin is searched exactly as in pilot 4; a difference comes from rail and ground copper of rungs '
                                         'b to d placed earlier in the same class (part by part order), or from a rail pin that took a site '
                                         'first; each difference lists the pilot 5 obstacles'}
    def trim(p):
        q = {k: v for k, v in p.items() if not k.endswith('rejections') and k not in ('cause', 'one_pad_part', 'part', 'class')}
        c = p.get('cause')
        if c:
            q['main_cause'] = c['main_cause'] and [c['main_cause']['kind'], c['main_cause']['identity'], c['main_cause']['share']]
        return q
    out['pins_note'] = (f'every pin with its rung, width, length, via and main cause; the rung failure counts and the whole cause record '
                        f'(every obstacle) are in the class record rec-6-fanout.json, durable copy {b}/stage2/rec-6-fanout.json')
    out['pins'] = [trim(p) for p in pins]
    return out


def main(study):
    st0, prep = load(f'{REL}stage0.json'), load(f'{REL}prep.json')
    fam = critical_nets(st0)
    X = {b: branch(b, st0) for b in BR}
    p4res = at(P4, P4_REL, 'result.json')
    p4dur = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in git('show', f'{P4}:{P4_REL}durable-files.sha256').splitlines() if '  ' in ln}
    ra = {b: at(RA, RA_REL, f'pins-{b}.json') for b in BR}
    ran = at(RA, RA_REL, 'analysis.json')
    shifts = json.loads(git('show', f'{RA}:{RA_REL}shifts.json') or '{}')
    p4fan = {}
    for b in BR:
        p = Path(f'/mnt/project-files/osc-fh12-variant/jr-pilot4/{b}/stage2/rec-6-fanout.json')
        p4fan[b] = json.loads(p.read_text())['pins'] if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == p4dur.get(f'{b}/stage2/rec-6-fanout.json') else []
    fans = {}
    for b, x in X.items():
        (Path(study) / f'route-{b}.json').write_text(json.dumps(x['route'], indent=1) + '\n')
        fans[b] = fanout_record(b, x, st0, p4fan[b])
        if fans[b]:
            (Path(study) / f'fanout-{b}.json').write_text(json.dumps({k: v for k, v in fans[b].items() if k != 'pins'}, indent=1)[:-2] + ',\n "pins": [\n'
                                                          + ',\n'.join(json.dumps(p_, separators=(',', ':')) for p_ in fans[b]['pins']) + '\n ]\n}\n')
    rows = {}
    seed = subprocess.run([PY, str(D / 's0_seed.py'), 'check', '/dev/stdout'], cwd=ROOT, capture_output=True, text=True)
    own = git('log', '--format=%H', f'{START}..HEAD', '--', REL).split()
    changed = sorted({f'{c[:8]} {f}' for c in own for f in git('show', '--name-only', '--format=', c).split() if not f.startswith(REL)})
    status = [s for s in git('status', '--porcelain').splitlines() if not s[3:].startswith(REL)]
    lock = git('diff', '--name-only', START, '--', 'design/grid/placements.lock.json').split()
    mgr = [c for c in git('log', '--format=%H', f'{START}..HEAD').split() if c not in own]
    mgr_rec = [{'commit': c[:8], 'subject': git('log', '-1', '--format=%s', c).strip(), 'files': git('show', '--name-only', '--format=', c).split()} for c in mgr]
    mgr_ok = all(c[:8] in ('ab730b8c', '84cc5643', '05c390d9') for c in mgr)
    lock_sha = sha('design/grid/placements.lock.json')
    rows['Inputs'] = row('PASS' if seed.returncode == 0 and st0['inputs_after'].get('all_equal', True) and not changed and not status and not lock and mgr_ok
                         and lock_sha.startswith('297300b0') else 'FAIL',
                         {'start_commit': START, 'regen_all': 'run at the start; no tracked file changed', 'inputs_check_now_exit': seed.returncode,
                          'lock_sha256': lock_sha, 'lock_changed_since_start': lock, 'study_commits_changing_files_outside_study': changed,
                          'git_status_outside_study': status, 'study_commits_since_start': git('log', '--format=%h %s', f'{START}..HEAD', '--', REL).splitlines(),
                          'own_changes': 'only under the study folder (the commits above and the working tree)',
                          'manager_commits_outside_study': mgr_rec,
                          'manager_commits_note': 'the manager\'s commits outside the study: ab730b8c appends DS-316 to decisions.md and 84cc5643 restores '
                                                  'decisions.md rows DS-1 to DS-314 lost in 5439411b; 05c390d9 adds the result review of this study '
                                                  '(reviews/mc04-jr-pilot5-result-review-20261202.md), after which only the record fixes were made; none is a pilot 5 change'})
    rows['Scripts'] = row('RECORDED', {'against': f'{P4_REL} at {P4} and {RA_REL} at {RA}', 'mapping': '.circuit-cache/jr-pilot4- -> .circuit-cache/jr-pilot5-, jr_pilot4 -> jr_pilot5',
                                       'files': scripts_diff(), 'changes_beyond_paths_and_terms': CHANGES, 'term_applications': TERMS,
                                       'exact_clearance_fix': exact_fix(),
                                       'wrappers': {'folder': 'wrappers/', 'invocations': INVOCATIONS}})
    pl = {}
    for b, x in X.items():
        p = x['poses']
        pl[b] = {'ok': bool(p) and not (p['moved_rotated_or_flipped'] or p['missing'] or p['added'] or p['lock_changed'] or p['uuid_changed']),
                 'counts': p and {k: (len(v) if isinstance(v, list) else v) for k, v in p.items()}}
    rows['Placement'] = row('PASS' if all(v['ok'] for v in pl.values()) else 'FAIL', pl)
    d1 = prep['drc']
    mk, ck = load(f'{S8}/s8-make.json'), load(f'{S8}/s8-check.json')
    h8 = sha(f'{S8}/osc-jack-right.kicad_pcb')
    prep_ok = (prep['pass'] and prep['board_sha256'].startswith('aaea92b8') and not d1['rule_errors'] and not d1['schematic_parity_issues']
               and h8 == p4dur.get('8l-copy/osc-jack-right.kicad_pcb') and bool(ck) and ck['verdict'] == 'PASS')
    rows['Preparation'] = row('PASS' if prep_ok else 'FAIL',
                              {'stage1': {'record': 'prep.json', 'board_sha256': prep['board_sha256'], 'drc': {k: d1[k] for k in ('rule_errors', 'schematic_parity_issues')}},
                               '8l_copy': {'sha256': h8, 'pilot4_durable_list': p4dur.get('8l-copy/osc-jack-right.kicad_pcb'),
                                           'equal': h8 == p4dur.get('8l-copy/osc-jack-right.kicad_pcb'), 'check': ck}})
    eq = {b: x['eq5'] for b, x in X.items()}
    rows['Equality through class 5'] = row('PASS' if all(v and v['equal'] for v in eq.values()) else 'FAIL', eq)
    fan_rows, geo_rows = {}, {}
    for b, f in fans.items():
        if not f:
            continue
        fan_rows[b] = {k: f[k] for k in ('rail_and_ground', 'unsited')} | {
            'share1_pins_of_the_analysis': {k: f['share1_pins_of_the_analysis'][k] for k in ('pins', 'by_outcome')},
            'signal_pins': {k: f['signal_pins'][k] for k in ('pilot5', 'pilot4', 'explanation')} | {'differences': len(f['signal_pins']['differences'])},
            'native_join_check': X[b]['joins'] and {k: X[b]['joins'][k] for k in ('by_rung',)} | {'rung_c_disagreements': len(X[b]['joins']['rung_c_disagreements'])},
            'record': f'fanout-{b}.json'}
        fan_rows[b]['unsited'] = {k: v for k, v in f['unsited'].items() if k != 'rows'}
        ng = f['neck_geometry']
        ok = (ng['segments_under_0.20_mm'] == 0 and ng['necks_over_1.5_mm'] == 0 and ng['joins_over_1.5_mm'] == 0
              and ng['rung_d_vias_not_in_an_exposed_pad'] == 0 and ng['rung_d_vias_less_than_0.25_mm_inside'] == 0)
        geo_rows[b] = {'status': 'PASS' if ok else 'FAIL'} | {k: v for k, v in ng.items() if k != 'items'}
    rows['Fan-out'] = row('RECORDED', fan_rows)
    rows['Neck geometry'] = row('PASS' if geo_rows and all(v['status'] == 'PASS' for v in geo_rows.values()) and len(geo_rows) == 2 else 'FAIL', geo_rows)
    cls_rows, m12_rows, comp_rows, plane_rows, drc_rows, par_rows, req_rows = {}, {}, {}, {}, {}, {}, {}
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
                       'link_against_pilot4': link_note(b, recs.get('link')),
                       'per_class': [{k: v for k, v in c.items() if k not in ('after_class',)} for c in x['classes']],
                       'gate_after_every_class': gate_ok, 'after_class': after}
        oe = x['oe']
        if b == '6l':
            m = x['m12']
            r8a = recs.get('m12')
            m12_rows[b] = {'status': 'PASS' if m and m['minus12v_open_edges'] == 0 else ('OPEN (a result)' if m else 'NOT RUN'),
                           'minus12v_open_edges_without_fill': m and m['minus12v_open_edges'], 'target': 0,
                           'track_length_mm': m and m['minus12v_track_length_mm'], 'vias': m and m['minus12v_vias'],
                           'in3_fill_as_routed': m and m['in3_fill_as_routed'],
                           'class_8a': r8a and {k: r8a[k] for k in ('connections', 'completed', 'open_by_cause', 'process_sec', 'segments', 'vias')},
                           'open_edges': m and m['edges']}
        else:
            f = x['figs']
            fan = recs.get('fanout') or {}
            planes = [z for z in (f or {}).get('zones', []) if z['net'] == '-12V' and z['layer'] == 'In4.Cu']
            dist = recs.get('dist') or {}
            n_open = sum(1 for e_ in (oe or {}).get('edges', []) if e_['net'] == '-12V')
            m12_rows[b] = {'status': (f'one area (term met); {n_open} -12V edges open' if planes and planes[0]['islands'] == 1 else 'FAIL'),
                           'minus12v_plane_In4': planes and {k: planes[0][k] for k in ('islands', 'largest_mm2')},
                           'pins_with_no_tap': {'fanout_not_sited': [p_['pin'] for p_ in fan.get('pins', []) if p_.get('net') == '-12V' and p_.get('sited') is False],
                                                'dist_open_islands': sorted({o if isinstance(o, str) else json.dumps(o) for o in dist.get('failed', []) if '-12V' in json.dumps(o)})},
                           'open_minus12v_edges_final': n_open}
        edges, saved, drc = x['edges'], x['saved'], x['drc']
        pt = drc['per_type'] if drc else {}
        comp_rows[b] = {'status': 'PASS' if edges and edges['native_unconnected_edges'] == 0 else 'OPEN (a result)',
                        'native_open_edges_refilled': edges and edges['native_unconnected_edges'], 'native_open_edges_as_saved': saved and saved['native_unconnected_edges'],
                        'open_nets': oe and oe['open_nets'], 'sort_counts': oe and oe['sort_counts'], 'causes_by_sort': oe and oe['causes_by_sort'],
                        'list': f'open-edges-{b}.json (each edge with net, ends, place, region, cell, cause and sort)'}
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
        dang = x['dang']
        drc_rows[b] = {'status': 'PASS' if drc and not forb and drc['rule_errors'] == 0 else 'FAIL',
                       'final': drc and {k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
                       'forbidden_types': forb, 'fh12_clearance_items': drc and len(drc['fh12_clearance_items']),
                       'other_type_causes': {'track_dangling': 'track ends whose onward route no class supplied; finish_routes.py not run',
                                             'via_dangling': 'stub-end and fan-out vias whose onward route no class supplied',
                                             'isolated_copper': 'zone fill fragments (2 on the stage 1 board)',
                                             'copper_sliver': 'zone fill slivers next to routed copper; warning severity',
                                             'silk_*': 'footprint artwork (library), not copper', 'text_height': 'footprint artwork (library)',
                                             'unconnected_items': 'the open connections of the Completion row',
                                             'lib_footprint_issues (8L copy check only)': 'the copy check runs in .circuit-cache/jr-pilot5-prep/s8/, one folder '
                                             'deeper than the project, so ${KIPRJMOD}/../../footprints does not resolve; warning severity; absent in the route folders'},
                       'capped_counts': {'rule': 'kicad-cli DRC reports at most 199 items per type; a count of 199 is a floor',
                                         'capped_types_final': sorted(k for k, n in pt.items() if n == 199),
                                         'unconnected_items': 'capped in the DRC JSON; the complete count is the native ratsnest (Completion row)',
                                         'via_dangling_uncapped': dang and dang['boards'][0]['dangling_vias'],
                                         'via_dangling_source': 'stage3/dangling.json (s3_dangling.py: native TestTrackEndpointDangling on the refilled board)',
                                         'silk_over_copper, silk_overlap': 'at least 199 (capped); footprint artwork, 199 already on the stage 1 board; not counted further'}}
        par_rows[b] = drc and drc['schematic_parity_issues']
        fanr, m2r = recs.get('fanout') or {}, recs.get('m2')
        uns_names = {p_['pin'] for p_ in fanr.get('pins', []) if 'skipped' not in p_ and not p_['sited']}
        sh_b = (shifts.get('branches') or {}).get(b, {})
        bearing = []
        for scope in ('brief', 'extension'):
            for s_ in sh_b.get(scope, []):
                if s_.get('shift') and s_['pin'] in uns_names:
                    bearing.append({'pin': s_['pin'], 'scope': scope, 'moved_part': s_['shift'].get('moved_part') or s_['shift'].get('part'),
                                    'distance_mm': s_['shift'].get('distance_mm'), 'clears_existing_copper': s_['shift'].get('clears_existing_copper')})
        found = sum(1 for scope in ('brief', 'extension') for s_ in sh_b.get(scope, []) if s_.get('shift'))
        req_rows[b] = {'m2_pads_over_10mm': m2r and m2r['placement_requests'],
                       'pins_still_unsited': [{'pin': p_['pin'], 'net': p_['net'], 'class': klass(p_['net']),
                                               'cause': cause_label(p_['cause']) if p_.get('cause') else None} for p_ in fanr.get('pins', [])
                                              if 'skipped' not in p_ and not p_['sited']],
                       'regions_holding_open_edges': oe and oe['by_region'],
                       'analysis_shifts_still_bearing': {'found_in_the_analysis': found, 'still_on_an_unsited_pin': len(bearing), 'rows': bearing}}
    rows['Classes, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in cls_rows.items()), cls_rows)
    rows['-12V, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in m12_rows.items()), m12_rows)
    rows['Completion, per branch'] = row(' / '.join(f'{b}: {r["status"]}' for b, r in comp_rows.items()), comp_rows)
    rows['Planes'] = row('PASS' if all(r['status'] == 'PASS' for r in plane_rows.values()) else 'FAIL', plane_rows)
    rows['DRC, new copper'] = row('PASS' if all(r['status'] == 'PASS' for r in drc_rows.values()) else 'FAIL', drc_rows)
    rows['Parity'] = row('PASS' if all(v == 0 for v in par_rows.values()) else 'FAIL', par_rows)
    # comparison, refilled basis
    t4 = p4res['acceptance']['Comparison']['evidence']['table']
    ua = {b: {k: sum(1 for p in ra[b]['pins'] if klass(p['net']) == k) for k in ('Ground', 'Rails', 'Signal')} for b in BR}
    comp = {}
    w15 = guard_secs_all(f'{LOGS}/run15.log')
    for b, x in X.items():
        p4 = t4[b]
        comp[f'pilot4 {b}'] = {k: p4[k] for k in ('open_edges', 'sort', 'm2_nodes', 'link', 'fanout', 'vias', 'track_length_mm_by_layer', 'copper_use',
                                                   'router_process_sec', 'wall_sec')} | {'unsited_by_class': ua[b], 'unsited_basis': 'relief analysis pins at c01732d1 (pilot 4 replay)'}
        comp[f'pilot4 {b}']['minus12v'] = m12_p4(b)
        comp[f'pilot4 {b}']['wall_runs'] = 'one pass'
        f = x['figs'] or {}
        ws = guard_secs_all(f'{LOGS}/s2-{b}-from6.log')
        w3 = guard_secs_all(f'{LOGS}/s3-{b}.log')
        w1 = w15[0 if b == '6l' else 1] if len(w15) > (0 if b == '6l' else 1) else None
        parts = {'classes_1_to_5': w1, 'classes_6_to_9': ws[-1] if ws else None, 'stage3': w3[-1] if w3 else None}
        w7 = guard_secs_all(f'{LOGS}/s2-{b}-from7.log')
        if w7:
            # 6L: class 6 ran in the run that the class 9 STOP ended; classes 7 to 9 were rerun with the exact check
            parts = {'classes_1_to_5': w1, 'classes_6_to_9_stopped_at_class_9': ws[-1] if ws else None,
                     'classes_7_to_9_rerun': w7[-1], 'stage3': w3[-1] if w3 else None}
        single = None
        if w7 and ws:
            # class 6 share of the stopped run: from the guard start (log end time less its run time) to the last class 6 file
            lg, j6 = ROOT / LOGS / f's2-{b}-from6.log', ROOT / BR[b] / 'stage2' / 'joins-6.json'
            c6 = round(j6.stat().st_mtime - (lg.stat().st_mtime - ws[-1]))
            single = {'wall_sec': w1 + c6 + w7[-1] + (w3[-1] if w3 else 0),
                      'parts_sec': {'classes_1_to_5': w1, 'class_6_share_of_the_stopped_run': c6, 'classes_7_to_9_rerun': w7[-1],
                                    'stage3': w3[-1] if w3 else None},
                      'how': 'class 6 share = modification time of stage2/joins-6.json (the last file class 6 writes) less the stopped '
                             'run\'s start (modification time of s2-6l-from6.log, written last at its end, less its heavy-guard seconds); '
                             'the rerun of classes 7 to 9 stands for them because its boards after classes 7, 8a and 8 equal the '
                             'stopped run\'s byte for byte; one pass on pilot 4\'s basis, but for the exact check\'s own cost in the rerun'}
        fr = fans.get(b) or {}
        comp[f'pilot5 {b}'] = {'open_edges': x['edges'] and x['edges']['native_unconnected_edges'], 'sort': x['oe'] and x['oe']['sort_counts'],
                               'unsited_by_class': fr.get('unsited', {}).get('by_class'),
                               'm2_nodes': {'class3': cls_rows[b]['m2_nodes_class3'][0], 'final': m2_final(x, fam), 'of': 56},
                               'link': cls_rows[b]['link'], 'fanout': cls_rows[b]['fanout_sited'], 'vias': f.get('copper', {}).get('vias'),
                               'track_length_mm_by_layer': f.get('copper', {}).get('track_length_mm_by_layer'),
                               'copper_use': x['cu'] and {l: {'peak': v['max'], 'mean': v['mean']} for l, v in x['cu']['layers'].items()},
                               'router_process_sec': x['route']['process_sec_total'],
                               'wall_sec': sum(v for v in parts.values() if v) if all(parts.values()) else None, 'wall_parts_sec': parts,
                               'wall_runs': 'two runs combined (classes 6 to 9 stopped at class 9, then classes 7 to 9 again)' if w7 else 'one pass',
                               'wall_single_pass': single,
                               'minus12v': ({'open_edges_without_in3_fill': m12_rows[b]['minus12v_open_edges_without_fill'],
                                             'class_8a': m12_rows[b]['class_8a'] and [m12_rows[b]['class_8a']['completed'], m12_rows[b]['class_8a']['connections']]}
                                            if b == '6l' else {'open_minus12v_edges_final': m12_rows[b].get('open_minus12v_edges_final'),
                                                               'pins_with_no_tap': m12_rows[b].get('pins_with_no_tap')}),
                               'wall_basis': 'heavy-guard run time of this branch: classes 1 to 5, classes 6 to 9 (resumed from the board after class 5), '
                                             'stage 3; stages 0 and 1 and the 8L copy (65 s, shared) not included'
                                             + ('; 6L includes the run of classes 6 to 9 that the class 9 STOP ended (its classes 7 to 9 superseded) '
                                                'and the rerun of classes 7 to 9' if w7 else '')}
    rows['Comparison'] = row('RECORDED', {'basis': 'refilled (complete native ratsnest after an in-memory refill)', 'table': comp,
                                          'why_unsited_pins_halved_while_open_edges_barely_moved': {b: explain(b, fans.get(b) or {}, X[b]) for b in X},
                                          'pilot4_records': f'{P4_REL}result.json at {P4}; unsited pins by class from {RA_REL}pins-<b>.json at {RA}'})
    rep = {}
    ok_all = True
    for b in BR:
        files = ('prop-6-fanout.json', 'board-after-6.kicad_pcb', 'dump-6.json', 'joins-6.json')
        fr = {f: {'first': sha(f'{BR[b]}/stage2/{f}'), 'second': sha(f'{REP[b]}/stage2/{f}')} for f in files}
        for v in fr.values():
            v['byte_identical'] = v['first'] is not None and v['first'] == v['second']
        d1, d2 = load(f'{BR[b]}/stage2/dump-6.json'), load(f'{REP[b]}/stage2/dump-6.json')
        if d1 and d2 and not fr['dump-6.json']['byte_identical']:
            same = {k: v for k, v in d1.items() if k != 'board'} == {k: v for k, v in d2.items() if k != 'board'}
            fr['dump-6.json']['equal_apart_from_its_board_path'] = same
            fr['dump-6.json']['note'] = (f"the dump names the board it was read from ({d1['board']} and {d2['board']}); every other field "
                                         f"{'is equal' if same else 'DIFFERS'}")
        ra_, rb_ = load(f'{BR[b]}/stage2/rec-6-fanout.json'), load(f'{REP[b]}/stage2/rec-6-fanout.json')
        strip = lambda r: r and {k: v for k, v in r.items() if k not in ('process_sec', 'cause_record_process_sec')}
        rec_same = bool(ra_ and rb_) and strip(ra_) == strip(rb_)
        keys = ('schematic_parity_issues', 'per_type', 'unconnected_items', 'rule_errors')
        da, db = load(f'{BR[b]}/stage2/drc-6/drc-summary.json'), load(f'{REP[b]}/stage2/drc-6/drc-summary.json')
        drc_same = bool(da and db) and all(da[k] == db[k] for k in keys)
        ok = all(v['byte_identical'] or v.get('equal_apart_from_its_board_path') for v in fr.values()) and rec_same and drc_same
        ok_all &= ok
        rep[b] = {'second_folder': REP[b], 'files': fr, 'record_equal_apart_from_process_time': rec_same, 'drc_after_class_6_equal': drc_same,
                  'drc_basis': 'DS-287 terms: parity, per-type counts, unconnected and error counts', 'pass': ok}
    rows['Reproducibility'] = row('PASS' if ok_all else 'FAIL', rep)
    rows['Requests'] = row('RECORDED', req_rows)
    gate = ('Inputs', 'Placement', 'Preparation', 'Equality through class 5', 'Neck geometry', 'Parity')
    fails = [k for k in gate if rows[k]['status'] == 'FAIL']
    stops = [f'{b}: a class ended with a DRC error or parity item, or changed earlier copper' for b, g in gate_all.items() if not g]
    stops += [f'{b}: escapes or M1 incomplete, or a class missing' for b, r in cls_rows.items() if r['status'] == 'FAIL']
    rows['Exit'] = row('FAIL' if fails or stops else 'PASS', {'failed_gate_rows': fails, 'stops': stops,
                                                              'note': 'an incomplete branch or open edges at the end are a result (brief)'})
    rows['Durable copy'] = row('RECORDED', {'folder': DURABLE, 'hash_list': 'SHA256SUMS there; durable-files.sha256 here', 'written': 'after this record'})
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot5-ground-fanout-brief-20261202.md Revision 1 (DS-315)', 'status': 'UNVALIDATED DRAFT',
           'start_commit': START, 'result_boards': {b: {'path': f'{x["s2"]}/board-stage2.kicad_pcb', 'sha256': x['route']['board_stage2_sha256']} for b, x in X.items()},
           'acceptance': rows, 'attempts': ATTEMPTS, 'not_run': NOT_RUN}
    (Path(study) / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))
    return 1 if fails or stops else 0


INVOCATIONS = [
    {'step': 'stages 0 and 1, 8L copy', 'wrapper': 'wrappers/run01.sh 5439411b', 'env': 'PYTHONDONTWRITEBYTECODE=1 HEAVY_GUARD_MAX_RUN=7200',
     'command': 's0_run.sh 5439411b; s1_run.sh .circuit-cache/jr-pilot5-base .circuit-cache/jr-pilot5-prep; s1_record.py; '
                's8_run.sh .circuit-cache/jr-pilot5-prep .circuit-cache/jr-pilot5-prep/s8; 8L copy hash against pilot 4\'s durable list', 'log': 'run01.log'},
    {'step': 'classes 1 to 5, 6L then 8L', 'wrapper': 'wrappers/run15.sh (run-branch.sh <b> .circuit-cache/jr-pilot5-<b> 5 1)',
     'env': 'PYTHONDONTWRITEBYTECODE=1 JR4_STACK=<b> HEAVY_GUARD_MAX_RUN=18000 (14,400 + 3,600); 8l: JR4_START_BOARD=.circuit-cache/jr-pilot5-prep/s8/osc-jack-right.kicad_pcb',
     'log': 'run15.log'},
    {'step': 'classes 6 to 9 per branch, resumed from the board after class 5', 'wrapper': 'wrappers/run-branch.sh <b> .circuit-cache/jr-pilot5-<b> 9 6',
     'env': 'as above', 'log': 's2-<b>-from6.log'},
    {'step': '6L classes 7 to 9 rerun with the exact clearance check, from the 6L board after class 6',
     'wrapper': 'wrappers/run-branch.sh 6l .circuit-cache/jr-pilot5-6l 9 7', 'env': 'as above', 'log': 's2-6l-from7.log'},
    {'step': 'test of the exact clearance check', 'env': 'PYTHONDONTWRITEBYTECODE=1 (host python, no guard)',
     'command': 'grid_dump.py (oracle) on pilot 4\'s final boards and s2_padshapes.py (oracle) on both boards after class 5 into '
                '.circuit-cache/jr-pilot5-exactclr-test/; s2_exactclr_test.py ... exactclr-test.json'},
    {'step': 'stage 3 per branch', 'wrapper': 'wrappers/run3.sh <b>', 'env': 'PYTHONDONTWRITEBYTECODE=1 JR4_STACK=<b> HEAVY_GUARD_MAX_RUN=7200', 'log': 's3-<b>.log'},
    {'step': 'class 6 replays', 'wrapper': 'wrappers/repro.sh <b>', 'env': 'as run-branch.sh; second folder .circuit-cache/jr-pilot5-r<b>', 'log': 'repro-<b>.log'},
    {'step': 'sort and copper use', 'env': 'JR4_STACK=<b>', 'command': 's3_sort.py .circuit-cache/jr-pilot5-<b> stage0.json open-edges-<b>.json '
     'pictures/<b>/jr-pilot5-<b>-open-edges.svgz copper-use-<b>.json (host python, no guard)'},
    {'step': 'durable copy', 'wrapper': 'wrappers/durable.sh'},
    {'note': 'every wrapper sets PYTHONDONTWRITEBYTECODE=1 and runs from /home/user/wt-a'},
]
ATTEMPTS = []   # filled from attempts.json when present (superseded or failed attempts, with their cost)
if (D / 'attempts.json').exists():
    ATTEMPTS = json.loads((D / 'attempts.json').read_text())


def m12_p4(b):
    e = at(P4, P4_REL, 'result.json')['acceptance']['-12V, per branch']['evidence'][b]
    if b == '6l':
        return {'open_edges_without_in3_fill': e['minus12v_open_edges_without_fill'], 'class_8a': [e['class_8a']['completed'], e['class_8a']['connections']]}
    return {'open_minus12v_edges_final': e['open_minus12v_edges_final'], 'pins_with_no_tap': e['pins_with_no_tap']}


def explain(b, fan, x):
    """Figures for: unsited pins halved, open edges barely moved, "no via site" rose (result review finding 1)."""
    rails = {'+12V', '-12V', 'AGND'}
    o4 = at(P4, P4_REL, f'open-edges-{b}.json')['edges']
    o5 = load(f'{REL}open-edges-{b}.json')['edges']
    nv = lambda o: [e for e in o if e['sort'] == 'no via site']
    bare = lambda o: {p_['pin'] for e in nv(o) for p_ in e['bare_pins']}
    pins = {p_['pin']: p_ for p_ in fan.get('pins', [])}
    new_bare = sorted(bare(o5) - bare(o4))
    p4d = Path(f'/mnt/project-files/osc-fh12-variant/jr-pilot4/{b}/stage2/rec-8-dist.json')
    d4 = json.loads(p4d.read_text()) if p4d.exists() else {}
    d5 = x['recs'].get('dist') or {}
    sg = fan.get('signal_pins', {})
    lost = [d_['pin'] for d_ in sg.get('differences', []) if d_['pilot4']['sited'] and not d_['pilot5']['sited']]
    gained = [d_['pin'] for d_ in sg.get('differences', []) if not d_['pilot4']['sited'] and d_['pilot5']['sited']]
    lost_with_fanout = [d_['pin'] for d_ in sg.get('differences', []) if d_['pilot4']['sited'] and not d_['pilot5']['sited']
                        and any(o[0] == 'earlier copper' and 'class 6 fanout' in o[1] for o in d_['pilot5'].get('top_obstacles', []))]
    return {
        'rail_pins_were_joined_later_in_pilot4': {
            'class8_deferred_pins': {'pilot4': len(d4.get('deferred_pins') or []), 'pilot5': len(d5.get('deferred_pins') or [])},
            'class8_process_sec': {'pilot4': d4.get('process_sec'), 'pilot5': d5.get('process_sec')},
            'no_via_site_rail_edges': {'pilot4': sum(e['net'] in rails for e in nv(o4)), 'pilot5': sum(e['net'] in rails for e in nv(o5))}},
        'no_via_site_edges_are_signal': {'pilot4': [sum(e['net'] not in rails for e in nv(o4)), len(nv(o4))],
                                         'pilot5': [sum(e['net'] not in rails for e in nv(o5)), len(nv(o5))]},
        'ladder_copper_took_signal_sites': {
            'signal_pins_sited': {'pilot4': sg.get('pilot4', {}).get('sited'), 'pilot5': sg.get('pilot5', {}).get('sited')},
            'signal_pins_lost': len(lost), 'signal_pins_gained': len(gained),
            'lost_with_class6_fanout_copper_among_top_obstacles': len(lost_with_fanout),
            'new_bare_pins_at_no_via_site_ends': len(new_bare),
            'of_them_unsited_signal_pins': sum(1 for p_ in new_bare if p_ in pins and pins[p_]['net'] not in rails and pins[p_].get('sited') is False)},
        'no_channel_fell': {'pilot4': at(P4, P4_REL, f'open-edges-{b}.json')['sort_counts'].get('no channel'),
                            'pilot5': load(f'{REL}open-edges-{b}.json')['sort_counts'].get('no channel')},
        'basis': 'pilot 4 open edges from its tracked open-edges-<b>.json at ac4c326b; pilot 4 class 8 record from its durable copy; '
                 'rail edges are +12V, -12V and AGND, every other net is signal'}


def link_note(b, rec):
    """Link connections per net against pilot 4's class 7 (durable copy), with the class 6 island joins that explain them."""
    p = Path(f'/mnt/project-files/osc-fh12-variant/jr-pilot4/{b}/stage2/rec-7-link.json')
    if not rec or not p.exists():
        return None
    p4 = json.loads(p.read_text())
    ca, cb = {}, {}
    for x in p4['connections_list']:
        ca[x['net']] = ca.get(x['net'], 0) + 1
    for x in rec['connections_list']:
        cb[x['net']] = cb.get(x['net'], 0) + 1
    S_ = ROOT / BR[b] / 'stage2'
    d5, d6 = (json.loads((S_ / f'dump-{n}.json').read_text()) for n in (5, 6))
    by = {x['uuid']: f"{x['ref']}.{x['pad']}" for x in d5['pads']}
    diff = []
    for n in sorted(set(ca) | set(cb)):
        if ca.get(n, 0) != cb.get(n, 0):
            diff.append({'net': n, 'pilot4': ca.get(n, 0), 'pilot5': cb.get(n, 0),
                         'islands_after_class5': [[by[u] for u in g if u in by] for g in d5['islands'].get(n, [])],
                         'islands_after_class6': [[by[u] for u in g if u in by] for g in d6['islands'].get(n, [])]})
    return {'pilot4_connections': p4['connections'], 'pilot5_connections': rec['connections'], 'nets_that_differ': diff,
            'why': 'a link connection is an edge of the minimum spanning tree over a net\'s islands after class 6. Where pilot 5 has fewer, '
                   'class 6 left two pads of the net in one island: a signal stub (pilot 4\'s rule, unchanged) took another site than in '
                   'pilot 4, as the class 6 records show, the rail and ground ladder copper of this class being the only change to its '
                   'obstacles, and the moved stub copper meets the other pin\'s copper, so the net reaches class 7 with one island fewer'}


def exact_fix():
    t = load(f'{REL}exactclr-test.json') or {}
    rej = {}
    for b in BR:
        for n in ('7-link', '8-dist', '8a-m12', '9-rest'):
            r = load(f'.circuit-cache/jr-pilot5-{b}/stage2/rec-{n}.json')
            if r and 'exact_clearance' in r:
                rej[f'{b} class {n}'] = {'paths_rejected': r['exact_clearance']['rejected_paths'],
                                         'pads_on_polygon_fallback': len(r['exact_clearance']['pads_on_polygon_fallback'])}
    return {'authority': 'manager ruling on the pilot 5 STOP (after 037dac7a): a correctness fix of the same kind as pilot 3\'s '
                         's2_netroute.py fix; no rule widened, no net class or margin term changed',
            'defect': 'the grid router (scripts/pcbgen/grid_router.py, 0.1 mm raster) undercut its 0.26 mm grid clearance (Ground '
                      '0.25 mm + 0.01 mm) to 0.2495 mm at the 0.05 mm corner radius of a roundrect pad: AGND track 56836089 (F.Cu, '
                      '0.50 mm, 325.0/126.9 to 325.0/126.8 mm) beside U8402 pad 15 (0.60 x 0.30 mm), the one DRC error of the first '
                      '6L class 9 (stop-6l-class9.json)',
            'fix': 's2_exactclr.py wraps grid_router.route (the router file is unchanged) in classes 7, 8 (dist), 8a and 9 only: each '
                   'result path becomes its copper rows (grid_router.copper_rows) and is tested exactly against every pad (its true '
                   'shape on that layer from s2_padshapes.py through the oracle: rectangle or roundrect = core rectangle grown by the '
                   'corner radius, circle = centre grown by the radius; checked against grid_dump\'s polygon), track and via of '
                   'another net on a shared layer at the larger net-class clearance of the two nets with no added margin; a path '
                   'that fails is not placed and its connection is open with cause "exact clearance". Classes 1 to 5 (s2_escapes, '
                   's2_route m1/m2/m3, s2_local) and class 6 (s2_fanout, no router) are untouched, so the equality through class 5 '
                   'and the 6L class 6 board stand. s2_route.py is shared with classes 2 to 4: the check is gated on its class '
                   'name dist',
            'test': {k: t.get(k) for k in ('test', 'pass', 'max_arc_error_mm', 'pads_on_polygon_fallback')} | {
                'stop_case': {k: (t.get('stop_case') or {}).get(k) for k in ('rows', 'rejected_rows', 'stop_track_rejected', 'rejected')},
                'pilot4_rows_that_would_fail': {b: {n: c['would_fail'] for n, c in x['classes'].items()} for b, x in (t.get('pilot4') or {}).items()},
                'record': f'{REL}exactclr-test.json', 'record_sha256': sha(f'{REL}exactclr-test.json')},
            'stricter_than_native_drc': 'the FH12 custom rules (0.20 mm land to track) are not used: the check holds those tracks at the '
                                        'net-class clearance, which may refuse a path native DRC would accept, never the reverse',
            'not_checked_exactly': 'holes, board edge, keep-out areas and zone fills stay with the router and native DRC',
            'paths_rejected_in_this_run': rej}


def S_roles(b):
    sys.path.insert(0, str(D))
    import stack
    return stack.roles(b)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
