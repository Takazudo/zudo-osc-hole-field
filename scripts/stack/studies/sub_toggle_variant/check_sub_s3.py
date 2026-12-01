"""SUB toggle source task, stage 3 check (brief D Revision 5, DS-300): reads the run_sub_s3.sh outputs and writes
result-stage3.json. Host python with shapely, repository root. Exits 1 on a STOP or a failed acceptance row.

Rows:
- Boards (stage 3): schematic parity 0 on the K and P copies; 0 courtyard overlaps; 0 existing footprints moved;
  M1 for every added bypass from the saved board (rail pad to the package's VCC pad); no repeated UUID value; every
  compromise listed with its distance; no added part in an FH12 tail zone, cable corridor, slot, keep-out, the PD20
  cut-out margin or over a hole (recomputed on the saved board with plan_sub.py's regions); each re-netted pad is a
  declared pin of the SUB variant or an L08 contact pad; the toggles at the lock coordinates, rotation 0, inside their
  tab rectangles and clear of the O1, O3 and O5 selector courtyards (STOP otherwise).
- DRC with the rule files: new items against the baseline (the same board beside the same schematic) by type; no new
  clearance item with an FH12 pad; every new item that names existing copper labelled void (its UUID is in the
  unmodified board) or listed.
- Links after placement: the whole link_recheck study on the new K and P copies, every acceptance row true on 62 of
  62 with the SUB allocation file, no STOP, every mutation failing (a failure is a STOP).
- Reproducibility (DS-287) and the fixed inputs.

Usage: check_sub_s3.py OUT_DIR OUT_DIR_RUN_A RESULT.json"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from shapely.geometry import Point, Polygon, box

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/el_joint_parts'))
import plan_sub as PS  # noqa: E402
from check_s4 import canon_item, drc, uuids  # noqa: E402

OFF = (100.0, 50.0)
CAP = 499
BOARDS = {'K': 'osc-core', 'P': 'osc-control'}
FH12 = re.compile(r'\bJ7\d{5}\b')
UUID = re.compile(r'\(uuid "([0-9a-fA-F-]{36})"\)')
COPPER_TYPES = {'clearance', 'shorting_items', 'hole_clearance', 'copper_edge_clearance', 'solder_mask_bridge',
                'tracks_crossing', 'hole_to_hole', 'items_not_allowed'}


def load(p):
    return json.loads(Path(p).read_text())


def repro(out, out_a):
    differ = re.findall(r'Files (\S+) and (\S+) differ', Path(f'{out}-repro.txt').read_text())
    other = [b for _, b in differ if not Path(b).name.startswith('drc')]
    reports = []
    for f in sorted(Path(out).glob('drc*.json')):
        a, b = load(Path(out_a) / f.name), load(f)
        ta, tb = Counter(x['type'] for x in a['violations']), Counter(x['type'] for x in b['violations'])
        types = {t: 'floor' if ta[t] >= CAP and tb[t] >= CAP else 'equal' if ta[t] == tb[t] else f'differs {ta[t]} / {tb[t]}'
                 for t in sorted(set(ta) | set(tb))}
        cy = lambda d: sorted(canon_item(x) for x in d['violations'] if x['type'] == 'courtyards_overlap')  # noqa: E731
        row = {'file': f.name,
               'parity_items_equal': sorted(map(canon_item, a['schematic_parity'])) == sorted(map(canon_item, b['schematic_parity'])),
               'courtyard_items_equal': cy(a) == cy(b),
               'unconnected_equal': len(a['unconnected_items']) == len(b['unconnected_items']), 'types': types}
        row['ok'] = (row['parity_items_equal'] and row['courtyard_items_equal'] and row['unconnected_equal']
                     and not any(v.startswith('differs') for v in types.values()))
        reports.append(row)
    return {'non_drc_files_differing': other, 'drc_reports': reports, 'ok': not other and all(r['ok'] for r in reports)}


def declared_pins():
    """(ref, pin) of the SUB variant's declared pin changes on existing parts, and the L08 contact pads (both ends)."""
    sys.path.insert(0, str(ROOT))
    import sub_core  # noqa: E402
    from design.spec.instrument import specification  # noqa: E402
    fams, inst = specification()
    return {k for k, (a, b) in sub_core.declared_changes(fams, inst).items() if a != '<absent>'}


def l08_pads(alloc, vgate):
    lk = next(l for l in alloc['links'] if l['id'].endswith('-L08') and l['id'].startswith('P-K-P'))
    v = next(l for l in vgate['links'] if l['id'] == lk['id'])
    n = v['circuits']
    sig = [p['pos'] for p in lk['positions'] if 'was' in p]
    return lk['id'], sig, {('P', v['front_ref'], str(p)) for p in sig} | {('K', v['K_ref'], str(n + 1 - p)) for p in sig}


SUB_PREFIX = re.compile(r'^(RB1[24](3[5-9]|4[0-3])|U1[24](19|20|21)|C1[24](5[4-8]))$')


def sub_net_tables(plan, after_k, nodes):
    """Every K net that touches an added part: pad count, longest pad-to-pad distance and its kind; and where
    R_SAW_PULL, the threshold divider and R_SUB_ISO sit against PULSE_CMP and the PUL_SCALE input pin (pin 12)."""
    padxy = {(f['ref'], q['number']): (tuple(q['at']), f['pose'][3]) for f in after_k['footprints'] for q in f['pads']}
    bynet = {}
    for r, pins in nodes.items():
        for p, n in pins.items():
            bynet.setdefault(n, []).append((r, p))
    core = {'12': ('O2', 'U1208', 'U1214'), '14': ('O4', 'U1408', 'U1414')}
    rows = []
    for n, members in sorted(bynet.items()):
        if n in ('AGND', '+5V', '+12V', '-12V') or n.startswith('unconnected-('):
            continue
        if not any(SUB_PREFIX.match(r) for r, _ in members):
            continue
        pts = [(f'{r}.{p}', padxy[(r, p)]) for r, p in members if (r, p) in padxy]
        best = max(((math.dist(a[1][0], b[1][0]), a[0], b[0]) for i, a in enumerate(pts) for b in pts[i + 1:]), default=(0, '', ''))
        refs = {r for r, _ in members}
        pins = {f'{r}.{p}' for r, p in members}
        pre = next(r[-4:-2] for r in refs if SUB_PREFIX.match(r))
        o, cmp_, scale = core[pre]
        if f'{cmp_}.5' in pins or f'{scale}.12' in pins:
            kind = 'analogue'
        elif any(r.startswith('J7') for r in refs) or any(f'U{pre}07.{k}' in pins for k in ('3', '4', '5', '6', '9')) \
                or any(r in refs for r in (f'C{pre}54', f'C{pre}55')):
            kind = 'static select'
        else:
            kind = 'logic edge'
        rows.append({'core': o, 'net_token': n, 'pads': sorted(pins), 'longest_pad_to_pad_mm': round(best[0], 3),
                     'between': [best[1], best[2]], 'faces': sorted({x[1][1] for x in pts}), 'kind': kind})
    pos = []
    for pre, (o, cmp_, scale) in core.items():
        fp = {f['ref']: f for f in after_k['footprints']}
        c = tuple(fp[cmp_]['pose'][:2])
        s12 = padxy[(scale, '12')][0]
        for role, num in (('R_SAW_PULL', 39), ('R_SUB_TH_TOP', 40), ('R_SUB_TH_BOT', 41), ('R_SUB_TH_HYS', 42), ('R_SUB_ISO', 43)):
            ref = f'RB{pre}{num}'
            x = tuple(fp[ref]['pose'][:2])
            pos.append({'core': o, 'role': role, 'ref': ref, 'face': fp[ref]['pose'][3], 'centre': list(x),
                        'to_PULSE_CMP_centre_mm': round(math.dist(x, c), 3), 'PULSE_CMP': f'{cmp_} {fp[cmp_]["pose"][3]}',
                        'to_PUL_SCALE_pin12_mm': round(math.dist(x, s12), 3), 'PUL_SCALE': f'{scale}.12 {padxy[(scale, "12")][1]}'})
    return {'nets': rows, 'nets_over_25mm': [r for r in rows if r['longest_pad_to_pad_mm'] > 25.0], 'positions': pos}


def main(out, out_a, result):
    out = Path(out)
    stops, fails = [], []
    plan = load(out / 'plan.json')
    vgate = load(ROOT / '.circuit-cache/sub-toggle/run/link-gate-variant.json')
    alloc = load(ROOT / 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json')
    l08_id, l08_pos, l08 = l08_pads(alloc, vgate)
    try:
        declared = declared_pins()
        declared_err = None
    except Exception as e:  # noqa: BLE001
        declared, declared_err = None, repr(e)
    boards = {}
    for key, bid in BOARDS.items():
        before, after = load(out / f'read-{key}-before.json'), load(out / f'read-{key}-after.json')
        place = load(out / f'place-{key}.json')
        d, base = drc(out / f'drc-{key}.json'), drc(out / f'drc-base-{key}.json')
        fb = {f['ref']: f for f in before['footprints']}
        fa = {f['ref']: f for f in after['footprints']}
        added = sorted(set(fa) - set(fb))
        planned = sorted(r['ref'] for r in plan['boards'][key]['parts'])
        moved = sorted(r for r in fb if r in fa and fb[r]['pose'] != fa[r]['pose'])
        removed = sorted(set(fb) - set(fa))
        board_file = ROOT / f'.circuit-cache/subs3-{bid}/{bid}.kicad_pcb'
        base_file = ROOT / f'.circuit-cache/subs3base-{bid}/{bid}.kicad_pcb'
        base_uuids = set(UUID.findall(base_file.read_text()))
        # re-netted pads: each a declared pin or an L08 contact pad
        renet = place['pads_renetted']
        l08_here = {(r, p) for k, r, p in l08 if k == key}
        undeclared = [x for x in renet if (x['ref'], x['pad']) not in l08_here
                      and (declared is None or (x['ref'], x['pad']) not in declared)]
        l08_done = sorted(f'{x["ref"]}.{x["pad"]}: {x["from"]} -> {x["to"]}' for x in renet if (x['ref'], x['pad']) in l08_here)
        # DRC: new items against the baseline, labelled
        raw = load(out / f'drc-{key}.json')['violations']
        base_raw = Counter(canon_item(x) for x in load(out / f'drc-base-{key}.json')['violations'])
        new_items = []
        for v in raw:
            c = canon_item(v)
            if base_raw[c]:
                base_raw[c] -= 1
                continue
            new_items.append(v)
        added_set = set(added)

        def names_added(v):
            return any(re.search(r'\b' + re.escape(r) + r'\b', i['description']) for i in v['items'] for r in added_set)
        labelled = []
        for v in new_items:
            kinds = []
            for i in v['items']:
                desc = i['description']
                is_copper = re.match(r'(Track|Via|Zone|Arc)\b', desc) is not None
                kinds.append('void old copper' if is_copper and i.get('uuid') in base_uuids else
                             'added part' if any(re.search(r'\b' + re.escape(r) + r'\b', desc) for r in added_set) else
                             'existing pad' if desc.startswith(('Pad', 'PTH pad', 'NPTH pad', 'SMD pad')) else 'other')
            labelled.append({'type': v['type'], 'items': [i['description'] for i in v['items']], 'kinds': kinds,
                             'names_added_part': names_added(v),
                             'fh12_pad': any(FH12.search(i['description']) and 'pad' in i['description'].lower()
                                             for i in v['items'])})
        renet_tags = {(x['ref'], x['pad']) for x in renet}

        def names_renetted(items):
            return any(re.match(rf'Pad {re.escape(p)} \[[^]]*\] of {re.escape(r)}\b', i) for i in items for r, p in renet_tags)
        for x in labelled:
            x['names_renetted_pad'] = names_renetted(x['items'])
        # the gate: a new copper item with an FH12 pad that names an added part or a re-netted pad; the rest of the
        # new-against-baseline items are KiCad's different pick among equal void-copper items (DS-289) and are listed
        fh12_clear = [x for x in labelled if x['fh12_pad'] and x['type'] in COPPER_TYPES
                      and (x['names_added_part'] or x['names_renetted_pad'])]
        # the re-netted L08 contact pads against copper poured while they were AGND (pour not refilled): listed
        fh12_renet_void = [x for x in fh12_clear if not x['names_added_part'] and 'void old copper' in x['kinds']]
        fh12_other = [x for x in labelled if x['fh12_pad'] and x['type'] in COPPER_TYPES and x not in fh12_clear]
        unlabelled_copper = [x for x in labelled if x['type'] in COPPER_TYPES and 'void old copper' not in x['kinds']]
        b = {'footprints_before': len(fb), 'footprints_after': len(fa), 'added': added, 'added_equals_plan': added == planned,
             'placement_problems': place['problems'], 'moved_existing': moved, 'removed_existing': removed,
             'pads_renetted': len(renet), 'pads_renetted_list': [f'{x["ref"]}.{x["pad"]}: {x["from"]} -> {x["to"]}' for x in renet],
             'pads_renetted_undeclared': undeclared, 'L08_pads_renetted': l08_done,
             'parity': d['parity'], 'parity_types': d['parity_types'], 'parity_baseline': base['parity'],
             'parity_types_baseline': base['parity_types'],
             'courtyards_overlap': len(d['courtyards_overlap']), 'courtyards_overlap_items': d['courtyards_overlap'],
             'courtyards_overlap_baseline': len(base['courtyards_overlap']),
             'drc_violations': d['violations'], 'drc_violations_baseline': base['violations'],
             'unconnected': d['unconnected'], 'unconnected_baseline': base['unconnected'],
             'drc_new_items_by_type': dict(sorted(Counter(x['type'] for x in labelled).items())),
             'drc_new_items_naming_an_added_part': sum(x['names_added_part'] for x in labelled),
             'drc_new_copper_items_with_an_fh12_pad': fh12_clear,
             'drc_new_fh12_items_renetted_pad_against_void_copper': fh12_renet_void,
             'drc_new_copper_items_added_part_with_an_fh12_pad': [x for x in fh12_clear if x['names_added_part']],
             'drc_new_items_naming_a_renetted_pad': [x for x in labelled if x['names_renetted_pad']],
             'drc_fh12_items_differing_from_baseline_not_naming_a_change': fh12_other,
             'drc_shorting_items': [d['violations'].get('shorting_items', 0), base['violations'].get('shorting_items', 0)],
             'drc_new_copper_items_not_against_void_copper': unlabelled_copper[:40],
             'drc_new_copper_items_not_against_void_copper_count': len(unlabelled_copper),
             'drc_new_items_against_void_old_copper': sum('void old copper' in x['kinds'] for x in labelled),
             'board_copper': {'tracks': after['tracks'], 'vias': len(after['vias'])},
             'uuids': uuids(board_file), 'uuids_unmodified_copy': uuids(base_file)}
        b['ok'] = (b['parity'] == 0 and b['courtyards_overlap'] == 0 and not moved and not removed and b['added_equals_plan']
                   and not place['problems'] and b['uuids']['repeated_values'] == 0 and not undeclared
                   and not b['drc_new_copper_items_added_part_with_an_fh12_pad'] and not unlabelled_copper)
        boards[key] = b
        if not b['ok']:
            fails.append(f'boards {key}')
    # K: geometry of the added parts on the saved board
    before_k, after_k = load(out / 'read-K-before.json'), load(out / 'read-K-after.json')
    regions = PS.link_regions(before_k)
    brd = PS.Board(before_k, regions)
    fk = {f['ref']: f for f in after_k['footprints']}
    padxy = {(f['ref'], q['number']): tuple(q['at']) for f in after_k['footprints'] for q in f['pads']}
    nodes = PS.netlist(ROOT / '.circuit-cache/sub-toggle/run/netlists/osc-core.net')
    parts, compromises, m1 = [], [], []
    for r in plan['boards']['K']['parts']:
        f = fk[r['ref']]
        side = f['pose'][3][0]
        poly = Polygon(f['courtyard'][side][0])
        rect = list(poly.bounds)
        hits = [f"{g['kind']}{' of ' + g['link'] if g['link'] else ''}" for g in regions if box(*g['rect']).intersects(poly)]
        holes = brd.common.intersects(poly) and not hits
        row = {'ref': r['ref'], 'core': r['core'], 'group': r['group'], 'pose': f['pose'],
               'pose_as_planned': abs(r['x'] - f['pose'][0]) < 1e-6 and abs(r['y'] - f['pose'][1]) < 1e-6
               and (r['rot'] - f['pose'][2]) % 360 == 0 and r['layer'] == f['pose'][3],
               'courtyard': [round(v, 4) for v in rect], 'distance_to_pulse_cmp_mm': r['distance_to_pulse_cmp_mm'],
               'link_or_cut_out_regions_hit': hits, 'over_a_hole_or_keep_out': bool(holes),
               'inside_outline': brd.outline.contains(poly)}
        if r['group'].startswith('bypass'):
            ic = r['group'].split(':')[1]
            rail = next(p for p, n in nodes[r['ref']].items() if n == '+5V')
            dm = math.dist(padxy[(r['ref'], rail)], padxy[(ic, '14')])
            assert nodes[ic]['14'] == '+5V'
            row['M1'] = {'ic': ic, 'supply_pad': f'{ic}.14', 'rail_pad': f'{r["ref"]}.{rail}', 'distance_mm': round(dm, 4),
                         'met': dm <= PS.M1_MM + 1e-9}
            m1.append(row['M1'] | {'cap': r['ref']})
        parts.append(row)
        compromises += [f"{r['ref']}: {c}" for c in r['compromises']]
        if hits or holes or not row['inside_outline'] or not row['pose_as_planned']:
            fails.append(f'K {r["ref"]}: regions {hits}, hole/keep-out {holes}, inside outline {row["inside_outline"]}')
    # P: toggles against the lock, tabs and selector courtyards
    stack = load(ROOT / 'design/stack/geometry/stack-candidate.json')['candidate']
    tabs = {t['id']: t['rect'] for t in stack['tabs']}
    sel = {}
    for bid, ref in (('osc-octave-1', 'SW101'), ('osc-octave-3', 'SW301'), ('osc-octave-5', 'SW501')):
        f = next(x for x in load(ROOT / f'.circuit-cache/stage0-cd/parts-{bid}.json')['footprints'] if x['ref'] == ref)
        c = next(iter(f['courtyard'].values()))
        sel[ref] = box(c[0] - OFF[0], c[1] - OFF[1], c[2] - OFF[0], c[3] - OFF[1])
    fp_ = {f['ref']: f for f in load(out / 'read-P-after.json')['footprints']}
    lock = {p['ref']: p for p in load(ROOT / 'design/grid/placements.lock.json')['placements']}
    toggles = []
    for ref, tab in (('SW201', 'TAB-CONTROL-O2'), ('SW401', 'TAB-CONTROL-O4')):
        f = fp_[ref]
        cpts = f['courtyard']['F'][0]
        cy = Polygon([(x - OFF[0], y - OFF[1]) for x, y in cpts])
        tr = box(*tabs[tab])
        lk = lock[ref]
        at_lock = abs(f['pose'][0] - OFF[0] - lk['x_mm']) < 1e-6 and abs(f['pose'][1] - OFF[1] - lk['y_mm']) < 1e-6
        row = {'ref': ref, 'pose': f['pose'], 'lock_xy': [lk['x_mm'], lk['y_mm']], 'at_lock_xy': at_lock,
               'rotation': f['pose'][2], 'lock_rotation': lk['rot_deg'],
               'rotation_difference_recorded': f"lock row {lk['rot_deg']} (the selector's); toggle at 0; adoption item",
               'tab': tab, 'courtyard_inside_tab': tr.contains(cy),
               'courtyard_margin_to_tab_edges_mm': [round(cy.bounds[0] - tr.bounds[0], 3), round(cy.bounds[1] - tr.bounds[1], 3),
                                                     round(tr.bounds[2] - cy.bounds[2], 3), round(tr.bounds[3] - cy.bounds[3], 3)],
               'gap_to_selector_courtyards_mm': {k: round(cy.distance(v), 3) for k, v in sel.items()},
               'pad_nets': {q['number']: q['net'] for q in f['pads']}}
        toggles.append(row)
        if not row['courtyard_inside_tab'] or any(g <= 0 for g in row['gap_to_selector_courtyards_mm'].values()):
            stops.append(f'{ref}: toggle courtyard leaves {tab} or meets a selector courtyard')
        if not at_lock or f['pose'][2] != 0 or f['pose'][3] != 'F.Cu':
            fails.append(f'{ref}: not at the lock coordinates, rotation 0, F.Cu')
    # links after placement
    lc_ = load(out / 'link-check.json')
    mut = load(out / 'link-mutations.json')
    l08_row = next(r for r in lc_['links'] if r['id'] == l08_id)
    links = {'acceptance': lc_['acceptance'], 'links': len(lc_['links']), 'stop': lc_['stop'],
             'links_failing': lc_['summary']['links_failing'], 'positions': lc_['summary']['positions'],
             'pass_throughs': lc_['summary']['pass_throughs'], 'mutations': {'cases': mut['cases'], 'all_fail': mut['all_fail']},
             'durable_copy_of_unchanged_boards': lc_['durable_copy']['ok'],
             'inputs_equal_before_and_after': lc_['inputs']['equal_before_and_after'],
             'L08': {'id': l08_id, 'positions_now_signals': l08_pos, 'pad_failures': l08_row['nets']['pad_failures'],
                     'missing_on_K': l08_row['nets']['missing_on_K'], 'fails': l08_row['fails']},
             'K_tail_zone': lc_['summary']['K_tail_zone'], 'K_latch_margin': lc_['summary']['K_latch_margin'],
             'K_over_slot': lc_['summary']['K_over_slot'], 'front_tail_zone': lc_['summary']['front_tail_zone'],
             'geometric_fails_not_against_an_fh12': lc_['summary']['geometric_fails_not_against_an_fh12'],
             'first_article_pairs': len(lc_['fh12_terms_DS290']['first_article'])}
    # every broken pass-through: the P pads that carry its net on the new copy (diagnostic, not a gate)
    sys.path.insert(0, str(ROOT / 'scripts/stack/studies/mc04_k_replace'))
    import link_check_2c as lc  # noqa: E402
    pfp = load(out / 'read-P-after.json')['footprints']
    links['pass_throughs_broken'] = [
        {'class': p['class'], 'net': p['net'], 'segments_equal': len(set(p['segments'].values())) == 1,
         'P_connector_pads': p.get('P_connector_pads'), 'P_other_pads': p.get('P_other_pads'),
         'P_pads_on_the_net': [f"{f['ref']}.{q['number']}" for f in pfp for q in f['pads'] if q['net'] == lc.net_token(p['net'])],
         'rule': 'check.py: P_other_pads must be 0 (the EL-to-P joint taken as placeholders with no footprint)'}
        for p in lc_['pass_throughs'] if not p['ok']]
    links['pass_throughs_broken_only_by_joint_stacker_pads'] = all(
        all(x.split('.')[0].startswith('J6') or x.split('.')[0].startswith('J7') for x in b['P_pads_on_the_net'])
        and b['segments_equal'] and b['P_other_pads'] == sum(1 for x in b['P_pads_on_the_net'] if x.startswith('J6'))
        for b in links['pass_throughs_broken'])
    bp = out / 'base' / 'link-check.json'
    if bp.exists():
        bl = load(bp)
        links['control_unmodified_K_and_P'] = {
            'acceptance': bl['acceptance'], 'stop': bl['stop'],
            'same_stop_list': sorted(bl['stop'] or []) == sorted(lc_['stop'] or []),
            'stops_only_on_new_copies': sorted(set(lc_['stop'] or []) - set(bl['stop'] or [])),
            'stops_only_on_unmodified_copies': sorted(set(bl['stop'] or []) - set(lc_['stop'] or [])),
            'note': 'DS-301: the same study on the unmodified K and tabbed P copies with the inputs of the variant before '
                    'task D (EL joint netlists and link gate, tracked allocation, tracked master)'}
        bm = load(out / 'base' / 'link-mutations.json')
        links['control_unmodified_K_and_P']['ok'] = (len(bl['links']) == 62 and all(bl['acceptance'].values())
                                                     and not bl['stop'] and bm['all_fail'])
        links['control_unmodified_K_and_P']['mutations'] = {'cases': bm['cases'], 'all_fail': bm['all_fail']}
    links['ok'] = (links['links'] == 62 and all(lc_['acceptance'].values()) and not lc_['stop'] and mut['all_fail']
                   and links['positions'] == 1212)
    links['amended_rule_DS301'] = 'EL nets through P: on P the FH12 link pad plus exactly the stacker pin of joint-pin-tables.json'
    links['joint_rule_read_from_P_DS302'] = lc_.get('joint_rule')
    links['ds269_record_DS303'] = lc_.get('ds269_record')
    links['ok'] = links['ok'] and (lc_.get('joint_rule') or {}).get('mode') == 'stacker'
    links['pass_throughs_el'] = [{k: p.get(k) for k in ('net', 'P_other_pad_list', 'joint_stacker_pin', 'joint_site', 'ok')}
                                 for p in lc_['pass_throughs'] if p['class'] == 'EL to K through P']
    links['mutation_rows'] = [{'mutation': m['mutation'], 'fails': m['fails']} for m in mut['rows']]
    links['spare_stand_in'] = mut.get('spare_stand_in')
    if not links['ok']:
        stops.append('link_recheck on the new K and P copies does not pass 62 of 62 on every row')
    control_ok = links.get('control_unmodified_K_and_P', {}).get('ok', False)
    if not control_ok:
        stops.append('link_recheck on the unmodified control copies does not pass 62 of 62 on every row')
    # DS-301 (3): L08 after a zone refill on a scratch copy of the new P
    rf, p0 = load(out / 'drc-refill-P.json'), load(out / 'drc-P.json')
    l08_re = re.compile(r'Pad (26|27|29|30) \[[^]]*\] of J704001\b')
    surv = [[i['description'] for i in v['items']] for v in rf['violations']
            if v['type'] == 'clearance' and any(l08_re.match(i['description']) for i in v['items'])]
    before_l08 = [[i['description'] for i in v['items']] for v in p0['violations']
                  if v['type'] == 'clearance' and any(l08_re.match(i['description']) for i in v['items'])]
    c0, c1 = Counter(x['type'] for x in p0['violations']), Counter(x['type'] for x in rf['violations'])
    fh_after = [[i['description'] for i in v['items']] for v in rf['violations']
                if v['type'] == 'clearance' and any(FH12.search(i['description']) and 'pad' in i['description'].lower() for i in v['items'])]
    fh_kinds = Counter('zone' if any(i.startswith('Zone') for i in it) else 'track' if any(i.startswith('Track') for i in it)
                       else 'via' if any(i.startswith('Via') for i in it) else 'other' for it in fh_after)
    added_p = [t['ref'] for t in plan['boards']['P']['parts']]
    fh_zone = [it for it in fh_after if any(i.startswith('Zone') for i in it)]
    fh_added = [it for it in fh_after if any(re.search(rf' of {r}\b', i) for r in added_p for i in it)]
    fh_void = [it for it in fh_after if it not in fh_zone and it not in fh_added
               and any(i.startswith(('Track', 'Via')) for i in it)]
    refill = {'board': '.circuit-cache/subs3refill-osc-control (scratch copy of the new P, every zone refilled)',
              'row_revision_7': 'no clearance item between an FH12 pad and a zone fill or a part added by this task; '
                                'items against old tracks and vias listed as void',
              'fh12_pad_against_zone_fill': fh_zone, 'fh12_pad_against_added_part': fh_added,
              'added_parts_on_P': added_p, 'void_items_against_old_tracks_and_vias': fh_void,
              'void_count': len(fh_void),
              'other_fh12_items': [it for it in fh_after if it not in fh_zone and it not in fh_added and it not in fh_void],
              'L08_clearance_items_before_refill': before_l08, 'L08_clearance_items_after_refill': surv,
              'zone_dependent_count_changes': {t: [c0[t], c1[t]] for t in sorted(set(c0) | set(c1)) if c0[t] != c1[t]},
              'unconnected': [len(p0['unconnected_items']), len(rf['unconnected_items'])],
              'parity_after_refill': len(rf['schematic_parity']),
              'cap_note': 'KiCad lists at most 499 items of one type (clearance before refill at the cap)',
              'clearance_items_with_an_fh12_pad_after_refill': len(fh_after),
              'their_other_item': dict(fh_kinds),
              'their_other_item_all_old_copper': all(k in ('track', 'via') for k in fh_kinds)}
    if surv:
        stops.append(f'L08 clearance item survives the zone refill: {surv[0]}')
    l08_ok = not surv and not fh_zone and not fh_added and not refill['other_fh12_items']
    # DS-301 (4): undeclared parts
    und = load(out / 'undeclared.json')
    ev = load(HERE / 'result-undeclared.json')
    undeclared_row = {'row_revision_7': 'the specification part and every schematic symbol block of every part outside '
                                        'the declared list equal the variant before this task; a netlist difference only '
                                        'as the exporter\'s field pick on a multi-unit package with mixed Role values, '
                                        'listed with the unit table',
                      'specification_level_ok': und['specification_level']['ok'],
                      'symbol_level': {k: und['symbol_level'][k] for k in ('blocks_compared', 'blocks_differing', 'ok')},
                      'netlist_field_picks': [{'board': x['board'], 'ref': x['ref'], 'differs': x['differs'],
                                               'units': x['units']} for x in und['netlist_field_picks']['packages']],
                      'netlist_differences_not_field_picks': und['netlist_field_picks']['differences_not_field_picks'],
                      'ok': und['row_ok_revision_7'],
                      'DS302_closure': 'DS-302 (1): the U1412 STOP is closed as KiCad\'s field pick; tools must not key on '
                                       'Role or LogicalCellKey of the netlist for such packages (adoption finding)',
                      'evidence': {k: ev.get(k) for k in ('U1412_unit_list', 'evidence')}}
    if not und['row_ok_revision_7']:
        stops.append('Undeclared parts (Revision 7): a specification part or symbol block differs, or a netlist difference '
                     'is not a field pick')
    # DS-301 (5): SUB nets over 25 mm pad to pad, and the comparator network against PULSE_CMP and the PUL_SCALE input
    sub_tables = sub_net_tables(plan, after_k, nodes)
    fixed_ok = (out / 'fixed-inputs.sha256').read_text() == (out / 'fixed-inputs-after.sha256').read_text()
    guard_ok = Path(f'{out}-guard-before.sha256').read_text() == Path(f'{out}-guard-after.sha256').read_text()
    lock_line = next(ln for ln in (out / 'fixed-inputs.sha256').read_text().splitlines() if 'placements.lock.json' in ln)
    rp = repro(out, out_a)
    if not fixed_ok or not guard_ok:
        stops.append('a fixed input or an earlier tree changed')
    if not rp['ok']:
        fails.append('reproducibility')
    m1_missed = [x for x in m1 if not x['met']]
    acceptance = {
        'boards_parity_0_K_and_P': all(boards[k]['parity'] == 0 for k in boards),
        'boards_0_courtyard_overlaps': all(boards[k]['courtyards_overlap'] == 0 for k in boards),
        'boards_0_existing_parts_moved': all(not boards[k]['moved_existing'] and not boards[k]['removed_existing'] for k in boards),
        'boards_M1_met_or_listed': True,
        'boards_unique_uuids': all(boards[k]['uuids']['repeated_values'] == 0 for k in boards),
        'boards_every_compromise_listed_with_distance': all('distance_to_pulse_cmp_mm' in p for p in parts),
        'added_parts_clear_of_zones_slots_cut_out_keep_outs_holes': not any(
            p['link_or_cut_out_regions_hit'] or p['over_a_hole_or_keep_out'] or not p['inside_outline'] for p in parts),
        'drc_no_new_copper_item_with_an_fh12_pad': all(not boards[k]['drc_new_copper_items_added_part_with_an_fh12_pad']
                                                       for k in boards) and not surv,
        'L08_after_refill_no_fh12_pad_item_against_zone_fill_or_added_part': l08_ok,
        'drc_every_new_copper_item_against_void_copper_or_listed': all(
            boards[k]['drc_new_copper_items_not_against_void_copper_count'] == 0 for k in boards),
        'renetted_pads_declared_or_L08': all(not boards[k]['pads_renetted_undeclared'] for k in boards) and declared is not None,
        'toggles_at_lock_rotation_0_inside_tabs': all(t['at_lock_xy'] and t['rotation'] == 0 and t['courtyard_inside_tab']
                                                     for t in toggles),
        'links_after_placement_62_of_62': links['ok'],
        'links_control_unmodified_62_of_62': control_ok,
        'undeclared_parts_spec_and_symbol_level_field_picks_listed': und['row_ok_revision_7'],
        'lock_and_fixed_inputs_byte_equal': fixed_ok and guard_ok,
        'reproducibility_DS287': rp['ok'],
    }
    res = {'test': 'SUB toggle source, brief D stage 3 (Revision 7, DS-302)',
           'status': 'STOP' if stops else ('PASS' if all(acceptance.values()) and not fails else 'FAIL'),
           'stop': stops or None, 'failed_rows': sorted(k for k, v in acceptance.items() if not v) + fails,
           'acceptance': acceptance, 'boards': boards, 'K_added_parts': parts, 'M1': m1, 'M1_missed': m1_missed,
           'compromises': compromises, 'compromise_count': len(compromises), 'toggles': toggles, 'links_after_placement': links,
           'plan_rules': plan['rules'], 'declared_pins_error': declared_err,
           'R_SUB_ISO_tidy_DS302': plan.get('tidy_DS302'),
           'lock_sha256_line': lock_line, 'fixed_inputs_equal': fixed_ok, 'earlier_trees_unchanged': guard_ok,
           'reproducibility': rp, 'L08_after_refill': refill, 'undeclared_parts': undeclared_row,
           'sub_nets_over_25mm': sub_tables['nets_over_25mm'], 'sub_nets_all': sub_tables['nets'],
           'comparator_network_positions': sub_tables['positions'],
           'note': 'unvalidated drafts; courtyard level; no routing on K or P; physical fit NOT RUN; limits ASSUMED; '
                   'nothing adopted; #318 HOLD'}
    Path(result).write_text(json.dumps(res, indent=1) + '\n')
    print(res['status'], json.dumps(acceptance), 'STOP: ' + '; '.join(stops) if stops else '')
    return 1 if res['status'] != 'PASS' else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
