"""Link checks for the K run 2c candidate (no routing): latch reach and finger access at both FH12 ends, cable length,
bend and twist, the nets of each FH12 position on both boards, and the fit of the re-sited JL connectors on JL.
Courtyard level on unvalidated drafts; physical fit NOT RUN. Run from the repository root (system python3).
Usage: link_check_2c.py OUT.json"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'project/osc-hole-field/instrument-preview'))
from kicad_pcb import read_board, rot  # noqa: E402

GATE = 'design/stack/geometry/links/link-gate.json'
RESITE = 'scripts/stack/studies/mc04_k_replace/link-resite-run2.json'
STACK = 'design/stack/geometry/stack-candidate.json'
K_FILE = '.circuit-cache/mc04-k-replace/run2c/fixed/board/k-candidate.kicad_pcb'
FRONT = {'JL': 'boards/osc-jack-left/osc-jack-left.kicad_pcb', 'JR': 'boards/osc-jack-right/osc-jack-right.kicad_pcb',
         'P': 'boards/osc-control/osc-control-routed-draft.kicad_pcb', 'O1': 'boards/osc-octave-1/osc-octave-1.kicad_pcb',
         'O3': 'boards/osc-octave-3/osc-octave-3.kicad_pcb', 'O5': 'boards/osc-octave-5/osc-octave-5.kicad_pcb'}
OFFSET = (100.0, 50.0)
# cable records: circuits per stock cable (link-gate-options.json sizes, SOURCED st01h item5_cables)
CABLE_CIRCUITS = {'C26618': 40, 'C32128': 26, 'C68390': 14, 'C29534': 8, 'C81339': 8}
SIZE_CIRCUITS = {'FH12-N40': 40, 'FH12-N26': 26, 'FH12-N14': 14, 'FH12-N8': 8}
INSERTION = 4.0          # link-options.json insertion_depth_mm (DERIVED from the stock cable's 4 +/- 1 mm contacts)
STIFF = 4.0              # link-options.json straight_stiffened_outside_mm (DERIVED: stiffener 8 less insertion 4)
R = 2.4                  # link-options.json bend_radius_mm (DERIVED for a custom flex; none SOURCED for the stock cable)
LATCH = 1.0              # link-gate.json parameters.latch_margin_mm (rule of DS-88)
FINGER = 3.0             # ASSUMED: free band for a finger nail or spudger on the actuator side; no figure on record
EXEMPT = re.compile(r'^(R|C|L)0(603|402|201)$|^SOD-123|^SOT-23')


def rect_of(fp, box):
    pts = [rot(x, y, fp.rot) for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))]
    xs = [fp.x + p[0] - OFFSET[0] for p in pts]; ys = [fp.y + p[1] - OFFSET[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def obstacles(path, face):
    """Courtyard rects of footprints on face, plus through-hole pads of every footprint (they reach both faces)."""
    b = read_board(ROOT / path)
    out = []
    for fp in b.footprints:
        ref = fp.props.get('Reference', '')
        name = fp.lib.split(':')[-1]
        if fp.side == face and (fp.court or fp.padbox):
            out.append({'ref': ref, 'package': name, 'rect': rect_of(fp, fp.court or fp.padbox), 'kind': 'courtyard',
                        'exempt': bool(EXEMPT.search(name))})
        for pd in fp.pads:
            if pd.kind == 'thru_hole':
                d = max(pd.w, pd.h, pd.drill) / 2
                px, py = rot(pd.x, pd.y, fp.rot)
                c = (fp.x + px - OFFSET[0], fp.y + py - OFFSET[1])
                if fp.side != face:
                    out.append({'ref': ref, 'package': name, 'rect': [c[0] - d, c[1] - d, c[0] + d, c[1] + d],
                                'kind': 'through-hole pad', 'exempt': False})
    nets = set(re.findall(rb'\(net "([^"]+)"\)', (ROOT / path).read_bytes()))
    return out, {n.decode() for n in nets}


def net_token(net):
    # boards store non-rail nets as hashed tokens (scripts/schgen/project_boards.py net_token)
    return 'X' + hashlib.sha256(net.encode()).hexdigest()[:20].upper()


def on_board(net, nets):
    return net in nets or net_token(net) in nets


def net_cause(net, joint, on_k_missing, on_f_missing, fb):
    if '(planning)' in net:
        return 'planning placeholder in link-gate, not a net of any board'
    if 'via K' in joint and on_k_missing and not on_f_missing:
        return 'JL-P pass-through via K: both front boards carry it, the K candidate carries no pass-through net or track'
    if on_f_missing and not on_k_missing:
        return f'on K but not on {fb}: the link-gate site does not match the current {fb} board'
    return 'absent from the board file(s)'


def hit(r, s):
    return r[0] < s[2] and r[2] > s[0] and r[1] < s[3] and r[3] > s[1]


def grow(r, g):
    return [r[0] - g, r[1] - g, r[2] + g, r[3] + g]


def toward(direction, from_front):
    """Unit vector from a connector toward the slot."""
    d = {'+x': (1, 0), '-x': (-1, 0), '+y': (0, 1), '-y': (0, -1)}[direction]
    return d if from_front else (-d[0], -d[1])


def opening_edge(rect, u):
    """Coordinate of the connector edge facing the slot, along the axis of u."""
    if u[0]:
        return rect[2] if u[0] > 0 else rect[0]
    return rect[3] if u[1] > 0 else rect[1]


def actuator_band(rect, u, width):
    """ASSUMED actuator side: the long side away from the cable opening (back flip)."""
    if u[0] > 0:
        return [rect[0] - width, rect[1], rect[0], rect[3]]
    if u[0] < 0:
        return [rect[2], rect[1], rect[2] + width, rect[3]]
    if u[1] > 0:
        return [rect[0], rect[1] - width, rect[2], rect[1]]
    return [rect[0], rect[3], rect[2], rect[3] + width]


def end_check(rect, u, obs, own_tail, outline_box=None, cut=None):
    near = [o for o in obs if hit(grow(rect, LATCH), o['rect']) and not hit(own_tail, o['rect'])]
    band = actuator_band(rect, u, FINGER)
    band_hits = [o for o in obs if hit(band, o['rect'])]
    res = {'latch_margin_hits': sorted({f"{o['ref']} ({o['package']}{', exempt' if o['exempt'] else ''}{', ' + o['kind'] if o['kind'] != 'courtyard' else ''})" for o in near}),
           'latch_margin_ok': not [o for o in near if not o['exempt']],
           'actuator_band': [round(v, 2) for v in band],
           'finger_band_hits': sorted({f"{o['ref']} ({o['package']})" for o in band_hits}),
           'finger_access_ok': not band_hits}
    if cut is not None and hit(band, cut):
        res['finger_band_in_pd20_cut_out'] = True
        res['finger_access_ok'] = False
    return res


def main(out):
    gate = json.loads((ROOT / GATE).read_text())
    resite = json.loads((ROOT / RESITE).read_text())
    planes = json.loads((ROOT / STACK).read_text())['candidate']['planes']
    re_by_id = {l['id']: l for l in resite['links']}
    cut = resite['cut_out']
    k_obs, k_nets = obstacles(K_FILE, 'B.Cu')       # K connectors sit on K's rear face (link-gate ST-07 keep-outs)
    f_obs, f_nets = {}, {}
    for key, path in FRONT.items():
        f_obs[key], f_nets[key] = obstacles(path, 'B.Cu')   # front connectors on the front boards' rear faces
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
        uf, uk = toward(l['direction'], True), toward(l['direction'], False)
        sc = ((g['slot'][0] + g['slot'][2]) / 2, (g['slot'][1] + g['slot'][3]) / 2)
        ax = 0 if uf[0] else 1
        a = abs(sc[ax] - opening_edge(g['front_connector'], uf))
        b = abs(sc[ax] - opening_edge(g['K_connector'], uk))
        V = planes[fb]['rear_z_mm'] - k_rear
        needed = 2 * INSERTION + a + b + V + (math.pi - 4) * R
        loop = length - needed
        lat = 1 - ax
        lat_f = (g['front_tail'][lat] + g['front_tail'][lat + 2]) / 2
        lat_k = (g['K_tail'][lat] + g['K_tail'][lat + 2]) / 2
        circuits = SIZE_CIRCUITS[l['size']]
        cable_ok = CABLE_CIRCUITS.get(cable) == circuits
        cable_row = {
            'cable': cable, 'cable_circuits': CABLE_CIRCUITS.get(cable), 'connector_circuits': circuits,
            'cable_matches_connector': cable_ok, 'length_mm': length, 'a_mm': round(a, 3), 'b_mm': round(b, 3),
            'vertical_mm': round(V, 3), 'needed_mm': round(needed, 3), 'loop_mm': round(loop, 3),
            'needed_on_record_mm': rs['cable_needed_mm'] if rs else l['cable_needed_mm'],
            'length_ok': loop >= 0,
            'bend_radius_mm': R, 'bends': 2, 'bend_room_ok': V >= 2 * R,
            'stiffened_straight_ok': a >= STIFF + R - 1e-6 and b >= STIFF + R - 1e-6,
            'twist_deg': 0, 'lateral_offset_mm': round(abs(lat_f - lat_k), 3), 'twist_ok': abs(lat_f - lat_k) <= 0.25,
        }
        fr = end_check(g['front_connector'], uf, f_obs[fb], g['front_tail'])
        kr = end_check(g['K_connector'], uk, k_obs, g['K_tail'], cut=cut)
        sig = [p for p in l['positions'] if p['kind'] == 'signal']
        grounds = [p for p in l['positions'] if p['kind'] == 'ground']
        miss_k = sorted({p['net'] for p in sig if not on_board(p['net'], k_nets)})
        miss_f = sorted({p['net'] for p in sig if not on_board(p['net'], f_nets[fb])})
        nets = {'pad_level_pin_check': 'NOT RUN: no FH12 footprint is placed on K or on any front board yet',
                'signals': len(sig), 'grounds': len(grounds), 'missing_on_K': miss_k, f'missing_on_{fb}': miss_f,
                'ground_net_on_both': 'AGND' in k_nets and 'AGND' in f_nets[fb], 'ok': not miss_k and not miss_f}
        fails = []
        if not cable_ok:
            fails.append(f'cable {cable} has {CABLE_CIRCUITS.get(cable)} circuits for a {circuits}-circuit connector')
        if not cable_row['length_ok']:
            fails.append(f'cable short by {-loop:.2f} mm')
        if not cable_row['stiffened_straight_ok']:
            fails.append('a tail is shorter than the stiffened straight plus the bend radius')
        if not cable_row['twist_ok']:
            fails.append(f'tails offset sideways by {cable_row["lateral_offset_mm"]} mm (needs a fold or a twist)')
        if not fr['latch_margin_ok']:
            fails.append(f'{fb} latch margin: ' + ', '.join(h for h in fr['latch_margin_hits'] if 'exempt' not in h))
        if not kr['latch_margin_ok']:
            fails.append('K latch margin: ' + ', '.join(h for h in kr['latch_margin_hits'] if 'exempt' not in h))
        if not fr['finger_access_ok']:
            fails.append(f'{fb} finger band: ' + ', '.join(fr['finger_band_hits']))
        if not kr['finger_access_ok']:
            fails.append('K finger band: ' + (', '.join(kr['finger_band_hits']) or 'in the PD20 cut-out'))
        if miss_k or miss_f:
            nets['causes'] = {n: net_cause(n, l['joint'], n in miss_k, n in miss_f, fb) for n in sorted(set(miss_k + miss_f))}
            if miss_k:
                fails.append('nets missing on K: ' + ', '.join(miss_k))
            if miss_f:
                fails.append(f'nets missing on {fb}: ' + ', '.join(miss_f))
        rows.append({'id': l['id'], 'joint': l['joint'], 'front': fb, 'size': l['size'], 'resited': bool(rs),
                     'cable': cable_row, 'latch_front': fr, 'latch_K': kr, 'nets': nets, 'fails': fails})
    # (4) re-sited JL connectors on JL
    jl = []
    for rs in resite['links']:
        if not rs['id'].startswith('JL-K-JL'):
            continue
        g = rs['geometry']
        zone = [min(g['front_connector'][0], g['front_tail'][0]), min(g['front_connector'][1], g['front_tail'][1]),
                max(g['front_connector'][2], g['front_tail'][2]), max(g['front_connector'][3], g['front_tail'][3])]
        hits = [o for o in f_obs['JL'] if hit(grow(g['front_connector'], LATCH), o['rect']) or hit(g['front_tail'], o['rect'])]
        names = sorted({f"{o['ref']} ({o['package']}{', ' + o['kind'] if o['kind'] != 'courtyard' else ''})" for o in hits})
        th = sorted({o['ref'] for o in hits if o['kind'] == 'through-hole pad'})
        smd = sorted({o['ref'] for o in hits if o['kind'] == 'courtyard'})
        edit = ('none' if not hits else
                (f'move or re-place {len(smd)} rear-face part(s) out of the connector field, tail and 1 mm latch margin'
                 + (f'; {len(th)} through-hole part(s) ({", ".join(th)}) reach the rear face and cannot be moved there: '
                    'the connector must move off their pins' if th else '')))
        jl.append({'id': rs['id'], 'JL_connector_moved_mm': rs.get('front_connector_moved_mm'), 'front_connector': g['front_connector'],
                   'zone': [round(v, 2) for v in zone], 'fits': not hits, 'hits': names, 'smd_parts': smd,
                   'through_hole_parts': th, 'JL_edit_needed': edit})
    fails = [r for r in rows if r['fails']]
    res = {
        'status': 'LINK CHECK on the K run 2c fixed candidate; courtyard level on unvalidated drafts; no routing; physical fit NOT RUN; nothing adopted',
        'inputs': {'gate': GATE, 'resite': RESITE, 'stack_planes': STACK, 'K': K_FILE, 'front_boards': FRONT},
        'figures': {
            'latch_margin_mm': {'value': LATCH, 'source': 'link-gate.json parameters.latch_margin_mm (rule of DS-88); no FH12 drawing behind it (Hirose FH12 catalogue UNAVAILABLE, flex-links.json sources_unavailable)'},
            'latch_exempt_packages': 'link-gate.json parameters.latch_exempt (ASSUMED lower than the 2.0 mm connector body)',
            'finger_band_mm': {'value': FINGER, 'status': 'ASSUMED', 'rule': 'a free band of this width along the full connector length on the actuator side, courtyards and through-hole pads of every package (no exemption); the actuator side is ASSUMED to be the long side away from the cable opening (back flip), as the FH12 drawing is UNAVAILABLE'},
            'vertical_access_mm': {'front_rear_to_K_front': {k: round(planes[k]['rear_z_mm'] - planes['K']['face_z_mm'], 2) for k in FRONT},
                                   'K_rear_to_case_rear': round(planes['K']['rear_z_mm'] - (-40.0), 2),
                                   'note': 'from the stack candidate planes and the 40 mm case; the open actuator height is UNSOURCED'},
            'insertion_mm': {'value': INSERTION, 'source': 'link-options.json insertion_depth_mm (DERIVED)'},
            'stiffened_straight_mm': {'value': STIFF, 'source': 'link-options.json straight_stiffened_outside_mm (DERIVED)'},
            'bend_radius_mm': {'value': R, 'source': 'link-options.json bend_radius_mm (DERIVED for a 2-layer custom flex); no minimum bend radius is SOURCED for the stock cables C26618 or C32128, so the bend verdict is NOT ESTABLISHED for them'},
            'length_rule': 'needed = 2 x insertion + a + b + V + (pi - 4) x R (link-options.json length_rule); V = front board rear face to K rear face (stack candidate planes); the cable passes through K at the slot',
            'cable_circuits': {k: v for k, v in CABLE_CIRCUITS.items()},
            'cable_circuits_source': 'link-gate-options.json sizes (SOURCED st01h item5_cables)',
            'net_rule': 'each signal net of a link position is present on a pad, track or zone of the K candidate and of the front board (net names of the KiCad files, or their project_boards.net_token hashes); this shows the boards carry the nets, not a schematic connection; the per-pin pad check is NOT RUN because no FH12 footprint is placed on any board',
        },
        'summary': {
            'links': len(rows), 'connectors': 2 * len(rows), 'links_with_a_failure': len(fails),
            'cable_mismatch': [r['id'] for r in rows if not r['cable']['cable_matches_connector']],
            'cable_short': [r['id'] for r in rows if not r['cable']['length_ok']],
            'tail_too_short': [r['id'] for r in rows if not r['cable']['stiffened_straight_ok']],
            'twist': [r['id'] for r in rows if not r['cable']['twist_ok']],
            'latch_margin_front': [r['id'] for r in rows if not r['latch_front']['latch_margin_ok']],
            'latch_margin_K': [r['id'] for r in rows if not r['latch_K']['latch_margin_ok']],
            'finger_front': [r['id'] for r in rows if not r['latch_front']['finger_access_ok']],
            'finger_K': [r['id'] for r in rows if not r['latch_K']['finger_access_ok']],
            'nets': [r['id'] for r in rows if not r['nets']['ok']],
            'resited_JL_not_fitting': [j['id'] for j in jl if not j['fits']],
            'bend_verdict': 'NOT ESTABLISHED for the stock cables (no minimum bend radius on record); room for two bends of 2.4 mm exists where bend_room_ok',
            'physical_fit': 'NOT RUN',
        },
        'links': rows, 'resited_JL': jl,
    }
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res['summary'], indent=1))
    for j in jl:
        print(j['id'], j['fits'], j['hits'][:8], j['JL_edit_needed'])


if __name__ == '__main__':
    main(sys.argv[1])
