"""DS-250 geometry study, report only: PD20 turned a quarter turn (USB-C to the y-min case wall) and flipped (cooler to the
case rear), with long legs screwed to JL. (a) rotated envelope and K cut-out, (b) flipped depth stack, (c) four JL screw
positions or panel-standoff fallbacks, (d) links and K areas the new cut-out displaces. Nothing is re-placed.
zudo-pd is read only through git show at the pins below. Courtyard level on unvalidated drafts; physical fit NOT RUN.
Run from the repository root (system python3): pd20_rotate_study.py [--check]"""
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_check_2c as lc  # noqa: E402
from kicad_pcb import read_board, rot  # noqa: E402

ROOT = lc.ROOT
HERE = 'scripts/stack/studies/mc04_k_replace'
OUT = f'{HERE}/pd20-rotate-study.json'
PIC = f'{HERE}/pictures/pd20-rotate-study.png'
DS249 = f'{HERE}/link-check-run2c-ds249.json'
ZPD = Path(os.environ.get('ZUDO_PD', ROOT.parent / 'zudo-pd'))
PIN_MAIN = 'b74a62922326c434ec29b13ada5c5dcde293e55a'
PIN_BRANCH = '2920bb1f3a74dc8bb184c5e460e368699b2299d7'   # claude/project-thread-gmj204: flush-base support, mount-envelope.json
ZFILES = {'b20': 'boards/board-b20-draft/board-b20-draft.kicad_pcb', 'p': 'boards/board-p/board-p.kicad_pcb',
          'b20_bodies': 'boards/board-b20-draft/assembly-preview/board-b20-draft-model-bodies.json',
          'p_bodies': 'boards/board-b20-draft/assembly-preview/board-p-model-bodies.json',
          'b20_mech': 'boards/board-b20-draft/mechanical.json', 'p_mech': 'boards/board-p/mechanical.json',
          'envelope': 'boards/board-b20-draft/mount-envelope.json', 'cooler': 'boards/board-b20-draft/cooling/mechanical.json',
          'flush_spec': '3dp-files/pd20-corner-support-flush/spec.json'}

CASE_INNER = [-2.0, -2.0, 320.0, 300.0]   # case inner walls, panel frame (as used in runs 2 to 2c)
# Run 2e re-check (DS-256): PD20_STUDY_RUN2E=1 takes the case inner top wall at y 6, the run 2e re-site record, K
# candidate and DS-249 link check, and writes pd20-rotate-study-run2e.json; without it the DS-250 record is unchanged.
RUN2E = bool(os.environ.get('PD20_STUDY_RUN2E'))
if RUN2E:
    CASE_INNER = [-2.0, 6.0, 320.0, 300.0]
    OUT = f'{HERE}/pd20-rotate-study-run2e.json'
    PIC = f'{HERE}/pictures/run2e/pd20-rotate-study.png'
    DS249 = f'{HERE}/link-check-run2e-ds249.json'
    lc.RESITE = f'{HERE}/link-resite-run2e.json'
    lc.K_FILE = os.environ.get('PD20_STUDY_K_FILE', '.circuit-cache/mc04-k-replace/run2e/fixed/board/k-candidate.kicad_pcb')
    OLD_CUT = [4.0, 8.0, 98.0, 110.5]   # run 2d cut-out (DS-250)
# DS-252/DS-261 B20 terminal positions (wire entries toward B20 y -10, i.e. toward K); J6 is a candidate, OPEN (DS-263)
TERMS_2E = {'J7': ((81.0, -4.0), 'B20 (81, -4), DS-252, kept by DS-258 and DS-261'),
            'J6': ((94.0, -4.0), 'OPEN (DS-263): candidate at B20 (94, -4) for the owner hand route (DS-261); not settled')}
CASE_REAR_Z = -40.0
MARGIN = 2.0                 # cut-out margin to K parts (run 2 rule)
X0 = 1.0                     # B20 left edge kept at panel x 1, as in run 2 (3 mm from the case wall)
PAD_T, PAD_COMP = (4.0, 0.20) if RUN2E else (1.0, 0.20)  # DS-250 ASSUMED pad; run 2e record: DS-251 4.0 mm free, 3.2 mm compressed (DS-264 (5))
PANEL_REAR_Z = -2.0          # design/partition/stage-optical-input.json panel_rear_z_mm
HEAD_D = 6.0                 # ASSUMED M3 button/pan head diameter on JL's front face (5.5 to 5.7 nominal, rounded up)
POLE_D = 7.0                 # flush support pole diameter (pd20-corner-support-flush spec, unchanged pole)
BASE = 14.0                  # flush support base square
CLR = 0.5                    # ASSUMED clearance from head, pole or base to any courtyard, pad, link site or board edge
DRILL_KEEPOUT = 3.2 / 2 + 0.3  # ASSUMED Ø3.2 clearance hole plus 0.3 mm copper keep-out
SHORT_OFFSET = 7.0           # ASSUMED "short offset" of a cranked leg foot: half the base
# ASSUMED nominal body heights of JL rear-face packages (no per-part height record for JL)
JL_H = {'R0603': 0.55, 'C0603': 0.9, 'R_1210_3225Metric': 0.65, 'SOT-23': 1.12, 'SOIC-14_3.9x8.7mm_P1.27mm': 1.75,
        'TSSOP-14_4.4x5mm_P0.65mm': 1.2, 'TI_RRP0016A': 1.0}
CHECK = sys.argv[1:] == ['--check']


def zshow(pin, path):
    return subprocess.run(['git', '-C', str(ZPD), 'show', f'{pin}:{path}'], check=True, capture_output=True).stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def r2(v):
    return round(v + 0.0, 3)


def R(rect):
    return [r2(v) for v in rect]


# B20 front view (x 0..110, y -10..85) to the panel frame, a proper quarter turn: x' = X0 + 85 - y, y' = Y0 + x
def turn(x, y, y0):
    return X0 + 85.0 - y, y0 + x


def turn_rect(r, y0):
    a, b = turn(r[0], r[1], y0), turn(r[2], r[3], y0)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def p_to_b(x, y):
    return y - 0.5, x + 12.0      # B20 mechanical.json pd_stack point_transform


def p_rect_to_b(r):
    a, b = p_to_b(r[0], r[1]), p_to_b(r[2], r[3])
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def fp_rect(fp, box):
    pts = [rot(x, y, fp.rot) for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))]
    xs = [fp.x + p[0] for p in pts]; ys = [fp.y + p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def heights(bodies):
    out = {}
    for f in bodies['footprints']:
        zs = [m['opaque_bounds_local_CAD_mm'][1][2] + (m.get('offset_mm') or [0, 0, 0])[2] for m in f['models'] if m.get('opaque_bounds_local_CAD_mm')]
        if zs:
            out[f['reference']] = max(zs)
    return out


def dist_rect(p, r):
    dx = max(r[0] - p[0], 0, p[0] - r[2]); dy = max(r[1] - p[1], 0, p[1] - r[3])
    return math.hypot(dx, dy)


def inside_by(p, r):
    return min(p[0] - r[0], r[2] - p[0], p[1] - r[1], r[3] - p[1])


def seg_dist(p, s):
    x1, y1, x2, y2 = s
    dx, dy = x2 - x1, y2 - y1
    t = 0 if dx == dy == 0 else max(0, min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - x1 - t * dx, p[1] - y1 - t * dy)


def area(r):
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def inter(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def main():
    tmp = Path(tempfile.mkdtemp())
    raw = {}
    for k, p in ZFILES.items():
        pin = PIN_BRANCH if k in ('envelope', 'flush_spec') else PIN_MAIN
        raw[k] = zshow(pin, p)
        if k in ('b20', 'p') and zshow(PIN_BRANCH, p) != raw[k]:
            raise SystemExit(f'{p} differs between the pins')
    (tmp / 'b20.kicad_pcb').write_bytes(raw['b20']); (tmp / 'p.kicad_pcb').write_bytes(raw['p'])
    b20 = read_board(tmp / 'b20.kicad_pcb'); pb = read_board(tmp / 'p.kicad_pcb')
    env = json.loads(raw['envelope']); b20m = json.loads(raw['b20_mech'])
    hb, hp = heights(json.loads(raw['b20_bodies'])), heights(json.loads(raw['p_bodies']))
    planes = json.loads((ROOT / lc.STACK).read_text())['candidate']['planes']
    resite = json.loads((ROOT / lc.RESITE).read_text())
    gate = json.loads((ROOT / lc.GATE).read_text())
    ds249 = json.loads((ROOT / DS249).read_text())

    # ---------- (a) rotated envelope and cut-out ----------
    outline = env['board_outline_b20_mm']
    rec = env['receptacle']
    y0 = CASE_INNER[1] - rec['opening_x_b20_mm']          # opening flush with the y-min wall
    board = turn_rect(outline, y0)
    usb_half = 4.47   # J1 model half width (board-p model bodies, opaque bounds +/-4.470)
    usb = [r2(X0 + 85 - (rec['centre_y_b20_mm'] + usb_half)), r2(X0 + 85 - (rec['centre_y_b20_mm'] - usb_half))]
    env_rot = [board[0], CASE_INNER[1], board[2], board[3]]
    k_out = planes['K']['outline']
    k_min = (min(p[0] for p in k_out), min(p[1] for p in k_out))
    old_cut = OLD_CUT if RUN2E else resite['cut_out']
    new_cut = [max(k_min[0], env_rot[0] - MARGIN), max(k_min[1], env_rot[1] - MARGIN), env_rot[2] + MARGIN, env_rot[3] + MARGIN]
    hole_xy = {r: (fp.x, fp.y) for fp in b20.footprints for r in [fp.props.get('Reference')] if r in ('H4', 'H5', 'H6', 'H7')}
    hole_rot = {r: [r2(v) for v in turn(*xy, y0)] for r, xy in sorted(hole_xy.items())}
    flush = env['plan_envelope']['variants'][1]
    bases_rot = {r: R(turn_rect(b, y0)) for r, b in sorted(flush['base_rectangles_b20_mm'].items())}
    p_rect_b = p_rect_to_b([0, 0, 27, 40])
    p_rot = R(turn_rect(p_rect_b, y0))
    terms = {}
    for fp in b20.footprints:
        ref = fp.props.get('Reference')
        if ref in ('J6', 'J7'):
            c = fp_rect(fp, fp.court)
            cr = turn_rect(c, y0)
            terms[ref] = {'centre_b20': [fp.x, fp.y], 'centre_panel': [r2(v) for v in turn(fp.x, fp.y, y0)], 'courtyard_panel': R(cr),
                          'wire_entry': 'toward -x in B20 (USB edge), so toward -y in the panel frame: the y-min case wall',
                          'entry_edge_to_case_wall_mm': r2(cr[1] - CASE_INNER[1]), 'height_mm': r2(hb.get(ref, 0))}
    p1 = {'J6': (96.0, -3.5), 'J7': (83.0, -3.5)}   # zudo-pd case-mount proposal P1 (proposed, not adopted)
    p1_rot = {k: [r2(v) for v in turn(*xy, y0)] for k, xy in p1.items()}
    if RUN2E:
        # DS-264 (5): the only J6/J7 reading is the B20 position through the turn; the courtyard is the pinned footprint's at angle 0
        p1_rot, terms = {}, {}
        for fp in b20.footprints:
            ref = fp.props.get('Reference')
            if ref in TERMS_2E:
                (bx, by), st_ = TERMS_2E[ref]
                c0 = fp.court
                cr = turn_rect([bx + c0[0], by + c0[1], bx + c0[2], by + c0[3]], y0)
                terms[ref] = {'position_b20': [bx, by], 'centre_panel': [r2(v) for v in turn(bx, by, y0)], 'courtyard_panel': R(cr),
                              'wire_entry': 'toward B20 y -10, so toward +x in the panel frame: toward PE-J67 across the cut-out edge',
                              'height_mm': r2(hb.get(ref, 0)), 'status': st_}
    gained = inter([new_cut[2], old_cut[1], old_cut[2], old_cut[3]], old_cut)
    lost = [old_cut[0], old_cut[3], new_cut[2], new_cut[3]]
    a = {'rotation': 'proper quarter turn (no mirror): panel x = %g + 85 - B20 y, panel y = %g + B20 x. The flipped PD20 shows its component face to the front, so its front view is the panel view; the run 2 placement (panel x = B20 x + 1, panel y = 93 - B20 y) was mirrored because B20 faced the rear then' % (X0, y0),
         'x_placement': f'B20 left edge kept at panel x {X0:g} as in run 2 (3 mm from the x-min case wall); free choice',
         'b20_outline_panel': R(board), 'b20_size_mm': [r2(board[2] - board[0]), r2(board[3] - board[1])],
         'receptacle': {'opening_panel_y': r2(y0 + rec['opening_x_b20_mm']), 'span_panel_x': usb, 'centre_panel_x': r2(X0 + 85 - rec['centre_y_b20_mm']),
                        'flush_with_case_wall': True, 'outermost_point': 'yes: 0.5 mm proud of the board edge and of the flush bases (P2, mount-envelope.json flush variant)',
                        'case_opening_needed': f'USB-C opening in the y-min wall at panel x {usb[0]:g} to {usb[1]:g} (shell only; plug overmould clearance not sized)',
                        'limit': rec['limit']},
         'envelope_panel': R(env_rot), 'envelope_size_mm': [r2(env_rot[2] - env_rot[0]), r2(env_rot[3] - env_rot[1])],
         'corner_holes_panel': hole_rot, 'flush_bases_panel': bases_rot, 'board_p_panel': p_rot,
         'cut_out_panel': R(new_cut), 'cut_out_size_mm': [r2(new_cut[2] - new_cut[0]), r2(new_cut[3] - new_cut[1])],
         'cut_out_rule': f'envelope plus {MARGIN:g} mm, clipped at the K outline minimum (x {k_min[0]:g}, y {k_min[1]:g}); the receptacle sits at the wall, so the y-min side is the K edge',
         'old_cut_out_panel': old_cut, 'cut_out_area_mm2': {'old': r2(area(old_cut)), 'new': r2(area(new_cut))},
         **({'screw_terminals': terms,
             'screw_terminal_source': 'B20 positions (DS-252, DS-261) through the turn only (DS-264 (5)); no other J6/J7 reading is kept',
             'conflicts': ['PE-J67 [98.3, 86, 108.3, 106] is PROVISIONAL: it faces the J7 (panel y 87.5) and candidate J6 (panel y 100.5) '
                           'wire entries; J6 is OPEN (DS-263), so PE-J67 may move once J6 settles',
                           'the JL-K-JL-L03 K connector stands 2.05 mm from PE-J67 (1.05 mm with the latch); that margin depends on the '
                           'provisional PE-J67 position']} if RUN2E else
            {'screw_terminals_now': terms,
             'screw_terminals_P1_proposal': {'centres_panel': p1_rot, 'wire_entry': 'toward -y in B20, so toward +x in the panel frame: across the 2 mm margin at the cut-out edge x %g, above K\'s front face' % new_cut[2],
                                             'state': 'zudo-pd proposal, not adopted'},
             'conflicts': [f'J6/J7 at their current B20 positions face the y-min case wall with their wire entries {min(t["entry_edge_to_case_wall_mm"] for t in terms.values()):g} mm from it: no wiring room (P1 open)',
                           f'with P1 the wire entries face K across the cut-out edge at x {new_cut[2]:g}; the run 2 reserve H7-Y [80.2, 105.3, 100.2, 115.3] no longer matches either terminal position']})}

    # ---------- (b) flipped depth stack ----------
    pad = PAD_T * (1 - PAD_COMP)
    plate_top = env['rear_face_heights_above_rear_surface_mm']['with_optional_cooling_plate']['plate_top_nominal']
    head = env['rear_face_heights_above_rear_surface_mm']['with_optional_cooling_plate']['screw_head_top_nominal']
    head_tol = env['rear_face_heights_above_rear_surface_mm']['with_optional_cooling_plate']['screw_head_top_with_recorded_tolerances']
    plate_face = CASE_REAR_Z + pad
    b_rear = plate_face + plate_top
    b_front = b_rear + b20.thickness
    p_sep = b20m['pd_stack']['nominal_board_p_top_z_mm']
    p_comp = b_front + p_sep
    p_back = p_comp + pb.thickness
    jl_rear, jl_face = planes['JL']['rear_z_mm'], planes['JL']['face_z_mm']
    k_face, k_rear = planes['K']['face_z_mm'], planes['K']['rear_z_mm']
    p_parts = []
    for fp in pb.footprints:
        ref = fp.props.get('Reference', '')
        if fp.side == 'B.Cu' and fp.court:
            r = turn_rect(p_rect_to_b(fp_rect(fp, fp.court)), y0)
            p_parts.append({'ref': ref, 'package': fp.lib.split(':')[-1], 'rect': r, 'h': hp.get(ref)})
    p_tall = max(p_parts, key=lambda q: q['h'] or 0)
    b_parts = []
    for fp in b20.footprints:
        ref = fp.props.get('Reference', '')
        if fp.side == 'F.Cu' and fp.court and ref in hb:
            b_parts.append({'ref': ref, 'package': fp.lib.split(':')[-1], 'rect': turn_rect(fp_rect(fp, fp.court), y0), 'h': hb[ref]})
    jl_obs_b, _ = lc.obstacles(lc.FRONT['JL'], 'B.Cu')
    jl_rear_parts = [o for o in jl_obs_b if o['kind'] == 'courtyard' and not o['package'].startswith('JST_GH') and lc.hit(o['rect'], board)]
    pairs = []
    items = [{'ref': 'P:' + q['ref'], 'package': q['package'], 'rect': q['rect'], 'top': p_back + (q['h'] or 0)} for q in p_parts]
    items += [{'ref': 'B20:' + q['ref'], 'package': q['package'], 'rect': q['rect'], 'top': b_front + q['h']} for q in b_parts]
    items.append({'ref': 'P substrate', 'package': 'board-p', 'rect': turn_rect(p_rect_b, y0), 'top': p_back})
    for o in jl_rear_parts:
        h = JL_H.get(o['package'])
        bottom = jl_rear - (h if h is not None else 2.0)
        for it in items:
            if lc.hit(o['rect'], it['rect']):
                pairs.append({'jl': o['ref'], 'jl_package': o['package'], 'jl_height_mm': h, 'pd20': it['ref'], 'pd20_package': it['package'],
                              'pd20_top_z': r2(it['top']), 'gap_mm': r2(bottom - it['top'])})
    pairs.sort(key=lambda q: q['gap_mm'])
    jack_budget = []
    for o in jl_obs_b:
        if o['kind'] == 'courtyard' or not o['package'].startswith('Jack'):
            continue
        tops = [it for it in items if lc.hit(o['rect'], it['rect'])]
        if tops:
            t = max(tops, key=lambda it: it['top'])
            jack_budget.append({'jack': o['ref'], 'pin_rect': R(o['rect']), 'pd20': t['ref'], 'pd20_top_z': r2(t['top']), 'tail_budget_mm': r2(jl_rear - t['top'])})
    jack_budget.sort(key=lambda q: q['tail_budget_mm'])
    jack_budget = jack_budget[:8]
    jl_tails = sorted({o['ref'] for o in jl_obs_b if o['kind'] != 'courtyard' and lc.hit(o['rect'], turn_rect(p_rect_b, y0))})
    over_p = sorted({o['ref'] for o in jl_rear_parts if lc.hit(o['rect'], turn_rect(p_rect_b, y0))})
    b_tall = max(b_parts, key=lambda q: q['h'])
    b = {'planes_z_mm': {'case_inner_rear': CASE_REAR_Z, 'pad_compressed_mm': r2(pad), 'cooler_plate_face': r2(plate_face),
                         'b20_rear': r2(b_rear), 'b20_front': r2(b_front), 'K_rear': k_rear, 'K_face': k_face,
                         'p_component_face': r2(p_comp), 'p_back_face': r2(p_back), 'JL_rear': jl_rear, 'JL_face': jl_face},
         'basis': {'pad': f'{PAD_T:g} mm at {PAD_COMP:.0%} compression ({"DS-251" if RUN2E else "DS-250"} ASSUMED)', 'plate_top_above_b20_rear_mm': plate_top,
                   'board_p_separation_mm': p_sep, 'thicknesses_mm': [b20.thickness, pb.thickness]},
         'b20_front_behind_K_rear_mm': r2(k_rear - b_front),
         'leg_length_b20_front_to_JL_rear_mm': r2(jl_rear - b_front),
         'corner_screw_heads': {'top_z_nominal': r2(b_rear - head), 'top_z_with_tolerances': r2(b_rear - head_tol),
                                'past_case_rear_mm': [r2(CASE_REAR_Z - (b_rear - head)), r2(CASE_REAR_Z - (b_rear - head_tol))],
                                'pad_needed_compressed_mm': r2(head_tol - plate_top), 'pad_needed_uncompressed_at_20pct_mm': r2((head_tol - plate_top) / (1 - PAD_COMP)),
                                'verdict': ('no conflict (DS-251): the %.2f mm compressed pad exceeds the %.2f mm the H4-H7 heads need; margin %.2f mm' % (pad, head_tol - plate_top, pad - (head_tol - plate_top)))
                                if RUN2E and pad >= head_tol - plate_top else 'CONFLICT: the H4-H7 button heads stand past the plate face by more than the compressed pad; they need case pockets at least %.2f mm deep, a pad of at least %.2f mm before compression, or low heads' % (CASE_REAR_Z - (b_rear - head_tol), (head_tol - plate_top) / (1 - PAD_COMP))},
         'p_tallest_back_part': {'ref': p_tall['ref'], 'package': p_tall['package'], 'height_mm': r2(p_tall['h']), 'top_z': r2(p_back + p_tall['h']),
                                 'to_JL_rear_mm': r2(jl_rear - p_back - p_tall['h'])},
         'p_back_face_to_JL_rear_mm': r2(jl_rear - p_back),
         'p_through_hole_tails': 'JOUT1 (PZ254V) and J1 shell tabs end on P\'s back face toward JL; tail lengths NOT ON RECORD (subtract from %.2f mm)' % (jl_rear - p_back),
         'b20_tallest_front_part': {'ref': b_tall['ref'], 'height_mm': r2(b_tall['h']), 'top_z': r2(b_front + b_tall['h']), 'to_JL_rear_mm': r2(jl_rear - b_front - b_tall['h']),
                                    'drawing_maximum_14_2_to_JL_rear_mm': r2(jl_rear - b_front - 14.2)},
         'jl_rear_parts_over_board_p': over_p, 'jl_jack_pins_over_board_p': jl_tails,
         'jl_jack_tail_length': 'NOT ON RECORD (WQP518MA drawing has no tail length); subtract from the gaps below where a jack pin lies over P',
         'jack_pins_over_pd20': jack_budget,
         'jl_rear_heights': 'ASSUMED package nominals ' + json.dumps(JL_H) + '; 2.0 mm for any other package',
         'tightest_pairs': pairs[:12], 'pairs_checked': len(pairs),
         'verdict': 'no overlap in depth: the tightest nominal gap between a PD20 part and a JL rear part above it is %.2f mm (%s under %s)' % (pairs[0]['gap_mm'], pairs[0]['pd20'], pairs[0]['jl']) if pairs else 'no PD20 part lies under a JL rear part'}

    # ---------- (c) JL screw positions ----------
    jl_obs_f, _ = lc.obstacles(lc.FRONT['JL'], 'F.Cu')
    rear_obs = [o for o in jl_obs_b if not o['package'].startswith('JST_GH')]
    front_obs = [o for o in jl_obs_f if not o['package'].startswith('JST_GH')]
    jl_box = planes['JL']['outline']; jl_box = [min(p[0] for p in jl_box), min(p[1] for p in jl_box), max(p[0] for p in jl_box), max(p[1] for p in jl_box)]
    re_by_id = {l['id']: l for l in resite['links']}
    sites = []
    for l in gate['links']:
        if l.get('placed') and l['front_board'] == 'JL':
            g = re_by_id[l['id']]['geometry'] if l['id'] in re_by_id else l['geometry']
            row = next(r for r in ds249['links'] if r['id'] == l['id'])
            sites.append({'id': l['id'], 'rects': [g['front_connector'], g['front_tail'], row['front_end']['tail_zone']], 'conn': g['front_connector']})
    jlb = read_board(ROOT / lc.FRONT['JL'])
    segs = [(s[0] - lc.OFFSET[0], s[1] - lc.OFFSET[1], s[2] - lc.OFFSET[0], s[3] - lc.OFFSET[1], s[4], lay) for lay, ss in jlb.segments.items() for s in ss]
    vias = [(v[0] - lc.OFFSET[0], v[1] - lc.OFFSET[1], v[2]) for v in jlb.vias]

    def near(p, obs, rad):
        best = None
        for o in obs:
            d = dist_rect(p, o['rect']) - rad
            if best is None or d < best[0]:
                best = (d, o)
        return best

    def dist_rect_r(a_, b_):
        dx = max(b_[0] - a_[2], 0, a_[0] - b_[2]); dy = max(b_[1] - a_[3], 0, a_[1] - b_[3])
        return math.hypot(dx, dy) if (dx or dy) else -min(a_[2] - b_[0], b_[2] - a_[0], a_[3] - b_[1], b_[3] - a_[1])

    def local(hxy, rad=25.0):
        win = [hxy[0] - rad, hxy[1] - rad, hxy[0] + rad, hxy[1] + rad]
        return ([o for o in rear_obs if lc.hit(o['rect'], win)], [o for o in front_obs if lc.hit(o['rect'], win)],
                [r for s in sites for r in s['rects'] if lc.hit(r, win)] and [(r, s['id']) for s in sites for r in s['rects'] if lc.hit(r, win)],
                [s for s in segs if lc.hit([min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3])], win)],
                [v for v in vias if lc.hit([v[0], v[1], v[0], v[1]], win)])

    def assess(p, foot, L):
        """foot: ('base', rect) for a flush base on JL's rear, or ('pole', None) for a Ø7 foot centred on p."""
        ro, fo, so, sg, vi = L
        far = (99.0, {'ref': '-', 'package': '-', 'kind': '-'})
        if foot[0] == 'base':
            rr = min(((dist_rect_r(foot[1], o['rect']), o) for o in ro), key=lambda t: t[0], default=far)
            rs = min(((dist_rect_r(foot[1], r), i) for r, i in so), default=(99.0, '-'))
        else:
            rr = min(((dist_rect(p, o['rect']) - POLE_D / 2, o) for o in ro), key=lambda t: t[0], default=far)
            rs = min(((dist_rect(p, r) - POLE_D / 2, i) for r, i in so), default=(99.0, '-'))
        fh = min(((dist_rect(p, o['rect']) - HEAD_D / 2, o) for o in fo), key=lambda t: t[0], default=far)
        edge = inside_by(p, jl_box) - HEAD_D / 2
        trk = min(((seg_dist(p, s[:4]) - s[4] / 2 - DRILL_KEEPOUT, s[5]) for s in sg), default=(99.0, '-'))
        via = min((math.hypot(p[0] - v[0], p[1] - v[1]) - v[2] / 2 - DRILL_KEEPOUT for v in vi), default=99.0)
        res = {'rear_clear_mm': r2(rr[0]), 'rear_nearest': f"{rr[1]['ref']} ({rr[1]['package']}, {rr[1]['kind']})",
               'front_head_clear_mm': r2(fh[0]), 'front_nearest': f"{fh[1]['ref']} ({fh[1]['package']}, {fh[1]['kind']})",
               'link_site_clear_mm': r2(rs[0]), 'link_nearest': rs[1], 'jl_edge_clear_mm': r2(edge),
               'drill_to_track_mm': r2(trk[0]), 'track_layer': trk[1], 'drill_to_via_mm': r2(via)}
        res['ok'] = min(rr[0], fh[0], rs[0], edge) >= CLR and trk[0] >= 0 and via >= 0
        return res

    screws = {}
    step = 0.25
    for ref, hxy in hole_rot.items():
        base = bases_rot[ref]
        cands = {'flush_base': None, 'cranked_foot': None}
        # flush base on JL's rear: screw anywhere in the base inset by the head radius
        L = local(hxy)
        if lc.hit(base, jl_box):
            n = int(BASE / step)
            for i in range(n + 1):
                for j in range(n + 1):
                    p = (base[0] + i * step, base[1] + j * step)
                    if inside_by(p, base) < HEAD_D / 2:
                        continue
                    r = assess(p, ('base', base), L)
                    if r['ok'] and (cands['flush_base'] is None or math.dist(p, hxy) < cands['flush_base'][0]):
                        cands['flush_base'] = (math.dist(p, hxy), p, r)
        n = int(2 * SHORT_OFFSET / step)
        for i in range(n + 1):
            for j in range(n + 1):
                p = (hxy[0] - SHORT_OFFSET + i * step, hxy[1] - SHORT_OFFSET + j * step)
                if math.dist(p, hxy) > SHORT_OFFSET or inside_by(p, board) < POLE_D / 2:
                    continue
                r = assess(p, ('pole', None), L)
                if r['ok'] and (cands['cranked_foot'] is None or math.dist(p, hxy) < cands['cranked_foot'][0]):
                    cands['cranked_foot'] = (math.dist(p, hxy), p, r)
        wide, LW = None, local(hxy, 40.0)
        for i in range(-60, 61):
            for j in range(-60, 61):
                q = (hxy[0] + i * 0.5, hxy[1] + j * 0.5)
                dq = math.dist(q, hxy)
                if dq > 30 or inside_by(q, board) < POLE_D / 2 or (wide and dq >= wide[0]):
                    continue
                r = assess(q, ('pole', None), LW)
                if r['ok']:
                    wide = (dq, q, r)
        at_axis = assess(tuple(hxy), ('pole', None), L) if inside_by(hxy, jl_box) > -HEAD_D else None
        entry = {'hole_panel': hxy, 'over_JL': bool(inside_by(hxy, jl_box) > 0),
                 'offset_to_JL_needed_mm': r2(max(0.0, jl_box[1] + HEAD_D / 2 + CLR - hxy[1], jl_box[0] + HEAD_D / 2 + CLR - hxy[0])),
                 'at_hole_axis': at_axis,
                 'flush_base_on_JL_rear': ({k: v for k, v in assess(tuple(hxy), ('base', base), L).items() if k in ('rear_clear_mm', 'rear_nearest', 'link_site_clear_mm', 'link_nearest')}
                                           | {'base_panel': base, 'base_inside_JL_by_mm': r2(min(base[0] - jl_box[0], base[1] - jl_box[1], jl_box[2] - base[2], jl_box[3] - base[3]))})}
        for k, v in cands.items():
            entry[k] = None if v is None else {'screw_panel': [r2(v[1][0]), r2(v[1][1])], 'offset_mm': r2(v[0]), **v[2]}
        entry['nearest_clear_point_any_offset'] = None if wide is None else {'screw_panel': [r2(wide[1][0]), r2(wide[1][1])], 'offset_mm': r2(wide[0]), **wide[2]}
        entry['found'] = bool(cands['flush_base'] or cands['cranked_foot'])
        screws[ref] = entry
    found = [k for k, v in screws.items() if v['found']]
    jl_holes = []
    for fp in jlb.footprints:
        ref = fp.props.get('Reference', '')
        if ref.startswith('MH_'):
            xy = (fp.x - lc.OFFSET[0], fp.y - lc.OFFSET[1])
            if inside_by(xy, board) > 0:
                near_h = min(hole_rot, key=lambda h: math.dist(hole_rot[h], xy))
                jl_holes.append({'ref': ref, 'xy': [r2(xy[0]), r2(xy[1])], 'drill_mm': max(pd.drill for pd in fp.pads), 'nearest_corner': near_h,
                                 'offset_mm': r2(math.dist(hole_rot[near_h], xy)), 'record': 'dropped sleeve site (DS-75, DS-76); the hole stays on JL'})
    lock = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']
    fallback = {}
    for ref, v in screws.items():
        if v['found']:
            continue
        hx = v['hole_panel']
        hw = min(lock, key=lambda q: math.dist((q['x_mm'], q['y_mm']), hx))
        dh = math.dist((hw['x_mm'], hw['y_mm']), hx) - hw.get('hole_d_mm', 0) / 2
        fallback[ref] = {'standoff_axis_panel': hx, 'from_panel_rear_z': PANEL_REAR_Z, 'to_b20_front_z': r2(b_front),
                         'length_mm': r2(PANEL_REAR_Z - b_front), 'nearest_panel_hardware': f"{hw['ref']} {hw['kind']} at ({hw['x_mm']}, {hw['y_mm']})",
                         'to_hardware_hole_edge_mm': r2(dh), 'to_case_wall_mm': r2(hx[1] - CASE_INNER[1]),
                         'jl_clear': (f'JL starts at panel y {jl_box[1]:g}; the standoff passes above JL\'s top edge' if not RUN2E or inside_by(hx, jl_box) <= 0
                                      else f'the axis lies {r2(inside_by(hx, jl_box))} mm inside JL\'s outline (x {jl_box[0]:g} to {jl_box[2]:g}, y {jl_box[1]:g} to {jl_box[3]:g}): '
                                           'the standoff must pass through JL; at the hole axis: ' + json.dumps(v['at_hole_axis'])),
                         **({'to_panel_top_edge_mm': r2(hx[1] - 8.0), 'panel_top_edge': 'y 8 (DS-256 study-local trim)'} if RUN2E else {}),
                         'K': 'inside the cut-out', 'note': 'screw through the panel shows on the front face; panel standoff hardware NOT SOURCED'}
    c = {'rules': {'head_d_mm': HEAD_D, 'pole_d_mm': POLE_D, 'base_mm': BASE, 'clearance_mm': CLR, 'drill_keepout_radius_mm': DRILL_KEEPOUT,
                   'short_offset_mm': SHORT_OFFSET, 'link_sites': 'JL front connectors, front tails and DS-249 10 mm tail zones (gate plus run 2 re-sites; step 4 re-sites HELD and will move some)',
                   'obstacles': 'JL courtyards on the face concerned plus every through-hole pad (jack pins included); JST GH headers dropped (DS-249)',
                   'models': 'flush_base: the 14 x 14 base of the flush support sits on JL\'s rear, screw from JL\'s front into it; cranked_foot: a Ø7 foot within the short offset of the hole axis, inside the PD20 outline'},
         'screws': screws, 'found': found, 'four_exist': len(found) == 4,
         'verdict': ('four JL screw positions exist' if len(found) == 4 else
                     f'four JL screw positions do NOT exist: {len(found)} found ({", ".join(found) or "none"}); '
                     + ', '.join(sorted(set(screws) - set(found))) + ' need panel standoffs'),
         'panel_standoff_fallback': fallback,
         **({'panel_standoff_fallback_status': 'not used (DS-251): PD20 is fixed to the case floor through the cooler side at the four B20 '
                                               'corner holes; no OSC board or panel carries a PD20 fixing (DS-262 (4))',
             'h4_h6_inside_jl_outline': 'no conflict under DS-251: nothing passes through JL at H4 or H6 (DS-262 (4))',
             'b20_front_fasteners': 'B20 front-face fasteners at H4 to H7 stay at most 6.0 mm tall (ASSUMED limit) and are captive or '
                                    'fitted before K and JL go in (DS-262 (4))',
             'erratum_run2d': ('pd20-rotate-study.json (run 2d, DS-250) says each panel-standoff fallback "passes above JL\'s top edge". That '
                               'holds for H5 and H7 only; H4 and H6 lie inside JL\'s outline (y 20 to 164). The fallback is not used (DS-251), '
                               'so no design consequence follows (DS-262 (4))')} if RUN2E else {}),
         'existing_jl_holes_in_pd20_outline': jl_holes,
         'panel_plane': f'panel rear z {PANEL_REAR_Z:g} (design/partition/stage-optical-input.json panel_rear_z_mm); the stack candidate lists no panel plane'}

    # ---------- (d) links and K areas ----------
    def where(rect, cut):
        return lc.hit(rect, cut)
    links = []
    for row in ds249['links']:
        l = next(x for x in gate['links'] if x['id'] == row['id'])
        g = re_by_id[row['id']]['geometry'] if row['id'] in re_by_id else l['geometry']
        e = {'id': row['id'], 'front': row['front'], 'resited_run2': row['id'] in re_by_id}
        for nm, cut in (('old', old_cut), ('new', new_cut)):
            e[nm] = sorted(k for k, r in (('K_connector', g['K_connector']), ('K_tail', g['K_tail']), ('slot', g['slot']),
                                          ('K_tail_zone', row['K_end']['tail_zone'])) if where(r, cut))
        e['front_connector_over_pd20'] = lc.hit(g['front_connector'], board)
        if row['id'] in re_by_id:
            rec_g = re_by_id[row['id']]['record']
            e['record_site_in_new_cut'] = sorted(k for k in ('K_connector', 'K_tail', 'slot') if where(rec_g[k], new_cut))
            e['record_front_connector_over_pd20'] = lc.hit(rec_g['front_connector'], board)
        if e['old'] or e['new'] or e['front_connector_over_pd20'] or e['resited_run2']:
            links.append(e)
    k_obs = {f: lc.obstacles(lc.K_FILE, f)[0] for f in ('F.Cu', 'B.Cu')}
    lost_parts = sorted({f"{o['ref']} ({o['package']}, {f})" for f in k_obs for o in k_obs[f] if o['kind'] == 'courtyard' and lc.hit(o['rect'], lost)})
    new_cut_parts = sorted({f"{o['ref']} ({o['package']}, {f})" for f in k_obs for o in k_obs[f] if o['kind'] == 'courtyard' and lc.hit(o['rect'], new_cut)})
    kb = read_board(ROOT / lc.K_FILE)
    k_segs = [(s[0] - lc.OFFSET[0], s[1] - lc.OFFSET[1], s[2] - lc.OFFSET[0], s[3] - lc.OFFSET[1], lay) for lay, ss in kb.segments.items() for s in ss]
    def seg_in(s, r):
        return lc.hit([min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]) + 1e-6, max(s[1], s[3]) + 1e-6], r)
    tracks_lost = {}
    for s in k_segs:
        if seg_in(s, lost):
            tracks_lost[s[4]] = tracks_lost.get(s[4], 0) + 1
    vias_lost = sum(1 for v in kb.vias if lc.hit([v[0] - 100 - 0.01, v[1] - 50 - 0.01, v[0] - 100 + 0.01, v[1] - 50 + 0.01], lost))
    fix = []
    for f in resite['fixings']:
        xy = f.get('new_K') or f.get('new')
        fix.append({'id': f['id'], 'site': xy, 'in_new_cut_out': lc.hit([xy[0] - 0.01, xy[1] - 0.01, xy[0] + 0.01, xy[1] + 0.01], new_cut),
                    'to_new_cut_out_mm': r2(dist_rect(xy, new_cut))})
    pe = [{'id': x['id'], 'rect': x['rect'], 'overlap_new_cut_out_mm2': r2(area(inter(x['rect'], new_cut)))} for x in resite['power_entry']]
    still = [e['id'] for e in links if e['resited_run2'] and not e.get('record_site_in_new_cut')]
    d = {'gained_by_K': {'rect': R(gained), 'area_mm2': r2(area(gained))}, 'lost_by_K': {'rect': R(lost), 'area_mm2': r2(area(lost))},
         'net_gain_mm2': r2(area(gained) - area(lost)),
         'links': links,
         'links_in_new_cut_out': [e['id'] for e in links if e['new']],
         'links_in_old_cut_out': [e['id'] for e in links if e['old']],
         'run2_resites_whose_record_K_site_clears_new_cut_out': still,
         'jl_front_connectors_over_pd20': [e['id'] for e in links if e['front_connector_over_pd20']],
         'k_parts_in_lost_strip': lost_parts, 'k_parts_in_new_cut_out': new_cut_parts,
         'k_tracks_in_lost_strip_by_layer': dict(sorted(tracks_lost.items())) or f'none (K candidate holds {len(k_segs)} track segments in all)', 'k_vias_in_lost_strip': vias_lost,
         'fixings': fix, 'power_entry_reserve': pe,
         'note': 'K is the run 2c fixed candidate; nothing is moved. Tail zones are the DS-249 10 mm zones from link-check-run2c-ds249.json'}

    res = {'schema_version': 1,
           'status': ('RUN 2E RE-CHECK (DS-256) of the DS-250 geometry with B20 at y 6.5 to 116.5, the case inner top wall at y 6, the run 2e re-sites '
                      'and the run 2e K candidate; report only; nothing adopted; courtyard level on unvalidated drafts; physical fit NOT RUN' if RUN2E else
                      'DS-250 GEOMETRY STUDY, report only: no K re-placement, no link re-site (DS-248 step 4 held), nothing adopted; courtyard level on unvalidated drafts; physical fit NOT RUN'),
           'inputs': {'zudo_pd': {'read': 'git show only', 'main': PIN_MAIN, 'branch_claude/project-thread-gmj204': PIN_BRANCH,
                                  'files_sha256': {f'{(PIN_BRANCH if k in ("envelope", "flush_spec") else PIN_MAIN)[:8]}:{p}': sha(raw[k]) for k, p in ZFILES.items()},
                                  'b20_and_p_identical_at_both_pins': True},
                      'osc': {p: sha((ROOT / p).read_bytes()) for p in (lc.STACK, lc.RESITE, lc.GATE, DS249, lc.FRONT['JL'], 'design/grid/placements.lock.json')},
                      'K_candidate': lc.K_FILE, 'K_candidate_sha256': sha((ROOT / lc.K_FILE).read_bytes())},
           'frame': 'panel frame of the placement lock (mm, x right, y down); z toward the panel is positive, case rear at -40',
           'a_envelope_and_cut_out': a, 'b_depth_stack': b, 'c_jl_screws': c, 'd_displacement': d,
           'picture': PIC}
    text = json.dumps(res, indent=1) + '\n'
    if CHECK:
        if (ROOT / OUT).read_text() != text:
            raise SystemExit(f'drift: {OUT}')
        print('pd20 rotate study current')
        return
    (ROOT / OUT).write_text(text)
    draw(res, board, p_rot, new_cut, old_cut, jl_box, sites, rear_obs, front_obs, b_parts, terms, p1_rot, k_out)
    print(json.dumps({'a': {k: a[k] for k in ('b20_outline_panel', 'envelope_size_mm', 'cut_out_panel', 'cut_out_area_mm2')},
                      'b': {k: b[k] for k in ('planes_z_mm', 'corner_screw_heads', 'p_tallest_back_part', 'b20_tallest_front_part', 'verdict')},
                      'c': {'verdict': c['verdict'], 'screws': {k: {kk: v[kk] for kk in ('hole_panel', 'found', 'offset_to_JL_needed_mm')} | {'best': v['flush_base'] or v['cranked_foot']} for k, v in screws.items()},
                            'fallback': fallback},
                      'd': {k: d[k] for k in ('gained_by_K', 'lost_by_K', 'net_gain_mm2', 'links_in_new_cut_out', 'links_in_old_cut_out', 'run2_resites_whose_record_K_site_clears_new_cut_out',
                                              'jl_front_connectors_over_pd20', 'k_parts_in_lost_strip', 'k_parts_in_new_cut_out', 'k_tracks_in_lost_strip_by_layer', 'fixings', 'power_entry_reserve')}}, indent=1))


def draw(res, board, p_rot, new_cut, old_cut, jl_box, sites, rear_obs, front_obs, b_parts, terms, p1_rot, k_out):
    from PIL import Image, ImageDraw, ImageFont
    S, X, Y, X1, Y1 = 6, -6.0, -6.0, 134.0, 136.0
    W, H = int((X1 - X) * S), int((Y1 - Y) * S)
    side_w, top_h = 330, 30
    im = Image.new('RGB', (W + side_w, H + top_h), 'white')
    plan = Image.new('RGB', (W, H), 'white')
    dr = ImageDraw.Draw(plan)
    try:
        ft = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
    except OSError:
        ft = ImageFont.load_default()
    view = [X, Y, X1, Y1]

    def P(x, y):
        return (x - X) * S, (y - Y) * S

    def box(r, **kw):
        a, b_ = P(r[0], r[1]), P(r[2], r[3])
        dr.rectangle([a, b_], **kw)

    dr.polygon([P(x, y) for x, y in k_out], outline=(0, 110, 0), fill=(222, 242, 222))
    box(new_cut, fill='white', outline=(0, 110, 0), width=2)
    box([CASE_INNER[0], CASE_INNER[1], X1 + 10, Y1 + 10], outline=(70, 70, 70), width=3)
    box(jl_box, outline=(0, 0, 200), width=2)
    for o in rear_obs:
        if lc.hit(o['rect'], view):
            box(o['rect'], outline=(185, 185, 230) if o['kind'] == 'courtyard' else (90, 90, 180))
    for o in front_obs:
        if o['package'].startswith('Jack') and o['kind'] == 'courtyard' and lc.hit(o['rect'], view):
            box(o['rect'], outline=(140, 140, 255))
    for s in sites:
        if lc.hit(s['conn'], view):
            box(s['rects'][2], outline=(240, 150, 0), width=2)
            box(s['conn'], fill=(255, 205, 90), outline=(200, 120, 0))
    box(old_cut, outline=(210, 0, 0), width=2)
    box(board, outline=(0, 0, 0), width=4)
    box(p_rot, outline=(130, 0, 130), width=3)
    for q in b_parts:
        if q['h'] >= 8:
            box(q['rect'], outline=(130, 70, 0), width=2)
    for t in terms.values():
        box(t['courtyard_panel'], fill=(255, 130, 130), outline=(180, 0, 0))
    for c in p1_rot.values():
        dr.ellipse([P(c[0] - 2.5, c[1] - 2.5), P(c[0] + 2.5, c[1] + 2.5)], outline=(180, 0, 0), width=2)
    a = res['a_envelope_and_cut_out']
    u = a['receptacle']['span_panel_x']
    box([u[0], -2.0, u[1], -0.5], fill=(0, 0, 0))
    for ref, base in a['flush_bases_panel'].items():
        box(base, outline=(110, 110, 110), width=2)
        h = a['corner_holes_panel'][ref]
        dr.ellipse([P(h[0] - 1.5, h[1] - 1.5), P(h[0] + 1.5, h[1] + 1.5)], outline='black', width=2)
        dr.text(P(h[0] + 2.5, h[1] - 1), ref, fill='black', font=ft)
    for f in res['c_jl_screws']['panel_standoff_fallback'].values():
        s = f['standoff_axis_panel']
        dr.rectangle([P(s[0] - 3, s[1] - 3), P(s[0] + 3, s[1] + 3)], outline=(220, 0, 220), width=3)
    for v in res['c_jl_screws']['screws'].values():
        best = v['flush_base'] or v['cranked_foot'] or v['nearest_clear_point_any_offset']
        if best:
            s = best['screw_panel']
            col = (0, 150, 0) if v['found'] else (0, 150, 150)
            dr.ellipse([P(s[0] - HEAD_D / 2, s[1] - HEAD_D / 2), P(s[0] + HEAD_D / 2, s[1] + HEAD_D / 2)], outline=col, width=3)
            dr.line([P(*v['hole_panel']), P(*s)], fill=col, width=2)
    for h in res['c_jl_screws']['existing_jl_holes_in_pd20_outline']:
        x, y = h['xy']
        dr.ellipse([P(x - 1.1, y - 1.1), P(x + 1.1, y + 1.1)], fill=(0, 150, 150))
    im.paste(plan, (0, top_h))
    dr = ImageDraw.Draw(im)
    dr.text((6, 8), 'DS-250 study: PD20 turned a quarter turn (USB-C to the y-min wall) and flipped (cooler to the case rear). Panel frame, mm; paper geometry, physical fit NOT RUN',
            fill='black', font=ft)
    lx = W + 12
    legend = [((0, 0, 0), 'B20 turned, 95 x 110 (H4-H7, flush bases)'), ((130, 0, 130), 'Board P r3'),
              ((0, 110, 0), 'K (green); new cut-out (white)'), ((210, 0, 0), 'run 2 cut-out x 4-116, y 8-105'),
              ((0, 0, 200), 'JL outline (from y 20); rear parts'), ((240, 150, 0), 'JL FH12 site, 10 mm tail zone'),
              ((255, 130, 130), 'J6/J7 now: entries face the wall'), ((180, 0, 0), 'J6/J7 at P1 proposal (circles)'),
              ((0, 150, 150), 'nearest clear JL screw (not short)'), ((0, 150, 150), 'existing JL hole (dot)'),
              ((220, 0, 220), 'panel standoff fallback')]
    for i, (col, t) in enumerate(legend):
        dr.rectangle([lx, top_h + 10 + i * 22, lx + 14, top_h + 24 + i * 22], fill=col)
        dr.text((lx + 20, top_h + 10 + i * 22), t, fill='black', font=ft)
    z = res['b_depth_stack']['planes_z_mm']
    y0 = top_h + 300
    zs = 11.0

    def Z(v):
        return y0 + (-8 - v) * zs
    dr.text((lx, y0 - 22), 'Depth stack, z mm (panel up)', fill='black', font=ft)
    layers = (('JL', z['JL_face'], z['JL_rear'], (0, 0, 200)), ('P r3', z['p_back_face'], z['p_component_face'], (130, 0, 130)),
              ('K', z['K_face'], z['K_rear'], (0, 110, 0)), ('B20', z['b20_front'], z['b20_rear'], (0, 0, 0)),
              ('plate', z['b20_rear'], z['cooler_plate_face'], (150, 150, 150)), ('pad', z['cooler_plate_face'], z['case_inner_rear'], (240, 150, 0)))
    last = -1e9
    for name, v0, v1, col in layers:
        dr.rectangle([lx + 10, Z(v0), lx + 120, Z(v1)], fill=col)
        ty = max(Z(v0) - 2, last + 15)
        dr.text((lx + 130, ty), f'{name} {v0:g} .. {v1:g}', fill='black', font=ft)
        last = ty
    hz = res['b_depth_stack']['corner_screw_heads']['top_z_nominal']
    dr.line([lx, Z(-40), lx + 125, Z(-40)], fill='black', width=2)
    dr.text((lx + 130, max(Z(-40), last + 15)), 'case inner rear -40', fill='black', font=ft)
    dr.line([lx, Z(hz), lx + 125, Z(hz)], fill=(220, 0, 0), width=2)
    dr.text((lx + 130, max(Z(-40), last + 15) + 15), f'H4-H7 screw heads {hz:g}', fill=(220, 0, 0), font=ft)
    tall = res['b_depth_stack']['b20_tallest_front_part']
    dr.line([lx + 60, Z(tall['top_z']), lx + 120, Z(tall['top_z'])], fill=(130, 70, 0), width=2)
    dr.text((lx + 130, Z(tall['top_z']) + 4), f"B20 {tall['ref']} top {tall['top_z']:g}", fill=(130, 70, 0), font=ft)
    (ROOT / PIC).parent.mkdir(parents=True, exist_ok=True)
    im.save(ROOT / PIC, optimize=True)


if __name__ == '__main__':
    main()
