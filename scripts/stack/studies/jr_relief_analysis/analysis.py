"""JR relief analysis (DS-314): assemble the records, the pictures and the README from the step outputs. Host python.

Usage: analysis.py WORK_DIR P4_TOP_COPY STUDY_DIR DURABLE_DIR
WORK_DIR holds trace-6l.json, trace-8l.json (fanout_trace.py), sizes-jr/jl/k.json (sizes_census.py), blocks.json
(blocks.py), fab-rows.json (fab_rows.py), inputs-before.json and inputs-after.json (seed.py), git-scope.json (run.sh).
P4_TOP_COPY is the seeded copy holding open-edges-6l.json, open-edges-8l.json and stage0.json.
Writes to STUDY_DIR: analysis.json, pins-6l.json, pins-8l.json, shifts.json, via-sizes.json, relief-6l.svgz,
relief-8l.svgz and README.md; to DURABLE_DIR: the full per-pin obstacle lists (obstacles-6l.json, obstacles-8l.json).
Exit 1 when an acceptance row fails. Unvalidated draft tooling.
"""
import gzip
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BRANCHES = ('6l', '8l')
PAD_KINDS = ('same-face pad', 'opposite-face pad')


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', s)]


def jload(p):
    return json.loads(Path(p).read_text())


def cause_label(c):
    """The picture and table label of a main cause."""
    m = c['main_cause']
    if m['kind'] in PAD_KINDS:
        return 'own part' if m['own_part'] else f"another part's pad ({'same' if m['kind'] == 'same-face pad' else 'opposite'} face)"
    return m['kind']


def short_obstacle(o):
    r = [o['kind'], o['identity'], o['share']]
    if o.get('own_part'):
        r.append('own part')
    return r


def edges_at_stake(oe, unsited):
    """Map each unsited pin to the open edges of the final board it ends whose sort is "no via site"."""
    by_pin = defaultdict(list)
    nvs = [(i, e) for i, e in enumerate(oe['edges']) if e['sort'] == 'no via site']
    other_bare = Counter()
    edges_with_unsited = set()
    for i, e in nvs:
        pins = [b['pin'] for b in e['bare_pins']]
        hit = [p for p in pins if p in unsited]
        for p in hit:
            by_pin[p].append(i)
        if hit:
            edges_with_unsited.add(i)
        else:
            for b in e['bare_pins']:
                f = b['fanout']
                other_bare['not in the fan-out set' if f is None else f"fan-out: {f.get('skipped') or ('sited' if f.get('sited') else 'unsited')}"] += 1
    return by_pin, nvs, edges_with_unsited, other_bare


def svg(dump_edges, pins_xy, rows, title, colors):
    xs = [v for e in dump_edges for v in (e[0] / 1e6, e[2] / 1e6)]
    ys = [v for e in dump_edges for v in (e[1] / 1e6, e[3] / 1e6)]
    x0, y0, x1, y1 = min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 14
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(x1 - x0) * 8:.0f}" height="{(y1 - y0) * 8:.0f}" viewBox="{x0:.3f} {y0:.3f} {x1 - x0:.3f} {y1 - y0:.3f}">',
         f'<rect x="{x0:.3f}" y="{y0:.3f}" width="{x1 - x0:.3f}" height="{y1 - y0:.3f}" fill="#ffffff"/>']
    for e in dump_edges:
        o.append(f'<line x1="{e[0] / 1e6:.4f}" y1="{e[1] / 1e6:.4f}" x2="{e[2] / 1e6:.4f}" y2="{e[3] / 1e6:.4f}" stroke="#000" stroke-width="0.2"/>')
    for p, poly, face in pins_xy['pads']:
        pts = ' '.join(f'{x / 1e6:.3f},{y / 1e6:.3f}' for x, y in poly)
        o.append(f'<polygon points="{pts}" fill="{"#d0d0d0" if face == "F" else "#b8c8b8"}"/>')
    for r in rows:
        x, y = pins_xy['pins'][r['pin']]
        col = colors[r['cause_label']]
        o.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="0.55" fill="none" stroke="{col}" stroke-width="0.22"/>')
        if r.get('shift_found'):
            o.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="0.18" fill="{col}"/>')
    yy = y1 - 11
    o.append(f'<text x="{x0 + 1:.3f}" y="{yy:.3f}" font-size="2.2" font-family="sans-serif">{title}</text>')
    for k, (lab, col) in enumerate(colors.items()):
        cx = x0 + 2 + (k % 4) * 45
        cy = yy + 3 + (k // 4) * 2.6
        o.append(f'<circle cx="{cx:.3f}" cy="{cy - 0.5:.3f}" r="0.55" fill="none" stroke="{col}" stroke-width="0.22"/>')
        o.append(f'<text x="{cx + 1.2:.3f}" y="{cy:.3f}" font-size="1.6" font-family="sans-serif">main cause: {lab}</text>')
    o.append(f'<text x="{x0 + 1:.3f}" y="{y1 - 0.6:.3f}" font-size="1.6" font-family="sans-serif">Ring: pins with no via site at 3.0 mm in the class 6 fan-out on '
             f'the board after class 5; filled dot: one-part shift found (measure 4). Pads grey (F) and green-grey (B). Unvalidated draft.</text>')
    o.append('</svg>\n')
    buf = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=buf, mtime=0) as g:
        g.write('\n'.join(o).encode())
    return buf.getvalue()



# Record fixes after the result review mc04-jr-relief-analysis-result-review-20261202.md (1e4fb4a6); computed from the
# same step outputs, no measure rerun.
RAIL_NETS = ('+12V', '-12V', '+5V', 'AGND')   # s2_exact.CLASS_CL: 0.25 mm for these nets, 0.20 mm for every other net
STUB_W = {'Ground': 0.50, 'Rails': 0.40, 'Default': 0.20}   # s2_fanout.py:11, stage0 item3_class_vias
TIE_RULE = ('obstacles are ordered by share, largest first; equal shares by kind in the order same-face pad, opposite-face '
            'pad, hole, keep-out, FH12 land row, board edge, earlier copper, outside the -12V target, inverting-node copper '
            '(relief_geom.KIND_ORDER); then by identity')


def cl(a, b):
    return max(0.25 if a in RAIL_NETS else 0.20, 0.25 if b in RAIL_NETS else 0.20)


def review_fixes(rows, dump, parts, types, sh_rows, nvs_count):
    from shapely.geometry import Point, Polygon
    pads = defaultdict(list)
    for q in dump['pads']:
        if q['poly'] and not q['drill']:
            pads[q['ref']].append(q)
    own = [r for r in rows if r['cause_label'] == 'own part']
    split = {}
    for r in own:
        k = split.setdefault(r['class'], {'share_1.0': 0, 'share_below_1.0': 0})
        k['share_1.0' if r['main_cause']['share'] == 1.0 else 'share_below_1.0'] += 1
    by_class = {}
    for r in rows:
        by_class.setdefault(r['cause_label'], Counter())[r['class']] += 1
    one = [r for r in own if r['main_cause']['share'] == 1.0]
    origin = []
    for r in one:
        ref, num = r['pin'].rsplit('.', 1)
        me = next(q for q in pads[ref] if q['pad'] == num)
        c = Point(me['xy'][0] / 1e6, me['xy'][1] / 1e6)
        face = r['face']
        best = None
        for q in pads[ref]:
            if q is me or q['net'] == r['net'] or face not in q['layers']:
                continue
            d = c.distance(Polygon([(x / 1e6, y / 1e6) for x, y in q['poly']]).buffer(0))
            need = STUB_W[r['class']] / 2 + cl(r['net'], q['net']) + 0.01
            if best is None or d - need < best[0] - best[1]:
                best = (d, need, f"{ref}.{q['pad']}", q['net'])
        origin.append({'pin': r['pin'], 'part': r['role'].split('@')[0], 'net': r['net'], 'nearest_other_net_own_pad': best[2] if best else None,
                       'distance_from_pad_centre_mm': round(best[0], 4) if best else None, 'needed_by_ground_stub_mm': round(best[1], 4) if best else None,
                       'needed_by_default_stub_mm': round(STUB_W['Default'] / 2 + cl(r['net'], best[3]) + 0.01, 4) if best else None})
    ties = [r for r in rows if r['main_cause']['own_part'] and r['main_cause_apart_from_own_part']
            and r['main_cause_apart_from_own_part']['share'] == r['main_cause']['share']]
    tie_with = Counter((r['main_cause']['share'] == 1.0, r['main_cause_apart_from_own_part']['identity'].split(', net')[0]) for r in ties)
    # measure 3: an edge ending at two unsited pins of different main causes is counted under both
    per_cause = defaultdict(set)
    per_type = defaultdict(set)
    for r in rows:
        for e in r['edges_at_stake']:
            per_cause[r['cause_label']].add(e['edge'])
            per_type[r['block_type']].add(e['edge'])
    distinct = set().union(*per_cause.values()) if per_cause else set()
    # measure 2 over the instances that hold the role
    holders = defaultdict(set)
    for ref, v in parts.items():
        holders[(v['block_type'], v['role'])].add(v['instance'])
    groups = defaultdict(set)
    for r in rows:
        groups[(r['block_type'], r['role'])].add(r['instance'])
    hold_rows = []
    for (t, role), insts in sorted(groups.items(), key=lambda kv: (kv[0][0], natural(kv[0][1]))):
        if t.startswith('no region') or len(types.get(t, [])) < 2:
            continue
        h = sorted(holders[(t, role.rsplit(' pad ', 1)[0])])
        hold_rows.append({'block_type': t, 'role': role, 'unsited_in': sorted(insts), 'holding_instances': h, 'instances_of_type': len(types[t]),
                          'every_holding_instance': len(insts) == len(h), 'repeating_by_holders': len(h) >= 2 and 2 * len(insts) >= len(h),
                          'repeating_by_type': 2 * len(insts) >= len(types[t])})
    ext = [s for s in sh_rows if s['scope'].startswith('extension')]
    share = {r['pin']: r['main_cause']['share'] for r in rows}
    ext1 = [s for s in ext if share[s['pin']] == 1.0]
    return {
        'measure1_record_fix': {
            'own_part_by_class_and_share': dict(sorted(split.items())),
            'main_cause_by_class': {k: dict(sorted(v.items())) for k, v in sorted(by_class.items())},
            'unsited_by_class': dict(sorted(Counter(r['class'] for r in rows).items())),
            'own_part_multi_pad_ics': sum(1 for r in own if '+' in r['role'].split(' pad ')[0]),
            'own_part_share_1.0': {'pins': len(one), 'parts': dict(sorted(Counter(o['part'] for o in origin).items())),
                                   'nets': dict(sorted(Counter(o['net'] for o in origin).items())),
                                   'stub_fails_at_its_origin': sum(1 for o in origin if o['distance_from_pad_centre_mm'] is not None and o['distance_from_pad_centre_mm'] < o['needed_by_ground_stub_mm']),
                                   'term': 'pilot 4 Ground stub: 0.50 mm wide with 0.25 mm clearance (jr_pilot4/s2_fanout.py:11); a stub starts at the pad centre, '
                                           'so when an other-net pad of the same part lies closer than 0.25 + 0.25 + 0.01 mm to that centre every stub fails',
                                   'rows': origin},
            'tie_rule': TIE_RULE,
            'own_part_rows_tied_with_next_cause': len(ties),
            'ties_by_share_1.0_and_next_cause': [[k[0], k[1], v] for k, v in tie_with.most_common()]},
        'measure2_record_fix': {
            'rule': 'repeating by holders: unsited in at least half of the instances whose sheet holds the role (two or more holders); '
                    'one-instance types (noise, wavefolder on JR) and no-region parts are set apart',
            'roles': len(hold_rows), 'repeating_by_holders': sum(r['repeating_by_holders'] for r in hold_rows),
            'repeating_by_type': sum(r['repeating_by_type'] for r in hold_rows),
            'every_holding_instance': sum(r['every_holding_instance'] and len(r['holding_instances']) >= 2 for r in hold_rows),
            'every_instance_of_type': sum(len(r['unsited_in']) == r['instances_of_type'] for r in hold_rows),
            'every_holding_but_not_every_instance_of_type': [r for r in hold_rows if r['every_holding_instance'] and len(r['holding_instances']) >= 2 and len(r['unsited_in']) < r['instances_of_type']],
            'single_holder_roles': [r for r in hold_rows if len(r['holding_instances']) < 2],
            'rows': hold_rows},
        'measure3_record_fix': {'edges_by_main_cause_sum': sum(len(v) for v in per_cause.values()), 'edges_distinct': len(distinct),
                                'edges_counted_under_two_causes': sum(len(v) for v in per_cause.values()) - len(distinct),
                                'edges_by_block_type_sum': sum(len(v) for v in per_type.values()), 'no_via_site_edges': nvs_count},
        'measure4_record_fix': {'sited_state_reading': 'INTERPRETATION: "sited state unchanged" read as every pin the fan-out sited still gets a site; a gain is not a '
                                                       'failure; unsited pins of the moved part and neighbours of a moved blocking part are not checked',
                                'extension': 'INTERPRETATION beyond the brief: pins whose main cause is their own part and whose next cause is a pad of another part',
                                'extension_pins': len(ext), 'extension_share_1.0': len(ext1), 'extension_share_1.0_found': sum(1 for s in ext1 if s['shift'])},
        'measure6_record_fix': {'pins_the_trial_default_via_can_change': sum(r['class'] == 'Default' for r in rows),
                                'pins_keeping_their_via': dict(sorted(Counter(r['class'] for r in rows if r['class'] != 'Default').items()))},
    }

COLORS = {'own part': '#7f7f7f', "another part's pad (same face)": '#d62728', "another part's pad (opposite face)": '#9467bd',
          'earlier copper': '#ff7f0e', 'keep-out': '#1f77b4', 'FH12 land row': '#2ca02c', 'inverting-node copper': '#8c564b',
          'hole': '#e377c2', 'board edge': '#17becf', 'outside the -12V target': '#bcbd22'}


def main(work, top, study, durable):
    W, T, S, D = Path(work), Path(top), Path(study), Path(durable)
    blocks = jload(W / 'blocks.json')
    parts = blocks['jr']['parts']
    types = blocks['jr']['block_types']
    fab = jload(W / 'fab-rows.json')
    st0 = jload(T / 'stage0.json')
    ib, ia = jload(W / 'inputs-before.json'), jload(W / 'inputs-after.json')
    scope = jload(W / 'git-scope.json')
    an = {'schema_version': 1, 'brief': 'mc04-jr-relief-analysis-brief-20261202.md Revision 1 (DS-314)', 'status': 'UNVALIDATED DRAFT; analysis only',
          'start_commit': scope['start_commit'], 'pilot4_commit': 'ac4c326b', 'census_commit': '26ceffbe', 'branches': {}}
    pins_out, shifts_out, sizes_fan = {}, {}, {}
    fails = []
    dumps = {b: jload(W / f'dump5-{b}.json') for b in BRANCHES}
    for b in BRANCHES:
        tr = jload(W / f'trace-{b}.json')
        oe = jload(T / f'open-edges-{b}.json')
        recs = {r['pin']: r for r in tr['recs']}
        causes = tr['causes']
        unsited = set(causes)
        rec6_unsited = sum(1 for r in tr['recs'] if 'skipped' not in r and not r['sited'])
        by_pin, nvs, with_unsited, other_bare = edges_at_stake(oe, unsited)
        sh_by = {s['pin']: s for s in tr['shifts']}
        rows, full = [], {}
        for pin in sorted(unsited, key=natural):
            r, c = recs[pin], causes[pin]
            pt = parts.get(r['part'], {'block_type': 'no region (none)', 'instance': 'no region', 'role': r['part']})
            s = sh_by.get(pin)
            row = {'pin': pin, 'part': r['part'], 'net': r['net'], 'class': r['class'], 'face': r['face'], 'region': r['region'],
                   'block_type': pt['block_type'], 'instance': pt['instance'], 'role': f"{pt['role']} pad {pin.rsplit('.', 1)[1]}",
                   'ring_candidates': c['ring_candidates'], 'main_cause': c['main_cause'], 'cause_label': cause_label(c),
                   'main_cause_apart_from_own_part': c['main_cause_apart_from_own_part'], 'by_kind': c['by_kind'],
                   'obstacles': len(c['obstacles']), 'top_obstacles': [short_obstacle(o) for o in c['obstacles'][:6]],
                   'edges_at_stake': [{'edge': i, 'net': oe['edges'][i]['net'], 'length_mm': oe['edges'][i]['length_mm']} for i in by_pin.get(pin, [])],
                   'shift_scope': s['scope'] if s else None, 'shift_found': bool(s and s['shift'])}
            rows.append(row)
            full[pin] = c['obstacles']
        pins_out[b] = rows
        # measure 2: repeats
        ninst = {t: len(v) for t, v in types.items()}
        groups = defaultdict(set)
        for row in rows:
            groups[(row['block_type'], row['role'])].add(row['instance'])
        rep, single, one_inst, noreg = [], [], [], []
        for (t, role), insts in sorted(groups.items(), key=lambda kv: (kv[0][0], natural(kv[0][1]))):
            e = {'block_type': t, 'role': role, 'unsited_in': sorted(insts), 'instances_of_type': ninst.get(t)}
            if t.startswith('no region'):
                noreg.append(e)
            elif ninst[t] == 1:
                one_inst.append(e)
            elif len(insts) * 2 >= ninst[t]:
                rep.append(e)
            else:
                single.append(e)
        rep_by_type = Counter(e['block_type'] for e in rep)
        all_by_type = Counter(e['block_type'] for e in rep if len(e['unsited_in']) == e['instances_of_type'])
        one_names = sorted(t for t, v in ninst.items() if v == 1)
        rep_pins = sum(len(e['unsited_in']) for e in rep)
        # measure 3 totals
        def tot(key):
            out = {}
            for row in rows:
                k = row[key]
                o = out.setdefault(k, {'pins': 0, 'pins_ending_a_no_via_site_edge': 0, 'edges': set()})
                o['pins'] += 1
                o['pins_ending_a_no_via_site_edge'] += bool(row['edges_at_stake'])
                o['edges'] |= {e['edge'] for e in row['edges_at_stake']}
            return {k: {'pins': v['pins'], 'pins_ending_a_no_via_site_edge': v['pins_ending_a_no_via_site_edge'], 'edges_at_stake': len(v['edges'])}
                    for k, v in sorted(out.items(), key=lambda kv: (-kv[1]['pins'], kv[0]))}
        nvs_count = oe['sort_counts']['no via site']
        # shifts
        sh_rows = tr['shifts']
        brief_rows = [s for s in sh_rows if s['scope'].startswith('brief')]
        ext_rows = [s for s in sh_rows if s['scope'].startswith('extension')]
        shifts_out[b] = {'brief': brief_rows, 'extension': ext_rows}
        sizes_fan[b] = tr['sizes']
        main_kind = Counter(row['cause_label'] for row in rows)
        ext_kind = Counter((row['main_cause_apart_from_own_part'] or {}).get('kind', 'none') for row in rows)
        br = {
            'board_after_class_5_sha256': tr['board_sha256'],
            'fanout': {'pins_at_open_edge_ends': tr['sizes']['0.6/0.3']['pins_at_open_edge_ends'], 'connections': tr['sizes']['0.6/0.3']['connections'],
                       'sited': tr['sizes']['0.6/0.3']['sited'], 'unsited': tr['sizes']['0.6/0.3']['unsited'],
                       'replay_equals_pilot_record_and_proposal': tr['sizes']['0.6/0.3'].get('equals_pilot_record_and_proposal', False)},
            'copper_labels': tr['labels'],
            'measure1_causes': {'unsited_pins': len(rows), 'with_cause_row': sum(1 for r in rows if r['main_cause']),
                                'main_cause': dict(main_kind.most_common()),
                                'main_cause_apart_from_own_part': dict(ext_kind.most_common()),
                                'own_part_main_cause_share_median': sorted(r['main_cause']['share'] for r in rows if r['cause_label'] == 'own part')[len([r for r in rows if r['cause_label'] == 'own part']) // 2] if any(r['cause_label'] == 'own part' for r in rows) else None,
                                'top_external_obstacles': Counter(f"{(r['main_cause_apart_from_own_part'] or {}).get('kind')}: {(r['main_cause_apart_from_own_part'] or {}).get('identity')}" for r in rows).most_common(15)},
            'measure2_repeats': {'rule': 'a role is repeating when unsited in at least half of the instances of its block type (types with two or more instances)',
                                 'repeating_roles': len(rep), 'repeating_pins': rep_pins, 'repeating_roles_by_block_type': dict(sorted(rep_by_type.items())),
                                 'roles_unsited_in_every_instance_by_block_type': dict(sorted(all_by_type.items())),
                                 'instances_per_block_type': dict(sorted(ninst.items())),
                                 'single_roles': len(single), 'single_pins': sum(len(e['unsited_in']) for e in single),
                                 'one_instance_types': {'roles': len(one_inst), 'pins': sum(len(e['unsited_in']) for e in one_inst),
                                                        'types': one_names, 'note': 'one instance on JR, so a repeat cannot be tested'},
                                 'no_region': {'roles': len(noreg), 'pins': sum(len(e['unsited_in']) for e in noreg)},
                                 'repeating': rep, 'single': single, 'one_instance': one_inst, 'no_region_rows': noreg},
            'measure3_edges': {'no_via_site_edges_final': nvs_count, 'edges_ending_at_an_unsited_pin': len(with_unsited),
                               'difference': nvs_count - len(with_unsited),
                               'difference_explained': {'edges_whose_bare_pins_are_not_unsited_fanout_pins': nvs_count - len(with_unsited),
                                                        'their_bare_pins_by_fanout_state': dict(sorted(other_bare.items()))},
                               'unsited_pins_ending_a_no_via_site_edge': sum(1 for r in rows if r['edges_at_stake']),
                               'unsited_pins_joined_by_later_classes': sum(1 for r in rows if not r['edges_at_stake']),
                               'by_main_cause': tot('cause_label'), 'by_block_type': tot('block_type')},
            'measure4_shifts': {'brief_scope_pins': len(brief_rows), 'brief_found': sum(1 for s in brief_rows if s['shift']),
                                'extension_pins': len(ext_rows), 'extension_found': sum(1 for s in ext_rows if s['shift']),
                                'found_clearing_existing_copper': sum(1 for s in sh_rows if s['shift'] and s['shift']['clears_existing_copper']),
                                'found_by_distance_mm': dict(sorted(Counter(str(s['shift']['distance_mm']) for s in sh_rows if s['shift']).items())),
                                'found_by_moved_part_role': dict(sorted(Counter(s['shift']['role'] for s in sh_rows if s['shift']).items())),
                                'not_found_reasons': dict(sorted(Counter(k for s in sh_rows if not s['shift'] for k in (s['trial_failures'] or {'no movable part': 1})).items())),
                                'pins_with_no_shift_search': {'reason': 'main cause not a pad (copper, keep-out, FH12 row, node copper), or own part with a next cause that is not a pad',
                                                              'pins': len(rows) - len(sh_rows)}},
            'measure6_fanout_sizes': {k: {kk: v[kk] for kk in ('sited', 'unsited') } | ({'freed_against_0.6/0.3': len(v['freed_against_0.6/0.3']), 'lost_against_0.6/0.3': len(v['lost_against_0.6/0.3'])} if 'freed_against_0.6/0.3' in v else {}) for k, v in tr['sizes'].items()},
        }
        br.update(review_fixes(rows, dumps[b], parts, types, sh_rows, nvs_count))
        an['branches'][b] = br
        D.mkdir(parents=True, exist_ok=True)
        (D / f'obstacles-{b}.json').write_text(json.dumps({'branch': b, 'board_after_class_5_sha256': tr['board_sha256'], 'pins': full}, sort_keys=True) + '\n')
        # consistency
        if len(rows) != rec6_unsited or len(rows) != br['fanout']['unsited']:
            fails.append(f'{b}: unsited count differs from the pilot record')
        if not br['fanout']['replay_equals_pilot_record_and_proposal']:
            fails.append(f'{b}: replay differs from the pilot')
    # measure 6 census
    census = {}
    for k in ('jr', 'jl', 'k'):
        z = jload(W / f'sizes-{k}.json')
        census[k] = {s: {kk: v[kk] for kk in v if kk != 'pins_no_free_site_3.0'} | {'no_free_site_3.0': len(v['pins_no_free_site_3.0'])} for s, v in z['sizes'].items()}
        if not z['sizes']['0.6/0.3'].get('equals_census_record'):
            fails.append(f'{k}: census 0.6/0.3 differs')
    p4 = {'6l': 1573, '8l': 1570}
    for b in BRANCHES:
        if sizes_fan[b]['0.6/0.3']['sited'] != p4[b]:
            fails.append(f'{b}: fan-out 0.6/0.3 differs from pilot 4')
    vs = {'schema_version': 1, 'trial_default_vias_mm': ['0.6/0.3', '0.5/0.25', '0.45/0.20'], 'limit': 'ASSUMED trial sizes; Rails and Ground vias 0.7/0.3 unchanged',
          'legality_terms_with_size': {'via disk': 'diameter: pad, copper, hole and keep-out clearances, FH12 row and -12V target tests use the trial disk',
                                       'drill': 'hole to hole (0.25 mm) from the trial drill', 'search': 'via-centre distances start at the trial radius + 0.05 mm',
                                       'unchanged': 'every clearance value, the stub width (Default 0.20 mm), reaches, directions and order'},
          'census_bare_boards': census, 'fanout_after_class_5': {b: {k: {kk: v[kk] for kk in ('sited', 'unsited')} | ({'freed': v['freed_against_0.6/0.3'], 'lost': v['lost_against_0.6/0.3']} if 'freed_against_0.6/0.3' in v else {}) for k, v in sizes_fan[b].items()} for b in BRANCHES},
          'annular_ring_arithmetic_mm': {'0.6/0.3': 0.15, '0.5/0.25': 0.125, '0.45/0.20': 0.125, 'rule': '(diameter - drill) / 2; acceptability NOT RUN'},
          'fabricator_rows': fab}
    (S / 'via-sizes.json').write_text(json.dumps(vs, indent=1, ensure_ascii=False) + '\n')
    (S / 'shifts.json').write_text(json.dumps({'schema_version': 1, 'rule': jload(W / 'trace-6l.json')['rule'], 'branches': shifts_out}, indent=1) + '\n')
    for b in BRANCHES:
        (S / f'pins-{b}.json').write_text(json.dumps({'schema_version': 1, 'branch': b, 'pins': pins_out[b]}, separators=(',', ':')).replace('},{"pin"', '},\n{"pin"') + '\n')
    an['measure5_room'] = blocks['room']
    an['measure7_shared_blocks'] = blocks['shared_block_types']
    an['blocks'] = {'jr_block_types': types, 'footprints_without_sheet_symbol': blocks['jr']['footprints_without_sheet_symbol'],
                    'sheet_mismatch_footprint_vs_copy': blocks['jr']['sheet_mismatch_footprint_vs_copy'], 'role_clashes': blocks['jr']['role_clashes']}
    # acceptance
    acc = {
        'inputs': {'copies_equal_before': ib['all_equal'], 'copies_equal_after': ia['all_equal'], 'lock_equal': ia['lock']['equal'],
                   'changes_only_under_study': scope['only_study'], 'paths_outside_study': scope['outside']},
        'placement': {'footprints_moved': 0, 'basis': 'every stored board is equal to its hash line after the run; the scripts write JSON and pictures only',
                      'candidate_copies_written': scope['pcb_files_written']},
        'coverage': {'measures': '1 to 7', 'unsited_pins_without_cause_row': {b: an['branches'][b]['measure1_causes']['unsited_pins'] - an['branches'][b]['measure1_causes']['with_cause_row'] for b in BRANCHES}},
        'consistency': {'unsited_equal_pilot_record': {b: an['branches'][b]['fanout']['unsited'] for b in BRANCHES},
                        'edges_at_stake_vs_no_via_site': {b: [an['branches'][b]['measure3_edges']['edges_ending_at_an_unsited_pin'], an['branches'][b]['measure3_edges']['no_via_site_edges_final']] for b in BRANCHES},
                        'fanout_0.6/0.3_sited_equal_pilot4': {b: sizes_fan[b]['0.6/0.3']['sited'] == p4[b] for b in BRANCHES},
                        'census_0.6/0.3_equal': {k: census[k]['0.6/0.3'].get('equals_census_record', False) for k in census}},
        'reproducibility': {'record': 'reproducibility.json', 'method': 'a second complete run.sh into a scratch folder; analysis.json, pins-6l.json, '
                            'pins-8l.json, shifts.json, via-sizes.json, the two pictures and the durable hash list (run outputs) compared byte for byte by repro.py',
                            'note': 'the result lives in reproducibility.json, written after both runs, so that this file stays comparable'},
        'exit': {'rule': 'run.sh and analysis.py exit non-zero on a STOP or a failed row', 'failed_rows_in_this_run': fails},
        'failures': fails}
    if not (ib['all_equal'] and ia['all_equal'] and scope['only_study'] and not scope['pcb_files_written']):
        fails.append('inputs or scope row failed')
    an['acceptance'] = acc
    an['not_run'] = ['routing of any kind, and any estimate of channels gained',
                     'applying a shift, changing a net class or changing a board definition',
                     'whether a smaller via is acceptable at 2 oz: current, annular ring, plating, the fabricator review',
                     'electrical effect of moving a part: loop areas at bypass capacitors, inverting-node lengths',
                     'physical fit, link geometry after a shift (the moved part\'s class 1 to 5 copper stays where it is), and any first article']
    (S / 'analysis.json').write_text(json.dumps(an, indent=1, sort_keys=False) + '\n')
    pads = [(p['ref'], p['poly'], 'F' if 'F.Cu' in p['layers'] else 'B') for p in dumps['6l']['pads'] if p['poly'] and not p['drill']]
    xy = {f"{p['ref']}.{p['pad']}": (p['xy'][0] / 1e6, p['xy'][1] / 1e6) for p in dumps['6l']['pads']}
    for b in BRANCHES:
        used = {k: v for k, v in COLORS.items() if any(r['cause_label'] == k for r in pins_out[b])}
        n = len(pins_out[b])
        (S / f'relief-{b}.svgz').write_bytes(svg(dumps[b]['edges'], {'pads': [(r, pl, f) for r, pl, f in pads], 'pins': xy}, pins_out[b],
                                                  f'JR pilot 4 {b.upper()} after class 5: {n} fan-out pins with no via site, by main cause (DS-314)', used))
    return an, vs, fails


if __name__ == '__main__':
    an, vs, fails = main(*sys.argv[1:5])
    print(json.dumps({b: {k: an['branches'][b][k] for k in ('fanout',)} for b in BRANCHES}))
    if fails:
        print('FAILED ROWS', fails)
        sys.exit(1)
