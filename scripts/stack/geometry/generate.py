"""Generate design/stack/geometry/stack-candidate.json from the sources.

    python3 scripts/stack/geometry/generate.py [--stdout]

Inputs are the partition, the placement lock, the retained mechanical heights, the
board files and the two planning-parameter files beside the output. Nothing is
copied from the plan page; the page is what check.py and the README reconcile.
"""
import json
import math
import sys

import stackgeom as sg

RAIL_NETS = ('+12V', '-12V', '+5V')


def board_index(ci):
    return {b['board_key']: b for b in ci['partition']['boards']}


def fp_by_ref(ci, key):
    return {f['ref']: f for f in ci['boards'][key]}


def ordered_pins(pin_map):
    return [pin_map[k] for k in sorted(pin_map, key=lambda s: int(s))]


def long_axis_x(rect):
    return (rect[2] - rect[0]) >= (rect[3] - rect[1])


def fill_template(template, signals, rails=()):
    slots = [c for c in template]
    out = []
    sig = list(signals)
    rail = list(rails)
    for c in slots:
        if c == 'S':
            out.append(sig.pop(0) if sig else 'NC')
        elif c == 'G':
            out.append('AGND')
        elif c == 'R':
            out.append(rail.pop(0) if rail else 'NC')
    return out, sig, rail


def p_edge_y(outline, x):
    """Topmost y of the P outline at a given x (sampled at 0.05 mm)."""
    for i in range(0, 6001):
        y = i * 0.05
        if sg.point_in_poly(x, y + 0.025, outline):
            return round(y, 2)
    raise ValueError('x outside outline')


def make_site(board, side, center, replaces, gh_courtyard, axis_x):
    return {'board': board, 'side': side, 'center': [round(center[0], 4), round(center[1], 4)],
            'replaces': replaces, 'replaced_gh_courtyard': gh_courtyard, 'long_axis_x': axis_x}


def partition_land(raw=None):
    """pcb_reference -> land_courtyard_mm of every partition connector (DS-377 (2): the GH headers the FA sync removed)."""
    raw = raw or sg.load_raw()
    return {c['pcb_reference']: c['land_courtyard_mm'] for c in raw['partition']['connectors']}


def build(ci, obstacles=None, gh_land=None):
    params = ci['parameters']
    land = ci['land_pattern']
    part = ci['partition']
    bidx = board_index(ci)
    # tabs reach the P body edge, not the adopted outline that already carries them (DS-363 step 5)
    p_body = params['p_body_outline']['outline']
    retired = set(params['retired_boards'])
    con = {c['id']: c for c in part['connectors']}
    fps = {k: fp_by_ref(ci, k) for k in ci['boards']}
    templates = params['pin_templates']
    positions = params['positions']

    # ---------------------------------------------------------- planes
    adapters = [k for k in ('O1', 'O3', 'O5')]
    adapter_rear = min(bidx[k]['face_z_mm'] - bidx[k]['thickness_mm'] for k in adapters)
    k_face = round(adapter_rear - params['k_plane']['adapter_mated_height_mm'], 4)
    k_rear = round(k_face - bidx['K']['thickness_mm'], 4)
    k_parts = round(k_rear - ci['mechanical']['core_rear_ceiling_mm'], 4)
    sel_tail = round(min(bidx[k]['face_z_mm'] for k in adapters) + ci['mechanical']['selector_body_support_z_mm'][0], 4)
    enclosure = -params['enclosure_inside_depth_mm']
    rule = params['stacker_rule']
    planes = {}
    for key, b in sorted(bidx.items()):
        if key in retired:
            continue
        face = k_face if key == 'K' else round(b['face_z_mm'] + params['plane_shift_mm'].get(key, 0), 4)
        planes[key] = {'face_z_mm': face, 'rear_z_mm': round(face - b['thickness_mm'], 4),
                       'thickness_mm': b['thickness_mm'], 'outline': b['outline'],
                       'plane_source': 'derived: adapter rear face minus adapter mated height' if key == 'K'
                       else ('partition.json face_z_mm shifted by %s mm (parameters plane_shift_mm)' % params['plane_shift_mm'][key]
                             if key in params['plane_shift_mm'] else 'partition.json face_z_mm (unchanged)')}
    gaps = {}
    for front in ('JL', 'JR', 'P', 'O1', 'O3', 'O5'):
        gaps[front + '/K'] = round(planes[front]['rear_z_mm'] - k_face, 4)
    gaps['EL/P'] = round(planes['EL']['rear_z_mm'] - planes['P']['face_z_mm'], 4)
    stack = {
        'K_face_z_mm': k_face, 'K_rear_z_mm': k_rear, 'K_rear_parts_z_mm': k_parts,
        'selector_tail_z_mm': sel_tail, 'selector_tail_to_K_mm': round(sel_tail - k_face, 4),
        'enclosure_inner_rear_z_mm': enclosure, 'rear_part_clearance_mm': round(k_parts - enclosure, 4),
        'mated_heights_mm': gaps,
        'enclosure_depth_cases': [{'inside_depth_mm': dpt, 'inner_rear_z_mm': -dpt,
                                   'rear_part_clearance_mm': round(k_parts + dpt, 4),
                                   'decided': dpt == params['enclosure_inside_depth_mm']}
                                  for dpt in params['enclosure_depth_cases_mm']],
        'stacker_height_by_gap': {g: stacker_height(v, rule) for g, v in sorted(gaps.items()) if g.endswith('/K')},
    }

    # ---------------------------------------------------------- pairs
    pairs = []
    retired_items = {'boards': sorted(retired), 'K_headers': [], 'front_headers': [], 'harnesses': []}

    def gh(key, ref):
        # DS-377 (2): the FA sync removed the GH headers from the synced boards (J900001 and the rest). A header still
        # on the board gives its board courtyard as before; a removed one gives the partition land_courtyard_mm, which
        # equals the recorded board courtyard on all 392 sites of the ruled stack-candidate.json.
        f = fps[key].get(ref)
        if f is not None:
            return f['courtyard']
        if ref not in (gh_land or {}):
            raise KeyError('%s: GH header %s is neither on the board nor in the partition land courtyards' % (key, ref))
        return gh_land[ref]

    def add_pair(pid, family, front, back, n, pins, mated, source_harness, note='', rows=1):
        pairs.append({'id': pid, 'family': family, 'boards': [front['board'], back['board']], 'positions': n, 'rows': rows,
                      'pin_map': pins, 'mated_height_mm': mated, 'source_harness': source_harness,
                      'sites': {'front': front, 'back': back}, 'note': note})

    el_harnesses = []
    jl_p = []
    for h in part['harnesses']:
        boards = h['boards']
        if any(b in retired for b in boards):
            retired_items['harnesses'].append(h['id'])
            for cid in h['header_ids']:
                c = con[cid]
                (retired_items['K_headers'] if c['board'] == 'K' else retired_items['front_headers']).append(c['pcb_reference'])
            continue
        a, b = [con[i] for i in h['header_ids']]
        if boards == ['EL', 'K']:
            el_harnesses.append((h, a, b))
            continue
        if boards == ['JL', 'P']:
            jl_p.append((h, a, b))
            continue
        k_con, f_con = (a, b) if a['board'] == 'K' else (b, a)
        fb = f_con['board']
        family = 'K/O' if fb.startswith('O') else ('K/P' if fb == 'P' else fb + '/K')
        n = positions[family]
        tkey = family
        if family == 'K/O':
            tkey = 'K/O first' if h['id'].endswith('-1') else 'K/O second'
        signals = [x for x in ordered_pins(f_con['pin_map']) if x not in ('AGND', 'NC') + RAIL_NETS]
        pins, left, _ = fill_template(templates[tkey], signals)
        fgh, kgh = gh(fb, f_con['pcb_reference']), gh('K', k_con['pcb_reference'])
        front = make_site(fb, f_con['side'], f_con['center_mm'], f_con['pcb_reference'], fgh, long_axis_x(fgh))
        back = make_site('K', k_con['side'], k_con['center_mm'], k_con['pcb_reference'], kgh, long_axis_x(kgh))
        add_pair(h['id'], tkey, front, back, n, pins, gaps[fb + '/K'], h['id'],
                 'unplaced signals: ' + ', '.join(left) if left else '')

    # JL-to-P nets pass through K at both existing header coordinates
    for i, (h, a, b) in enumerate(sorted(jl_p, key=lambda t: t[0]['id']), 1):
        jl_con, p_con = (a, b) if a['board'] == 'JL' else (b, a)
        tkey = 'JL/P pass-through'
        n = positions[tkey]
        signals = [x for x in ordered_pins(jl_con['pin_map']) if x not in ('AGND', 'NC') + RAIL_NETS]
        pins, _, _ = fill_template(templates[tkey], signals)
        for fcon, fb, pid, gap in ((jl_con, 'JL', 'JL-K-X%d' % i, gaps['JL/K']), (p_con, 'P', 'P-K-X%d' % i, gaps['P/K'])):
            fgh = gh(fb, fcon['pcb_reference'])
            front = make_site(fb, fcon['side'], fcon['center_mm'], fcon['pcb_reference'], fgh, long_axis_x(fgh))
            back = make_site('K', 'F.Cu', fcon['center_mm'], None, None, long_axis_x(fgh))
            add_pair(pid, tkey, front, back, n, list(pins), gap, h['id'],
                     'pass-through: %s carried JL to P through K' % h['id'])

    # EL plugs into a P tab on six 2x4 pairs; P passes the EL nets to K at K's existing sites
    el_rows = params['rows']['EL/P']
    relief = params['el_relief_holes']
    for k, (h, a, b) in enumerate(sorted(el_harnesses, key=lambda t: t[1]['center_mm'][0] if t[1]['board'] == 'EL' else t[2]['center_mm'][0])):
        el_con, k_con = (a, b) if a['board'] == 'EL' else (b, a)
        signals = [x for x in ordered_pins(el_con['pin_map']) if x not in ('AGND', 'NC') + RAIL_NETS]
        egh, kgh = gh('EL', el_con['pcb_reference']), gh('K', k_con['pcb_reference'])
        pins, _, _ = fill_template(templates['EL/P'], signals, params['el_rails'])
        axis = long_axis_x(egh)
        front = make_site('EL', el_con['side'], el_con['center_mm'], el_con['pcb_reference'], egh, axis)
        back = make_site('P', 'F.Cu', el_con['center_mm'], None, None, axis)
        add_pair('EL-P-%s' % h['id'].split('-')[-1], 'EL/P', front, back, positions['EL/P'], pins, gaps['EL/P'],
                 h['id'], 'CLT socket on EL B.Cu, double-row TW-SM stacker on the P tab F.Cu; all three rails per site (DA-01 D3)',
                 rows=el_rows)
        pairs[-1]['relief_holes'] = relief_holes(el_con['center_mm'], positions['EL/P'], el_rows, relief, axis)
        pins2, _, _ = fill_template(templates['P/K for EL'], signals)
        front2 = make_site('P', 'B.Cu', el_con['center_mm'], None, None, long_axis_x(egh))
        back2 = make_site('K', k_con['side'], k_con['center_mm'], k_con['pcb_reference'], kgh, long_axis_x(kgh))
        add_pair('P-K-%s' % h['id'].split('-')[-1], 'P/K for EL', front2, back2, positions['P/K for EL'], pins2,
                 gaps['P/K'], h['id'], 'pass-through: EL nets carried EL to K through P')

    # ---------------------------------------------------------- obstacles
    model = params['obstacle_model']
    if obstacles is None:
        obstacles = sg.stack_obstacles(ci)
    obs_k, obs_p = obstacles['K'], obstacles['P']

    # ---------------------------------------------------------- control tabs and SUB toggles
    sub = params['sub_toggle']
    toggle = next(f for f in sorted(ci['boards'][sub['reuse_board']], key=lambda f: f['ref'])
                  if f['value'] == sub['reuse_value'] and f['angle'] == 0)
    rows = {r['block']: r for r in ci['lock']['octave_rows']}
    selectors = []
    for blk, r in rows.items():
        if blk in retired:
            continue
        f = fps[blk][r['ref']]
        selectors.append({'block': blk, 'ref': r['ref'], 'courtyard': f['courtyard']})
    m = params['tab_edge_margin_mm']
    step = params['window_step_mm']
    pad_g = model['opposite_face_through_hole_pad_growth_mm']
    sub_env = [sg.envelope(land, positions['SUB'], half) for half in ('front', 'K')]
    w_sub = max(e[0] for e in sub_env)
    l_sub = max(e[1] for e in sub_env)
    control_tabs = []
    sub_sites = []
    k_conn_centres = {c['pcb_reference']: c['center_mm'] for c in part['connectors'] if c['board'] == 'K'}
    for blk in sub['retired_selectors']:
        r = rows[blk]
        cx, cy = r['x_mm'], r['y_mm']
        dx, dy = cx - toggle['origin'][0], cy - toggle['origin'][1]
        t_cy = [round(toggle['courtyard'][0] + dx, 4), round(toggle['courtyard'][1] + dy, 4),
                round(toggle['courtyard'][2] + dx, 4), round(toggle['courtyard'][3] + dy, 4)]
        t_pads = [[round(p['bbox'][0] + dx, 4), round(p['bbox'][1] + dy, 4), round(p['bbox'][2] + dx, 4),
                   round(p['bbox'][3] + dy, 4)] for p in toggle['pads']]
        t_pads_g = [sg.grow(p, pad_g) for p in t_pads]
        left = max(s['courtyard'][2] for s in selectors if s['courtyard'][2] <= cx)
        right = min(s['courtyard'][0] for s in selectors if s['courtyard'][0] >= cx)
        p_edge = p_edge_y(p_body, cx)
        tab_x = [round(left + m, 4), round(right - m, 4)]
        ys = sg.frange(cy - 15, cy + 15, step)
        both, p_only, k_only = [], [], []
        k_block = {}
        for y in ys:
            rect = sg.env_rect(cx, y, w_sub, l_sub, True)
            if rect[0] < tab_x[0] + m - 1e-9 or rect[2] > tab_x[1] - m + 1e-9:
                continue
            p_ok = not any(sg.inter(rect, t) for t in t_pads_g) and not obs_p.hits('B', rect)
            kh = obs_k.hits('F', rect)
            if p_ok:
                p_only.append(y)
            if not kh:
                k_only.append(y)
            else:
                k_block[y] = kh
            if p_ok and not kh:
                both.append(y)
        win = sg.runs(both, step)
        above = [w for w in win if w[1] < cy]
        if not above:
            raise ValueError('fit conflict: no SUB pair position above the toggle at %s for a %s x %s mm envelope; '
                             'windows found: %s' % (blk, w_sub, l_sub, win))
        wmin, wmax = above[-1]
        site_y = round(round(((wmin + wmax) / 2) / step) * step, 4)
        tab_top = round(site_y - w_sub / 2 - m, 4)
        below_p = [y for y in p_only if y > cy]
        below_k = [y for y in k_only if y > cy]
        first_p = below_p[0] if below_p else None
        nearest = None
        if first_p is not None and below_k:
            cand = [(abs(a - b), a, b) for a in below_p for b in below_k if abs(a - b) < 3]
            if cand:
                d, a, b = min(cand)
                nearest = {'miss_mm': round(d, 4), 'p_clear_centre_y': a, 'k_free_centre_y': b,
                           'k_blockers_at_p_centre': sorted({ref for ref, _ in k_block.get(a, [])})}
        retired_overlap = []
        for kref in sorted(x for x in retired_items['K_headers'] if x in k_conn_centres):
            kx, ky = k_conn_centres[kref]
            if abs(kx - cx) > sg.OFFSET_TOL_MM:
                continue
            rect = sg.env_rect(cx, ky, w_sub, l_sub, True)
            depth = max([sg.overlap_depth(rect, t) for t in t_pads_g if sg.inter(rect, t)] or [0])
            retired_overlap.append({'retired_K_header': kref, 'centre_y': ky, 'toggle_pad_clearance_overlap_mm': round(depth, 4)})
        tab = [tab_x[0], tab_top, tab_x[1], p_edge]
        control_tabs.append({'id': 'TAB-CONTROL-' + blk, 'block': blk, 'rect': tab, 'board': 'P',
                             'basis': 'x: neighbouring selector courtyards less the edge margin; top: SUB site less half the envelope and the edge margin; bottom: P edge'})
        sub_sites.append({'block': blk, 'uid': r['uid'], 'toggle_centre': [cx, cy], 'toggle_value': sub['reuse_value'], 'toggle_lib': toggle['lib'],
                          'toggle_courtyard': t_cy, 'toggle_pads': t_pads,
                          'corridor_x': [left, right], 'corridor_mm': round(right - left, 4),
                          'toggle_margins_mm': [round(t_cy[0] - left, 4), round(right - t_cy[2], 4)],
                          'window_centre_y': [wmin, wmax], 'window_mm': round(wmax - wmin, 4),
                          'all_windows': win, 'site_centre': [cx, site_y], 'below_toggle': nearest,
                          'retired_header_overlap': retired_overlap})
        pins, _, _ = fill_template(templates['SUB'], ['%s:%s' % (blk, n) for n in sub['select_nets']])
        front = make_site('P', 'B.Cu', [cx, site_y], None, None, True)
        back = make_site('K', 'F.Cu', [cx, site_y], None, None, True)
        add_pair('P-K-SUB-' + blk, 'SUB', front, back, positions['SUB'], pins, gaps['P/K'], None,
                 'new control; pin map is a planning assumption (ST-06)')

    # ---------------------------------------------------------- power posts and power tab
    terms = {t['reference']: t for t in part['load_side_terminals']}
    resite = {m['id']: m for m in params['post_resites']['moves']}
    land_d = params['post_resites']['front_land_diameter_mm']
    posts = []
    moved = []
    for w in part['load_side_wires']:
        ta, tb = [terms[r] for r in w['terminal_refs']]
        kt, ft = (ta, tb) if ta['board'] == 'K' else (tb, ta)
        off = round(((kt['center_mm'][0] - ft['center_mm'][0]) ** 2 + (kt['center_mm'][1] - ft['center_mm'][1]) ** 2) ** 0.5, 4)
        post = {'id': w['id'], 'net': w['net'], 'front_board': ft['board'], 'front_land': ft['center_mm'],
                'front_ref': ft['reference'], 'K_land': kt['center_mm'], 'K_ref': kt['reference'],
                'present_offset_mm': off, 'land_courtyard_mm': ft['maximum_courtyard_mm'],
                'proposed_front_land': ft['center_mm'], 'resolved_by': None}
        if off > sg.OFFSET_TOL_MM:
            post['proposed_front_land'] = kt['center_mm']
            post['resolved_by'] = 'TAB-POWER'
        if w['id'] in resite:
            mv = resite[w['id']]
            post['proposed_front_land'] = list(mv['xy'])
            post['proposed_K_land'] = list(mv['xy'])
            post['resite'] = {'status': mv.get('status', 'ACCEPTED (da-02 rulings)'), 'basis': mv['basis']}
            post['resolved_by'] = mv.get('tab', post['resolved_by'])
        else:
            post['proposed_K_land'] = list(kt['center_mm'])
        if post['resolved_by']:
            moved.append(post)
        posts.append(post)
    tabs = list(control_tabs)
    for tid in sorted({p['resolved_by'] for p in moved}):
        group = [p for p in moved if p['resolved_by'] == tid]
        xs = [p['proposed_front_land'][0] for p in group]
        ys = [p['proposed_front_land'][1] for p in group]
        x0 = round(min(xs) - land_d / 2 - m, 4)
        x1 = round(max(xs) + land_d / 2 + m, 4)
        top = round(min(ys) - land_d / 2 - m, 4)
        tabs.append({'id': tid, 'rect': [x0, top, x1, p_edge_y(p_body, (x0 + x1) / 2)], 'board': 'P',
                     'basis': 'Ø%s mm P lands of %s plus the edge margin, to the P edge (ST-04 items 3 and 6)'
                              % (land_d, ', '.join(p['id'] for p in group))})

    # ---------------------------------------------------------- EL tab
    el_sites = [p for p in pairs if p['family'] == 'EL/P']
    rects = []
    for p in el_sites:
        cx, cy = p['sites']['front']['center']
        # only the halves that sit on P: the stacker on the tab F.Cu and the socket of the P-to-K pass-through on its B.Cu
        for half, fam in (('K', 'EL/P'), ('front', 'P/K for EL')):
            w, l = sg.envelope(land, positions[fam], half, params['rows'].get(fam, 1))
            rects.append(sg.env_rect(cx, cy, w, l, p['sites']['front']['long_axis_x']))
    x0 = round(min(r[0] for r in rects) - m, 4)
    x1 = round(max(r[2] for r in rects) + m, 4)
    top = round(min(r[1] for r in rects) - m, 4)
    el_tab = {'id': 'TAB-EL', 'rect': [x0, top, x1, p_edge_y(p_body, (x0 + x1) / 2)], 'board': 'P',
              'basis': 'the P halves of the six EL sites (2x4 stacker on F.Cu, 1x6 pass-through socket on B.Cu) plus the edge margin, to the P edge'}
    tabs.insert(0, el_tab)
    pass_holes = []
    for s in part['supports']:
        x, y = s['position_mm']
        for t in tabs:
            r = t['rect']
            if r[0] < x < r[2] and r[1] < y < r[3]:
                pass_holes.append({'tab': t['id'], 'support': s['id'], 'board': s['board'], 'position': s['position_mm']})
    for t in tabs:
        t['pass_through_supports'] = [h['support'] for h in pass_holes if h['tab'] == t['id']]
        t['carried_posts'] = [p['id'] for p in posts if p['resolved_by'] == t['id']]

    # ---------------------------------------------------------- declared courtyard-level blockers
    for p in pairs:
        for half_name, half in (('front', 'front'), ('back', 'K')):
            s = p['sites'][half_name]
            e = sg.envelope_info(land, p['positions'], half, p['rows'])
            rect = sg.env_rect(s['center'][0], s['center'][1], e['width_mm'], e['length_mm'], s['long_axis_x'])
            s['envelope'] = rect
            s['envelope_entry'] = '%s %s %s' % (half, e['key'], e['status'])
            skip = {s['replaces']} if s['replaces'] else set()
            s['blockers'] = [list(x) for x in obstacles[s['board']].hits(s['side'][0], rect, skip)]

    retired_items['K_service_apertures'] = len(part['K_service_apertures'])
    retired_items['K_service_aperture_footprints'] = sorted(f['ref'] for f in ci['boards']['K'] if f['ref'].startswith('MH_K-SERVICE'))
    retired_items['K_headers'] = sorted(retired_items['K_headers'])
    retired_items['front_headers'] = sorted(retired_items['front_headers'])
    retired_items['selectors'] = sorted(rows[b]['uid'] for b in sub['retired_selectors'])

    return {
        'schema_version': 1,
        'status': 'GENERATED PLANNING CANDIDATE; courtyard-and-pad level; unvalidated draft; not adopted',
        'stack': stack,
        'planes': planes,
        'pairs': sorted(pairs, key=lambda p: p['id']),
        'posts': posts,
        'tabs': tabs,
        'sub_toggles': sub_sites,
        'selectors_kept': selectors,
        'retired': retired_items,
        'land_pattern': {'status': land['status'], 'envelopes_used': used_envelopes(land, pairs)},
        'fixings': fixing_list(ci, posts),
        'interior_candidate_sites': interior_sites(ci),
        'pilot_pins': pilot_pin_needs(ci, gaps),
        'st08_K_part_moves_at_pass_through_sites': st08_k_moves(pairs),
        'el_pot_passages': pot_passages(ci),
    }


def stacker_height(gap, rule):
    """DA-01 D3: stacker "A" <= gap - socket - clearance, rounded down to the 0.005 in step."""
    step = rule['height_step_mm']
    a = math.floor(round((gap - rule['socket_seated_height_mm'] - rule['body_clearance_mm']) / step, 6)) * step
    return {'gap_mm': gap, 'stacker_A_mm': round(a, 3), 'socket_mm': rule['socket_seated_height_mm'],
            'body_gap_mm': round(gap - a - rule['socket_seated_height_mm'], 3)}


def relief_holes(center, positions, rows, relief, axis_x):
    """One hole per pin of the double-row pattern: column i // rows, row i % rows."""
    per_row = positions // rows
    out = []
    for i in range(positions):
        col, row = i // rows, i % rows
        u = (col - (per_row - 1) / 2) * relief['pitch_mm']
        v = (row - (rows - 1) / 2) * relief['row_pitch_mm']
        x, y = (center[0] + u, center[1] + v) if axis_x else (center[0] + v, center[1] + u)
        out.append({'pin': i + 1, 'center': [round(x, 4), round(y, 4)],
                    'diameter_mm': round(relief['nominal_diameter_mm'] + relief['plus_tolerance_mm'], 4)})
    return out


def used_envelopes(land, pairs):
    out = {}
    for p in pairs:
        for half in ('front', 'K'):
            e = sg.envelope_info(land, p['positions'], half, p['rows'])
            out.setdefault(half, {})[e['key']] = {'width_mm': e['width_mm'], 'length_mm': e['length_mm'],
                                                  'status': e['status'], 'source': e['source']}
    return {h: dict(sorted(v.items())) for h, v in sorted(out.items())}


def fixing_list(ci, posts):
    """Posts (at their K lands), the supports ST-03 keeps as tie posts, the 66-site interior candidate screen
    that ST-03 adopted, and the PROVISIONAL added tie sites of DA-01 D4."""
    fx = ci['parameters']['fixings']
    sup = {s['id']: s for s in ci['partition']['supports']}
    outlines = {b['board_key']: b['outline'] for b in ci['partition']['boards'] if b['board_key'] in ('JL', 'JR', 'P')}

    def board_of(xy):
        hits = [k for k, ol in sorted(outlines.items()) if sg.point_in_poly(xy[0], xy[1], ol)]
        return hits[0] if hits else None
    out = [{'id': p['id'], 'kind': 'post', 'xy': p['proposed_K_land'], 'front_board': p['front_board'], 'declared': True,
            'status': 'partition load-side post' + (' (re-sited)' if 'resite' in p else '')} for p in posts]
    out += [{'id': i, 'kind': 'kept support', 'xy': sup[i]['position_mm'], 'front_board': board_of(sup[i]['position_mm']),
             'declared': True, 'status': fx['kept_support_basis']} for i in fx['kept_support_ids']]
    out += [{'id': t['id'], 'kind': 'declared site', 'xy': t['xy'], 'front_board': board_of(t['xy']), 'declared': True,
             'status': fx['declared_sites_basis']} for t in fx['declared_sites']]
    out += [{'id': t['id'], 'kind': 'tie site', 'xy': t['xy'], 'front_board': board_of(t['xy']), 'declared': False,
             'status': fx['provisional_tie_status']} for t in fx['provisional_tie_sites']]
    return out


def interior_sites(ci):
    """The interior clear sites of the ST-02 screen: candidates for ST-08, not fixings (reviews/da-02.md G4)."""
    return {'rule': sg.INTERIOR_SITE_RULE, 'status': 'clear candidate sites; not fixings until ST-08 declares them',
            'sites': {k: v for k, v in sorted(sg.interior_fastener_sites(ci).items())}}


def pilot_pin_needs(ci, gaps):
    pp = ci['parameters']['pilot_pins']
    return {'status': pp['status'], 'per_board': pp['per_board'], 'min_spacing_mm': pp['min_spacing_mm'],
            'holes_in_K': pp['holes_in_K'], 'radial_play_max_mm': pp['radial_play_max_mm'],
            'land_engaged_before_first_tip_mm': pp['land_engaged_before_first_tip_mm'],
            'min_height_above_front_rear_mm': {b: round(gaps[b + '/K'] + pp['height_allowance_mm'], 3) for b in sorted(pp['per_board'])},
            'height_basis': pp['height_basis']}


def st08_k_moves(pairs):
    """K parts in the way of new pass-through sites on K, by reference (reviews/da-02.md G8, E8)."""
    out = []
    for p in sorted(pairs, key=lambda q: q['id']):
        s = p['sites']['back']
        if s['board'] == 'K' and not s['replaces'] and s['blockers']:
            out.append({'pair': p['id'], 'K_site': s['center'], 'side': s['side'],
                        'K_parts_to_move': sorted({b[0] for b in s['blockers']})})
    return out


def pot_passages(ci):
    d = ci['parameters']['el_pot_passage_diameter_mm']
    holes = {tuple(f['origin']): f['ref'] for f in ci['boards']['EL'] if f['ref'].startswith('MH_EL-PASSAGE')}
    return [{'uid': o['uid'], 'center': o['center_mm'], 'diameter_mm': d,
             'previous_diameter_mm': o['diameter_mm'], 'el_footprint': holes.get(tuple(o['center_mm']))}
            for o in ci['partition']['optical_passages'] if o['kind'] == 'pot']


def generate(root=sg.ROOT):
    raw = sg.load_raw(root)
    boards = sg.load_boards(raw, root)
    ci = sg.canonical_inputs(raw, boards)
    candidate = build(ci, gh_land=partition_land(raw))
    out = {
        'provenance': {
            'generator': 'scripts/stack/geometry/generate.py',
            'regenerate': sg.REGEN_COMMAND,
            'input_sha256': sg.input_hashes(root),
            'board_checkpoint_match': checkpoint_match(raw, root),
        },
        'canonical_input_digest': sg.canonical_digest(ci),
        'canonical_input_scope': 'footprint reference, library, side, origin, angle, courtyard box and pad geometry of every board; the partition, lock, mechanical and parameter fields listed in stackgeom.canonical_inputs. Tracks, vias, zones and nets are excluded',
        'candidate': candidate,
    }
    return out, ci


def checkpoint_match(raw, root):
    res = {}
    for key, b in raw['checkpoint']['boards'].items():
        path = b.get('board')
        if not path:
            continue
        actual = sg.sha256_file(sg.Path(root) / path)
        succ = b.get('metadata_successor', {}).get('successor_board_sha256')
        res[path] = ('checkpoint board_sha256' if actual == b.get('board_sha256') else
                     'checkpoint metadata successor' if actual == succ else 'DIFFERS from checkpoint')
    for key, path in sg.BOARD_FILES.items():
        res.setdefault(path, 'not covered by the checkpoint')
    return res


def render(out):
    """The tracked file text; it depends on the inputs only, never on the commit or the clock."""
    return json.dumps(out, indent=1, sort_keys=False) + '\n'


def main(argv):
    out, _ = generate()
    text = render(out)
    if '--stdout' in argv:
        sys.stdout.write(text)
    else:
        sg.CANDIDATE.write_text(text)
        print('wrote', sg.CANDIDATE.relative_to(sg.ROOT), 'digest', out['canonical_input_digest'][:16])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
