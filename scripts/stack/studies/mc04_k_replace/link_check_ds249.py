"""DS-248 step 2: link checks on the K run 2c fixed candidate under the DS-248 (a) rules as corrected by DS-249.
FH12 actuator and latch lip on the cable-entry side (Hirose FH12 catalogue pp. 4 and 17), finger operation only.
Courtyard level on unvalidated drafts; physical fit NOT RUN. Run from the repository root (system python3).
Usage: link_check_ds249.py OUT.json"""
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_check_2c as lc  # noqa: E402

ROOT = lc.ROOT
TAIL_ZONE = 10.0     # DS-249: from the cable-side edge, over the connector's full length (ASSUMED)
SHORT_END = 3.0      # DS-249 goal: no part over 2.0 mm within 3 mm of the short ends on the cable-side half (ASSUMED)
LATCH = 1.0          # DS-88 / DS-249: cable side and short ends (ASSUMED)
LEAD_GAP_FRONT = 0.35  # DS-249: courtyard gap on the solder-lead side of front boards
LEAD_GAP_K = 1.0     # DS-88 margin kept on K's lead side (DS-249 names only the front boards)
MIN_LOOP = 2.0       # DS-248 (a) ASSUMED
MAX_OFFSET = 0.5     # DS-248 (c) ASSUMED tail alignment
GH = re.compile(r'^JST_GH')
# LX same-side FFC drawing A1 total-length tolerance: 15-50 mm +/-1.5, 51-100 mm +/-2.0
TOL = lambda L: 1.5 if L <= 50 else 2.0  # noqa: E731


def obstacles(path, face):
    obs, nets = lc.obstacles(path, face)
    return [o for o in obs if not GH.search(o['package'])], nets


def bands(rect, u, lead_gap):
    """Cable-side edge, long-axis extent and the margin/zone rectangles of one connector (u points to the slot)."""
    x0, y0, x1, y1 = rect
    if u[0]:
        e = x1 if u[0] > 0 else x0
        s = 1 if u[0] > 0 else -1
        zone = [min(e, e + s * TAIL_ZONE), y0, max(e, e + s * TAIL_ZONE), y1]
        margin = [x0 - (lead_gap if s > 0 else LATCH), y0 - LATCH, x1 + (LATCH if s > 0 else lead_gap), y1 + LATCH]
        mid = (x0 + x1) / 2
        half = [mid, y0, x1, y1] if s > 0 else [x0, y0, mid, y1]
        ends = [[half[0], y0 - SHORT_END, half[2], y0], [half[0], y1, half[2], y1 + SHORT_END]]
    else:
        e = y1 if u[1] > 0 else y0
        s = 1 if u[1] > 0 else -1
        zone = [x0, min(e, e + s * TAIL_ZONE), x1, max(e, e + s * TAIL_ZONE)]
        margin = [x0 - LATCH, y0 - (lead_gap if s > 0 else LATCH), x1 + LATCH, y1 + (LATCH if s > 0 else lead_gap)]
        mid = (y0 + y1) / 2
        half = [x0, mid, x1, y1] if s > 0 else [x0, y0, x1, mid]
        ends = [[x0 - SHORT_END, half[1], x0, half[3]], [x1, half[1], x1 + SHORT_END, half[3]]]
    return e, s, zone, margin, ends


def split_zone(zone, u, slot):
    """Hard part of the tail zone (connector edge to the slot's far edge) and the goal part beyond the slot."""
    z = list(zone)
    if u[0] > 0:
        far = slot[2]; return [z[0], z[1], min(far, z[2]), z[3]], [far, z[1], z[2], z[3]] if far < z[2] else None
    if u[0] < 0:
        far = slot[0]; return [max(far, z[0]), z[1], z[2], z[3]], [z[0], z[1], far, z[3]] if far > z[0] else None
    if u[1] > 0:
        far = slot[3]; return [z[0], z[1], z[2], min(far, z[3])], [z[0], far, z[2], z[3]] if far < z[3] else None
    far = slot[1]; return [z[0], max(far, z[1]), z[2], z[3]], [z[0], z[1], z[2], far] if far > z[1] else None


def tag(o):
    return f"{o['ref']} ({o['package']}{', through-hole pad' if o['kind'] != 'courtyard' else ''})"


def end_check(rect, u, obs, slot, front, lead_gap, cut=None):
    e, s, zone, margin, ends = bands(rect, u, lead_gap)
    hard, beyond = split_zone(zone, u, slot)
    body = [o for o in obs if lc.hit(rect, o['rect'])]
    near = [o for o in obs if lc.hit(margin, o['rect']) and not lc.hit(rect, o['rect'])]
    margin_fail = [o for o in near if o['kind'] == 'courtyard' and not o['exempt']]
    trim_margin = [o for o in near if o['kind'] != 'courtyard']
    in_zone = [o for o in obs if lc.hit(hard, o['rect'])]
    if front:   # only through-hole leads trimmed to 1.0 mm or less may stay in the zone on a front board
        zone_fail = [o for o in in_zone if o['kind'] == 'courtyard']
        zone_trim = [o for o in in_zone if o['kind'] != 'courtyard']
    else:       # nothing on K
        zone_fail, zone_trim = in_zone, []
    goal_beyond = [o for o in obs if beyond and lc.hit(beyond, o['rect']) and not o['exempt']]
    goal_ends = [o for o in obs if any(lc.hit(r, o['rect']) for r in ends) and not o['exempt']]
    r = {
        'cable_side_edge': round(e, 3), 'tail_zone': [round(v, 2) for v in zone],
        'body_hits': sorted({tag(o) for o in body}),
        'latch_margin_fails': sorted({tag(o) for o in margin_fail}),
        'latch_margin_exempt': sorted({tag(o) for o in near if o['kind'] == 'courtyard' and o['exempt']}),
        'tail_zone_fails': sorted({tag(o) for o in zone_fail}),
        'leads_to_trim': sorted({o['ref'] for o in trim_margin + zone_trim}),
        'goal_beyond_slot': sorted({tag(o) for o in goal_beyond}),
        'goal_short_ends': sorted({tag(o) for o in goal_ends}),
    }
    if cut is not None and lc.hit(zone, cut):
        r['tail_zone_in_pd20_cut_out'] = True
    r['ok'] = not body and not margin_fail and not zone_fail and not r.get('tail_zone_in_pd20_cut_out')
    return r


# run 2d: LC_K_FILE and LC_RESITE point the check at another K candidate and re-site record (defaults: run 2c fixed)
lc.K_FILE = os.environ.get('LC_K_FILE', lc.K_FILE)
lc.RESITE = os.environ.get('LC_RESITE', lc.RESITE)
CANDIDATE = os.environ.get('LC_CANDIDATE', 'the K run 2c fixed candidate')


def main(out):
    gate = json.loads((ROOT / lc.GATE).read_text())
    resite = json.loads((ROOT / lc.RESITE).read_text())
    planes = json.loads((ROOT / lc.STACK).read_text())['candidate']['planes']
    re_by_id = {l['id']: l for l in resite['links']}
    cut = resite['cut_out']
    k_obs, k_nets = obstacles(lc.K_FILE, 'B.Cu')
    k_front, _ = obstacles(lc.K_FILE, 'F.Cu')
    f_obs, f_nets = {}, {}
    for key, path in lc.FRONT.items():
        f_obs[key], f_nets[key] = obstacles(path, 'B.Cu')
    k_rear = planes['K']['rear_z_mm']
    rows = []
    for l in gate['links']:
        if not l.get('placed'):
            continue
        rs = re_by_id.get(l['id'])
        g = rs['geometry'] if rs else l['geometry']
        cable = rs['cable'] if rs else l['cable']
        length = rs['cable_length_mm'] if rs else l['cable_length_mm']
        fb = l['front_board']
        # a re-sited link may change direction (run 2 L07/L08 turned to +y); the record direction gave them a false 7.15 mm offset
        d = rs.get('direction', l['direction']) if rs else l['direction']
        uf, uk = lc.toward(d, True), lc.toward(d, False)
        sc = ((g['slot'][0] + g['slot'][2]) / 2, (g['slot'][1] + g['slot'][3]) / 2)
        ax = 0 if uf[0] else 1
        a = abs(sc[ax] - lc.opening_edge(g['front_connector'], uf))
        b = abs(sc[ax] - lc.opening_edge(g['K_connector'], uk))
        V = planes[fb]['rear_z_mm'] - k_rear
        needed = 2 * lc.INSERTION + a + b + V + (math.pi - 4) * lc.R
        loop = length - needed
        lat = 1 - ax
        off = abs((g['front_tail'][lat] + g['front_tail'][lat + 2]) / 2 - (g['K_tail'][lat] + g['K_tail'][lat + 2]) / 2)
        circuits = lc.SIZE_CIRCUITS[l['size']]
        cab = {'cable': cable, 'cable_circuits': lc.CABLE_CIRCUITS.get(cable), 'connector_circuits': circuits,
               'cable_matches_connector': lc.CABLE_CIRCUITS.get(cable) == circuits, 'length_mm': length,
               'a_mm': round(a, 3), 'b_mm': round(b, 3), 'vertical_mm': round(V, 3), 'needed_mm': round(needed, 3),
               'loop_mm': round(loop, 3), 'loop_ok': loop >= MIN_LOOP - 1e-6,
               'loop_at_minimum_length_mm': round(loop - TOL(length), 3),
               'tail_offset_mm': round(off, 3), 'offset_ok': off <= MAX_OFFSET + 1e-6,
               'tails_ok': a >= lc.STIFF + lc.R - 1e-6 and b >= lc.STIFF + lc.R - 1e-6}
        fr = end_check(g['front_connector'], uf, f_obs[fb], g['slot'], True, LEAD_GAP_FRONT)
        kr = end_check(g['K_connector'], uk, k_obs, g['slot'], False, LEAD_GAP_K, cut=cut)
        slot_front = sorted({tag(o) for o in k_front if lc.hit(g['slot'], o['rect'])})
        sig = [p for p in l['positions'] if p['kind'] == 'signal']
        miss_k = sorted({p['net'] for p in sig if not lc.on_board(p['net'], k_nets)})
        miss_f = sorted({p['net'] for p in sig if not lc.on_board(p['net'], f_nets[fb])})
        causes = {n: lc.net_cause(n, l['joint'], n in miss_k, n in miss_f, fb) for n in sorted(set(miss_k + miss_f))}
        fails = []
        if not cab['cable_matches_connector']:
            fails.append(f'cable {cable} ({cab["cable_circuits"]} circuits) on a {circuits}-circuit connector')
        if not cab['loop_ok']:
            fails.append(f'loop {loop:.2f} mm under the {MIN_LOOP} mm minimum')
        if not cab['offset_ok']:
            fails.append(f'tails offset {off:.2f} mm (fold needed)')
        if not cab['tails_ok']:
            fails.append('a tail is shorter than stiffened straight + bend radius')
        for name, r in ((fb, fr), ('K', kr)):
            if r['body_hits']:
                fails.append(f'{name} connector body on: ' + ', '.join(r['body_hits']))
            if r['latch_margin_fails']:
                fails.append(f'{name} latch margin: ' + ', '.join(r['latch_margin_fails']))
            if r['tail_zone_fails']:
                fails.append(f'{name} tail zone: ' + ', '.join(r['tail_zone_fails']))
            if r.get('tail_zone_in_pd20_cut_out'):
                fails.append(f'{name} tail zone reaches the PD20 cut-out')
        if slot_front:
            fails.append('K front-face parts over the slot: ' + ', '.join(slot_front))
        if miss_k or miss_f:
            fails.append('nets: ' + '; '.join(sorted({v for v in causes.values()})))
        rows.append({'id': l['id'], 'joint': l['joint'], 'front': fb, 'size': l['size'], 'resited': bool(rs), 'direction': d,
                     'cable': cab, 'front_end': fr, 'K_end': kr, 'K_front_over_slot': slot_front,
                     'nets': {'missing_on_K': miss_k, f'missing_on_{fb}': miss_f, 'causes': causes,
                              'pad_level_pin_check': 'NOT RUN: no FH12 footprint is placed on any board'},
                     'fails': fails, 'goals': {'front_beyond_slot': fr['goal_beyond_slot'], 'front_short_ends': fr['goal_short_ends'],
                                               'K_beyond_slot': kr['goal_beyond_slot'], 'K_short_ends': kr['goal_short_ends']}})
    s = lambda f: [r['id'] for r in rows if f(r)]  # noqa: E731
    by_board = {}
    for r in rows:
        if any(not f.startswith('nets') and not f.startswith('cable') and not f.startswith('loop') and not f.startswith('tails')
               for f in r['fails'] if f.startswith(r['front'])):
            by_board.setdefault(r['front'], []).append(r['id'])
    res = {
        'status': f'DS-248 step 2: LINK CHECK under DS-249 on {CANDIDATE}; courtyard level on unvalidated drafts; no routing; physical fit NOT RUN; open-actuator height NOT ESTABLISHED; nothing adopted',
        'inputs': {'gate': lc.GATE, 'resite': lc.RESITE, 'stack_planes': lc.STACK, 'K': lc.K_FILE, 'front_boards': lc.FRONT},
        'rules': {
            'source': 'Hirose FH12 catalogue (circuit-dev-resources hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf, sha256 9f056f58...) pp. 4 and 17: actuator and latch lip on the cable-entry side, thumb or index finger, no thin tool; owner bundle component-hirose-fh12-0-5sh',
            'body': 'the connector courtyard may not overlap any courtyard or through-hole pad (no exemption)',
            'latch_margin_mm': {'cable_side_and_short_ends': LATCH, 'lead_side_front_boards': LEAD_GAP_FRONT, 'lead_side_K': LEAD_GAP_K,
                                'status': 'ASSUMED (DS-88, DS-249); exempt: chip 0603 and smaller, SOD-123, SOT-23 (ASSUMED lower than the 2.0 mm body, SOURCED p. 4 Note 5); through-hole leads only if trimmed to 1.0 mm or less (listed as leads_to_trim)'},
            'tail_zone_mm': {'value': TAIL_ZONE, 'status': 'ASSUMED (DS-249)', 'reading': 'from the cable-side edge over the full connector length; hard from the edge to the far edge of the slot (nothing on K; only trimmed through-hole leads on front boards); the rest up to 10 mm is the reported goal of no part over 2.0 mm (non-exempt packages listed, heights NOT ESTABLISHED)'},
            'short_end_goal_mm': {'value': SHORT_END, 'status': 'ASSUMED goal (DS-249): non-exempt parts within 3 mm of the short ends on the cable-side half are listed'},
            'finger_band_on_lead_side': 'withdrawn (DS-249); the run 2c finger-band results are void',
            'tool_access': 'none recorded (DS-249)',
            'gh_headers': 'JST GH harness headers dropped on every board (DS-248 a)',
            'cable': {'min_loop_mm': MIN_LOOP, 'max_tail_offset_mm': MAX_OFFSET, 'status': 'ASSUMED (DS-248)',
                      'length_tolerance': 'LX same-side FFC drawing A1: 15-50 mm +/-1.5, 51-100 mm +/-2.0 (loop_at_minimum_length_mm, reported)',
                      'bend_radius_mm': lc.R, 'bend_status': 'planning figure; no bend guidance in the LX drawing or the FH12 catalogue (NOT ESTABLISHED)'},
            'assembly_order': 'front ends latched before K goes on; K ends from the open rear (DS-249, ASSUMED)',
        },
        'summary': {
            'links': len(rows), 'links_failing': len(s(lambda r: r['fails'])), 'links_passing': s(lambda r: not r['fails']),
            'cable_mismatch': s(lambda r: not r['cable']['cable_matches_connector']),
            'loop_under_2mm': s(lambda r: not r['cable']['loop_ok']),
            'tail_offset': s(lambda r: not r['cable']['offset_ok']),
            'front_body': s(lambda r: r['front_end']['body_hits']),
            'front_latch_margin': s(lambda r: r['front_end']['latch_margin_fails']),
            'front_tail_zone': s(lambda r: r['front_end']['tail_zone_fails']),
            'K_body': s(lambda r: r['K_end']['body_hits']),
            'K_latch_margin': s(lambda r: r['K_end']['latch_margin_fails']),
            'K_tail_zone': s(lambda r: r['K_end']['tail_zone_fails']),
            'K_tail_zone_in_cut_out': s(lambda r: r['K_end'].get('tail_zone_in_pd20_cut_out')),
            'K_front_over_slot': s(lambda r: r['K_front_over_slot']),
            'nets': s(lambda r: r['nets']['causes']),
            'front_board_failures_by_board': {k: len(v) for k, v in sorted(by_board.items())},
            'goal_misses': {'front_beyond_slot': len(s(lambda r: r['goals']['front_beyond_slot'])),
                            'front_short_ends': len(s(lambda r: r['goals']['front_short_ends'])),
                            'K_beyond_slot': len(s(lambda r: r['goals']['K_beyond_slot'])),
                            'K_short_ends': len(s(lambda r: r['goals']['K_short_ends']))},
            'physical_fit': 'NOT RUN',
        },
        'links': rows,
    }
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res['summary'], indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
