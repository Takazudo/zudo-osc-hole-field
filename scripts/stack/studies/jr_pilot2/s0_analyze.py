"""JR pilot stage 0, items 1 to 8: inventory of the JR rule copy from the oracle extracts (brief Revision 2, DS-298).

Host python with shapely (venv312). Reads only. Usage:
  s0_analyze.py EXTRACT.json RATSNEST.json METRICS.json NECKDOWN_DRU.txt OUT.json
Board frame = KiCad millimetres; panel frame = board less (100, 50). Unvalidated draft; limits ASSUMED.
"""
import json
import math
import re
import sys
import uuid
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BOARD_ID = 'osc-jack-right'
OFF = (100.0, 50.0)
DEF = ROOT / 'design/boards/osc-jack-right.json'
ALLOC = ROOT / 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
NECK = ROOT / 'design/partition/neckdown-areas.json'
IO = ROOT / 'design/reports/io-partition.json'
TOKENS = ROOT / 'design/reports/board-net-tokens.json'
FH12_BUNDLE = ROOT / '.claude/skills/component-hirose-fh12-0-5sh/pin-map.json'
RESERVE_PANEL = (177.5, 143.0, 310.0, 161.0)
TRIM = {'future-output-protection-BCu-19': 'J701901', 'future-output-protection-BCu-31': 'J701701',
        'future-output-protection-BCu-1': 'J701801'}
FH12_LINKS = {'J701301': 'JR-K-JR-L01', 'J701401': 'JR-K-JR-L02', 'J701501': 'JR-K-JR-L03', 'J701601': 'JR-K-JR-L04',
              'J701701': 'JR-K-JR-L05', 'J701801': 'JR-K-JR-L06', 'J701901': 'JR-K-JR-L07'}
RAILS = ('+12V', '-12V', '+5V')
GROUND = ('AGND',)
REF_RE = re.compile(r'/(REF5|REFN5)$')
GRID = 0.1
NS = uuid.UUID('00000000-0000-0000-0000-000000000000')


def jl(p):
    return json.loads(Path(p).read_text())


def stable_uuid(kind, key):
    import importlib.util
    spec = importlib.util.spec_from_file_location('uuid_tools', ROOT / 'scripts/pcbgen/uuid_tools.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.stable_uuid(BOARD_ID, kind, key)


def poly(rings):
    ps = [Polygon(r['outline'], r['holes']) for r in rings]
    return unary_union(ps) if ps else None


def r4(v):
    return round(v, 4)


def bounds(g):
    return [r4(v) for v in g.bounds]


def panel_rect(b):
    return [r4(b[0] - OFF[0]), r4(b[1] - OFF[1]), r4(b[2] - OFF[0]), r4(b[3] - OFF[1])]


def keepout_id(name):
    m = re.match(r'pcbgen:osc-jack-right:keepout:(.+):([FB]\.Cu|In\d\.Cu)$', name or '')
    return m.group(1) if m else None


def item2(ex, defn):
    pro = jl(Path(ex['board']).with_suffix('.kicad_pro'))
    classes = {c['name']: {'track_width_mm': c['track_width'], 'clearance_mm': c['clearance'], 'via_diameter_mm': c['via_diameter'],
                           'via_drill_mm': c['via_drill']} for c in pro['net_settings']['classes']}
    patterns = pro['net_settings'].get('netclass_patterns', [])
    want = {c['name']: {'track_width_mm': c['track_width_mm'], 'clearance_mm': c['clearance_mm'], 'via_diameter_mm': c['via_diameter_mm'],
                        'via_drill_mm': c['via_drill_mm']} for c in defn['routing']['net_classes']}
    want_pat = sorted((c['name'], n) for c in defn['routing']['net_classes'] for n in c['nets'])
    got_pat = sorted((p['netclass'], p['pattern']) for p in patterns)
    resolved = {}
    for n, c in ex['net_class_of'].items():
        resolved.setdefault(c, []).append(n)
    return {
        'stackup_definition': defn['stackup'],
        'copper_layers_on_copy': ex['copper_layers'],
        'all_copper_layers_type_signal': all(c['type'] == 'signal' for c in ex['copper_layers']),
        'net_classes_definition': want, 'net_classes_kicad_pro': classes,
        'classes_equal': all(classes.get(k) == v for k, v in want.items()),
        'patterns_definition': want_pat, 'patterns_kicad_pro': got_pat, 'patterns_equal': want_pat == got_pat,
        'resolved_on_board': {k: (sorted(v) if k != 'Default' else len(v)) for k, v in resolved.items()},
        'min_track_width_mm': {'definition': defn['routing']['min_track_width_mm'], 'board': ex['min_track_width_mm']},
    }


def ic_rows(ex):
    rows = {}
    for f in ex['footprints']:
        if not f['ref'].startswith('U'):
            continue
        bb = [min(p['bbox'][0] for p in f['pads']), min(p['bbox'][1] for p in f['pads']),
              max(p['bbox'][2] for p in f['pads']), max(p['bbox'][3] for p in f['pads'])]
        rows[f['ref']] = {'package': f['fpid'].split(':')[-1], 'pad_box': bb, 'pads': len(f['pads']), 'face': 'B' if f['back'] else 'F'}
    return rows


def item3(ex, rats, dru_default):
    neck = jl(NECK)
    refs = neck['boards'][BOARD_ID]
    margin = neck['rule']['margin_mm']
    areas = [z for z in ex['zones'] if z['name'] == 'pcbgen:osc-jack-right:neckdown']
    rows = ic_rows(ex)
    by_uuid = {stable_uuid('neckdown', r): r for r in refs}
    area_rows = []
    covered = set()
    for a in areas:
        g = poly(a['polygon'])
        inside = sorted(r for r, v in rows.items() if box(*v['pad_box']).within(g))
        covered.update(inside)
        listed = by_uuid.get(a['uuid'])
        expect = None
        stale = None
        if listed and listed in rows:
            b = rows[listed]['pad_box']
            expect = [r4(b[0] - margin), r4(b[1] - margin), r4(b[2] + margin), r4(b[3] + margin)]
            stale = any(abs(x - y) > 1e-3 for x, y in zip(expect, g.bounds)) or len(a['polygon'][0]['outline']) != 4
        area_rows.append({'uuid': a['uuid'], 'listed_ref': listed, 'layers': a['layers'], 'rect': bounds(g),
                          'default_mode_rect': expect, 'stale': stale, 'ic_rows_inside': inside})
    uncovered = sorted((r for r in rows if r not in covered), key=lambda r: (len(r), r))
    open_default = {n for n in rats['native_open_edges_by_net'] if ex['net_class_of'].get(n) == 'Default'}
    select_equiv = sorted({f['ref'] for f in ex['footprints'] if f['ref'].startswith('U')
                           for p in f['pads'] if p['net'] in open_default}, key=lambda r: (len(r), r))
    cur = (Path(ex['board']).with_suffix('.kicad_dru')).read_text().splitlines(keepends=True)
    new = dru_default.splitlines(keepends=True)
    return {
        'areas_on_copy': len(areas), 'ic_list_source': str(NECK.relative_to(ROOT)), 'ic_list': refs, 'ic_list_count': len(refs),
        'areas_matched_to_listed_ic_by_uuid': sum(1 for a in area_rows if a['listed_ref']),
        'stale_areas': [a['uuid'] for a in area_rows if a['stale']],
        'areas_covering_no_ic_row': [a['uuid'] for a in area_rows if not a['ic_rows_inside']],
        'ic_rows_today': len(rows), 'ic_rows_covered': len(covered),
        'ic_rows_without_area': [{'ref': r, **{k: rows[r][k] for k in ('package', 'pads', 'face')}} for r in uncovered],
        'default_mode_would_redraw': {
            'areas': len(refs), 'geometry_changes': sum(1 for a in area_rows if a['stale']),
            'uuid_set_equal': sorted(a['uuid'] for a in areas) == sorted(by_uuid),
            'rule_file': 'rewritten with the neck-down text only: DS-290 comment, rule 1 and rule 2 dropped',
            'neck_down_lines_differ_from_copy': [i for i, (x, y) in enumerate(zip(new, cur[:len(new)])) if x != y],
            'differing_line_note': 'line index 1 is the comment line (reason text in neckdown-areas.json changed since the copy was written); the two rule lines are byte-equal'},
        'select_equivalent_ic_list': {
            'basis': 'U* footprints with a pad on a Default-class net that has open native ratsnest edges (complete native ratsnest of the copy); '
                     'computed here, not by --select, which writes design/ and is not run',
            'count': len(select_equiv), 'added_vs_list': sorted(set(select_equiv) - set(refs), key=lambda r: (len(r), r)),
            'dropped_vs_list': sorted(set(refs) - set(select_equiv), key=lambda r: (len(r), r))},
        'areas': area_rows,
    }


def item4(ex, defn):
    pours = [z for z in ex['zones'] if not z['rule_area']]
    rule_areas = [z for z in ex['zones'] if z['rule_area']]
    groups = {}
    for z in rule_areas:
        kid = keepout_id(z['name'])
        g = 'neckdown' if z['name'].endswith(':neckdown') else (re.sub(r'-\d+$', '', kid) if kid else z['name'])
        e = groups.setdefault(g, {'zones': 0, 'layers': set(), 'disallow': set()})
        e['zones'] += 1
        e['layers'].update(z['layers'])
        e['disallow'].add(json.dumps(z['disallow'], sort_keys=True))
    named = {'agnd_plane': 'In1.Cu', '+12V_plane': 'In4.Cu', '-12V_plane': 'In3.Cu', 'agnd_surface': 'F.Cu, B.Cu'}
    return {
        'definition_zones': [{k: v for k, v in z.items() if k != 'polygon'} for z in defn['routing']['zones']],
        'copy_pours': [{k: v for k, v in z.items() if k not in ('polygon',)} for z in pours],
        'pour_count': len(pours), 'named': named,
        'all_pours_cover_full_outline': all(abs(z['area_mm2'] - 136.5 * 144) < 1e-3 for z in pours),
        'filled_on_copy': False,
        'rule_area_groups': {k: {'zones': v['zones'], 'layers': sorted(v['layers']), 'disallow': [json.loads(x) for x in sorted(v['disallow'])]}
                             for k, v in sorted(groups.items())},
        'rule_area_count': len(rule_areas), 'definition_keepouts': len(defn['keepouts']),
    }


def b_obstacles(ex, keep_zones):
    cy, pads = [], []
    for f in ex['footprints']:
        if 'B.CrtYd' in f['courtyard']:
            cy.append(poly(f['courtyard']['B.CrtYd']))
        for p in f['pads']:
            if 'B.Cu' in p['layers'] or p['attr'] == 'NPTH':
                pads.append(box(*p['bbox']))
    return unary_union(cy), unary_union(pads), unary_union(keep_zones)


def max_rect(grid):
    """Largest all-true axis rectangle in a boolean grid (rows y, columns x): (area, r0, c0, r1, c1) inclusive."""
    h = np.zeros(grid.shape[1], dtype=int)
    best = (0, 0, 0, -1, -1)
    for r in range(grid.shape[0]):
        h = np.where(grid[r], h + 1, 0)
        stack = []
        for c in range(len(h) + 1):
            cur = h[c] if c < len(h) else 0
            start = c
            while stack and stack[-1][1] >= cur:
                s, hh = stack.pop()
                a = hh * (c - s)
                if a > best[0]:
                    best = (a, r - hh + 1, s, r, c - 1)
                start = s
            stack.append((start, cur))
    return best


def item5(ex, defn, debit):
    fos = [z for z in ex['zones'] if (keepout_id(z['name']) or '').startswith('future-output-protection-BCu-')]
    total = sum(poly(z['polygon']).area for z in fos)
    fps = {f['ref']: f for f in ex['footprints']}
    overlaps = []
    trimmed = {}
    for kid, ref in TRIM.items():
        z = next(z for z in fos if keepout_id(z['name']) == kid)
        g = poly(z['polygon'])
        c = poly(fps[ref]['courtyard']['B.CrtYd'])
        inter = g.intersection(c)
        rest = g.difference(c)
        grown = box(*c.bounds).buffer(0.025, join_style=2)
        trimmed[kid] = rest
        overlaps.append({'keepout': kid, 'uuid': z['uuid'], 'area_mm2': r4(g.area), 'footprint': ref,
                         'courtyard_bounds': bounds(c), 'overlap_mm2': r4(inter.area), 'overlap_line_outer_edge_mm2': r4(g.intersection(grown).area), 'remaining_mm2': r4(rest.area),
                         'remaining_parts': len(getattr(rest, 'geoms', [rest])),
                         'remaining_polygon': [list(map(lambda p: [r4(p[0]), r4(p[1])], gg.exterior.coords)) for gg in getattr(rest, 'geoms', [rest])]})
    other_hits = []
    for z in fos:
        g = poly(z['polygon'])
        for f in ex['footprints']:
            if 'B.CrtYd' in f['courtyard'] and keepout_id(z['name']) not in TRIM:
                a = g.intersection(poly(f['courtyard']['B.CrtYd'])).area
                if a > 1e-6:
                    other_hits.append({'keepout': keepout_id(z['name']), 'footprint': f['ref'], 'overlap_mm2': r4(a)})
    keep_b = []
    for z in ex['zones']:
        if not z['rule_area'] or 'B.Cu' not in z['layers'] or not any(z['disallow'].values()):
            continue
        kid = keepout_id(z['name'])
        keep_b.append(trimmed[kid] if kid in trimmed else poly(z['polygon']))
    cy, pads, keep = b_obstacles(ex, keep_b)
    rx0, ry0, rx1, ry1 = RESERVE_PANEL
    reserve = box(rx0 + OFF[0], ry0 + OFF[1], rx1 + OFF[0], ry1 + OFF[1])
    outline = Polygon([(x + OFF[0], y + OFF[1]) for x, y in defn['outline']])
    free = reserve.intersection(outline).difference(cy).difference(pads).difference(keep)
    nx = int(round((reserve.bounds[2] - reserve.bounds[0]) / GRID))
    ny = int(round((reserve.bounds[3] - reserve.bounds[1]) / GRID))
    xs = reserve.bounds[0] + np.arange(nx) * GRID
    ys = reserve.bounds[1] + np.arange(ny) * GRID
    X, Y = np.meshgrid(xs, ys)
    cells = shapely.box(X, Y, X + GRID, Y + GRID)
    grid = shapely.within(cells, shapely.buffer(free, 1e-9))
    rects, acc = [], 0.0
    while len(rects) < 8:
        a, r0, c0, r1, c1 = max_rect(grid)
        if a == 0:
            break
        rb = [xs[c0], ys[r0], xs[c1] + GRID, ys[r1] + GRID]
        rb = [r4(v) for v in rb]
        ar = (rb[2] - rb[0]) * (rb[3] - rb[1])
        if ar < 1.0 or min(rb[2] - rb[0], rb[3] - rb[1]) < 0.5:
            break
        assert box(*rb).within(free.buffer(1e-6)), rb
        acc += ar
        rects.append({'board_rect': rb, 'panel_rect': panel_rect(rb), 'area_mm2': r4(ar), 'cumulative_mm2': r4(acc)})
        grid[r0:r1 + 1, c0:c1 + 1] = False
    return {
        'keepouts': len(fos), 'total_area_mm2': r4(total),
        'forbid': sorted({k for z in fos for k, v in z['disallow'].items() if v}),
        'areas_28_49': sorted(keepout_id(z['name']) for z in fos if abs(poly(z['polygon']).area - 28.49) < 0.01),
        'overlaps': overlaps, 'overlap_sum_mm2': r4(sum(o['overlap_mm2'] for o in overlaps)),
        'overlap_sum_line_outer_edge_mm2': r4(sum(o['overlap_line_outer_edge_mm2'] for o in overlaps)),
        'overlap_basis': 'overlap_mm2 uses the native courtyard polygon (line centre, KiCad GetCourtyard); overlap_line_outer_edge_mm2 grows the courtyard box by the 0.025 mm half line width, the basis of the brief figures 21.77/17.88/14.32',
        'other_keepout_courtyard_overlaps': other_hits,
        'free_rear_area': {
            'basis': 'B.Cu, inside the reserve rectangle [177.5, 143, 310, 161] (panel frame) and the outline, less every B.CrtYd courtyard, '
                     'every pad box with B.Cu copper (and NPTH), and every remaining B.Cu keep-out (the three trimmed, the other 40 and all other B.Cu reserves); zero margin',
            'reserve_board_frame': bounds(reserve), 'free_mm2': r4(free.area), 'free_parts': len(getattr(free, 'geoms', [free])),
            'needed_mm2': debit, 'enough_area': free.area >= 54.0,
            'candidate_rectangles': {'grid_mm': GRID, 'rule': 'greedy largest all-free axis rectangle on the grid, up to 8, stopping below 1 mm2 or 0.5 mm side; cumulative_mm2 shows where 54 mm2 is reached',
                                     'count': len(rects), 'sum_mm2': r4(acc), 'first_rectangle_alone_reaches_54_mm2': bool(rects and rects[0]['area_mm2'] >= 54.0), 'rects': rects}},
    }


def item6(ex):
    alloc = {l['id']: l for l in jl(ALLOC)['links']}
    fps = {f['ref']: f for f in ex['footprints']}
    bundle = jl(FH12_BUNDLE)
    rows, total_sig = [], 0
    for ref, lid in FH12_LINKS.items():
        f = fps[ref]
        pos = {str(p['pos']): p for p in alloc[lid]['positions']}
        lands, mism = [], []
        for p in f['pads']:
            if p['num'].startswith('MP'):
                continue
            a = pos.get(p['num'])
            want = a.get('net') if a and a['kind'] == 'signal' else 'AGND'
            src = ex['_tokens'].get(p['net'], p['net'])
            ok = (src == want) or (p['net'] == want)
            if not ok:
                mism.append({'land': p['num'], 'board_net': p['net'], 'source_net': src, 'allocation': a})
            lands.append({'land': int(p['num']), 'net': p['net'], 'source_net': src, 'kind': a['kind'] if a else None})
        lands.sort(key=lambda x: x['land'])
        sig = [x for x in lands if x['kind'] == 'signal']
        total_sig += len(sig)
        mp = [{'pad': p['num'], 'net': p['net'], 'attr': p['attr'], 'layers': p['layers'], 'xy': p['xy']} for p in f['pads'] if p['num'].startswith('MP')]
        rows.append({'ref': ref, 'link': lid, 'face': 'B.Cu' if f['back'] else 'F.Cu', 'locked': f['locked'], 'package': f['fpid'].split(':')[-1],
                     'lands': len(lands), 'signal_lands': len(sig), 'agnd_lands': sum(x['net'] == 'AGND' for x in lands),
                     'unused_positions_on_agnd': sum(1 for x in lands if x['kind'] == 'unused' and x['net'] == 'AGND'),
                     'allocation_mismatches': mism, 'mounting_pads': mp, 'land_nets': lands})
    fp40 = next((p for p in bundle.get('pin_maps', bundle.get('footprints', [])) if '40S' in json.dumps(p)[:400]), None)
    tabs = []
    for blob in [bundle]:
        txt = json.dumps(blob)
        tabs = sorted(set(re.findall(r'"footprint_pad": "(MP\d)", "function": "(\w+)", "net": "(\w+)"', txt)))
    return {'connectors': rows, 'signal_lands_total': total_sig, 'mounting_pads_total': sum(len(r['mounting_pads']) for r in rows),
            'owner_bundle': {'bundle': '.claude/skills/component-hirose-fh12-0-5sh', 'mounting_tab_records': [list(t) for t in tabs],
                             'forbids_agnd_on_tabs': False,
                             'note': 'pin-map.json: MP1/MP2 function metal_fitting, net UNASSIGNED; no fact, interaction or routing record forbids a net on the tabs'}}


def item7(ex, metrics, fh):
    io = {p['ref']: p for p in jl(IO)['physical_packages']}
    fps = {f['ref']: f for f in ex['footprints']}
    tokens = ex['_tokens']
    link_nets = sorted({l['net'] for c in fh['connectors'] for l in c['land_nets'] if l['kind'] == 'signal'})
    refnets = sorted(n for n in ex['net_class_of'] if REF_RE.search(tokens.get(n, n)))
    m1 = []
    for row in metrics['M1']['rows']:
        cap, ic = fps[row['cap']], fps[row['ic']]
        best = None
        for p in cap['pads']:
            if not p['net'] or p['net'] in GROUND:
                continue
            for q in ic['pads']:
                if q['net'] == p['net']:
                    d = math.dist(p['xy'], q['xy'])
                    if best is None or d < best[0]:
                        best = (d, p, q)
        if best is None:
            m1.append({'cap': row['cap'], 'ic': row['ic'], 'net': None})
            continue
        d, p, q = best
        m1.append({'cap': row['cap'], 'cap_pad': p['num'], 'ic': row['ic'], 'ic_pad': q['num'], 'net': p['net'],
                   'distance_mm': r4(d), 'faces': ('same' if cap['back'] == ic['back'] else 'opposite'),
                   'cap_face': 'B' if cap['back'] else 'F', 'ic_face': 'B' if ic['back'] else 'F', 'metrics_met': row['met']})
    m2 = {}
    for row in metrics['M2']['rows']:
        amp = fps[row['amp']]
        ipad = next(p for p in amp['pads'] if p['num'] == row['pin'])
        k = (row['amp'], row['pin'])
        e = m2.setdefault(k, {'amp': row['amp'], 'pin': row['pin'], 'net': ipad['net'], 'source_net': tokens.get(ipad['net'], ipad['net']),
                              'amp_face': 'B' if amp['back'] else 'F', 'pads': []})
        part = fps[row['part']]
        e['pads'].append({'ref': row['part'], 'pad': row['pad'], 'distance_mm': row['distance_mm'], 'face': 'B' if part['back'] else 'F',
                          'within_5mm_same_face': row['met']})
    m2 = list(m2.values())
    m3rows = metrics['M3']['parts']
    m3_nets = sorted({r['net'] for r in m3rows if r['met']})
    jacks = [f for f in ex['footprints'] if f['fpid'].split(':')[-1].startswith('Jack_')]
    pots = [f for f in ex['footprints'] if re.search(r'Potentiometer|PTV09|RK09|SRBV|TC33', f['fpid'])]
    crit = set(link_nets) | set(RAILS) | {r['net'] for r in m1 if r.get('net')} | {r['net'] for r in m2} | set(m3_nets)
    return {
        'link_nets': {'producer': 'FH12 land nets on the copy, checked against scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json',
                      'signal_lands': fh['signal_lands_total'], 'distinct_nets': len(link_nets),
                      'nets': [{'net': n, 'source_net': tokens.get(n, n)} for n in link_nets]},
        'rails': {'nets': list(RAILS), 'class': 'Rails',
                  'local_reference_nets': {'rule': 'source net name ends /REF5 or /REFN5 (board-net-tokens.json); Default class',
                                           'count': len(refnets), 'nets': [{'net': n, 'source_net': tokens.get(n, n), 'class': ex['net_class_of'][n]} for n in refnets]}},
        'bypass_pairs_M1': {'producer': 'scripts/stack/studies/front_replace/metrics.py M1 set (io-partition decouples_ref); pad pair and face from the copy',
                            'count': len(m1), 'same_face': sum(r.get('faces') == 'same' for r in m1),
                            'opposite_face': sum(r.get('faces') == 'opposite' for r in m1),
                            'no_shared_rail_pad': [r['cap'] for r in m1 if not r.get('net')], 'pairs': m1},
        'inverting_nodes_M2': {'producer': 'scripts/stack/studies/front_replace/metrics.py M2 set (AMP_PINS inverting inputs, followers left out)',
                               'nodes': len(m2), 'pads_other_than_amp_pin': sum(len(x['pads']) for x in m2), 'pad_sets': m2},
        'jack_pot_nets_M3': {'producer': 'scripts/stack/studies/front_replace/metrics.py M3 (pad to nearest jack pin on the net, 10 mm)',
                             'jacks': len(jacks), 'pots': len(pots), 'pot_note': 'no potentiometer footprint on JR',
                             'jack_signal_nets': metrics['M3']['jack_signal_nets'], 'excluded_jack_nets': metrics['M3']['excluded_jack_nets'],
                             'parts_counted': len(m3rows), 'parts_within_10mm': sum(r['met'] for r in m3rows),
                             'nets_within_10mm': len(m3_nets),
                             'nets': [{'net': n, 'source_net': tokens.get(n, n),
                                       'parts': sorted(r['ref'] for r in m3rows if r['met'] and r['net'] == n)} for n in m3_nets]},
        '_critical': sorted(crit),
    }


def item8(ex, crit):
    keep = {}
    for z in ex['zones']:
        if z['rule_area'] and z['disallow']['tracks']:
            kid = keepout_id(z['name'])
            for l in z['layers']:
                keep.setdefault(l, []).append((kid, poly(z['polygon'])))
    crit = set(crit)
    neck = unary_union([poly(z['polygon']) for z in ex['zones'] if z['name'].endswith(':neckdown')])
    rows = []
    for f in ex['footprints']:
        for p in f['pads']:
            if p['net'] not in crit:
                continue
            th = p['attr'] == 'PTH'
            if not (f['locked'] or th):
                continue
            pb = box(*p['bbox'])
            blocked = {}
            for l in p['layers']:
                hits = [kid for kid, g in keep.get(l, []) if g.intersects(pb)]
                if hits:
                    blocked[l] = hits
            planes = {'In1.Cu': 'AGND', 'In4.Cu': '+12V'}
            open_layers = [l for l in p['layers'] if l not in blocked and (l not in planes or planes[l] == p['net'])]
            rows.append({'ref': f['ref'], 'pad': p['num'], 'net': p['net'], 'source_net': ex['_tokens'].get(p['net'], p['net']),
                         'kind': 'PTH' if th else 'locked SMD', 'package': f['fpid'].split(':')[-1], 'layers': p['layers'],
                         'blocked_by_keepout': blocked, 'open_layers_after_stage1': open_layers,
                         'inside_neckdown_area_dsn_keepout': bool(neck.intersects(pb))})
    unreachable = [r for r in rows if not r['open_layers_after_stage1']]
    by_kind = {}
    for r in rows:
        by_kind.setdefault(r['package'], 0)
        by_kind[r['package']] += 1
    return {'rule': 'pads of locked or plated through-hole footprints on a critical net (item 7 union); open layers are the pad copper layers '
                    'less layers where a track-forbidding rule area overlaps the pad box, and less In1.Cu/In4.Cu unless the net is that plane (stage 1 step 5)',
            'critical_nets': len(crit), 'pads': len(rows), 'by_package': by_kind,
            'pads_with_no_open_layer': unreachable,
            'pads_touching_a_neckdown_area': sum(r['inside_neckdown_area_dsn_keepout'] for r in rows), 'pads_with_a_blocked_layer': [r for r in rows if r['blocked_by_keepout']], 'rows': rows}


def main(extract, ratsnest, metrics, dru_default, out):
    ex = jl(extract)
    ex['_tokens'] = jl(TOKENS)
    enabled = [c['name'] for c in ex['copper_layers']]
    for f in ex['footprints']:
        for p in f['pads']:
            p['layers'] = [l for l in enabled if l in p['layers']]
    rats = jl(ratsnest)
    mets = jl(metrics)
    defn = jl(DEF)
    res = {'schema_version': 1, 'brief': 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot2-routing-brief-20261201.md Revision 2 (DS-307), carried pilot 1 analysis',
           'status': 'stage 0 inventory on an unvalidated draft copy; limits ASSUMED; nothing adopted',
           'board': ex['board'], 'board_sha256': ex['board_sha256']}
    rf = {k: v for k, v in rats.items() if k not in ('multi_pad_candidate_net_names', 'native_open_edge_source_identities', 'native_open_edges_by_net')}
    e = rats['native_open_edges_by_net']
    res['item1_copper'] = {'tracks': ex['copper']['tracks'], 'arcs': ex['copper']['arcs'], 'vias': ex['copper']['vias'],
                           'pours': [{'name': z['name'], 'uuid': z['uuid']} for z in ex['zones'] if not z['rule_area']],
                           'native_ratsnest': rf,
                           'rail_and_ground_edges': {k: e.get(k, 0) for k in GROUND + RAILS},
                           'note': 'zones are unfilled on the stored copy (no filled_polygon); the count is for the board as stored'}
    res['item2_layers_classes'] = item2(ex, defn)
    res['item3_neckdown'] = item3(ex, rats, Path(dru_default).read_text())
    res['item4_zones'] = item4(ex, defn)
    res['item5_keepouts'] = item5(ex, defn, 53.97)
    fh = item6(ex)
    res['item6_fh12'] = fh
    i7 = item7(ex, mets, fh)
    crit = i7.pop('_critical')
    res['item7_critical_nets'] = i7
    res['item7_critical_nets']['union_count'] = len(crit)
    res['item8_fixed_hardware'] = item8(ex, crit)
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=False, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
    s = res
    print('item1', s['item1_copper']['tracks'], s['item1_copper']['arcs'], s['item1_copper']['vias'], len(s['item1_copper']['pours']), rats['native_unconnected_edges'])
    print('item3 stale', len(s['item3_neckdown']['stale_areas']), 'uncovered', len(s['item3_neckdown']['ic_rows_without_area']), 'empty areas', len(s['item3_neckdown']['areas_covering_no_ic_row']))
    k = s['item5_keepouts']
    print('item5', k['keepouts'], k['total_area_mm2'], [(o['keepout'], o['overlap_mm2']) for o in k['overlaps']], 'free', k['free_rear_area']['free_mm2'],
          'rects', k['free_rear_area']['candidate_rectangles']['count'], k['free_rear_area']['candidate_rectangles']['sum_mm2'])
    print('item6', [(c['ref'], c['signal_lands'], c['agnd_lands'], len(c['allocation_mismatches'])) for c in fh['connectors']], fh['signal_lands_total'])
    print('item7', i7['link_nets']['distinct_nets'], i7['rails']['local_reference_nets']['count'], i7['bypass_pairs_M1']['count'],
          i7['bypass_pairs_M1']['opposite_face'], i7['inverting_nodes_M2']['nodes'], i7['jack_pot_nets_M3']['nets_within_10mm'], len(crit))
    print('item8', s['item8_fixed_hardware']['pads'], len(s['item8_fixed_hardware']['pads_with_no_open_layer']), len(s['item8_fixed_hardware']['pads_with_a_blocked_layer']))


if __name__ == '__main__':
    main(*sys.argv[1:6])
