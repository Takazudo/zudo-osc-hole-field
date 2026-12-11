"""Addendum 11 T1: the power posts (TAB-POWER, ST-04 items 4 and 6) and the four sleeves on the cut K.

Screens are those of ST-08 (scripts/stack/fixings/fixings.py: keep-outs of 4.05 mm on K and 3.75 mm on a front board
and EL, the panel-side test of DS-73 with the 3.0 mm head radius against locked panel hardware, the edge rule of
3.80 mm, the 70 mm rule for a clamped sleeve, displaced parts with their nearest free position) and of ST-03
(scripts/stack/mechanics/stack_mechanics_a6.movement_for: K's movement under 5 g at most 1.4 mm and the strain figure
below 593 microstrain, DS-72, on the largest grid that covers the cut K outline, DS-383; the sleeve strain at the 0.55 mm worst case, Calc.strain). Nothing is
re-implemented; this module chooses the sites and records the figures. The mechanics need numpy and scipy
(scripts/pcbgen/numerical-requirements.txt). Courtyard level; paper figures on ASSUMED models; unvalidated drafts.
"""
import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for p in ('scripts/stack/fixings', 'scripts/stack/geometry', 'scripts/stack/mechanics', 'scripts/stack/power_posts'):
    sys.path.insert(0, str(ROOT / p))
import fixings as fx  # noqa: E402
import power_posts as pp  # noqa: E402
import stackgeom as sg  # noqa: E402

AXIS_TOL_MM = 0.05              # TAB-POWER closing rule: both lands on one axis within 0.05 mm
REPLACEMENT_MM = 25.0           # DS-74, DS-88: the re-placement search radius for a part with no free position at 12 mm
AGND3_TARGET_X = 110.0          # ST-04 item 6: AGND3 at the free site nearest x 110 on the y 175 axis
AGND2_XY = (98.5, 175.0)        # ST-04 item 6 as accepted by DS-32 and DS-44
TAB_Y = 175.0                   # TAB-POWER: P lands to y 175, on the K axis (DA-02 review, DS-32)
SITE_GRID_MM = 0.5              # T1 search step for AGND3 (ASSUMED)
MAX_SLEEVES = 4


def r3(v):
    return round(float(v) + 0.0, 3)


class Screens:
    """ST-08's screens on the tracked boards, with its parameters from fixing-sites.json."""

    def __init__(self, root=ROOT):
        self.inp = fx.load_inputs(root)
        stored = json.loads((Path(root) / fx.SITES_JSON.relative_to(fx.ROOT)).read_text())
        self.stored = stored
        self.prm = stored['parameters']
        self.cand = self.inp['cand']
        self.ol = fx.outlines(self.cand)
        self.fcls = fx.footprint_classes(self.inp)
        self.free = fx.FreeSearch(self.fcls, self.ol, self.prm)
        wide = copy.deepcopy(self.prm)
        wide['move_search']['value'] = dict(wide['move_search']['value'], max_mm=REPLACEMENT_MM)
        self.free_wide = fx.FreeSearch(self.fcls, self.ol, wide)
        self.lock = {r['ref'] for r in self.inp['raw']['lock']['placements']}
        self.joints = json.loads((ROOT / fx.JOINTS).read_text())

    def edge(self):
        return fx.val(self.prm['sleeve_outer_diameter_mm']) / 2 + fx.val(self.prm['board_edge_margin_mm'])

    def radius(self, board):
        return fx.radius_on(board, self.prm)

    def free_moves(self, hits, circles_by_board):
        """Displaced movable parts with their free position: ST-04's 12 mm first, then the 25 mm re-placement radius
        of DS-74 and DS-88."""
        out = []
        for h in hits:
            if h['class'] != 'movable' or not (h['in_keepout'] or h['ceramic_0805_or_larger_within_5mm']):
                continue
            f = next(f for f, _ in self.fcls[h['board']] if f['ref'] == h['ref'])
            base = circles_by_board.get(h['board'], [])
            shift, pos = self.free.search(h['board'], f, base)
            how = 'ST-04 search, 12 mm'
            if shift is None:
                shift, pos = self.free_wide.search(h['board'], f, base)
                how = 'DS-74 re-placement radius, 25 mm'
            out.append({'board': h['board'], 'ref': h['ref'], 'lib': h['lib'], 'lock_row': h['ref'] in self.lock,
                        'distance_mm': h['distance_mm'], 'origin': [r3(v) for v in f['origin']],
                        'free_shift_mm': shift, 'free_origin': pos, 'free_search': how if shift is not None else None})
        return sorted(out, key=lambda m: (m['board'], m['ref']))

    def point(self, xy, boards, others, skip_tabs=(), own_refs=(), moves_if_clear=False):
        """Hard findings and displaced parts of one fixing point on `boards`: edge rule, tabs (other than the tab
        that carries it), adapters, selectors, SUB toggles, locked panel hardware (panel-side test) and every other
        hole; movable parts in the keep-out with their free position."""
        findings = []
        edge = self.edge()
        for b in boards:
            o = self.ol[b]
            d = sg.distance_to_outline(xy[0], xy[1], o)
            if not sg.point_in_poly(xy[0], xy[1], o) or d < edge - fx.EPS:
                findings.append('board edge of %s within %.2f mm (%.3f mm)' % (b, edge, d if sg.point_in_poly(xy[0], xy[1], o) else -d))
        front = next((b for b in boards if b in fx.FRONTS), None)
        for w in fx.obstacle_reasons(xy, front, self.ol, self.cand, self.prm, edge=0.0):
            if w.startswith('board edge'):
                continue
            if w.startswith('tab ') and w[4:] in skip_tabs:
                continue
            findings.append(w)
        hits = [h for b in boards for h in fx.keepout_hits(xy, b, self.fcls, self.prm) if h['ref'] not in own_refs]
        panel = []
        for h in hits:
            if h['class'] != 'movable' and h['in_keepout']:
                findings.append('%s %s on %s (courtyard %.2f mm%s)' % (
                    h['class'], h['ref'], h['board'], h['distance_mm'],
                    '' if h.get('rear_face_pad_mm') is None else ', rear pad %.2f mm' % h['rear_face_pad_mm']))
            if h['class'].startswith('panel hardware'):
                panel.append({'board': h['board'], 'ref': h['ref'], 'courtyard_mm': h['panel_face_courtyard_mm'],
                              'rear_pad_mm': h['rear_face_pad_mm'], 'in_keepout': h['in_keepout']})
        circles = {b: [(o['xy'], o['keepout_radius_mm'][b]) for o in others if b in o['keepout_radius_mm']] for b in boards}
        for b in boards:
            circles[b] = circles[b] + [(list(xy), self.radius(b))]
        moves = [] if (moves_if_clear and findings) else self.free_moves(hits, circles)
        edge_d = {b: r3(sg.distance_to_outline(xy[0], xy[1], self.ol[b])) for b in boards}
        return {'findings': sorted(set(findings)), 'edge_distance_mm': edge_d, 'panel_side': panel, 'parts_displaced': moves,
                'no_free_position': [m['ref'] for m in moves if m['free_shift_mm'] is None],
                'lock_rows_displaced': [m['ref'] for m in moves if m['lock_row']]}


# ---------------------------------------------------------------- posts

def post_entry(pid, xy, front_xy, board, scr):
    return {'id': pid, 'xy': list(xy), 'front_xy': list(front_xy), 'boards': ['K', board],
            'keepout_radius_mm': {'K': scr.radius('K'), board: scr.radius(board)}}


def link_clear(gate, xy, board, radius):
    """Link fields, tails and slots (the gate's placed set, re-sited links in place) that the keep-out circle at xy
    meets, on K and on the fixing's front board (`radius(board)`: 4.05 mm on K, 3.75 mm on a front board), with the
    penetration in mm."""
    hits = []
    for key in ('K', board):
        r = radius(key)
        for face in ('F', 'B', 'S'):
            for rect, label in gate.placed_items(key, face):
                dep = sg.circle_rect_depth(xy[0], xy[1], r, rect)
                if dep > 1e-9:
                    hits.append('%s %s %s (%.3f mm)' % (key, face, label, dep))
    return sorted(set(hits))


def posts_plan(scr, gate):
    """One row per power post that T1 re-sites or rules on: TAB-POWER (4), ST-04 item 4 (4), item 6 (2)."""
    cand_posts = {p['id']: p for p in scr.cand['posts']}
    joints = {j['id']: j for j in scr.joints['joints']}
    tabs = {t['id']: t for t in scr.cand['tabs']}
    carried = {pid: t['id'] for t in scr.cand['tabs'] for pid in t.get('carried_posts', [])}
    own = {r for p in scr.cand['posts'] for r in (p['K_ref'], p['front_ref'])}
    rows, site = [], {}
    # fixed posts (unchanged by T1): JL, JR +12V/-12V
    for pid, p in cand_posts.items():
        site[pid] = (tuple(p['K_land']), tuple(p['front_land']), p['front_board'])

    def others_for(pid, sleeves=()):
        out = []
        for q, (k, f, b) in site.items():
            if q != pid:
                out.append(post_entry(q, k, f, b, scr))
        return out + list(sleeves)

    # TAB-POWER: P lands to y 175 on the K axis
    for pid in ('POWER-P-+12V', 'POWER-P--12V', 'POWER-P-+5V', 'POWER-P-AGND1'):
        p = cand_posts[pid]
        new = (float(p['K_land'][0]), TAB_Y)
        site[pid] = (tuple(p['K_land']), new, 'P')
    for pid in ('POWER-P-+12V', 'POWER-P--12V', 'POWER-P-+5V', 'POWER-P-AGND1'):
        p = cand_posts[pid]
        new = site[pid][1]
        scr_p = scr.point(new, ['P'], others_for(pid), skip_tabs=(carried.get(pid),), own_refs=own)
        axis = math.dist(new, p['K_land'])
        rows.append({'id': pid, 'item': 'TAB-POWER', 'ruling': 'DA-02 review (DS-32): P power tab lands at y 175, tab to y 171.0',
                     'current': {'K': p['K_land'], 'P': p['front_land']}, 'new': {'K': p['K_land'], 'P': list(new)},
                     'P_move_mm': r3(math.dist(new, p['front_land'])),
                     'checks': {'lands_on_one_axis_mm': {'value': r3(axis), 'limit': AXIS_TOL_MM, 'passed': axis <= AXIS_TOL_MM},
                                'P_site': dict(scr_p, passed=not scr_p['findings'] and not scr_p['no_free_position']
                                               and not scr_p['lock_rows_displaced']),
                                'link_fields': _links(gate, new, 'P', scr)},
                     'tab': tabs[carried[pid]]['rect'] if pid in carried else None})

    # ST-04 item 4: the JR +0.5 mm shift; its reason is the 3.0 mm panel-side head keep-out at the clip LEDs
    head = fx.val(scr.prm['panel_head_radius_mm'])
    for pid in ('POWER-JR-+5V', 'POWER-JR-AGND1', 'POWER-JR-AGND2', 'POWER-JR-AGND3'):
        p = cand_posts[pid]
        target = tuple(p['K_land'])
        listed = tuple(joints[pid]['K_xy'])
        at_t = scr.point(target, ['JR'], others_for(pid), own_refs=own)
        at_l = scr.point(listed, ['JR'], others_for(pid), own_refs=own)
        near_t = min((h['courtyard_mm'] for h in at_t['panel_side']), default=None)
        near_l = min((h['courtyard_mm'] for h in at_l['panel_side']), default=None)
        reason_holds = near_t is not None and near_t < head - 1e-9
        choose = listed if reason_holds else target
        site[pid] = (choose, choose, 'JR')
        rows.append({'id': pid, 'item': 'ST-04 item 4', 'ruling': 'DS-44 (DA-03 F7): JR lands +0.5 mm in x, so that the 3.0 mm '
                     'panel-side head keep-out clears the locked clip LEDs and jacks',
                     'current': {'K': list(target), 'JR': list(target)}, 'list': list(listed),
                     'reason_test': {'panel_head_radius_mm': head,
                                     'at_target': {'nearest_panel_courtyard_mm': near_t, 'panel_side': at_t['panel_side']},
                                     'at_list': {'nearest_panel_courtyard_mm': near_l, 'panel_side': at_l['panel_side']},
                                     'reason_holds': reason_holds},
                     'new': {'K': list(choose), 'JR': list(choose)},
                     'outcome': ('re-site applies: %.1f' % choose[0]) if reason_holds else
                                're-site withdrawn: at the target x the nearest locked panel courtyard is %.3f mm from the '
                                'land centre, outside the %.1f mm head keep-out' % (near_t, head),
                     'record_correction': None if reason_holds else
                     {'path': fx.JOINTS, 'pointer': 'joints[id=%s] K_xy and front_xy' % pid, 'from': list(listed),
                      'to': list(target), 'how': 'through its generator (scripts/stack/power_posts) in the task that applies '
                                                 'the lands; T1 changes no tracked record'},
                     'checks': {'site': dict(at_t if not reason_holds else at_l,
                                             passed=not (at_t if not reason_holds else at_l)['findings']),
                                'link_fields': _links(gate, choose, 'JR', scr)}})

    # ST-04 item 6: AGND2 to (98.5, 175); AGND3 at the free site nearest x 110 on y 175
    a2 = AGND2_XY
    site['POWER-P-AGND2'] = (a2, a2, 'P')
    s2 = scr.point(a2, ['K', 'P'], others_for('POWER-P-AGND2'), skip_tabs=(carried.get('POWER-P-AGND2'),), own_refs=own)
    a3, s3, tried = None, None, 0
    xs = sorted({r3(AGND3_TARGET_X + k * SITE_GRID_MM) for k in range(-40, 41)}, key=lambda x: (abs(x - AGND3_TARGET_X), x))
    for x in xs:
        tried += 1
        xy = (x, TAB_Y)
        if math.dist(xy, a2) < 2 * scr.radius('K') - 1e-9:
            continue
        site['POWER-P-AGND3'] = (xy, xy, 'P')
        s = scr.point(xy, ['K', 'P'], others_for('POWER-P-AGND3'), skip_tabs=(carried.get('POWER-P-AGND3'),), own_refs=own)
        if not s['findings'] and not s['no_free_position'] and not s['lock_rows_displaced'] and not _links(gate, xy, 'P', scr):
            a3, s3 = xy, s
            break
    if a3 is None:
        site.pop('POWER-P-AGND3', None)
    for pid, xy, s in (('POWER-P-AGND2', a2, s2), ('POWER-P-AGND3', a3, s3)):
        p = cand_posts[pid]
        rows.append({'id': pid, 'item': 'ST-04 item 6', 'ruling': 'DS-32, DS-44: AGND2 and AGND3 on the second tab segment '
                     '(TAB-POWER-AGND, x 94.5 to 114, y 171 to 176)',
                     'current': {'K': p['K_land'], 'P': p['front_land']}, 'list': joints[pid]['K_xy'],
                     'new': None if xy is None else {'K': list(xy), 'P': list(xy)},
                     'search': None if pid == 'POWER-P-AGND2' else
                     {'axis_y': TAB_Y, 'from_x': AGND3_TARGET_X, 'grid_mm': SITE_GRID_MM, 'sites_tried': tried,
                      'spacing_rule': 'keep-out circles on K do not overlap (%.2f mm, ASSUMED)' % (2 * scr.radius('K'))},
                     'move_mm': None if xy is None else {'K': r3(math.dist(xy, p['K_land'])), 'P': r3(math.dist(xy, p['front_land']))},
                     'checks': {'site': None if s is None else dict(s, passed=not s['findings'] and not s['no_free_position']
                                                                    and not s['lock_rows_displaced']),
                                'link_fields': None if xy is None else _links(gate, xy, 'P', scr)},
                     'returns': None if xy is not None else 'R6: no free site on the y 175 axis within 20 mm of x 110'})
    return rows, site


def _links(gate, xy, board, scr):
    if gate is None:
        return None
    return link_clear(gate, xy, board, scr.radius)


def return_figures(site):
    """P main-return and P spreading figures, old (target lands) and new (site plan), against their limits."""
    part = json.loads((ROOT / 'design/partition/partition.json').read_text())
    rb = part['power']['GH_normal_return_bounds']['P'] if 'GH_normal_return_bounds' in part['power'] else None
    jd = pp.load()
    new = copy.deepcopy(jd)
    for j in new['joints']:
        if j['id'] in site and j['front_board'] == 'P':
            k, f, _ = site[j['id']]
            j['K_xy'], j['front_xy'] = list(k), list(f)
    sp_old = max(pp.spreading(new, True).values(), key=lambda r: r['parallel_ohm'])
    sp_new = max(pp.spreading(new, False).values(), key=lambda r: r['parallel_ohm'])
    share = pp.p_share_with_spreading(new)
    neck = pp.v(jd, 'return_plane_ohm')
    hdr = pp.v(jd, 'header_contact_working_limit_A')
    bounds = json.loads((ROOT / 'design/stack/link-electrical/fa-contact-bounds.json').read_text())
    return {
        'P_main_return': {
            'source': 'design/partition/partition.json power (scripts/checks/partition35.py return_bounds): the figure reads '
                      'the harness counts and wire terms of load_distribution, no post or pad position',
            'old': rb, 'new': rb, 'position_dependent': False,
            'worst_single_contact_A': None if rb is None else r3(rb['worst_single_contact_A']), 'limit_A': 0.5,
            'passed': rb is not None and rb['worst_single_contact_A'] <= 0.5},
        'P_spreading': {
            'source': 'scripts/stack/power_posts/power_posts.py spreading() and p_share_with_spreading() on joint-design.json '
                      'with the P AGND posts at the site-plan positions (old: target lands (210, 179) and (227, 179))',
            'old_parallel_mOhm': r3(sp_old['parallel_ohm'] * 1e3), 'new_parallel_mOhm': r3(sp_new['parallel_ohm'] * 1e3),
            'limit_mOhm': r3(neck * 1e3),
            'old_P_share_with_spreading_A': round(share['old'], 4), 'new_P_share_with_spreading_A': round(share['new'], 4),
            'share_limit_A': hdr, 'share_limit_source': 'DA-02 working header-contact limit 1.0 A (DS-32); GH-era joint design, '
                                                         'registered stale under DS-362 (3)',
            'passed': sp_new['parallel_ohm'] <= neck + 1e-12 and share['new'] <= hdr},
        'flat_link_contact_bound': {
            'source': 'design/stack/link-electrical/fa-contact-bounds.json (FA11, step 4c): reads post counts and the post '
                      'length, no post position', 'position_dependent': False,
            'worst': _worst(bounds), 'passed': _worst(bounds)['A'] <= _worst(bounds)['limit_A']},
    }


def _worst(bounds):
    """The largest branch-return contact bound of FA11 (every case, every branch) against its own limit."""
    rows = bounds['branch_return']['rows']
    w = max(rows, key=lambda r: r['worst_contact_A'])
    return {'A': w['worst_contact_A'], 'branch': w['branch'], 'case': w['case'], 'limit_A': w['limit_A']}


# ---------------------------------------------------------------- sleeves

def sleeve_point(scr, sid, xy, front, others, gate, quick=False):
    bs = fx.pierced(list(xy), front, scr.ol)
    s = scr.point(xy, bs, others, moves_if_clear=quick)
    on = {b: sg.point_in_poly(xy[0], xy[1], scr.ol[b]) for b in bs}
    near = fx.nearest_other(list(xy), [(o['id'], o['xy']) for o in others])
    spacing = fx.val(scr.prm['sleeve_min_spacing_mm'])
    s['findings'] += ['%s within %.0f mm (%.2f mm)' % (o['id'], spacing, math.dist(xy, o['xy'])) for o in others
                      if math.dist(xy, o['xy']) < spacing - fx.EPS]
    s['findings'] = sorted(set(s['findings']))
    ics = [m['ref'] for m in s['parts_displaced'] if m['free_shift_mm'] is None and fx.is_ic(m)]
    lf = None if gate is None else sorted(set(sum((link_clear(gate, xy, b, scr.radius) for b in bs if b in ('JL', 'JR', 'P')), [])))
    return {'id': sid, 'xy': list(xy), 'front_board': front, 'boards': bs, 'on_material': on,
            'keepout_radius_mm': {b: scr.radius(b) for b in bs}, 'nearest_other_fixing': near,
            'edge_rule_mm': r3(scr.edge()), 'link_fields': lf, 'ics_without_free_position': ics, **s,
            'st08_passed': all(on.values()) and not s['findings'] and not s['no_free_position'] and not s['lock_rows_displaced']
            and not lf}


def mechanics():
    import stack_mechanics as sm
    import stack_mechanics_a6 as a6
    c = sm.Calc(sm.load())
    return c, a6.A6(c), a6


def covering_step(outline, step_of_record):
    """The largest grid step, at most the grid of record, on which every vertex of `outline` lies on a node line
    (stack_mechanics_a5.Grillage.covers); in 0.001 mm units."""
    x0, y0 = min(v[0] for v in outline), min(v[1] for v in outline)
    g = 0
    for vx, vy in outline:
        for d in (vx - x0, vy - y0):
            g = math.gcd(g, int(round(d * 1000)))
    n = 1
    while g / n / 1000 > step_of_record + 1e-9 or g % n:
        n += 1
    return g / n / 1000


def st03(mech, fixings_xy, sleeves):
    """ST-03 a6 criteria on one fixing set, on a grid that covers the cut K outline (DS-383 (2)): movement under 5 g
    at most 1.4 mm and the strain figure below 593 microstrain (DS-72), and each sleeve's strain at the 0.55 mm worst
    case below 593 microstrain."""
    c, a, a6 = mech
    step = covering_step(a.outline, a.step)
    points = tuple((n, tuple(xy)) for n, xy in a.p['check_points_xy'].items())
    m = a6.movement_for(a.outline, step, tuple(tuple(map(float, p)) for p in fixings_xy), a.bending, False,
                        a.a3.weight_pressure(a.hg), a.a5.t, points, a.post_rows('ruled'))
    if not m['covers']:
        raise ValueError('the %.3f mm grid does not cover the cut K outline' % step)
    err = a.a5.p['sleeve_error_mm']
    rows = []
    for s in sleeves:
        span = s['nearest_other_fixing']['distance_mm']
        e2, e5 = c.strain(err['printer'], span), c.strain(err['worst_case'], span)
        rows.append({'id': s['id'], 'span_mm': span, 'nearest': s['nearest_other_fixing']['id'],
                     'strain_printer_microstrain': round(e2 * 1e6, 1), 'strain_worst_case_microstrain': round(e5 * 1e6, 1),
                     'passed': e5 < a.lim})
    ok_w = m['max']['w'] <= a.p['movement_limit_mm']
    ok_e = m['strain']['eps'] < a.lim
    return {'fixings_xy': [[r3(v) for v in p] for p in fixings_xy], 'grid_mm': step, 'grid_of_record_mm': a.step,
            'grid_rule': 'largest step not above the grid of record on which every cut-K vertex lies (DS-383 (2))',
            'nodes': m['nodes'], 'outline': [list(v) for v in a.outline], 'grid_covers_outline': m['covers'],
            'max_movement_mm': r3(m['max']['w']), 'at': m['max']['at'], 'limit_mm': a.p['movement_limit_mm'],
            'movement_passed': ok_w,
            'points_mm': {k: None if v is None else r3(v) for k, v in m['points'].items()},
            'strain_microstrain': round(m['strain']['eps'] * 1e6, 1), 'strain_at': m['strain']['at'],
            'strain_at_fixing_node': m['strain']['pinned'],
            'strain_limit_microstrain': round(a.lim * 1e6, 1), 'strain_passed': ok_e,
            'largest_snap_mm': r3(max(m['snap_mm'])),
            'sleeves': rows, 'passed': ok_w and ok_e and all(r['passed'] for r in rows)}


# ---------------------------------------------------------------- U8103 inside its own instance region (DS-339)

M1_CAP_MM = 3.0                 # DS-339 C1: bypass capacitor rail pad within 3.0 mm of the IC pad on that net, same face
REGION_GRID_MM = 0.25           # T1 supplement search step for a group translation inside the region (ASSUMED)
BOARD_IDS = {'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'K': 'osc-core', 'P': 'osc-control'}
GROUND_NETS = ('AGND', 'GND', 'DGND')


def pad_nets(board, refs):
    """{ref: {pad number: net}} read from the tracked board file."""
    import re
    t = (ROOT / sg.BOARD_FILES[board]).read_text()
    out = {}
    for ref in refs:
        i = t.index('(property "Reference" "%s"' % ref)
        s0 = t.rfind('(footprint ', 0, i)
        depth, j = 0, s0
        while True:
            ch = t[j]
            depth += ch == '('
            depth -= ch == ')'
            if ch == ')' and depth == 0:
                break
            j += 1
        out[ref] = {m.group(1): m.group(2) for m in re.finditer(r'\(pad "([^"]+)" \w+ \w+.*?\(net (?:\d+ )?"([^"]*)"\)', t[s0:j], re.S)}
    return out


def instance_of(board, ref):
    """(instance, sheet) of `ref`: the region instance named in its schematic sheet file (DS-339 instance regions)."""
    d = json.loads((ROOT / ('design/boards/%s.json' % BOARD_IDS[board])).read_text())
    insts = sorted({r['instance'] for r in d['regions']}, key=len, reverse=True)
    for f in sorted((ROOT / 'boards' / BOARD_IDS[board] / 'sheets').glob('*.kicad_sch')):
        if '"Reference" "%s"' % ref in f.read_text():
            for i in insts:
                if '_%s_%s' % (i, board) in f.name:
                    return i, f.relative_to(ROOT).as_posix()
            return None, f.relative_to(ROOT).as_posix()
    return None, None


def bypass_caps(ref):
    d = json.loads((ROOT / 'design/partition/adopted-placement-pins.json').read_text())
    return sorted({p['ref'] for p in d['pins'] if p.get('bypass_cluster') == ref and p['ref'] != ref})


def m1_figures(fps, nets, ic, caps, offset=(0.0, 0.0)):
    """DS-339 C1 (M1): per cap, the smallest pad-centre distance from its rail pad to the IC pad on that net."""
    out = {}
    uc = [(n, (p['center'][0] + offset[0], p['center'][1] + offset[1])) for p in fps[ic]['pads'] for n in [p['number']] if n]
    for c in caps:
        best = None
        for p in fps[c]['pads']:
            net = nets[c].get(p['number'])
            if not net or net in GROUND_NETS:
                continue
            for n, xy in uc:
                if nets[ic].get(n) == net:
                    d = math.dist((p['center'][0] + offset[0], p['center'][1] + offset[1]), xy)
                    if best is None or d < best[0]:
                        best = (d, net, n)
        out[c] = {'mm': None if best is None else r3(best[0]), 'net': best and best[1], 'ic_pad': best and best[2],
                  'same_face': fps[c]['side'] == fps[ic]['side'],
                  'passed': best is not None and best[0] <= M1_CAP_MM + fx.EPS and fps[c]['side'] == fps[ic]['side']}
    return out


def relocate_in_region(scr, gate, board, ic, circles):
    """The nearest translation of `ic` with its bypass capacitors (one group, so every DS-339 C1 distance is kept)
    on a REGION_GRID_MM grid whose boxes lie inside the IC's own instance region on its face (definition + board
    outline, outline margin of the ST-04 search), clear every other footprint box on those faces, every fixing
    keep-out circle on the board and every placed link item on the board."""
    inst, sheet = instance_of(board, ic)
    caps = bypass_caps(ic)
    fps = {f['ref']: f for f, _ in scr.fcls[board]}
    nets = pad_nets(board, [ic] + caps)
    side = fps[ic]['side']
    d = json.loads((ROOT / ('design/boards/%s.json' % BOARD_IDS[board])).read_text())
    rects = [r['rect'] for r in d['regions'] if r['instance'] == inst and r['side'] == side + '.Cu']
    group = [ic] + caps
    margin = fx.val(scr.prm['move_search'])['outline_margin_mm']
    links_items = [rect for face in (side, 'S') for rect, _ in gate.placed_items(board, face)]
    base = {r: fx.box(fps[r]) for r in group}
    idx = scr.free.index[board]

    def inside_region(bx):
        return any(rc[0] - fx.EPS <= bx[0] and rc[1] - fx.EPS <= bx[1] and bx[2] <= rc[2] + fx.EPS and bx[3] <= rc[3] + fx.EPS
                   for rc in rects)

    def ok(dx, dy):
        for r in group:
            b0 = base[r]
            nb = [b0[0] + dx, b0[1] + dy, b0[2] + dx, b0[3] + dy]
            if not inside_region(nb) or not sg.rect_inside_poly(nb, scr.ol[board], margin):
                return False
            if any(fx.box_dist(nb, c) < rr - fx.EPS for c, rr in circles):
                return False
            for s in fx.faces(fps[r]):
                if any(ref not in group and sg.inter(nb, rect) for rect, ref in idx[s].near(nb)):
                    return False
            if any(sg.inter(nb, rect) for rect in links_items):
                return False
        return True

    x0 = min(rc[0] for rc in rects) - max(b[2] for b in base.values())
    x1 = max(rc[2] for rc in rects) - min(b[0] for b in base.values())
    y0 = min(rc[1] for rc in rects) - max(b[3] for b in base.values())
    y1 = max(rc[3] for rc in rects) - min(b[1] for b in base.values())
    n = int(math.ceil(max(abs(x0), abs(x1), abs(y0), abs(y1)) / REGION_GRID_MM))
    offs = sorted(((math.hypot(i * REGION_GRID_MM, j * REGION_GRID_MM), i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                   if x0 - 1 <= i * REGION_GRID_MM <= x1 + 1 and y0 - 1 <= j * REGION_GRID_MM <= y1 + 1))
    rec = {'ic': ic, 'board': board, 'instance': inst, 'sheet': sheet, 'face': side, 'region_rects': rects,
           'bypass_caps': caps, 'search': 'group translation on a %.2f mm grid (ASSUMED), nearest first' % REGION_GRID_MM,
           'm1_before': m1_figures(fps, nets, ic, caps)}
    for dist, i, j in offs:
        dx, dy = r3(i * REGION_GRID_MM), r3(j * REGION_GRID_MM)
        if ok(dx, dy):
            m1 = m1_figures(fps, nets, ic, caps)
            rec.update({'found': True, 'shift_mm': [dx, dy], 'distance_mm': r3(dist),
                        'new_origins': {r: [r3(fps[r]['origin'][0] + dx), r3(fps[r]['origin'][1] + dy)] for r in group},
                        'm1_after': m1, 'm1_passed': all(v['passed'] for v in m1.values())})
            return rec
    rec.update({'found': False})
    return rec


def moved_screens(scr, board, shift, refs):
    """A copy of the screens with `refs` on `board` translated by `shift` (the T4 move, for the ST-08 rerun)."""
    s2 = copy.copy(scr)
    fcls = dict(scr.fcls)
    rows = []
    for f, c in scr.fcls[board]:
        if f['ref'] in refs:
            f = copy.deepcopy(f)
            dx, dy = shift
            f['origin'] = [r3(f['origin'][0] + dx), r3(f['origin'][1] + dy)]
            if f['courtyard']:
                f['courtyard'] = [r3(f['courtyard'][0] + dx), r3(f['courtyard'][1] + dy), r3(f['courtyard'][2] + dx), r3(f['courtyard'][3] + dy)]
            for p in f['pads']:
                p['center'] = [r3(p['center'][0] + dx), r3(p['center'][1] + dy)]
                b = p['bbox']
                p['bbox'] = [r3(b[0] + dx), r3(b[1] + dy), r3(b[2] + dx), r3(b[3] + dy)]
        rows.append((f, c))
    fcls[board] = rows
    s2.fcls = fcls
    s2.free = fx.FreeSearch(fcls, scr.ol, scr.prm)
    wide = copy.deepcopy(scr.prm)
    wide['move_search']['value'] = dict(wide['move_search']['value'], max_mm=REPLACEMENT_MM)
    s2.free_wide = fx.FreeSearch(fcls, scr.ol, wide)
    return s2


def sleeves_plan(scr, site, gate, mech):
    """DS-383 (2): ST-03 on the cut K with three sleeves (SLV-U2, SLV-L1, SLV-L2) and every post, on a grid that
    covers the cut outline. If it passes, the three-sleeve set is accepted, SLV-U1 is retired and (159, 38) stays the
    reserve. If not, SLV-R1 at (159, 38) with U8103 moved (T4) to a free position inside its own instance region
    (DS-339) with its bypass capacitors within 3.0 mm, and ST-08 and ST-03 rerun on that set. If neither, STOP."""
    posts = [post_entry(q, k, f, b, scr) for q, (k, f, b) in sorted(site.items())]
    ruled = {s['id']: s for s in scr.inp['ruled']['sleeves']}
    reserve = {r['id']: r for r in scr.inp['ruled'].get('reserve', [])}

    def entry(sid, xy, front, sc=scr):
        bs = fx.pierced(list(xy), front, sc.ol)
        return {'id': sid, 'xy': list(xy), 'keepout_radius_mm': {b: sc.radius(b) for b in bs}}

    def run_set(label, members, sc):
        rows = []
        for i, (sid, xy, f) in enumerate(members):
            others = posts + [entry(j, x2, f2, sc) for k, (j, x2, f2) in enumerate(members) if k != i]
            rows.append(sleeve_point(sc, sid, xy, f, others, gate))
        m = st03(mech, [p['xy'] for p in posts] + [r['xy'] for r in rows], rows)
        st08 = all(r['st08_passed'] for r in rows)
        return {'label': label, 'sleeves': rows, 'count': len(rows), 'st08_passed': st08, 'st03': m,
                'passed': len(rows) <= MAX_SLEEVES and st08 and m['passed']}

    fixed = [(i, tuple(ruled[i]['xy']), ruled[i]['front_board']) for i in ('SLV-U2', 'SLV-L1', 'SLV-L2')]
    u1 = ruled['SLV-U1']
    ruled_u1 = sleeve_point(scr, 'SLV-U1', tuple(u1['xy']), u1['front_board'],
                            posts + [entry(i, xy, f) for i, xy, f in fixed], gate)
    out = {'ruled_SLV-U1_on_cut_K': ruled_u1, 'sets': []}
    three = run_set('three sleeves', fixed, scr)
    out['sets'].append(three)
    if three['passed']:
        out.update({'accepted': three['label'],
                    'retired': {'id': 'SLV-U1', 'xy': u1['xy'], 'cause': 'DS-256 cut-out; ST-03 passes on three'},
                    'reserve': {'id': 'SLV-R1', 'xy': reserve['SLV-R1']['xy'], 'status': 'kept as reserve (DS-73, DS-383)'},
                    'returns_for_ruling': None})
        return out
    r1 = reserve['SLV-R1']
    r1m = (r1['id'], tuple(r1['xy']), r1['front_board'])
    as_is = run_set('SLV-R1 with U8103 in place', [r1m] + fixed, scr)
    out['sets'].append(as_is)
    circles = [(p['xy'], p['keepout_radius_mm'][r1['front_board']]) for p in posts if r1['front_board'] in p['keepout_radius_mm']]
    circles += [(list(xy), scr.radius(r1['front_board'])) for _, xy, f in [r1m] + fixed
                if r1['front_board'] in fx.pierced(list(xy), f, scr.ol)]
    reloc = relocate_in_region(scr, gate, r1['front_board'], 'U8103', circles)
    out['U8103_in_own_region'] = reloc
    if reloc['found'] and reloc['m1_passed']:
        s2 = moved_screens(scr, r1['front_board'], reloc['shift_mm'], [reloc['ic']] + reloc['bypass_caps'])
        moved = run_set('SLV-R1 with U8103 moved in T4 (DS-339 region)', [r1m] + fixed, s2)
        out['sets'].append(moved)
        if moved['passed']:
            out.update({'accepted': moved['label'], 'returns_for_ruling': None,
                        'retired': {'id': 'SLV-U1', 'xy': u1['xy'], 'cause': 'DS-256 cut-out; replaced by SLV-R1 (DS-383 (2))'},
                        'T4_move': {'refs': [reloc['ic']] + reloc['bypass_caps'], 'shift_mm': reloc['shift_mm'],
                                    'new_origins': reloc['new_origins']}})
            return out
    out.update({'accepted': None,
                'returns_for_ruling': 'STOP (DS-383 (2)): three sleeves fail ST-03 on the cut K, and SLV-R1 has no '
                                      'passing set with U8103 inside its own instance region; both tables recorded'})
    return out
