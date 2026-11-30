"""Assemble result-run2e.json from the run 2e outputs (driver log, final and fixed candidates, re-site record, link check,
PD20 re-check) and copy the pictures into pictures/run2e/. Also checks the JL link cables that pass over PD20 against
P r3 and B20 at the DS-256 position, and compares the candidate with the run 2d candidate.
Host python with shapely, repository root. Usage: result_run2e.py"""
import json
import os
import shutil
import sys
from pathlib import Path

os.environ['KR_RUN2E'] = '1'
os.environ['KR_RUN2D'] = '1'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
C = ROOT / '.circuit-cache/mc04-k-replace/run2e'
RUN2D = ROOT / '.circuit-cache/mc04-k-replace/run2d'   # the run 2d candidate outputs (6bb0fae8), for the M2 comparison
PIC = 'pictures/run2e'
LINK = C / 'link-check-ds249.json'
OUT = 'result-run2e.json'
STRIP = (98.5, 98.5, 116.5, 119.0)
S = 'scripts/stack/studies/mc04_k_replace'
RUN2D_COMMIT = '6bb0fae8'
FH12_H = 2.0          # FH12 body height, SOURCED (catalogue p. 4 Note 5)
Y0 = 6.5              # DS-256: B20 x 0 at panel y 6.5 (run 2d: -1.5)


def jl(p):
    return json.loads(Path(p).read_text())


def pairs_under(rects, lim=3.0):
    out = []
    for i, (fa, ra) in enumerate(rects):
        for fb, rb in rects[i + 1:]:
            ox = min(ra[2], rb[2]) - max(ra[0], rb[0])
            oy = min(ra[3], rb[3]) - max(ra[1], rb[1])
            if oy > 0 and 0 <= max(rb[0] - ra[2], ra[0] - rb[2]) < lim - 1e-6:
                out.append({'a': fa, 'b': fb, 'gap_mm': round(max(rb[0] - ra[2], ra[0] - rb[2]), 2), 'axis': 'x'})
            elif ox > 0 and 0 <= max(rb[1] - ra[3], ra[1] - rb[3]) < lim - 1e-6:
                out.append({'a': fa, 'b': fb, 'gap_mm': round(max(rb[1] - ra[3], ra[1] - rb[3]), 2), 'axis': 'y'})
    return out


def m2_all(board_dir, meta_path):
    import metrics as M
    a = jl(Path(board_dir) / 'k-after.json')
    meta = jl(meta_path)
    W = {f['ref']: M.world(f) + (f['back'],) for f in a['footprints'] if not f['ref'].startswith('MH_')}
    pads_of = {r: {n: (net, xy) for n, net, xy in w[1]} for r, w in W.items() if w[1]}
    rows = {}
    for amp, pins in meta['inv_pins'].items():
        if amp not in pads_of:
            continue
        for ip in pins:
            net, ixy = pads_of[amp][ip]
            for r, pd in pads_of.items():
                if r == amp:
                    continue
                for n, (pn, xy) in pd.items():
                    if pn == net:
                        d = ((xy[0] - ixy[0]) ** 2 + (xy[1] - ixy[1]) ** 2) ** 0.5
                        same = W[r][2] == W[amp][2]
                        rows[(amp, ip, r, n)] = {'amp': amp, 'pin': ip, 'part': r, 'pad': n, 'distance_mm': round(d, 3),
                                                 'same_face': same, 'met': d <= 5.0 and same}
    return rows


def strip_use():
    from shapely.geometry import box
    import metrics as M
    st = box(*STRIP)
    pd = jl(C / 'fixed/plan-draft.json')
    res_in = [{'face': fc, 'kind': k, 'id': i, 'rect': r, 'area_in_strip_mm2': round(box(*r).intersection(st).area, 1)}
              for fc, lst in pd['reservations'].items() for k, i, r in lst if box(*r).intersects(st)]
    parts = []
    for f in jl(C / 'fixed/board/k-after.json')['footprints']:
        bb, _ = M.world(f)
        if bb and box(*bb).intersects(st):
            parts.append({'ref': f['ref'], 'face': 'B' if f['back'] else 'F'})
    cover = {}
    for fc in 'FB':
        u = None
        for x in res_in:
            if x['face'] == fc:
                g = box(*x['rect']).intersection(st)
                u = g if u is None else u.union(g)
        cover[fc] = round(u.area, 1) if u is not None else 0.0
    return {'rect': list(STRIP), 'area_mm2': round(st.area, 1), 'reservations': res_in, 'reserved_mm2_by_face': cover,
            'parts': parts,
            'reading': ('No band is assigned here: F-upper and B-upper end at y 97.5 and the row-1 bands begin at x 116.5 '
                        '(F-row1/B-row1) or y 119 (F-row1-left/B-row1-left, DS-256). The reservations listed are what the strip carries; '
                        'no band places parts there.')}



def ds97_near(lim=20.0):
    import os
    os.environ.setdefault('KR_RUN2E', '1')
    import k_rows as K
    import metrics as M
    from shapely.geometry import box
    cut = box(*K.CUT)
    a = jl(C / 'fixed/board/k-after.json')
    rows = []
    for f in a['footprints']:
        if f['value'] in K.DS97:
            bb, _ = M.world(f)
            d = box(*bb).distance(cut)
            if d < lim:
                rows.append({'ref': f['ref'], 'value': f['value'], 'face': 'B' if f['back'] else 'F', 'distance_mm': round(d, 2)})
    return sorted(rows, key=lambda r: r['distance_mm'])


def compare(fp, res):  # fp: {pass key: earlier result}
    def pd(r):
        return {'nearest_ds97_package': r['pd20'].get('nearest_ds97_package'), 'nearest_protected_net_pad': r['pd20'].get('nearest_protected_net_pad')}
    def row(r):
        return {'placed': r['placed']['parts'], 'courtyard_overlaps': r['courtyard_overlaps'], 'ics_outside_their_area': r['ics_outside_their_area'],
                'ics_over_their_edge': r['ics_over_their_edge_ds245_4'], 'M1_met': r['M1'].get('met'), 'M2_met': r['M2']['met'],
                'spilled_passives': len(r['spilled_passives']), 'ratsnest_per_rail': r['ratsnest_per_rail'],
                'channels_narrowed': len(r['channels']['narrowed']), 'pairs_under_3mm': r['channels']['pairs_under_3mm'],
                'hand_moves': [x.get('ref') for x in r['hand_moves_ds247']['moved']], 'drc_violation_types': r['drc_native']['violation_types'],
                'unconnected_items': r['drc_native']['unconnected_items'], 'schematic_parity_items': r['drc_native']['schematic_parity_items'],
                'link_check': r['link_check_ds249'], 'cables_over_pd20': r['cables_over_pd20'].get('summary', r['cables_over_pd20']) if isinstance(r['cables_over_pd20'], dict) else r['cables_over_pd20'],
                'pd20': pd(r)}
    return {k: row(v) for k, v in fp.items()} | {'candidate': row(res)}



def main():
    log = jl(C / 'run2c-log.json')
    rs = jl(HERE / 'link-resite-run2e.json')
    study = jl(HERE / 'pd20-rotate-study-run2e.json')
    lk = jl(LINK)
    out = {}
    for tag in ('final', 'fixed'):
        out[tag] = {'s': jl(C / tag / 'summary.json'), 'm': jl(C / tag / 'board/metrics.json'), 'p': jl(C / tag / 'plan-draft.json')}
    f = out['fixed']
    plan = jl(C / 'area-plan-r3.json')
    rects = {'F': [], 'B': []}
    for a in plan['functions']:
        rects[a['face']].append((f"{a['function']} {a['face']}", a['rect']))
    narrow = [x['band'] for x in log['channels_narrowed']]
    band_of = {f"{a['function']} {a['face']}": a.get('band') for a in plan['functions']}
    under = []
    for face in 'FB':
        for x in pairs_under(rects[face]):
            x['inside_reported_narrowed_band'] = band_of[x['a']] in narrow or band_of[x['b']] in narrow
            under.append(x)
    # JL cables over PD20 at the DS-256 position: cable plane at most FH12 body height below JL's rear face (ASSUMED),
    # against the tallest PD20 item under the front connector and front tail
    b = study['b_depth_stack']
    zc = b['planes_z_mm']['JL_rear'] - FH12_H
    over = []
    from shapely.geometry import box
    pd20 = box(*study['a_envelope_and_cut_out']['b20_outline_panel'])
    p_rect = box(*study['a_envelope_and_cut_out']['board_p_panel'])
    import tempfile
    import pd20_rotate_study as st
    from kicad_pcb import read_board
    tmp = Path(tempfile.mkdtemp()) / 'b20.kicad_pcb'
    tmp.write_bytes(st.zshow(st.PIN_MAIN, st.ZFILES['b20']))
    hb = st.heights(json.loads(st.zshow(st.PIN_MAIN, st.ZFILES['b20_bodies'])))
    b20_parts = [(fp.props.get('Reference'), box(*st.turn_rect(st.fp_rect(fp, fp.court), Y0)), hb[fp.props.get('Reference')])
                 for fp in read_board(tmp).footprints if fp.side == 'F.Cu' and fp.court and fp.props.get('Reference') in hb]
    for e in rs['links']:
        g = e['geometry']
        path = box(*g['front_connector']).union(box(*g['front_tail']))
        if not path.intersects(pd20):
            continue
        tops = [('B20 front face', b['planes_z_mm']['b20_front'])]
        if path.intersects(p_rect):
            tops += [('P r3 back face', b['planes_z_mm']['p_back_face']),
                     (f"P r3 tallest back part ({b['p_tallest_back_part']['ref']}, {b['p_tallest_back_part']['height_mm']} mm)", b['p_tallest_back_part']['top_z'])]
        for ref, rr, hh in b20_parts:
            if path.intersects(rr):
                tops.append((f'B20 {ref} ({hh:.2f} mm)', round(b['planes_z_mm']['b20_front'] + hh, 3)))
        hi = max(tops, key=lambda t: t[1])
        over.append({'link': e['id'], 'cable_plane_z_mm': zc, 'highest_pd20_item_under_it': hi[0], 'item_top_z_mm': hi[1],
                     'clearance_mm': round(zc - hi[1], 2),
                     'b20_parts_under': sorted({t[0] for t in tops if t[0].startswith('B20 ') and 'front face' not in t[0]}),
                     'over_board_p': path.intersects(p_rect), 'resited_run2e': e['id'] in rs['run2e']['resited']})
    (HERE / PIC).mkdir(parents=True, exist_ok=True)
    for tag in ('final', 'fixed'):
        for side in ('front', 'rear'):
            shutil.copy(C / tag / f'board/k-candidate-{side}.png', HERE / f'{PIC}/{tag}-k-candidate-{side}.png')
    for fc in ('F', 'B'):
        shutil.copy(C / f'plan-r3.{fc}.png', HERE / f'{PIC}/plan-r3.{fc}.png')
    shutil.copy(C / 'area-plan-r3.json', HERE / 'area-plan-run2e-r3.json')
    shutil.copy(LINK, HERE / 'link-check-run2e-ds249.json')
    hm = jl(C / 'fixed/hand-moves.json')
    sf, mf, pf = f['s'], f['m'], f['p']
    lay = jl(HERE / 'area-plan-run2e-layout.json')
    pd = mf['PD20']
    c = study['c_jl_screws']
    res = {
        'status': ('K CANDIDATE run 2e (DS-256: panel top at y 8 by a study-local override, B20 at y 6.5 to 116.5, cut-out x 4 to 98, '
                   'y 8 to 118.5), unvalidated draft; not adopted; #318 stays HOLD; physical fit NOT RUN'),
        'decisions': ['DS-239', 'DS-245', 'DS-246', 'DS-247', 'DS-248', 'DS-249', 'DS-250', 'DS-251', 'DS-252', 'DS-253', 'DS-254',
                      'DS-255', 'DS-256', 'DS-257'],
        'stop': None,
        'switch': ('KR_RUN2E=1 (k_rows.py, run2c.py; implies KR_RUN2D); off by default, and runs 2 to 2d are unchanged without it. '
                   'The pipeline is run2e.sh'),
        'inputs': {'cut_out': rs['cut_out'], 'outline': rs['outline'], 'resite': f'{S}/link-resite-run2e.json',
                   'layout': f'{S}/area-plan-run2e-layout.json', 'pd20_recheck': f'{S}/pd20-rotate-study-run2e.json',
                   'step1': f'{S}/run2e-step1.json', 'fill_after_resites': f'{S}/run2e-fill-after-resites.json'},
        'panel_override': {'y_range_mm': [8, 298], 'height_mm': 290, 'how': 'study-local (DS-256); placements.lock.json, panel-params.json and partition.json unchanged',
                           'owner_item': 'the title at y 9.2 must move or go (DS-256, art choice)'},
        'replan': {'scope': 'only the bands at the cut-out\'s lower edge: F-row1-left and B-row1-left now start at y 119 (run 2d: 111); every other band as run 2d',
                   'bands': lay['run2e_band_changes'], 'unassigned_strip': list(STRIP)},
        'hand_decisions_carried': {'n1_against_cut_out': lay['run2d_b_upper_order'], 'face_move': lay['hand_face_moves'],
                                   'f_upper_order': lay['run2d_f_upper_order']},
        'fill': {'step1_before_resites': jl(HERE / 'run2e-step1.json').get('fill'), 'after_resites': jl(HERE / 'run2e-fill-after-resites.json')['fill'],
                 'target': 0.96, 'stop_above': 0.97},
        'driver': {'face_moves': log['moves'], 'fill_before_moves': log['fill_before_moves'], 'fill_after_moves': log['fill_after_moves'],
                   'rounds': [{'round': r['round'], 'returncode': r['returncode'],
                               'ics_without_room': [x['ic'] + ' ' + x['function'] + ' ' + x['face'] for x in (r['stop'] or {}).get('ics', [])]} for r in log['rounds']],
                   'channels_narrowed': log['channels_narrowed'], 'result_dir': log['result_dir']},
        'hand_placements': {'U6101': list(pf['hand_fixed']['U6101'][:3]) if 'U6101' in pf.get('hand_fixed', {}) else None},
        'placed': {'parts': sf['parts_posed'], 'unplaced': len(sf['unplaced']), 'unlocked': sf['unlocked'], 'placement_how': pf['placement_how']},
        'courtyard_overlaps': sf['courtyards_overlap'], 'pth_inside_courtyard': sf['pth_inside_courtyard'],
        'ics_outside_their_area': pf['ics_outside_their_area'], 'ics_over_their_edge_ds245_4': pf['edge_overlaps'],
        'M1': {k: v for k, v in mf['C6']['M1'].items() if k != 'unmet'},
        'M2': {'pads': mf['C6']['M2']['pads'], 'met': mf['C6']['M2']['met'], 'unmet_by_class': mf['C6']['M2']['unmet_by_class']},
        'spilled_passives': [x if isinstance(x, str) else x.get('ref') for x in pf['spilled_passives']],
        'ratsnest_per_rail': mf['C7'],
        'channels': {'narrowed': log['channels_narrowed'], 'pairs_under_3mm': len(under),
                     'pairs_under_3mm_outside_reported_narrowed_bands': [x for x in under if not x['inside_reported_narrowed_band']]},
        'hand_moves_ds247': {'rule': hm['rule'], 'moved': [x for x in hm['moves'] if x.get('moved')], 'not_moved': len([x for x in hm['moves'] if not x.get('moved')])},
        'tail_zone_move_ds254': jl(C / 'fixed/tail-zone-move.json'),
        'drc_native': {'kicad': sf['kicad_version'], 'violation_types': sf['drc_violation_types'], 'unconnected_items': sf['drc_unconnected_items'],
                       'schematic_parity_items': sf['drc_schematic_parity_items'], 'note': 'no copper (Ruling 4), so unconnected items are expected'},
        'pd20': pd,
        'pd20_goal': {'goal_mm': pd['goal_mm'], 'every_ds97_package_meets_goal': pd['nearest_ds97_package']['distance_mm'] >= pd['goal_mm'],
                      'every_protected_net_pad_meets_goal': pd['nearest_protected_net_pad']['distance_mm'] >= pd['goal_mm']},
        'ds97_within_20mm_of_cut_out': ds97_near(),
        'pd20_standoff_sites': {'jl_screws_found': c['found'], 'verdict': 'not used (DS-251, DS-262 (4))',
                                'jl_screw_search': c['verdict'], 'panel_standoff_fallback': c['panel_standoff_fallback'],
                                'panel_standoff_fallback_status': c.get('panel_standoff_fallback_status'),
                                'h4_h6_inside_jl_outline': c.get('h4_h6_inside_jl_outline'), 'b20_front_fasteners': c.get('b20_front_fasteners'),
                                'erratum_run2d': c.get('erratum_run2d'),
                                'corner_holes_panel': study['a_envelope_and_cut_out']['corner_holes_panel'],
                                'usb_opening': study['a_envelope_and_cut_out']['receptacle'],
                                'depth_stack': {k: b[k] for k in ('planes_z_mm', 'corner_screw_heads', 'verdict')}},
        'fixings': rs['fixings'],
        # DS-264 (5): PE-J67 stays PROVISIONAL; the J6/J7 positions come only from the B20 positions through the turn
        'power_entry': [dict(e, status=('PROVISIONAL (DS-256, DS-264): 10 x 20 mm ASSUMED, faces the J7 wire entry at panel (90, 87.5) '
                                        'and the candidate J6 at panel (90, 100.5), which is OPEN (DS-263); the 2.05 mm margin of the '
                                        'JL-K-JL-L03 K connector depends on this position'))
                        for e in rs['power_entry']],
        'screw_terminals': study['a_envelope_and_cut_out'].get('screw_terminals'),
        'pd20_fixing_on_K': 'none: PD20 is fixed to the case floor (DS-251)',
        'rail_protection_reserve': pf['rail_protection_reserve'],
        'link_resites_run2e': [{k: e.get(k) for k in ('id', 'direction', 'record_direction', 'front_connector_moved_mm', 'front_connector_moved_from_run2d_mm',
                                                     'cable', 'cable_needed_mm', 'loop_mm', 'members_beyond_class_distance', 'over_pd20', 'candidates_considered')}
                               | {'K_connector': e['geometry']['K_connector'], 'slot': e['geometry']['slot'], 'front_connector': e['geometry']['front_connector'],
                                  'run2d_front_connector': (e.get('run2d') or {}).get('front_connector')}
                               for e in rs['links'] if e['id'] in rs['run2e']['resited']],
        'power_entry_conflicts': rs['run2e'].get('power_entry_conflicts'),
        'cables_over_pd20': over,
        'link_check_ds249': lk['summary'],
        'final_before_hand_moves': {'M1': out['final']['m']['C6']['M1'].get('met'), 'M2_met': out['final']['m']['C6']['M2']['met']},
        'pictures': [f'{S}/{PIC}/fixed-k-candidate-front.png', f'{S}/{PIC}/fixed-k-candidate-rear.png',
                     f'{S}/{PIC}/plan-r3.F.png', f'{S}/{PIC}/plan-r3.B.png', f'{S}/{PIC}/pd20-rotate-study.png'],
        'durable_copies': '/mnt/project-files/osc-k-replace/run2e/',
        'not_run': ['routing', 'ERC', 'connected-copper evidence', 'physical fit', 'JL re-placement for the proposed JL connector sites',
                    'the DS-258 J6 search (zudo-pd)'],
        'assumed': ('5 %, 0.95, 1.5 mm, 15, 10 mm tail zone, 2.0 mm loop, 1.0 mm spacing, the 10 x 20 mm power-entry reserve, the 0.96 fill target, '
                    'the 2.0 mm K edge to the case wall and the cable plane 2.0 mm under JL are ASSUMED'),
    }
    m4a = [x for x in plan['functions'] if x['function'] == 'M4A' and x['face'] == 'F'][0]
    res['m4a_front_area'] = {k: m4a[k] for k in ('rect', 'need_mm2', 'free_mm2', 'free_over_need', 'short_side_mm')} | {
        'ds245_need_plus_5pct_met': m4a['free_over_need'] >= 1.05}
    tz = res['tail_zone_move_ds254']
    res['open_items'] = [{
        'item': 'C1607 decoupled IC not named by the source',
        'finding': ('C1607 (100 nF, -12V/AGND, sheet /OCTAVE_REF/) has no Decouples field in schematic/boards/osc-core.net and decouples_ref '
                    'null in design/reports/io-partition.json; the sheet holds three OPA4197IDR packages on the same -12V pin 11: U1602, U1603 '
                    'and U1604. No link is assumed, so M1 does not count C1607.'),
        'c1607_minus12v_pad_to_pin11_mm': tz.get('pin_distance_mm_after'),
        'needs': 'the decoupled package recorded in the schematic source (Decouples / decouples_ref), then M1 re-run'},
        {'item': 'J6 position pending', 'finding': ('PE-J67 and K are drawn for J6 at its DS-252 position (B20 (94, -4)); the PD20 agent is moving J6 '
                                                    'along the y = -4 edge under DS-258/DS-259, which does not change PE-J67'),
         'needs': 'the J6 position fixed in zudo-pd, then the wire length to PE-J67 recorded'}]
    m2c = m2_all(C / 'fixed/board', C / 'fixed/meta.json')
    m2d = m2_all(RUN2D / 'fixed/board', RUN2D / 'fixed/meta.json')
    lost = [m2c[k] | {'run2d_distance_mm': m2d[k]['distance_mm']} for k in sorted(m2c) if m2c[k]['met'] is False and k in m2d and m2d[k]['met']]
    gained = [m2c[k] | {'run2d_distance_mm': m2d[k]['distance_mm']} for k in sorted(m2c) if m2c[k]['met'] and k in m2d and not m2d[k]['met']]
    res['m2_against_run2d'] = {'candidate_met': sum(v['met'] for v in m2c.values()), 'run2d_met': sum(v['met'] for v in m2d.values()),
                               'pads': len(m2c), 'lost': lost, 'gained': gained,
                               'rule': 'M2: a part pad on an inverting-input net within 5 mm of the amplifier pin, same face'}
    res['m2_worst_ten'] = sorted(m2c.values(), key=lambda v: -v['distance_mm'])[:10]
    res['unassigned_strip'] = strip_use()
    res['reproducibility'] = jl(HERE / 'reproducibility-run2e.json')
    res['checks_c1_to_c8'] = {
        'C1': mf['C1'].get('pass', mf['C1']) if isinstance(mf['C1'], dict) else mf['C1'],
        'C2_courtyards_overlap': len(sf['courtyards_overlap']),
        'C3': {'pass': mf['C3']['pass'], 'hits': len(mf['C3']['hits']), 'independent_hits': len(mf['C3']['independent']['hits'])},
        'C4_parity': mf['C4']['pass'],
        'C5_fixed_inputs': res['reproducibility'].get('c5_fixed_inputs'),
        'C6': {'M1': [mf['C6']['M1']['met'], mf['C6']['M1']['pairs']], 'M2': [mf['C6']['M2']['met'], mf['C6']['M2']['pads']]},
        'C7_ratsnest_signals_mm': mf['C7']['after']['signals_mm'],
        'C8_pd20': mf['PD20'],
        'oracle': sf['kicad_version'], 'pose_verify': sf['pose_verify'],
    }
    if (HERE / 'result-run2f.json').exists():   # DS-262: the re-balance pass that did not replace run 2e
        r2f = jl(HERE / 'result-run2f.json')
        res['compromise_ds262'] = {'run2f_status': r2f['status'], 'failed': r2f['failed'], 'compromise': r2f['compromise'],
                                   'record': f'{S}/result-run2f.json'}
    res['run2d'] = jl(HERE / 'result-run2d.json')
    res['against_run2d'] = compare({'run2d': res.pop('run2d')}, res)
    # DS-266 record corrections (run 2g re-check, finding D): run 2e is history (DS-265)
    res['status_ds265'] = 'history (DS-265): replaced by run 2g (result-run2g.json); not the K candidate'
    res['ics_outside_their_area'] = ['U6101']
    res['ics_outside_their_area_note'] = ('DS-264 (2): hand parts count. U6101 keeps the DS-245 (1) hand pose (278.0, 24.5) inside M4A rear, '
                                          '141.6 mm from N1 rear; the run 2e plan check left hand parts out and gave none')
    fm = res['hand_decisions_carried']['face_move']
    fm['decision'] = fm['decision'].replace('as the hand placements U6101 (DS-245) and U219 (DS-246)',
                                            'beside the hand placement of U6101 (DS-245; re-sited inside N1 rear by DS-264 in run 2g) '
                                            'and the DS-246 hand pose of U219 (retired by DS-264 (4); U219 is tool-placed from run 2g)')
    (HERE / OUT).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res['against_run2d'], indent=1, default=str)[:8000])
    print(json.dumps({k: res[k] for k in ('fill', 'pd20_goal', 'cables_over_pd20', 'm4a_front_area')}, indent=1, default=str)[:5000])
    print(json.dumps(res['m2_against_run2d'], default=str)[:3000])


if __name__ == '__main__':
    main()
