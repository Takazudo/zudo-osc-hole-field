"""Assemble result-run2d.json from the run 2d outputs (driver log, final and fixed candidates, re-site record, link check)
and copy the pictures into pictures/run2d/. Also checks the JL link cables that pass over PD20 against P r3 and B20.
Host python with shapely, repository root, KR_RUN2D=1. Usage: result_run2d.py"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
C = ROOT / '.circuit-cache/mc04-k-replace/run2d'
THIRD = ROOT / '.circuit-cache/mc04-k-replace/run2d-third-noN1'   # the third pass's bulk outputs (65d3a1c3), for the M2 comparison
PIC = 'pictures/run2d'
LINK = C / 'link-check-ds249.json'
OUT = 'result-run2d.json'
STRIP = (98.5, 98.5, 116.5, 111.0)
S = 'scripts/stack/studies/mc04_k_replace'
FIRST_PASS_COMMIT = '01652575'   # the first run 2d (F-upper column H1/M4A/H2 against the cut-out)
FIRST_PASS_KEYS = ('placed', 'courtyard_overlaps', 'ics_outside_their_area', 'ics_over_their_edge_ds245_4', 'M1', 'M2', 'spilled_passives',
                   'ratsnest_per_rail', 'channels', 'hand_moves_ds247', 'drc_native', 'pd20', 'cables_over_pd20', 'link_check_ds249', 'driver')
FH12_H = 2.0          # FH12 body height, SOURCED (catalogue p. 4 Note 5)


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


PASSES = (('first_pass', '01652575', 'H1/M4A/H2 column at x 98.5 against the cut-out, then E1, then E3; B-upper H1/H2/M5B column against the cut-out',
           f'{S}/pictures/run2d/first-pass/'),
          ('second_pass', 'd868e147', 'F-upper E1 against the cut-out, then the H1/M4A/H2 column (weights H1 1.3, M4A 0.85), then E3; '
           'B-upper unchanged', f'{S}/pictures/run2d/second-pass/'),
          ('third_pass', '65d3a1c3', 'second-pass order; F-upper column re-weighted H1 1.13, M4A 1.25; B-upper as before (the N1 reorder STOPped)',
           f'{S}/pictures/run2d/third-pass/'))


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
                        '(F-row1/B-row1) or y 111 (F-row1-left/B-row1-left). The strip carries the re-sited JL-K-JL-L03 link '
                        '(DS-248 step 4, +x 1.0 mm): its slot on both faces, and on the rear its K connector with latch margin, '
                        'its K tail and its connector channel. What the rear reservations leave and the front outside the slot '
                        'stays empty; no part is placed there.')}



def earlier_pass(key, commit, order, pictures):
    import subprocess
    txt = subprocess.run(['git', 'show', f'{commit}:{S}/result-run2d.json'], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    old = json.loads(txt)
    return {'commit': commit, 'order': order, 'pictures': pictures} | {k: old[k] for k in FIRST_PASS_KEYS}


def ds97_near(lim=20.0):
    import os
    os.environ.setdefault('KR_RUN2D', '1')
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
    rs = jl(HERE / 'link-resite-run2d.json')
    study = jl(HERE / 'pd20-rotate-study.json')
    lk = jl(LINK)
    out = {}
    for tag in ('final', 'fixed'):
        s = jl(C / tag / 'summary.json')
        m = jl(C / tag / 'board/metrics.json')
        p = jl(C / tag / 'plan-draft.json')
        P = jl(C / tag / 'poses.json')
        out[tag] = {'s': s, 'm': m, 'p': p, 'P': P}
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
    # JL cables over PD20: cable plane at most FH12 body height below JL's rear face (ASSUMED), against the tallest
    # PD20 item under the front connector and front tail (pd20-rotate-study.json b_depth_stack items)
    b = study['b_depth_stack']
    zc = b['planes_z_mm']['JL_rear'] - FH12_H
    over = []
    from shapely.geometry import box
    pd20 = box(*study['a_envelope_and_cut_out']['b20_outline_panel'])
    p_rect = box(*study['a_envelope_and_cut_out']['board_p_panel'])
    terms = {k: box(*v['courtyard_panel']) for k, v in study['a_envelope_and_cut_out']['screw_terminals_now'].items()}
    # every B20 front-face part, turned into the panel frame, with its model height (zudo-pd via git show at the pin)
    import tempfile
    import pd20_rotate_study as st
    from kicad_pcb import read_board
    tmp = Path(tempfile.mkdtemp()) / 'b20.kicad_pcb'
    tmp.write_bytes(st.zshow(st.PIN_MAIN, st.ZFILES['b20']))
    hb = st.heights(json.loads(st.zshow(st.PIN_MAIN, st.ZFILES['b20_bodies'])))
    y0 = -1.5
    b20_parts = [(fp.props.get('Reference'), box(*st.turn_rect(st.fp_rect(fp, fp.court), y0)), hb[fp.props.get('Reference')])
                 for fp in read_board(tmp).footprints if fp.side == 'F.Cu' and fp.court and fp.props.get('Reference') in hb]
    for e in rs['links']:
        g = e['geometry']
        path = box(*g['front_connector']).union(box(*g['front_tail']))
        if not path.intersects(pd20):
            continue
        tops = [('B20 front face', b['planes_z_mm']['b20_front'])]
        if path.intersects(p_rect):
            tops += [('P r3 back face', b['planes_z_mm']['p_back_face']), ('P r3 tallest back part (C36/C1, 1.3 mm)', b['p_tallest_back_part']['top_z'])]
        for ref, rr, hh in b20_parts:
            if path.intersects(rr):
                tops.append((f'B20 {ref} ({hh:.2f} mm)', round(b['planes_z_mm']['b20_front'] + hh, 3)))
        hi = max(tops, key=lambda t: t[1])
        over.append({'link': e['id'], 'cable_plane_z_mm': zc, 'highest_pd20_item_under_it': hi[0], 'item_top_z_mm': hi[1],
                     'clearance_mm': round(zc - hi[1], 2), 'b20_parts_under': sorted({t[0] for t in tops if t[0].startswith('B20 ') and 'front face' not in t[0]}), 'against_7_8_mm_gap': '7.8 mm is JL rear to P\'s tallest back part; the cable plane takes 2.0 mm of it',
                     'over_board_p': path.intersects(p_rect), 'slot_outside_cut_out': True})
    for tag in ('final', 'fixed'):
        for src, dst in ((C / tag / 'board/k-candidate-front.png', f'{PIC}/{tag}-k-candidate-front.png'),
                         (C / tag / 'board/k-candidate-rear.png', f'{PIC}/{tag}-k-candidate-rear.png')):
            (HERE / dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, HERE / dst)
    for fc in ('F', 'B'):
        shutil.copy(C / f'plan-r3.{fc}.png', HERE / f'{PIC}/plan-r3.{fc}.png')
    shutil.copy(C / 'area-plan-r3.json', HERE / 'area-plan-run2d-r3.json')
    shutil.copy(LINK, HERE / 'link-check-run2d-ds249.json')
    hm = jl(C / 'fixed/hand-moves.json')
    sf, mf, pf = f['s'], f['m'], f['p']
    res = {
        'status': 'CANDIDATE run 2d (DS-250 cut-out, run 2c method), unvalidated draft; not adopted; #318 stays HOLD; physical fit NOT RUN',
        'decisions': ['DS-245', 'DS-246', 'DS-247', 'DS-248', 'DS-249', 'DS-250'],
        'stop': None,
        'switch': 'KR_RUN2D=1 (k_rows.py, run2c.py); without it runs 2, 2b and 2c are unchanged',
        'reproducibility': {'run2c': 'k_rows.py with the run 2c env (KR_RUN2C, KR_MOVE=M5B, KR_OVERLAP, KR_HAND U219/U218) on run2c/area-plan-r3.json: poses.json, plan-draft.json and meta.json byte-identical to run2c/final after the change'},
        'inputs': {'cut_out': rs['cut_out'], 'outline': rs['outline'], 'resite': f'{S}/link-resite-run2d.json',
                   'layout': f'{S}/area-plan-run2d-layout.json', 'study': f'{S}/pd20-rotate-study.json'},
        'replan': {'scope': 'only the four bands that border the cut-out (F-upper, B-upper start at x 98.5; F-row1-left, B-row1-left start at y 111); every other band as run 2; the function rectangles inside all bands are re-cut by the run 2c driver from measured need, as in run 2c',
                   'bands': jl(HERE / 'area-plan-run2d-layout.json')['run2d_band_changes'],
                   'unassigned_strip': [98.5, 98.5, 116.5, 111.0]},
        'driver': {'face_moves': log['moves'], 'fill_before_moves': log['fill_before_moves'], 'fill_after_moves': log['fill_after_moves'],
                   'rounds': [{'round': r['round'], 'returncode': r['returncode'], 'ics_without_room': [x['ic'] + ' ' + x['function'] + ' ' + x['face'] for x in (r['stop'] or {}).get('ics', [])]} for r in log['rounds']],
                   'channels_narrowed': log['channels_narrowed'], 'result_dir': log['result_dir']},
        'hand_placements': [{'ref': 'U6101', 'pose': list(pf['hand_fixed']['U6101'][:3]), 'decision': 'DS-245 (1)', 'note': 'as run 2c'}],
        'hand_placements_not_needed': ['U219', 'U218 (DS-246): the round 3 overlap pass completed without them'],
        'placed': {'parts': sf['parts_posed'], 'unplaced': len(sf['unplaced']), 'locked_kept': 50, 'unlocked': sf['unlocked'],
                   'placement_how': pf['placement_how']},
        'courtyard_overlaps': sf['courtyards_overlap'], 'pth_inside_courtyard': sf['pth_inside_courtyard'],
        'ics_outside_their_area': pf['ics_outside_their_area'], 'ics_over_their_edge_ds245_4': pf['edge_overlaps'],
        'M1': mf['C6']['M1'] if 'unmet' not in mf['C6']['M1'] else {k: v for k, v in mf['C6']['M1'].items() if k != 'unmet'},
        'M2': {'pads': mf['C6']['M2']['pads'], 'met': mf['C6']['M2']['met'], 'unmet_by_class': mf['C6']['M2']['unmet_by_class']},
        'spilled_passives': [x if isinstance(x, str) else x.get('ref') for x in pf['spilled_passives']],
        'ratsnest_per_rail': mf['C7'],
        'channels': {'narrowed': log['channels_narrowed'], 'pairs_under_3mm': len(under),
                     'pairs_under_3mm_outside_reported_narrowed_bands': [x for x in under if not x['inside_reported_narrowed_band']]},
        'hand_moves_ds247': {'rule': hm['rule'], 'moved': [x for x in hm['moves'] if x.get('moved')], 'not_moved': len([x for x in hm['moves'] if not x.get('moved')])},
        'drc_native': {'kicad': sf['kicad_version'], 'violation_types': sf['drc_violation_types'], 'unconnected_items': sf['drc_unconnected_items'],
                       'schematic_parity_items': sf['drc_schematic_parity_items'], 'note': 'no copper (Ruling 4), so unconnected items are expected'},
        'checks': {'C1': {k: v for k, v in mf['C1'].items() if k not in ('dropped_headers', 'dropped_K_SERVICE_holes')} | {'dropped_headers': len(mf['C1']['dropped_headers'])},
                   'C3': {'hits': mf['C3']['hits'], 'in_cut_out': mf['C3']['in_cut_out'], 'k_connector_strip_entries': mf['C3']['k_connector_strip_entries'],
                          'independent_hits': mf['C3']['independent']['hits'], 'pass': mf['C3']['pass']},
                   'C4_parity': {k: v for k, v in mf['C4'].items() if k != 'component_differences'}, 'pose_verify': sf['pose_verify']},
        'pd20': mf['PD20'],
        'fixings': rs['fixings'], 'power_entry': rs['power_entry'], 'power_entry_released': rs['power_entry_released'],
        'pd20_fixing_on_K': rs['pd20_fixing'], 'rail_protection_reserve': pf['rail_protection_reserve'],
        'link_resites': [{k: e[k] for k in ('id', 'direction', 'record_direction', 'front_connector_moved_mm', 'front_connector_shift_along_long_axis_only',
                                            'cable', 'cable_needed_mm', 'loop_mm', 'tail_offset_mm', 'members_beyond_class_distance', 'over_pd20')}
                         | {'K_connector': e['geometry']['K_connector'], 'slot': e['geometry']['slot'], 'front_connector': e['geometry']['front_connector'],
                            'ds248_c': e.get('ds248_c')} for e in rs['links']],
        'link_resite_limits': 'DS-248 (b) shifts (at most 5 mm along the long axis, at most 10 links) apply to front-board re-placement; these six are DS-248 step 4 hand re-sites with JL connector moves proposed only (no JL file written)',
        'cables_over_pd20': over,
        'link_check_ds249': lk['summary'],
        'final_before_hand_moves': {'M1': out['final']['m']['C6']['M1'].get('met'), 'M2_met': out['final']['m']['C6']['M2']['met']},
        'pictures': [f'{S}/{PIC}/fixed-k-candidate-front.png', f'{S}/{PIC}/fixed-k-candidate-rear.png',
                     f'{S}/{PIC}/plan-r3.F.png', f'{S}/{PIC}/plan-r3.B.png'],
        'durable_copies': '/mnt/project-files/osc-k-replace/run2d/',
        'not_run': ['routing', 'ERC', 'connected-copper evidence', 'physical fit', 'JL re-placement for the proposed JL connector sites'],
        'assumed': '5 %, 0.95, 1.5 mm, 15, 10 mm tail zone, 2.0 mm loop, 1.0 mm spacing, the 10 x 20 mm power-entry reserve and the cable plane 2.0 mm under JL are ASSUMED',
    }
    res['f_upper_order'] = jl(HERE / 'area-plan-run2d-layout.json')['run2d_f_upper_order']
    lay = jl(HERE / 'area-plan-run2d-layout.json')
    res['b_upper_order'] = lay['run2d_b_upper_order']
    res['ds97_within_20mm_of_cut_out'] = ds97_near()
    pd = mf['PD20']
    res['pd20_goal'] = {'goal_mm': pd['goal_mm'], 'every_ds97_package_meets_goal': pd['nearest_ds97_package']['distance_mm'] >= pd['goal_mm'],
                        'every_protected_net_pad_meets_goal': pd['nearest_protected_net_pad']['distance_mm'] >= pd['goal_mm']}
    m4a = [f for f in jl(C / 'area-plan-r3.json')['functions'] if f['function'] == 'M4A' and f['face'] == 'F'][0]
    res['m4a_front_area'] = {k: m4a[k] for k in ('rect', 'need_mm2', 'free_mm2', 'free_over_need', 'short_side_mm')} | {
        'ds245_need_plus_5pct_met': m4a['free_over_need'] >= 1.05}
    res['status'] = ('K CANDIDATE run 2d (DS-254: the N1 probe with its two hand decisions recorded in the area plan), unvalidated '
                     'draft; not adopted; #318 stays HOLD; physical fit NOT RUN')
    res['decisions'] = ['DS-239', 'DS-245', 'DS-246', 'DS-247', 'DS-248', 'DS-249', 'DS-250', 'DS-254']
    res['switch'] = ('KR_RUN2D=1 (k_rows.py, run2c.py); off by default, and runs 2, 2b and 2c are unchanged without it. '
                     'KR_RUN2D_LAYOUT=area-plan-run2d-third-layout.json re-runs the third pass. The pipeline is run2d.sh')
    res['hand_decisions_ds254'] = {'n1_against_cut_out': lay['run2d_b_upper_order'], 'face_move': lay['hand_face_moves']}
    res['hand_placements_not_needed'] = ['U219', 'U218 (DS-246): the round 3 overlap pass completed without them']
    res['tail_zone_move_ds254'] = jl(C / 'fixed/tail-zone-move.json')
    res['reproducibility'] = jl(HERE / 'reproducibility-run2d.json')
    tz = res['tail_zone_move_ds254']
    res['open_items'] = [{
        'item': 'C1607 decoupled IC not named by the source',
        'finding': ('C1607 (100 nF, -12V/AGND, sheet /OCTAVE_REF/, role oscillator:C_DEC_PACK_OPA4197IPWR_1_1) has no Decouples field in '
                    'schematic/boards/osc-core.net and decouples_ref null in design/reports/io-partition.json and in the architecture-278 '
                    'inventories; the role names an OPA4197 pack index (1) but no source maps that index to a reference. The sheet holds three '
                    'OPA4197IDR packages on the same -12V rail pin 11: U1602 (reference_generator:A1), U1603 (octave_reference:A1) and '
                    'U1604 (octave_reference:A5). No link is assumed, so M1 does not count C1607.'),
        'c1607_minus12v_pad_to_pin11_mm': tz['pin_distance_mm_after'],
        'within_m1_3mm': {k: v <= 3.0 for k, v in tz['pin_distance_mm_after'].items()},
        'needs': 'the decoupled package recorded in the schematic source (Decouples / decouples_ref), then M1 re-run'}]
    m2c = m2_all(C / 'fixed/board', C / 'fixed/meta.json')
    m2t = m2_all(THIRD / 'fixed/board', THIRD / 'fixed/meta.json')
    lost = [m2c[k] | {'third_pass_distance_mm': m2t[k]['distance_mm']} for k in sorted(m2c) if m2c[k]['met'] is False and k in m2t and m2t[k]['met']]
    gained = [m2c[k] | {'third_pass_distance_mm': m2t[k]['distance_mm']} for k in sorted(m2c) if m2c[k]['met'] and k in m2t and not m2t[k]['met']]
    res['m2_against_third_pass'] = {'candidate_met': sum(v['met'] for v in m2c.values()), 'third_pass_met': sum(v['met'] for v in m2t.values()),
                                    'pads': len(m2c), 'lost': lost, 'gained': gained,
                                    'rule': 'M2: a part pad on an inverting-input net within 5 mm of the amplifier pin, same face'}
    res['m2_worst_ten'] = sorted(m2c.values(), key=lambda v: -v['distance_mm'])[:10]
    res['unassigned_strip'] = strip_use()
    res['checks_c1_to_c8'] = {
        'C1': mf['C1'].get('pass', mf['C1']) if isinstance(mf['C1'], dict) else mf['C1'],
        'C2_courtyards_overlap': len(sf['courtyards_overlap']),
        'C3': {'pass': mf['C3']['pass'], 'hits': len(mf['C3']['hits']), 'independent_hits': len(mf['C3']['independent']['hits'])},
        'C4_parity': mf['C4']['pass'],
        'C5_fixed_inputs': jl(HERE / 'reproducibility-run2d.json').get('c5_fixed_inputs'),
        'C6': {'M1': [mf['C6']['M1']['met'], mf['C6']['M1']['pairs']], 'M2': [mf['C6']['M2']['met'], mf['C6']['M2']['pads']]},
        'C7_ratsnest_signals_mm': mf['C7']['after']['signals_mm'],
        'C8_pd20': mf['PD20'],
        'oracle': sf['kicad_version'], 'pose_verify': sf['pose_verify'],
    }
    res['durable_copies'] = '/mnt/project-files/osc-k-replace/run2d/'
    for key, *rest in PASSES:
        res[key] = earlier_pass(key, *rest)
    res['third_pass_stop'] = jl(HERE / 'stop-run2d-third.json')
    res['against_earlier_passes'] = compare({k: res[k] for k, *_ in PASSES}, res)
    (HERE / OUT).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('placed', 'courtyard_overlaps', 'ics_outside_their_area', 'ics_over_their_edge_ds245_4', 'M1', 'M2', 'spilled_passives', 'drc_native', 'cables_over_pd20')}, indent=1, default=str)[:6000])
    print(json.dumps(res['against_earlier_passes'], indent=1, default=str)[:8000])
    print(json.dumps(res['channels'])[:1500]); print(json.dumps(res['ratsnest_per_rail'])); print(json.dumps(res['checks']['C4_parity']))


if __name__ == '__main__':
    main()
