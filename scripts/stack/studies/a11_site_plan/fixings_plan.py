"""Addendum 11 T1: the power posts (TAB-POWER, ST-04 items 4 and 6) and the four sleeves on the cut K.

Screens are those of ST-08 (scripts/stack/fixings/fixings.py: keep-outs of 4.05 mm on K and 3.75 mm on a front board
and EL, the panel-side test of DS-73 with the 3.0 mm head radius against locked panel hardware, the edge rule of
3.80 mm, the 70 mm rule for a clamped sleeve, displaced parts with their nearest free position) and of ST-03
(scripts/stack/mechanics/stack_mechanics_a6.movement_for: K's movement under 5 g at most 1.4 mm and the strain figure
below 593 microstrain on the 2 mm grid, DS-72; the sleeve strain at the 0.55 mm worst case, Calc.strain). Nothing is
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
SITE_GRID_MM = 0.5              # T1 search step for AGND3 and for the cut-out-corner sleeve site (ASSUMED)
CORNER = (98.0, 118.5)          # the re-entrant corner of the DS-256 cut-out on K
CORNER_RADIUS_MM = 30.0         # T1 search radius around that corner (ASSUMED)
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


def corner_site(scr, others, gate):
    """The nearest site to the cut-out corner on K and JL material that passes every ST-08 screen, on a grid of
    SITE_GRID_MM within CORNER_RADIUS_MM."""
    n = int(round(CORNER_RADIUS_MM / SITE_GRID_MM))
    pts = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            xy = (r3(CORNER[0] + i * SITE_GRID_MM), r3(CORNER[1] + j * SITE_GRID_MM))
            d = math.dist(xy, CORNER)
            if d <= CORNER_RADIUS_MM + 1e-9:
                pts.append((r3(d), xy))
    pts.sort()
    tried = 0
    best = None
    for d, xy in pts:
        if not sg.point_in_poly(xy[0], xy[1], scr.ol['K']) or fx.front_board_at(list(xy), scr.ol) != 'JL':
            continue
        if sg.distance_to_outline(xy[0], xy[1], scr.ol['K']) < scr.edge() - fx.EPS:
            continue
        tried += 1
        rec = sleeve_point(scr, 'SLV-U1-C', xy, 'JL', others, gate, quick=True)
        if rec['st08_passed']:
            return dict(rec, distance_from_corner_mm=d, sites_tried=tried)
        n = len(rec['findings']) + len(rec['no_free_position']) + len(rec['link_fields']) + len(rec['lock_rows_displaced'])
        if best is None or (n, d) < best[0]:
            best = ((n, d), dict(rec, distance_from_corner_mm=d, open_items=n))
    return {'st08_passed': False, 'sites_tried': tried, 'search_radius_mm': CORNER_RADIUS_MM, 'grid_mm': SITE_GRID_MM,
            'best_site': None if best is None else best[1]}


def mechanics():
    import stack_mechanics as sm
    import stack_mechanics_a6 as a6
    c = sm.Calc(sm.load())
    return c, a6.A6(c), a6


def st03(mech, fixings_xy, sleeves):
    """ST-03 a6 criteria on one fixing set: movement under 5 g at most 1.4 mm and the strain figure below 593
    microstrain (DS-72), and each sleeve's strain at the 0.55 mm worst case below 593 microstrain."""
    c, a, a6 = mech
    points = tuple((n, tuple(xy)) for n, xy in a.p['check_points_xy'].items())
    m = a6.movement_for(a.outline, a.step, tuple(tuple(map(float, p)) for p in fixings_xy), a.bending, False,
                        a.a3.weight_pressure(a.hg), a.a5.t, points, a.post_rows('ruled'))
    err = a.a5.p['sleeve_error_mm']
    rows = []
    for s in sleeves:
        span = s['nearest_other_fixing']['distance_mm']
        e2, e5 = c.strain(err['printer'], span), c.strain(err['worst_case'], span)
        rows.append({'id': s['id'], 'span_mm': span, 'nearest': s['nearest_other_fixing']['id'],
                     'strain_printer_microstrain': round(e2 * 1e6, 1), 'strain_worst_case_microstrain': round(e5 * 1e6, 1),
                     'passed': e5 < a.lim})
    ok = m['max']['w'] <= a.p['movement_limit_mm'] and m['strain']['eps'] < a.lim
    return {'fixings_xy': [[r3(v) for v in p] for p in fixings_xy], 'grid_mm': a.step,
            'outline': [list(v) for v in a.outline], 'grid_covers_outline': m['covers'],
            'max_movement_mm': r3(m['max']['w']), 'at': m['max']['at'], 'limit_mm': a.p['movement_limit_mm'],
            'points_mm': {k: None if v is None else r3(v) for k, v in m['points'].items()},
            'strain_microstrain': round(m['strain']['eps'] * 1e6, 1), 'strain_at': m['strain']['at'],
            'strain_limit_microstrain': round(a.lim * 1e6, 1), 'largest_snap_mm': r3(max(m['snap_mm'])),
            'sleeves': rows, 'passed': ok and all(r['passed'] for r in rows)}


def sleeves_plan(scr, site, gate, mech):
    """The candidate sets: the upper-left sleeve at the reserve (159, 38) or at the corner site, with the ruled SLV-U2,
    SLV-L1 and SLV-L2 (or their DS-74 alternatives where a ruled site fails). The accepted set passes ST-08 and ST-03;
    of two passing sets the one with the smaller movement is taken."""
    posts = [post_entry(q, k, f, b, scr) for q, (k, f, b) in sorted(site.items())]
    ruled = {s['id']: s for s in scr.inp['ruled']['sleeves']}
    alts = scr.inp['ruled'].get('alternatives', [])
    reserve = scr.inp['ruled'].get('reserve', [])

    def entry(sid, xy, front):
        bs = fx.pierced(list(xy), front, scr.ol)
        return {'id': sid, 'xy': list(xy), 'keepout_radius_mm': {b: scr.radius(b) for b in bs}}

    fixed = [('SLV-U2', tuple(ruled['SLV-U2']['xy']), ruled['SLV-U2']['front_board']),
             ('SLV-L1', tuple(ruled['SLV-L1']['xy']), ruled['SLV-L1']['front_board']),
             ('SLV-L2', tuple(ruled['SLV-L2']['xy']), ruled['SLV-L2']['front_board'])]
    u1 = ruled['SLV-U1']
    ruled_u1 = sleeve_point(scr, 'SLV-U1', tuple(u1['xy']), u1['front_board'],
                            posts + [entry(i, xy, f) for i, xy, f in fixed], gate)
    options = []
    for r in reserve:
        options.append(('reserve %s' % r['id'], r['id'], tuple(r['xy']), r['front_board']))
    corner = corner_site(scr, posts + [entry(i, xy, f) for i, xy, f in fixed], gate)
    if corner['st08_passed']:
        options.append(('cut-out corner site', 'SLV-U1-C', tuple(corner['xy']), 'JL'))
    sets = []
    for label, uid, uxy, uf in options:
        members = [(uid, uxy, uf)] + fixed
        rows = []
        for i, (sid, xy, f) in enumerate(members):
            others = posts + [entry(j, x2, f2) for k, (j, x2, f2) in enumerate(members) if k != i]
            rec = sleeve_point(scr, sid, xy, f, others, gate)
            if not rec['st08_passed'] and sid in ('SLV-L1', 'SLV-L2'):
                for a in alts:
                    if a['replaces'] == sid:
                        ra = sleeve_point(scr, a['id'], tuple(a['xy']), a['front_board'], others, gate)
                        if ra['st08_passed']:
                            rec = dict(ra, replaces=sid)
                            members[i] = (a['id'], tuple(a['xy']), a['front_board'])
                            break
            rows.append(rec)
        mech_row = st03(mech, [p['xy'] for p in posts] + [r['xy'] for r in rows], rows) if mech else None
        sets.append({'label': label, 'sleeves': rows, 'count': len(rows),
                     'st08_passed': all(r['st08_passed'] for r in rows),
                     'st03': mech_row, 'passed': len(rows) <= MAX_SLEEVES and all(r['st08_passed'] for r in rows)
                     and mech_row is not None and mech_row['passed']})
    passing = [s for s in sets if s['passed']]
    chosen = min(passing, key=lambda s: (s['st03']['max_movement_mm'], s['label'])) if passing else None
    return {'ruled_SLV-U1_on_cut_K': ruled_u1, 'corner_site': corner, 'sets': sets,
            'accepted': None if chosen is None else chosen['label'],
            'returns_for_ruling': None if chosen else 'STOP (DS-381): no candidate set of at most four sleeves meets ST-03 and '
                     'ST-08 on the cut K; the upper-left sleeve has no passing site (reserve and corner search recorded)'}
