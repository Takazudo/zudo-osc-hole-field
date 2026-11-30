"""Record run 2h (DS-266: run 2g with the face-aware, exact-gap hand steps of exact_fit.py, the six further DS-265
nudges, the metrics hand-part count and the record corrections) against the DS-264 (6) acceptance list with M1 not
below 623 and two byte-identical runs. Run 2h replaces run 2g only when every item holds; otherwise run 2g stays the
K candidate and the reasons are recorded. Pictures and the durable files are copied only when run 2h is adopted.
Host python with shapely, repository root. Usage: result_run2h.py"""
import hashlib
import json
import math
import os
import shutil
import sys
from pathlib import Path

os.environ.update(KR_RUN2H='1', KR_RUN2G='1', KR_RUN2F='1', KR_RUN2E='1', KR_RUN2D='1')
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
C = ROOT / '.circuit-cache/mc04-k-replace/run2h'
S = 'scripts/stack/studies/mc04_k_replace'
LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
GROUND = ('AGND', 'GND', 'DGND')


def jl(p):
    return json.loads(Path(p).read_text())


def main():
    import metrics as M
    s = jl(C / 'fixed/summary.json')
    m = jl(C / 'fixed/board/metrics.json')
    p = jl(C / 'fixed/plan-draft.json')
    lk = jl(C / 'link-check-ds249.json')['summary']
    log = jl(C / 'run2c-log.json')
    plan = jl(C / 'area-plan-r3.json')
    a = jl(C / 'fixed/board/k-after.json')
    f2f = jl(C.parent / 'run2f/area-plan-r3.json')
    W = {f['ref']: M.world(f) + (f['back'],) for f in a['footprints']}
    # U6101 and C6110: C6110's rail pad to U6101's supply pad on the same net
    u = W['U6101']
    rail = []
    for n, net, xy in W['C6110'][1]:
        if net in GROUND:
            continue
        for un, unet, uxy in u[1]:
            if unet == net:
                rail.append((round(math.dist(xy, uxy), 3), n, un, net))
    c6110 = min(rail) if rail else None
    n1 = next(x['rect'] for x in plan['functions'] if x['function'] == 'N1' and x['face'] == 'B')
    ub = u[0]
    u_inside = u[2] and ub[0] >= n1[0] and ub[1] >= n1[1] and ub[2] <= n1[2] and ub[3] <= n1[3]
    block = {}
    for r in ('C6110', 'C6101', 'C6102', 'R6101', 'R6102', 'C6103'):
        if r in W:
            cx = (W[r][0][0] + W[r][0][2]) / 2
            cy = (W[r][0][1] + W[r][0][3]) / 2
            block[r] = {'centre': [round(cx, 2), round(cy, 2)], 'face': 'B' if W[r][2] else 'F',
                        'to_U6101_centre_mm': round(math.dist((cx, cy), ((ub[0] + ub[2]) / 2, (ub[1] + ub[3]) / 2)), 2),
                        'how': p['how'].get(r)}
    # spills in two classes (DS-264 (3)), with the distance to the owner IC centre
    meta = jl(C / 'fixed/meta.json')

    def owner_d(r):
        o = meta['owner'].get(r)
        if not o or o not in W or not W[r][0] or not W[o][0]:
            return None, o
        c1 = ((W[r][0][0] + W[r][0][2]) / 2, (W[r][0][1] + W[r][0][3]) / 2)
        c2 = ((W[o][0][0] + W[o][0][2]) / 2, (W[o][0][1] + W[o][0][3]) / 2)
        return round(math.dist(c1, c2), 2), o
    same, kept = [], []
    for r in sorted(p['spilled_passives']):
        d, o = owner_d(r)
        row = {'ref': r, 'owner': o, 'owner_distance_mm': d, 'how': p['how'].get(r)}
        (kept if p['how'].get(r, '').startswith('face-kept') else same).append(row)
    k_side = sum(len(lk[k]) for k in ('K_body', 'K_latch_margin', 'K_tail_zone', 'K_tail_zone_in_cut_out', 'K_front_over_slot'))
    lock = hashlib.sha256((ROOT / 'design/grid/placements.lock.json').read_bytes()).hexdigest()
    c8 = min(m['PD20']['nearest_ds97_package']['distance_mm'], m['PD20']['nearest_protected_net_pad']['distance_mm'])
    ratios_2f = {(x['function'], x['face']): x['free_over_need'] for x in f2f['functions']}
    ratios = {(x['function'], x['face']): x['free_over_need'] for x in plan['functions']}
    fell = sorted(f'{k[0]} {k[1]}' for k, v in ratios.items() if ratios_2f.get(k, 0) >= 1.0 and v < 1.0)
    e1 = ratios.get(('E1', 'F'))
    fill = log['fill_after_moves']
    repro = jl(HERE / 'reproducibility-run2h.json') if (HERE / 'reproducibility-run2h.json').exists() else None
    over = [x for x in p['edge_overlaps'] if x['depth_mm'] > 1.5]
    c5f = jl(HERE / 'reproducibility-run2e.json')['c5_fixed_inputs']['files']
    c5 = all(hashlib.sha256((ROOT / f['path']).read_bytes()).hexdigest() == f['sha256'] for f in c5f)
    hand = p.get('hand_placed_check', [])
    nudge = jl(C / 'fixed/bypass-nudge.json')
    dec = meta['dec']

    def rail_d(cap, ic):
        best = None
        for n, net, xy in W[cap][1]:
            if not net or net in GROUND:
                continue
            for un, unet, uxy in W[ic][1]:
                if unet == net:
                    d = math.dist(xy, uxy)
                    best = d if best is None else min(best, d)
        return None if best is None else round(best, 3)
    nudges = [{'cap': x['cap'], 'ic': x['ic'], 'net': x['net'], 'before_mm': x['before_mm'], 'moved': x['moved'],
               'moved_mm': x.get('moved_mm'), 'after_mm_board': rail_d(x['cap'], x['ic']),
               'smallest_courtyard_gap_after_mm': x.get('smallest_courtyard_gap_after_mm'), 'reason': x.get('reason'),
               'refused_poses_by_reason': x.get('refused_poses_by_reason')} for x in nudge['nudges']]
    unmet = {x['cap']: x for x in m['C6']['M1']['unmet']}
    compromise = [{'cap': c_, 'ic': x['ic'], 'distance_mm': x.get('distance_mm'), 'why': next(
        (y['reason'] for y in nudge['nudges'] if y['cap'] == c_ and not y['moved']), 'outside the DS-265 nudge band or the nudge did not reach 3.0 mm')}
        for c_, x in sorted(unmet.items())]
    acc = [
        {'item': 'C1 to C5 pass', 'value': {'C1': m['C1'].get('pass'), 'C2_overlaps': len(s['courtyards_overlap']), 'C3': m['C3']['pass'],
                                            'C4': m['C4']['pass'], 'C5_fixed_inputs_equal_to_run2c_record': c5},
         'pass': bool(m['C1'].get('pass') and not s['courtyards_overlap'] and m['C3']['pass'] and m['C4']['pass'] and c5)},
        {'item': 'lock byte-equal', 'value': lock[:16], 'pass': lock == LOCK_SHA},
        {'item': 'U6101 inside N1 rear', 'value': {'courtyard': [round(v, 2) for v in ub], 'N1_rear': n1, 'hand_placed_check': hand},
         'pass': bool(u_inside and hand and all(h['inside'] for h in hand))},
        {'item': 'C6110 rail pad within 3.0 mm of the U6101 supply pad', 'value': c6110, 'pass': bool(c6110 and c6110[0] <= 3.0)},
        {'item': 'no IC outside its area beyond edge overlaps of at most 1.5 mm', 'value': {'ics_outside_their_area': p['ics_outside_their_area'],
                                                                                         'edge_overlaps': p['edge_overlaps']},
         'pass': not p['ics_outside_their_area'] and not over},
        {'item': 'M1 at least 621', 'value': m['C6']['M1']['met'], 'pass': m['C6']['M1']['met'] >= 621},
        {'item': 'M1 not below 623 (run 2g)', 'value': m['C6']['M1']['met'], 'pass': m['C6']['M1']['met'] >= 623},
        {'item': 'M2 at least 700', 'value': m['C6']['M2']['met'], 'pass': m['C6']['M2']['met'] >= 700},
        {'item': 'same-face spilled passives at most 10', 'value': len(same), 'pass': len(same) <= 10},
        {'item': 'ratsnest signals at most 75,000 mm', 'value': m['C7']['after']['signals_mm'], 'pass': m['C7']['after']['signals_mm'] <= 75000},
        {'item': 'C8 at least 15 mm', 'value': c8, 'pass': c8 >= 15.0},
        {'item': 'zero K-side link failures', 'value': k_side, 'pass': k_side == 0},
        {'item': 'fill at most 0.97', 'value': fill, 'pass': max(fill.values()) <= 0.97},
        {'item': 'no function at or above 1.00 in run 2f below 1.00 (E1 front at least 1.00)', 'value': {'fell_below_1': fell, 'E1_F': e1},
         'pass': not fell and e1 is not None and e1 >= 1.0},
        {'item': 'two byte-identical runs', 'value': repro['candidate']['twice'] if repro else None,
         'pass': bool(repro and repro['candidate']['twice']['byte_identical'])},
    ]
    failed = [x['item'] for x in acc if x['pass'] is False]
    g2 = jl(HERE / 'result-run2g.json')
    tz = jl(C / 'fixed/tail-zone-move.json')
    res = {
        'status': ('K CANDIDATE run 2h (DS-266): replaces run 2g; unvalidated draft; #318 stays HOLD; physical fit NOT RUN'
                   if not failed else 'RUN 2H (DS-266): NOT ADOPTED, fails ' + '; '.join(failed) + '; run 2g stays the K candidate; '
                   'unvalidated draft; #318 stays HOLD'),
        'decision': 'DS-264, DS-265, DS-266',
        'switch': 'KR_RUN2H=1 with KR_RUN2G, KR_RUN2F and KR_RUN2E; the pipeline is run2h.sh (tail_zone_fix.py and bypass_nudge.py use exact_fit.py)',
        'c1607_move_ds254': {k: tz.get(k) for k in ('pose_before_board', 'pose_after_board', 'moved_mm', 'pin_distance_mm_after', 'clearance_test', 'check_after')},
        'outside_area_geometric': m.get('outside_area_geometric'),
        'bypass_nudge_ds265': {'rule': nudge['rule'], 'target_mm': nudge['target_mm'], 'max_move_mm': nudge['max_move_mm'], 'pairs': nudges},
        'm1_unmet_after_nudge': compromise,
        'u6101': {'site': jl(HERE / 'u6101-run2g.json'), 'block': block, 'c6110_rail_to_supply': c6110},
        'hand_placements': {'U6101': 'DS-264 (1), inside N1 rear', 'U219': 'tool-placed; the DS-246 hand pose is retired (DS-264 (4))'},
        'acceptance': acc, 'failed': failed,
        'spills': {'same_face': same, 'face_kept_trimmers': kept, 'rule': ('DS-264 (3): same-face spills (nearest free spot on the face) are gated '
                                                                         'at 10; face-kept trimmers are reported with their owner distance, not gated')},
        'run2h': {'placed': s['parts_posed'], 'unplaced': len(s['unplaced']), 'courtyard_overlaps': len(s['courtyards_overlap']),
                  'rounds': [{'round': r['round'], 'returncode': r['returncode'], 'ics': [x['ic'] for x in (r['stop'] or {}).get('ics', [])],
                              'stop': (r['stop'] or {}).get('stop')} for r in log['rounds']],
                  'face_moves': log['moves'], 'fill': fill, 'M1': m['C6']['M1']['met'], 'M1_pairs': m['C6']['M1']['pairs'],
                  'M1_unmet': [{k: x.get(k) for k in ('part', 'ic', 'pin', 'distance_mm') if k in x} or x for x in m['C6']['M1']['unmet']],
                  'M2': m['C6']['M2']['met'], 'C7': m['C7']['after'], 'C8': m['PD20'], 'drc_violation_types': s['drc_violation_types'],
                  'schematic_parity_items': s['drc_schematic_parity_items'], 'oracle': s['kicad_version'], 'pose_verify': s['pose_verify'],
                  'links_failing': lk['links_failing'], 'k_side_link_failures': k_side,
                  'below_1_final_plan': {f'{k[0]} {k[1]}': v for k, v in ratios.items() if v < 1.0}},
        'run2g': {'M1': g2['run2g']['M1'], 'M2': g2['run2g']['M2'], 'C7_signals_mm': g2['run2g']['C7']['signals_mm'],
                  'board_sha256': g2['candidate_board']['sha256'], 'status': ('history (DS-266): replaced by run 2h' if not failed else
                                                                               'stays the K candidate (DS-266)')},
        'run2f': {k: jl(HERE / 'result-run2f.json')['run2f'][k] for k in ('M1', 'M2', 'C7_signals_mm', 'C8')},
        'run2e': {k: jl(HERE / 'result-run2e.json')[k] for k in ('M1', 'M2')},
        'reproducibility': repro,
        'run2e_history': {
            'status': 'history (DS-265): replaced by run 2g; not the K candidate',
            'ics_outside_their_area': ['U6101'],
            'u6101_defect': ('U6101 (NOISE2) keeps the DS-245 (1) hand pose (278.0, 24.5) on the rear, inside M4A rear and 141.6 mm '
                             'from N1 rear; its block stands with N1, and C6110 is 143.86 mm from the U6101 supply pad (an M1 miss). '
                             'It counts as an IC outside its area under DS-264 (2) (review adee27cd, finding 1)'),
            'run2g_fix': 'the DS-264 site (124.0, 20.0) inside N1 rear places the whole block within 9.6 mm and C6110 at 2.46 mm'},
        'not_run': ['routing', 'ERC', 'physical fit', 'JL re-placement for the proposed JL connector sites'],
    }
    if not failed:
        pic = HERE / 'pictures/run2h'
        pic.mkdir(parents=True, exist_ok=True)
        for tag in ('final', 'fixed'):
            for side in ('front', 'rear'):
                shutil.copy(C / tag / f'board/k-candidate-{side}.png', pic / f'{tag}-k-candidate-{side}.png')
        for fc in ('F', 'B'):
            shutil.copy(C / f'plan-r3.{fc}.png', pic / f'plan-r3.{fc}.png')
        shutil.copy(C / 'area-plan-r3.json', HERE / 'area-plan-run2h-r3.json')
        shutil.copy(C / 'link-check-ds249.json', HERE / 'link-check-run2h-ds249.json')
        shutil.copy(C / 'fixed/bypass-nudge.json', HERE / 'bypass-nudge-run2h.json')
        res['pictures'] = [f'{S}/pictures/run2h/{tag}-k-candidate-{side}.png' for tag in ('final', 'fixed') for side in ('front', 'rear')] + \
            [f'{S}/pictures/run2h/plan-r3.{fc}.png' for fc in ('F', 'B')]
        res['candidate_board'] = {'file': '.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb',
                                  'sha256': hashlib.sha256((C / 'fixed/board/k-candidate.kicad_pcb').read_bytes()).hexdigest()}
    (HERE / 'result-run2h.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('status', 'acceptance')}, indent=1, default=str)[:6000])
    print(json.dumps(res['u6101']['block'], indent=1))
    print('same', len(same), 'kept', len(kept))


if __name__ == '__main__':
    main()
