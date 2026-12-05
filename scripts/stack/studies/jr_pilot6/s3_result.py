"""JR pilot 6 result (brief Revision 1, DS-317): route-8l.json (per class), fanout-8l.json (class 6 per pin, with the
neck-down stubs), swaps.json (the swap pass) and result.json (every acceptance row; the comparison of pilot 5 8L, pilot 6
after class 9 and pilot 6 final). Host python.

Usage: s3_result.py STUDY_DIR
Reads the study's stage0.json, prep.json, open-edges-after-9.json, open-edges-final.json, copper-use-after-9.json and
copper-use.json; the route folder .circuit-cache/jr-pilot6-8l/ (stage2 class records, DRC, keep, island, joins,
equality and swap records; stage3-after9 and stage3 checks); the 8L copy .circuit-cache/jr-pilot6-prep/s8/; the
replays .circuit-cache/jr-pilot6-r6/ (class 6) and -rswap/ (the swap pass); the heavy-guard logs in
.circuit-cache/jr-pilot6-logs/; pilot 5's records at d583550e through git show. It checks the inputs again (s0_seed.py
check) and the git status from the start commit, and diffs the scripts against pilot 5 at d583550e. Unvalidated draft
tooling.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
D = Path(__file__).resolve().parent
REL = 'scripts/stack/studies/jr_pilot6/'
START = '39b23683'
HANDED = '3f96fc51'
P5, P5_REL = 'd583550e', 'scripts/stack/studies/jr_pilot5/'
PREP = '.circuit-cache/jr-pilot6-prep'
RT = '.circuit-cache/jr-pilot6-8l'
S2 = f'{RT}/stage2'
R6, RSW = '.circuit-cache/jr-pilot6-r6', '.circuit-cache/jr-pilot6-rswap'
SWR = '.circuit-cache/jr-pilot6-swap'   # the swap pass and the final board (fresh folder after the container restart)
SWS = f'{SWR}/stage2'
S8 = f'{PREP}/s8'
LOGS = '.circuit-cache/jr-pilot6-logs'
DURABLE = '/mnt/project-files/osc-fh12-variant/jr-pilot6/'
PY = '/home/user/venv312/bin/python'
RAIL = ('+12V', '-12V', 'AGND')
NECK_NAME = 'pcbgen:osc-jack-right:neckdown'
NAMES = ['escapes', 'm1', 'm2', 'm3', 'local', 'fanout', 'link', 'dist', 'rest']
TITLES = {'escapes': 'FH12 escapes', 'm1': 'Bypass (M1)', 'm2': 'Inverting nodes (M2)', 'm3': 'Jack and pot nets (M3)', 'local': 'Local connections',
          'fanout': 'Fan-out', 'link': 'Link nets', 'dist': 'Rail distribution', 'rest': 'Remainder'}
FORBIDDEN = ('clearance', 'shorting_items', 'track_width', 'hole_clearance', 'copper_edge_clearance', 'items_not_allowed')
MGR_KNOWN = {'39b23683': 'records DS-318 and the eight-layer definitions brief (decisions.md and the campaign folder); made after the '
                         'hand-over at 3f96fc51 and before this study started; the start commit',
             '7e830f7f': 'records DS-319, the eight-layer definitions checkpoint (decisions.md, one line)'}
CHANGES = [
    {'file': 's0_seed.py, s0_run.sh, s1_record.py', 'what': 'inputs of pilot 6: pilot 5\'s records at d583550e as pins (with its '
     'record fixes), the relief analysis at c01732d1 and pilot 2 at 605351c0 as before; brief strings DS-317'},
    {'file': 's1_run.sh, s1_prep_edit.py, s1_diff.py (new), s1_record.py', 'what': 'stage 1 keeps the 44 neck-down areas (pilot 2\'s '
     'first step, s1_drop_neckdown.py, is not run and not copied); s1_prep_edit.py requires the 44 areas instead of none; s1_diff.py '
     'removes the 44 area blocks as text and compares the rest byte for byte with pilot 5\'s board (stage 1 against aaea92b8, the 8L '
     'copy against 6fa391a5), both from pilot 5\'s durable copy checked against its hash list'},
    {'file': 's8_run.sh', 'what': 'reads the stage 1 open-edge count from stage1/ratsnest.json instead of prep.json, which pilot 6 '
     'writes after the 8L copy'},
    {'file': 's2_exact.py', 'what': 'track_ok(neck=True): Default-to-Default clearance 0.15 mm (+ the 0.01 mm margin) for the class 6 '
     'neck-down stub; FH12 lands stay at 0.20 mm'},
    {'file': 's2_fanout.py', 'what': 'class 6 neck-down term: a signal pin whose normal reaches all failed and whose pad lies in a '
     'neck-down area on its face may take a 0.15 mm stub (rung a geometry) whose whole line lies inside the area, Default copper '
     'at 0.15 mm, Rails/Ground and FH12 lands at class clearance; per-pin neck_down flag and the record\'s neck_down block'},
    {'file': 's2_netroute.py', 'what': 'classes 7 and 9: a Default-class connection that fails (cause other than no layer or safety '
     'stop) is tried again with grid_router\'s neck_width 0.15 mm and neck_clearance 0.16 mm (0.15 + 0.01), same budget; each '
     'connection records its copper UUIDs (for the swap pass), the neck-down try and its length at 0.15 mm; the width assertion '
     'admits 0.15 mm Default tracks'},
    {'file': 's2_exactclr.py', 'what': 'the exact clearance check knows the areas: a Default-to-Default pair where either item '
     'intersects an area on a shared layer needs 0.15 mm (0.20 mm to an FH12 land); a new segment under 0.20 mm must be Default '
     'class, at least 0.15 mm, and lie inside an area on its layer'},
    {'file': 's2_run.sh', 'what': '8L only; after class 5 the copper of classes 1 to 5 is compared item by item with pilot 5\'s 8L '
     'proposals (s2_equal5.py, new; recorded) instead of the board-hash STOP'},
    {'file': 's2b_swap.py, s2b_run.sh (new)', 'what': 'stage 2b, the swap pass, its application, gate, keep checks and open-edge check'},
    {'file': 's3_run.sh, s3_sort.py', 'what': 'stage 3 takes the board and output folder (stage3-after9 for the board after class 9, '
     'stage3 for the final board); the sort takes the stage 3 folder; picture label "JR pilot 6"'},
    {'file': 's3_result.py, readme.py, wrappers/', 'what': 'new for pilot 6: this record, the README and the run wrappers'},
    {'file': 'all copied scripts', 'what': 'UUID tags (jr-pilot3-*, jr-pilot2-*) kept so classes 1 to 5 can equal pilot 5 item for '
     'item; JR4_STACK and JR4_START_BOARD keep their names'},
]
TERMS = [
    {'term': 'neck-down: Default-class track 0.15 mm wide and 0.15 mm from other Default copper inside the areas',
     'applied_as': 'the rule file\'s two neck-down rules (unchanged, byte-equal); the router and the class 6 check add the study\'s '
                   '0.01 mm margin to the 0.15 mm clearance (0.16 mm), as every other clearance here; the exact check uses 0.15 mm'},
    {'term': 'rails and Ground unchanged', 'applied_as': 'the neck-down term is used only for a Default-class net (net-class clearance '
                   'equal to Default\'s); Rails and Ground copper keeps class clearance from a necked track'},
    {'term': 'width changes only at an area edge or inside it', 'applied_as': 'a segment under 0.20 mm must lie wholly inside an area on '
                   'its layer (exact check, class 6 stub containment); the router narrows only while its raster cell is in the area '
                   'mask eroded by one cell; the areas are on F.Cu, In2.Cu, In3.Cu and B.Cu, none on In6.Cu, so a narrowed In6.Cu '
                   'path is refused by the exact check (its connection stays open)'},
    {'term': 'class 6: a signal pin inside an area may take a 0.15 mm stub after the normal reaches fail',
     'applied_as': 'pad polygon intersecting an area on the pad\'s face; rung a geometry (reach 1.0, 2.0, 3.0 mm) with the stub line '
                   'inside the area'},
    {'term': 'classes 7 and 9: a failed connection is retried under the term', 'applied_as': 'one retry per failed Default-class '
                   'connection (and per budget retry of class 9), same budget; causes "no layer" and "safety stop" are not retried'},
    {'term': 'swap pass: candidates in the edge bbox grown 5.0 mm (ASSUMED), nearest first, at most 6 (ASSUMED)',
     'applied_as': 'the edge bbox = the box of the edge\'s two nearest anchors; "in" = any segment or via of the connection meets the '
                   'grown box; nearest = least distance from that copper to the edge line; same-net connections are skipped'},
    {'term': 'swap pass: reroute the lifted connection', 'applied_as': 'the lifted net\'s islands by copper contact before and after the '
                   'lift; every split island is joined again along a minimum spanning tree of its pieces, each under class 9 terms '
                   '(with the neck-down retry); kept only when the island count is restored'},
]
NOT_RUN = [
    'any electrical check: current in a 0.15 mm track, crosstalk, return paths, stability',
    'fabricator review of 0.15 mm track and gap at 2 oz copper (zero margin to the rule)',
    'a smaller signal via, a smaller annular ring, or a via in a signal pad',
    'part shifts; any placement change',
    'the eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz; no quote requested',
    'the FH12 mask web and solder bridging',
    'Freerouting; finishing by finish_routes.py',
    "#59 output-protection geometry; qualified 'M1 by via' sites",
    'physical fit and any first article',
    'JL, K, P and EL routing',
]


def load(p):
    p = Path(p) if str(p).startswith('/') else ROOT / p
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


def scripts_diff():
    out = {}
    have = set(git('ls-tree', '--name-only', P5, P5_REL).split())
    for f in sorted(list(D.iterdir()) + list((D / 'wrappers').iterdir())):
        if f.suffix not in ('.py', '.sh'):
            continue
        name = f.name if f.parent == D else f'wrappers/{f.name}'
        src = f'{P5_REL}{name}'
        old = git('show', f'{P5}:{src}') if (f.parent == D and src in have) or f.parent != D else ''
        if not old:
            out[name] = {'copied': False}
            continue
        mapped = old.replace('jr-pilot5-', 'jr-pilot6-').replace('jr_pilot5', 'jr_pilot6')
        ns = lambda a: subprocess.run(['git', 'diff', '--no-index', '--numstat', '--', '-', str(f)], cwd=ROOT, capture_output=True, text=True,
                                      input=a).stdout.split()
        raw, beyond = ns(old), ns(mapped)
        out[name] = {'copied': True, 'from': f'{src} at {P5}', 'added_lines': int(raw[0]) if raw else 0, 'removed_lines': int(raw[1]) if raw else 0,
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
                                      'cause_record_process_sec', 'neck_down') if k in rec})
        s['neck_down'] = {k: v for k, v in (rec.get('neck_down') or {}).items()}
    elif c == 'dist':
        s.update({'connections': None, 'completed': None, 'deferred_pins': len(rec['deferred_pins']), 'failed': rec['failed'], 'open': rec['open'],
                  'crossings': rec['crossings'], 'violations_final': rec['violations_final'], 'rounds': len(rec['rounds']),
                  'open_by_cause': {'open (see open)': len(rec['failed'])}, 'note': 'the class works by nets and islands, not one connection list'})
    else:
        s.update({k: rec[k] for k in ('connections', 'completed', 'open_by_cause', 'retry', 'safety_stop_index', 'completed_connection_index',
                                      'layers', 'layer_cost', 'clearance_mm', 'budget_expansions', 'retry_budget_expansions', 'left_by_class',
                                      'neck_down') if k in rec})
        s['neck_down_connections'] = [{'index': x['index'], 'net': x['net'], 'length_mm': x['length_mm'], 'pass': x['pass'],
                                       'length_at_0_15_mm': x.get('length_at_0_15_mm'), 'segments': x.get('segments'), 'vias': x.get('vias')}
                                      for x in rec['connections_list'] if x.get('neck_down') and x['ok']]
    return s


def klass(net):
    return 'Ground' if net == 'AGND' else 'Rails' if net in RAIL else 'Signal'


def board_part():
    labels = [(str(n), c) for n, c in enumerate(NAMES, 1) if load(f'{S2}/rec-{n}-{c}.json')]
    recs = {c: load(f'{S2}/rec-{lab}-{c}.json') for lab, c in labels}
    after = {}
    for lab, c in labels + [('s', 'swap')]:
        sd = SWS if lab == 's' else S2
        drc = load(f'{sd}/drc-{lab}/drc-summary.json')
        keep = load(f'{sd}/keep-{lab}.json')
        isl = load(f'{sd}/islands-{lab}.json')
        if not (drc or keep or isl):
            continue
        after[lab] = {'drc': drc and {k: drc[k] for k in ('rule_errors', 'schematic_parity_issues')},
                      'earlier_copper': keep and {k: keep[k] for k in ('items', 'missing', 'changed', 'unchanged')},
                      'planes': isl and [{k: p[k] for k in ('net', 'layer', 'islands', 'area_mm2', 'largest_mm2')} for p in isl['planes']]}
    classes = [class_summary(lab, c, recs[c]) | {'after_class': after[lab]} for lab, c in labels]
    i0 = load(f'{S2}/islands-0.json')
    stop_file = ROOT / S2 / 'safety-stop-class'
    route = {'schema_version': 1, 'brief': 'mc04-jr-pilot6-finishing-brief-20261202.md Revision 1 (DS-317)', 'status': 'UNVALIDATED DRAFT',
             'branch': '8l', 'route_dir': RT, 'board_after_9_sha256': sha(f'{S2}/board-after-9.kicad_pcb'),
             'board_after_swap_sha256': sha(f'{SWS}/board-after-swap.kicad_pcb'),
             'board_after_5_sha256': sha(f'{S2}/board-after-5.kicad_pcb'), 'board_after_6_sha256': sha(f'{S2}/board-after-6.kicad_pcb'),
             'safety_stop_class': stop_file.read_text().strip() if stop_file.exists() else None,
             'process_sec_total_classes_1_to_9': round(sum(x['process_sec'] for x in classes if isinstance(x['process_sec'], (int, float))), 3),
             'planes_before_class_1': i0 and [{k: p[k] for k in ('net', 'layer', 'islands', 'area_mm2', 'largest_mm2')} for p in i0['planes']],
             'classes': classes}
    st = lambda s3, rt=RT: {'edges': load(f'{rt}/{s3}/edges.json'), 'saved': load(f'{rt}/{s3}/ratsnest.json'), 'figs': load(f'{rt}/{s3}/figures.json'),
                            'drc': load(f'{rt}/{s3}/final/drc-summary.json'), 'poses': load(f'{rt}/{s3}/poses.json'), 'isl': load(f'{rt}/{s3}/islands.json'),
                            'dang': load(f'{rt}/{s3}/dangling.json'), 'dump': load(f'{rt}/{s3}/dump.json')}
    return {'labels': labels, 'recs': recs, 'after': after, 'classes': classes, 'route': route,
            'a9': st('stage3-after9') | {'oe': load(f'{REL}open-edges-after-9.json'), 'cu': load(f'{REL}copper-use-after-9.json')},
            'fin': st('stage3', SWR) | {'oe': load(f'{REL}open-edges-final.json'), 'cu': load(f'{REL}copper-use.json')},
            'joins': load(f'{S2}/joins-6.json'), 'eq5': load(f'{S2}/equality-5.json'), 'swap': load(f'{SWS}/rec-s-swap.json'),
            'swap_oe': load(f'{SWS}/open-edges-swap-check.json'), 'keep79': load(f'{SWS}/keep-s-79.json')}


def pilot5_narrow_rails(p5dur):
    """Rails/Ground segments under class width in pilot 5's 8L proposals (durable copies checked against its hash list)."""
    keys, per = set(), {}
    for name, h in sorted(p5dur.items()):
        if not (name.startswith('8l/stage2/prop-') and name.endswith('.json')):
            continue
        p = Path(DURABLE.replace('jr-pilot6', 'jr-pilot5')) / name
        b = p.read_bytes()
        assert hashlib.sha256(b).hexdigest() == h, name
        for r in json.loads(b)['copper']:
            if r['kind'] == 'segment' and r['net'] in CLS_W and r['width_nm'] < CLS_W[r['net']]:
                keys.add((r['net'], r['layer'], tuple(r['start_nm']), tuple(r['end_nm']), r['width_nm']))
                per[name] = per.get(name, 0) + 1
    return keys, per


CLS_W = {'AGND': 500000, '+12V': 400000, '-12V': 400000, '+5V': 400000}


def neck_geometry(dump, props, p5keys, label):
    """Segment widths on a board: under 0.15 mm; under 0.20 mm outside an area on its layer; Rails/Ground under class width
    that are not pilot 5's (the same segment, net, layer and width in pilot 5's 8L proposals)."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    if not dump:
        return None
    areas = {}
    for k in dump['keepouts']:
        if k.get('name') == NECK_NAME and len(k['poly']) >= 3:
            for l in k['layers']:
                areas.setdefault(l, []).append(Polygon(k['poly']).buffer(0))
    areas = {l: unary_union(v) for l, v in areas.items()}
    src = {r['uuid']: name for name, pr in props.items() for r in pr['copper']}
    u15, u20_out, rail_under, narrow = [], [], [], 0
    rail_p5 = {}
    length15 = 0.0
    for t in dump['tracks']:
        w = t['width']
        if w < 150000 - 1:
            u15.append(t['uuid'])
        if w < 200000 - 1:
            narrow += 1
            g = LineString([t['a'], t['b']]) if t['a'] != t['b'] else None
            inside = g is not None and t['layer'] in areas and areas[t['layer']].contains(g)
            if not inside:
                u20_out.append({'uuid': t['uuid'], 'net': t['net'], 'layer': t['layer'], 'width_mm': w / 1e6})
            if w == 150000:
                length15 += math.dist(t['a'], t['b']) / 1e6
        if t['net'] in CLS_W and w < CLS_W[t['net']]:
            if (t['net'], t['layer'], tuple(t['a']), tuple(t['b']), w) in p5keys:
                n = src.get(t['uuid'], 'not in a proposal')
                rail_p5[n] = rail_p5.get(n, 0) + 1
            else:
                rail_under.append({'uuid': t['uuid'], 'net': t['net'], 'layer': t['layer'], 'width_mm': w / 1e6, 'from': src.get(t['uuid'])})
    return {'board': label, 'segments_under_0_20_mm': narrow, 'length_at_0_15_mm': round(length15, 4),
            'segments_under_0_15_mm': len(u15), 'segments_under_0_20_mm_outside_an_area': len(u20_out), 'outside_rows': u20_out[:20],
            'rails_ground_segments_under_class_width': sum(rail_p5.values()) + len(rail_under),
            'of_them_also_in_pilot5_8l_by_proposal': dict(sorted(rail_p5.items())),
            'other_rails_ground_under_class_width': len(rail_under), 'other_rows': rail_under[:20], 'areas_by_layer': sorted(areas),
            'rule': 'a Rails/Ground segment under class width counts as pilot 5\'s when pilot 5\'s 8L proposals hold the same segment '
                    '(net, layer, ends and width); they come from pilot 5\'s terms (FH12 escapes, M1, local, the class 6 ladder and '
                    'class 8), which classes 1 to 5 reproduce item for item',
            'pass': not u15 and not u20_out and not rail_under}


def main(study):
    st0, prep = load(f'{REL}stage0.json'), load(f'{REL}prep.json')
    X = board_part()
    recs = X['recs']
    p5res = at(P5, P5_REL, 'result.json')
    p5dur = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in git('show', f'{P5}:{P5_REL}durable-files.sha256').splitlines() if '  ' in ln}
    (Path(study) / 'route-8l.json').write_text(json.dumps(X['route'], indent=1) + '\n')
    fan = recs.get('fanout')
    if fan:
        pins = fan['pins']
        trim = lambda p: {k: v for k, v in p.items() if not k.endswith('rejections') and k not in ('cause', 'one_pad_part', 'part', 'class')} | (
            {'main_cause': p['cause']['main_cause'] and [p['cause']['main_cause']['kind'], p['cause']['main_cause']['identity'], p['cause']['main_cause']['share']]}
            if p.get('cause') else {})
        head = {'schema_version': 1, 'branch': '8l', 'status': 'UNVALIDATED DRAFT', 'rule': fan['rule'],
                'neck_down': fan.get('neck_down'),
                'neck_down_pins': [trim(p) for p in pins if p.get('neck_down')],
                'signal_pins_in_an_area_tried': sum(1 for p in pins if p.get('in_neck_area_tried')),
                'signal': fan.get('signal'), 'rail_and_ground': fan.get('rail_and_ground'),
                'pins_note': 'every pin with its rung, width, length, via and main cause; the whole cause record is in the class record '
                             'rec-6-fanout.json, durable copy 8l/stage2/rec-6-fanout.json'}
        (Path(study) / 'fanout-8l.json').write_text(json.dumps(head, indent=1)[:-2] + ',\n "pins": [\n'
                                                    + ',\n'.join(json.dumps(trim(p_), separators=(',', ':')) for p_ in pins) + '\n ]\n}\n')
    sw = X['swap']
    if sw:
        rail = set(CLS_W)
        same = [x for x in sw['swaps'] if all(x['lifted']['old'][k] == x['lifted']['new'][k] for k in ('length_mm', 'vias', 'segments'))]
        X['swap_facts'] = {'kept_by_edge_class': {'rails/ground edge': sum(1 for x in sw['swaps'] if x['edge']['net'] in rail),
                                                  'signal edge': sum(1 for x in sw['swaps'] if x['edge']['net'] not in rail)},
                           'kept_with_the_lifted_connection_rerouted_unchanged': len(same),
                           'unchanged_note': 'the pass tries an edge only with a candidate lifted (brief); where the lifted connection came back '
                                             'with the same length, vias and segments, the lift was not what made room',
                           'edges_tried_by_class': {'rails/ground': sum(1 for e_ in sw['edges'] if 'trials' in e_ and e_['net'] in rail),
                                                    'signal': sum(1 for e_ in sw['edges'] if 'trials' in e_ and e_['net'] not in rail)}}
        slim = [{k: v for k, v in e_.items() if k not in ('trials', 'skipped_candidates')}
                | {'trials': len(e_.get('trials', [])), 'skipped_candidates': len(e_.get('skipped_candidates', []))} for e_ in sw['edges']]
        (Path(study) / 'swaps.json').write_text(json.dumps({'schema_version': 1, 'status': 'UNVALIDATED DRAFT',
                                                            **{k: v for k, v in sw.items() if k not in ('edges', 'swaps', 'exact_clearance')},
                                                            'exact_clearance': {'rejected_paths': sw['exact_clearance']['rejected_paths']},
                                                            'facts': X['swap_facts'], 'swaps': sw['swaps'],
                                                            'edges_note': 'per edge without its trials; every trial (lifted connection, edge and rejoin '
                                                                          'outcome) is in the durable copy swap/stage2/rec-s-swap.json',
                                                            'edges': slim}, indent=0) + '\n')
    rows = {}
    seed = subprocess.run([PY, str(D / 's0_seed.py'), 'check', '/dev/stdout'], cwd=ROOT, capture_output=True, text=True)
    own = git('log', '--format=%H', f'{START}..HEAD', '--', REL).split()
    changed = sorted({f'{c[:8]} {f}' for c in own for f in git('show', '--name-only', '--format=', c).split() if not f.startswith(REL)})
    status = [s for s in git('status', '--porcelain').splitlines() if not s[3:].startswith(REL)]
    lock = git('diff', '--name-only', START, '--', 'design/grid/placements.lock.json').split()
    mgr = [c for c in git('log', '--format=%H', f'{HANDED}..HEAD').split() if c not in own]
    mgr_rec = [{'commit': c[:8], 'subject': git('log', '-1', '--format=%s', c).strip(), 'files': git('show', '--name-only', '--format=', c).split(),
                'note': MGR_KNOWN.get(c[:8], 'UNKNOWN to this record')} for c in mgr]
    mgr_design = [f for m in mgr_rec for f in m['files'] if f.startswith(('design/', 'boards/', 'scripts/pcbgen/'))]
    mgr_ok = all(m['note'] != 'UNKNOWN to this record' for m in mgr_rec) and not mgr_design
    lock_sha = sha('design/grid/placements.lock.json')
    rows['Inputs'] = row('PASS' if seed.returncode == 0 and st0['inputs_after'].get('all_equal', True) and not changed and not status and not lock and mgr_ok
                         and lock_sha.startswith('297300b0') else 'FAIL',
                         {'handed_over_at': HANDED, 'start_commit': START, 'pilot5_input': f'{P5} (pilot 5 with its record fixes)',
                          'regen_all': 'run at the start; no tracked file changed', 'inputs_check_now_exit': seed.returncode,
                          'lock_sha256': lock_sha, 'lock_changed_since_start': lock, 'study_commits_changing_files_outside_study': changed,
                          'git_status_outside_study': status, 'study_commits_since_start': git('log', '--format=%h %s', f'{START}..HEAD', '--', REL).splitlines(),
                          'manager_commits_since_hand_over': mgr_rec, 'manager_commits_touching_design_boards_or_pcbgen': mgr_design,
                          'manager_commits_note': 'commits by the manager outside the study; none is a pilot 6 change'})
    rows['Scripts'] = row('RECORDED', {'against': f'{P5_REL} at {P5}', 'mapping': 'jr-pilot5- -> jr-pilot6-, jr_pilot5 -> jr_pilot6',
                                       'scripts_pcbgen_edited': bool(git('diff', '--name-only', START, '--', 'scripts/pcbgen/').split()),
                                       'router_copy': 'none: scripts/pcbgen/grid_router.py already takes neck_width and neck_clearance',
                                       'files': scripts_diff(), 'changes_beyond_paths_and_terms': CHANGES, 'term_applications': TERMS,
                                       'wrappers': {'folder': 'wrappers/', 'invocations': INVOCATIONS}})
    pl = {}
    for k in ('a9', 'fin'):
        p = X[k]['poses']
        pl[{'a9': 'after class 9', 'fin': 'final'}[k]] = {'ok': bool(p) and not (p['moved_rotated_or_flipped'] or p['missing'] or p['added'] or p['lock_changed'] or p['uuid_changed']),
                                                         'counts': p and {kk: (len(v) if isinstance(v, list) else v) for kk, v in p.items()}}
    rows['Placement'] = row('PASS' if all(v['ok'] for v in pl.values()) else 'FAIL', pl)
    d1 = prep['drc']
    ck = load(f'{S8}/s8-check.json')
    c8 = prep.get('copy_8l') or {}
    prep_ok = (prep['pass'] and len({sha('.circuit-cache/jr-pilot6-base/osc-jack-right.kicad_dru'), sha(f'{PREP}/osc-jack-right.kicad_dru'), sha(f'{RT}/osc-jack-right.kicad_dru')}) == 1 and prep['against_pilot5']['equal_apart_from_the_areas'] and prep['against_pilot5']['neckdown_areas'] == 44
               and not d1['rule_errors'] and not d1['schematic_parity_issues'] and bool(ck) and ck['verdict'] == 'PASS'
               and (c8.get('against_pilot5') or {}).get('equal_apart_from_the_areas'))
    planes8 = (ck or {}).get('planes')
    rows['Preparation'] = row('PASS' if prep_ok else 'FAIL',
                              {'stage1': {'record': 'prep.json', 'board_sha256': prep['board_sha256'], 'against_pilot5_aaea92b8': prep['against_pilot5'] | {'other_differences': len(prep['against_pilot5']['other_differences'])},
                                          'drc': {k: d1[k] for k in ('rule_errors', 'schematic_parity_issues')}, 'rule_file_byte_equal': {'base': sha('.circuit-cache/jr-pilot6-base/osc-jack-right.kicad_dru'), 'prep': sha(f'{PREP}/osc-jack-right.kicad_dru'), 'route': sha(f'{RT}/osc-jack-right.kicad_dru'), 'equal': len({sha('.circuit-cache/jr-pilot6-base/osc-jack-right.kicad_dru'), sha(f'{PREP}/osc-jack-right.kicad_dru'), sha(f'{RT}/osc-jack-right.kicad_dru')}) == 1}},
                               '8l_copy': {'sha256': sha(f'{S8}/osc-jack-right.kicad_pcb'), 'against_pilot5_6fa391a5': c8.get('against_pilot5'),
                                           'check': ck, 'planes': planes8}})
    eq = X['eq5']
    after = X['after']
    gate15 = all(after.get(str(n)) and after[str(n)]['drc']['rule_errors'] == 0 and after[str(n)]['drc']['schematic_parity_issues'] == 0
                 and (after[str(n)]['earlier_copper'] is None or after[str(n)]['earlier_copper']['unchanged']) for n in range(1, 6))
    e, m1 = recs.get('escapes'), recs.get('m1')
    esc_ok = bool(e) and not e['failed'] and len(e['lands']) == 280 and e['link_stub_end_vias'] == 118
    m1_ok = bool(m1) and not m1['link_failed'] and not m1['via_failed'] and len(m1['pairs']) == 194
    rows['Classes 1 to 5'] = row(('PASS' if eq and eq['all_equal'] else 'GATES PASS; copper differs from pilot 5 (listed)') if gate15 and esc_ok and m1_ok else 'FAIL',
                                 {'equality_with_pilot5_8l': eq, 'gates_after_classes_1_to_5': gate15,
                                  'escapes': [sum(t['ok'] for t in e['lands']), len(e['lands'])] if e else None,
                                  'm1': [m1 and len(m1['pairs']) - len(set(m1['link_failed']) | set(m1['via_failed'])), m1 and len(m1['pairs'])],
                                  'per_class': [{k: v for k, v in c.items() if k != 'after_class'} for c in X['classes'][:5]]})
    # neck-down
    nd6 = (fan or {}).get('neck_down') or {}
    nd = {'class 6': {'pins_sited_by_a_neck_down_stub': len(nd6.get('pins_sited_by_a_neck_down_stub', [])),
                      'pins': nd6.get('pins_sited_by_a_neck_down_stub'), 'length_at_0_15_mm': nd6.get('length_at_0_15_mm'),
                      'signal_pins_in_an_area_without_a_class_width_site': nd6.get('signal_pins_in_an_area_without_a_class_width_site'),
                      'areas_by_layer': nd6.get('areas_by_layer')}}
    for c, lab in (('link', 'class 7'), ('rest', 'class 9')):
        r = recs.get(c)
        if r:
            nd[lab] = r['neck_down'] | {'connections': [{'index': x['index'], 'net': x['net'], 'pass': x['pass'], 'length_mm': x['length_mm'],
                                                          'length_at_0_15_mm': x.get('length_at_0_15_mm')}
                                                         for x in r['connections_list'] if x.get('neck_down') and x['ok']]}
    swn = {'connections_completed_under_the_term': sum(1 for s_ in (sw or {}).get('swaps', []) if s_['edge']['new']['neck_down']) +
           sum(1 for s_ in (sw or {}).get('swaps', []) if s_['lifted']['new']['neck_down']),
           'length_at_0_15_mm': round(sum(s_['edge']['new']['length_at_0_15_mm'] + s_['lifted']['new']['length_at_0_15_mm'] for s_ in (sw or {}).get('swaps', [])), 4)}
    nd['swap pass'] = swn
    props = {Path(f).name: json.loads(Path(f).read_text()) for f in sorted((ROOT / S2).glob('prop-[1-9]-*.json'))}
    props['prop-s-swap.json'] = load(f'{SWS}/prop-s-swap.json') or {'copper': []}
    p5keys, p5per = pilot5_narrow_rails(p5dur)
    geo = {'after class 9': neck_geometry(X['a9']['dump'], props, p5keys, 'board after class 9'),
           'final': neck_geometry(X['fin']['dump'], props, p5keys, 'final board'),
           'pilot5_8l_rails_ground_under_class_width_by_proposal': p5per}
    totals = {'pins_sited_under_the_term': nd['class 6']['pins_sited_by_a_neck_down_stub'],
              'connections_completed_under_the_term_classes_7_and_9': sum(nd[k]['completed'] for k in ('class 7', 'class 9') if k in nd),
              'connections_completed_under_the_term_swap_pass': swn['connections_completed_under_the_term'],
              'length_at_0_15_mm_final_board': geo['final'] and geo['final']['length_at_0_15_mm']}
    geo_ok = all(geo[k] and geo[k]['pass'] for k in ('after class 9', 'final'))
    rows['Neck-down'] = row(('PASS' if geo_ok else 'FAIL'), {'totals': totals, 'by_class': nd, 'geometry': geo,
                                                             'note': 'PASS here means the geometry terms hold (0 segments under 0.15 mm, 0 under 0.20 mm outside '
                                                                     'an area, no Rails/Ground segment under class width that pilot 5\'s 8L proposals do not hold); '
                                                                     'no electrical or fabrication property is claimed'})
    # classes 6 to 9
    gate_ok = bool(after) and all(v['drc'] and v['drc']['rule_errors'] == 0 and v['drc']['schematic_parity_issues'] == 0
                                  and (v['earlier_copper'] is None or v['earlier_copper']['unchanged']) for k, v in after.items() if k != 's')
    incomplete = [c['label'] for c in X['classes'] if c['class'] not in ('escapes', 'm1') and
                  ((c.get('connections') is not None and c.get('completed') != c.get('connections')) or (c['class'] == 'dist' and c.get('failed')))]
    lk = recs.get('link')
    p5_link = p5res['acceptance']['Classes, per branch']['evidence']['8l']['link']
    rows['Classes 6 to 9'] = row('FAIL' if not (gate_ok and len(X['labels']) == 9) else
                                 ('PASS' if not any(int(i) >= 6 for i in incomplete) else 'GATES PASS; classes incomplete (a result): ' + ', '.join(i for i in incomplete if int(i) >= 6)),
                                 {'link_connections': [lk and lk['completed'], lk and lk['connections']], 'link_pilot5_8l': p5_link,
                                  'link_of_182': lk and lk['connections'] == 182,
                                  'fanout_sited': [fan and fan['completed'], fan and fan['connections']],
                                  'per_class': [{k: v for k, v in c.items() if k != 'after_class'} for c in X['classes'][5:]],
                                  'gate_after_every_class': gate_ok, 'after_class': after,
                                  'board_after_9_sha256': X['route']['board_after_9_sha256'],
                                  'open_edges_after_9': f'open-edges-after-9.json (the neck-down result)'})
    # swap
    sw_ok = None
    if sw:
        a_s = after.get('s') or {}
        k79 = X['keep79']
        oe_chk = X['swap_oe']
        sw_ok = bool(a_s) and a_s['drc']['rule_errors'] == 0 and a_s['drc']['schematic_parity_issues'] == 0 and a_s['earlier_copper']['unchanged'] \
            and bool(k79) and k79['unchanged'] and bool(oe_chk) and oe_chk['not_raised']
        rows['Swap pass'] = row(('PASS' if sw_ok else 'FAIL'),
                                {k: sw[k] for k in ('trials', 'swaps_kept', 'passes', 'liftable_connections', 'liftable_by_class', 'open_edges_before',
                                                    'open_edges_after', 'removed_items', 'segments', 'vias', 'process_sec', 'safety_stop_trial',
                                                    'grow_mm', 'max_candidates', 'grow_and_candidates', 'budget_expansions', 'max_lifts_per_connection')}
                                | {'swaps': sw['swaps'], 'drc_after': a_s.get('drc'), 'classes_1_to_6_and_8_unchanged': a_s.get('earlier_copper'),
                                   'classes_7_and_9_not_lifted_unchanged': k79 and {k: k79[k] for k in ('items', 'missing', 'changed', 'unchanged')},
                                   'open_edges_check': oe_chk,
                                   'facts': X.get('swap_facts'),
                                   'edges_by_result': {r_: sum(1 for e_ in sw['edges'] if e_.get('result') == r_) for r_ in sorted({e_.get('result') for e_ in sw['edges']}, key=str)},
                                   'record': 'swaps.json'})
    else:
        rows['Swap pass'] = row('FAIL', {'note': 'no swap record'})
    comp = {}
    for k, lab in (('a9', 'after class 9'), ('fin', 'final (after the swap pass)')):
        x = X[k]
        comp[lab] = {'status': 'PASS' if x['edges'] and x['edges']['native_unconnected_edges'] == 0 else 'OPEN (a result)',
                     'native_open_edges_refilled': x['edges'] and x['edges']['native_unconnected_edges'],
                     'native_open_edges_as_saved': x['saved'] and x['saved']['native_unconnected_edges'],
                     'open_nets': x['oe'] and x['oe']['open_nets'], 'sort_counts': x['oe'] and x['oe']['sort_counts'],
                     'causes_by_sort': x['oe'] and x['oe']['causes_by_sort'], 'by_region': x['oe'] and x['oe'].get('by_region'),
                     'list': 'open-edges-after-9.json' if k == 'a9' else 'open-edges-final.json'}
    rows['Completion'] = row(' / '.join(f'{l}: {v["status"]}' for l, v in comp.items()), comp)
    f = X['fin']['figs'] or {}
    zones = [{k: z[k] for k in ('name', 'net', 'layer', 'islands', 'largest_mm2')} for z in f.get('zones', [])]
    want = [('AGND', 'In1.Cu'), ('-12V', 'In4.Cu'), ('+12V', 'In5.Cu')]
    one = all(any(z['net'] == n and z['layer'] == l and z['islands'] == 1 for z in zones) for n, l in want)
    on_planes = f.get('copper', {}).get('tracks_on_plane_layers', [])
    n_open = {lab: sum(1 for e_ in (X[k]['oe'] or {}).get('edges', []) if e_['net'] == '-12V') for k, lab in (('a9', 'after class 9'), ('fin', 'final'))}
    rows['-12V and planes'] = row('PASS' if f and not on_planes and one else 'FAIL',
                                  {'planes_one_area_final': one, 'signal_tracks_on_plane_layers': len(on_planes), 'final_zones': zones,
                                   'open_minus12v_edges': n_open,
                                   'after_each_class': {lab: a['planes'] for lab, a in after.items()}, 'before_class_1': X['route']['planes_before_class_1']})
    drc_rows = {}
    for k, lab in (('a9', 'after class 9'), ('fin', 'final')):
        drc = X[k]['drc']
        pt = drc['per_type'] if drc else {}
        forb = {kk: n for kk, n in pt.items() if kk.split('/')[0] in FORBIDDEN}
        dang = X[k]['dang']
        drc_rows[lab] = {'status': 'PASS' if drc and not forb and drc['rule_errors'] == 0 else 'FAIL',
                         'final': drc and {kk: drc[kk] for kk in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
                         'forbidden_types': forb, 'fh12_clearance_items': drc and len(drc['fh12_clearance_items']),
                         'capped_counts': {'rule': 'kicad-cli DRC reports at most 199 items per type; a count of 199 is a floor',
                                           'capped_types': sorted(kk for kk, n in pt.items() if n == 199),
                                           'unconnected_items': 'capped in the DRC JSON; the complete count is the native ratsnest (Completion row)',
                                           'via_dangling_uncapped': dang and dang['boards'][0]['dangling_vias'],
                                           'silk_over_copper, silk_overlap': 'at least 199 (capped); footprint artwork, already capped on the stage 1 board'}}
    drc_rows['other_type_causes'] = {'track_dangling': 'track ends whose onward route no class supplied; finish_routes.py not run',
                                     'via_dangling': 'stub-end and fan-out vias whose onward route no class supplied',
                                     'isolated_copper': 'zone fill fragments', 'copper_sliver': 'zone fill slivers next to routed copper; warning severity',
                                     'silk_*, text_height': 'footprint artwork (library), not copper',
                                     'unconnected_items': 'the open connections of the Completion row'}
    rows['DRC new copper'] = row('PASS' if all(v['status'] == 'PASS' for kk, v in drc_rows.items() if kk != 'other_type_causes') else 'FAIL', drc_rows)
    par = {lab: X[k]['drc'] and X[k]['drc']['schematic_parity_issues'] for k, lab in (('a9', 'after class 9'), ('fin', 'final'))}
    rows['Parity'] = row('PASS' if all(v == 0 for v in par.values()) else 'FAIL', par)
    # comparison
    t5 = p5res['acceptance']['Comparison']['evidence']['table']['pilot5 8l']
    keys = ('open_edges', 'sort', 'm2_nodes', 'link', 'fanout', 'vias', 'track_length_mm_by_layer', 'copper_use', 'router_process_sec', 'wall_sec')
    table = {'pilot5 8l': {k: t5.get(k) for k in keys} | {'unsited_by_class': t5.get('unsited_by_class'), 'minus12v': t5.get('minus12v'),
                                                           'length_at_0_15_mm': 0}}
    fam = {s_['net'] for s_ in st0['item7_critical_nets']['inverting_nodes_M2']['pad_sets']}
    m2r = recs.get('m2')
    uns = {k: sum(1 for p in (fan or {}).get('pins', []) if 'skipped' not in p and not p['sited'] and klass(p['net']) == k) for k in ('Ground', 'Rails', 'Signal')}
    w_cls = guard_secs_all(f'{LOGS}/run-8l-1to6.log') + guard_secs_all(f'{LOGS}/run-8l-7to9.log')
    w_a9 = guard_secs_all(f'{LOGS}/s3-after9.log')
    w_sw = guard_secs_all(f'{LOGS}/swap-2.log')
    w_fin = guard_secs_all(f'{LOGS}/s3-final.log')
    for k, lab in (('a9', 'pilot6 after class 9'), ('fin', 'pilot6 final')):
        x = X[k]
        ff = x['figs'] or {}
        g = geo['after class 9' if k == 'a9' else 'final']
        parts = {'classes_1_to_9': sum(w_cls) if w_cls else None, 'stage3_after9': w_a9[-1] if w_a9 else None}
        if k == 'fin':
            parts |= {'swap_pass': w_sw[-1] if w_sw else None, 'stage3_final': w_fin[-1] if w_fin else None}
        table[lab] = {'open_edges': x['edges'] and x['edges']['native_unconnected_edges'], 'sort': x['oe'] and x['oe']['sort_counts'],
                      'unsited_by_class': uns,
                      'm2_nodes': {'class3': m2r and sum(nd_['complete'] for nd_ in m2r['nodes']),
                                   'final': x['oe'] and 56 - len({e_['net'] for e_ in x['oe']['edges'] if e_['net'] in fam}), 'of': 56},
                      'link': [lk and lk['completed'], lk and lk['connections']], 'fanout': [fan and fan['completed'], fan and fan['connections']],
                      'vias': ff.get('copper', {}).get('vias'), 'track_length_mm_by_layer': ff.get('copper', {}).get('track_length_mm_by_layer'),
                      'copper_use': x['cu'] and {l: {'peak': v['max'], 'mean': v['mean']} for l, v in x['cu']['layers'].items()},
                      'router_process_sec': round(X['route']['process_sec_total_classes_1_to_9'] + ((sw or {}).get('process_sec') or 0 if k == 'fin' else 0), 3),
                      'wall_sec': sum(v for v in parts.values() if v) if all(parts.values()) else None, 'wall_parts_sec': parts,
                      'minus12v': {'open_minus12v_edges_final': n_open['after class 9' if k == 'a9' else 'final']},
                      'length_at_0_15_mm': g and g['length_at_0_15_mm']}
    rows['Comparison'] = row('RECORDED', {'basis': 'refilled (complete native ratsnest after an in-memory refill)', 'table': table,
                                          'pilot5_record': f'{P5_REL}result.json at {P5} (Comparison, pilot5 8l)',
                                          'wall_basis': 'heavy-guard run times: classes 1 to 9, stage 3 after class 9, the swap pass and stage 3 '
                                                        'final; stages 0 and 1 and the 8L copy not included; replays not included'})
    # reproducibility
    rep = {}
    for lab, src, dst, files in (('class 6', S2, f'{R6}/stage2', ('prop-6-fanout.json', 'board-after-6.kicad_pcb', 'joins-6.json')),
                                 ('swap pass', SWS, f'{RSW}/stage2', ('prop-s-swap.json', 'board-after-swap.kicad_pcb'))):
        fr = {f_: {'first': sha(f'{src}/{f_}'), 'second': sha(f'{dst}/{f_}')} for f_ in files}
        for v in fr.values():
            v['byte_identical'] = v['first'] is not None and v['first'] == v['second']
        rn = 'rec-6-fanout.json' if lab == 'class 6' else 'rec-s-swap.json'
        ra_, rb_ = load(f'{src}/{rn}'), load(f'{dst}/{rn}')
        strip = lambda r: r and {k: v for k, v in r.items() if k not in ('process_sec', 'cause_record_process_sec', 'safety_stop_trial', 'replay_max_trial', 'rule')} | (
            {'edges': [{k: v for k, v in e_.items() if not (k == 'result' and v in ('safety stop', 'replay trial count reached'))} for e_ in r['edges']]} if 'edges' in r else {})
        rec_same = bool(ra_ and rb_) and strip(ra_) == strip(rb_)
        ok = all(v['byte_identical'] for v in fr.values()) and rec_same
        rep[lab] = {'second_folder': dst.rsplit('/', 1)[0], 'files': fr, 'record_equal_apart_from_process_time': rec_same, 'pass': ok,
                    **({'replay_terms': 'replayed to the record run\'s trial count (its safety stop, a clock decision): the replay applies no safety stop and ends at that count; the records are compared apart from process time, the safety-stop and replay-count fields, the stopping edge\'s result label and the rule text (the script\'s docstring, which gained the replay sentence after the record run)'} if lab == 'swap pass' else {})}
    rows['Reproducibility'] = row('PASS' if all(v['pass'] for v in rep.values()) else 'FAIL', rep)
    fr_ = fan or {}
    rows['Requests'] = row('RECORDED', {'m2_pads_over_10mm': m2r and m2r['placement_requests'],
                                        'pins_still_unsited': [{'pin': p_['pin'], 'net': p_['net'], 'class': klass(p_['net'])} for p_ in fr_.get('pins', [])
                                                               if 'skipped' not in p_ and not p_['sited']],
                                        'unsited_pin_causes': 'stage 3: open-edges-final.json, sort "no via site" with each bare pin; class 6 cause per pin '
                                                              'in fanout-8l.json',
                                        'regions_holding_open_edges_final': X['fin']['oe'] and X['fin']['oe'].get('by_region')})
    gate = ('Inputs', 'Placement', 'Preparation', 'Swap pass', 'Parity')
    fails = [k for k in gate if rows[k]['status'] == 'FAIL']
    stops = []
    if not gate_ok:
        stops.append('a class ended with a DRC error or parity item, or changed earlier copper')
    if not (esc_ok and m1_ok):
        stops.append('FH12 escapes or M1 incomplete')
    if rows['-12V and planes']['status'] == 'FAIL':
        stops.append('a signal on a plane or a plane not one area')
    rows['Exit'] = row('FAIL' if fails or stops else 'PASS', {'failed_gate_rows': fails, 'stops': stops,
                                                              'note': 'open edges, no swap kept, the safety stop, or neck-down not used are results (brief)'})
    rows['Durable copy'] = row('RECORDED', {'folder': DURABLE, 'hash_list': 'SHA256SUMS there; durable-files.sha256 here', 'written': 'after this record',
                                            'contents': 'boards after classes 5, 6 and 9 and after the swap; every proposal and record; the swap '
                                                        'record; DRC, keep, island, joins and equality records; stage 3 of both boards; the replays; '
                                                        'stage 0, prep and the 8L copy records; logs'})
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot6-finishing-brief-20261202.md Revision 1 (DS-317)', 'status': 'UNVALIDATED DRAFT',
           'start_commit': START, 'result_boards': {'after class 9': {'path': f'{S2}/board-after-9.kicad_pcb', 'sha256': X['route']['board_after_9_sha256']},
                                                    'final': {'path': f'{SWS}/board-after-swap.kicad_pcb', 'sha256': X['route']['board_after_swap_sha256']}},
           'acceptance': rows, 'attempts': ATTEMPTS, 'not_run': NOT_RUN}
    (Path(study) / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: v['status'] for k, v in rows.items()}, indent=0))
    return 1 if fails or stops else 0


INVOCATIONS = [
    {'step': 'stages 0 and 1, 8L copy', 'wrapper': 'wrappers/run01.sh 39b23683', 'env': 'PYTHONDONTWRITEBYTECODE=1 HEAVY_GUARD_MAX_RUN=7200',
     'command': 's0_run.sh 39b23683; s1_run.sh .circuit-cache/jr-pilot6-base .circuit-cache/jr-pilot6-prep; s1_diff.py against pilot 5\'s stage 1 '
                'board; s8_run.sh .circuit-cache/jr-pilot6-prep .circuit-cache/jr-pilot6-prep/s8; s1_diff.py against pilot 5\'s 8L copy; s1_record.py',
     'log': 'run01.log'},
    {'step': 'classes 1 to 6', 'wrapper': 'wrappers/run-branch.sh 8l .circuit-cache/jr-pilot6-8l 6 1',
     'env': 'PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000 (14,400 + 3,600) JR4_START_BOARD=.circuit-cache/jr-pilot6-prep/s8/osc-jack-right.kicad_pcb',
     'log': 'run-8l-1to6.log'},
    {'step': 'classes 7 to 9, resumed from the board after class 6', 'wrapper': 'wrappers/run-branch.sh 8l .circuit-cache/jr-pilot6-8l 9 7',
     'env': 'as above', 'log': 'run-8l-7to9.log'},
    {'step': 'stage 3 on the board after class 9', 'wrapper': 'wrappers/run3.sh after9', 'env': 'PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=7200',
     'log': 's3-after9.log'},
    {'step': 'stage 2b, the swap pass, in the fresh folder .circuit-cache/jr-pilot6-swap/ made from the verified class 9 outputs', 'wrapper': 'wrappers/swap.sh', 'env': 'PYTHONDONTWRITEBYTECODE=1 JR4_STACK=8l HEAVY_GUARD_MAX_RUN=18000', 'log': 'swap-2.log (swap.log: the run stopped by the container restart)'},
    {'step': 'stage 3 on the final board', 'wrapper': 'wrappers/run3.sh final', 'env': 'as stage 3 above', 'log': 's3-final.log'},
    {'step': 'replays', 'wrapper': 'wrappers/repro.sh class6 and wrappers/repro.sh swap', 'env': 'as run-branch.sh; fresh folders '
     '.circuit-cache/jr-pilot6-r6 and .circuit-cache/jr-pilot6-rswap', 'log': 'repro-class6.log, repro-swap.log'},
    {'step': 'durable copy', 'wrapper': 'wrappers/durable.sh'},
    {'note': 'every wrapper sets PYTHONDONTWRITEBYTECODE=1 and runs from /home/user/wt-a; wrappers/dev6.sh is a development check, not a record'},
]
ATTEMPTS = json.loads((D / 'attempts.json').read_text()) if (D / 'attempts.json').exists() else []


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
