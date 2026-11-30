"""DS-270: record the second eviction pass (per-board runs, steps, shoves, face changes, stuck parts with re-site
candidates, acceptance, reproducibility) from a run folder. Host python, repository root.
Usage: result270.py [RUN_DIR] [REPRO.json] [REPRO_CHECKS.json]"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402
from result import K_RUN2H_SHA, LOCK_SHA  # noqa: E402

HERE = F.HERE


def jl(p):
    return json.loads(Path(p).read_text())


def _fewest(x):
    """The shift with the fewest front-end failures (ties: smallest shift), and its failures."""
    best = min(x['shifts'], key=lambda c: (len(c['front_fails']), abs(c['shift_mm']), c['shift_mm']))
    return {'fewest_front_failures': {'shift_mm': best['shift_mm'], 'front_fails': best['front_fails'], 'K_ok': best['K_ok']},
            'front_failures_at_zero': x['at_zero']['front_fails']}


def board_rec(R, b, shas, lk_all):
    m = jl(R / b / 'metrics.json')
    e = jl(R / b / 'evict' / 'eviction.json')
    vo = jl(R / b / 'voided.json')
    da, db = jl(R / b / 'drc-before-summary.json'), jl(R / b / 'drc-after-summary.json')
    rc = jl(R / b / 'resite-candidates.json')
    mine = [x for x in lk_all['links'] if x['front'] == b]
    hard = [x['id'] for x in mine if any(not f.startswith('nets') for f in x['fails'])]
    acc = [
        {'item': f'no body, latch-margin, tail-zone or loop failure on the {b} links', 'value': hard, 'pass': not hard},
        {'item': 'K byte-equal (run 2h)', 'value': shas[F.K_BOARD][:16], 'pass': shas[F.K_BOARD] == K_RUN2H_SHA},
        {'item': 'lock byte-equal', 'value': shas[F.LOCK][:16], 'pass': shas[F.LOCK] == LOCK_SHA},
        {'item': '0 courtyard overlaps, own box test', 'value': m['C2_box_test']['after'], 'pass': m['C2_box_test']['pass']},
        {'item': '0 courtyard overlaps, native DRC', 'value': db['courtyard_violations'], 'pass': not db['courtyard_violations']},
        {'item': 'footprint count unchanged', 'value': [m['C1']['before'], m['C1']['after']], 'pass': m['C1']['pass']},
        {'item': 'schematic parity 0 (DRC) and pad-net parity', 'value': [db['schematic_parity_items'], m['C4_pad_net_parity']['differences']],
         'pass': db['schematic_parity_items'] == 0 and m['C4_pad_net_parity']['pass']},
        {'item': 'M1 not below its baseline', 'value': {k: m['M1'][k] for k in ('pairs', 'before', 'after', 'lost')}, 'pass': m['M1']['pass']},
        {'item': 'M2 at most 2 % lower, lost pads named', 'value': {k: m['M2'][k] for k in ('pads', 'before', 'after', 'change_pct', 'lost')},
         'pass': m['M2']['pass']},
        {'item': 'ratsnest at most 3 % higher', 'value': m['C7_ratsnest'], 'pass': m['C7_ratsnest']['pass']},
        {'item': f'part cap ({F.CAP[b]})', 'value': e['moved_parts'], 'pass': e['moved_parts'] <= F.CAP[b]},
        {'item': 'at most three passes', 'value': e['passes_used'], 'pass': e['passes_used'] <= 3},
        {'item': 'at most 6 IC blocks to the front face', 'value': [x['ic'] for x in e['front_ic_blocks']], 'pass': len(e['front_ic_blocks']) <= 6},
        {'item': 'at most 10 single-part face changes (DS-269)', 'value': e['front_single_parts'], 'pass': len(e['front_single_parts']) <= 10},
        {'item': 'pose verification', 'value': m['pose_verify']['mismatches'], 'pass': m['pose_verify']['pass']},
    ]
    steps = {}
    for s in e['steps']:
        steps.setdefault(s['step'], []).append(s['ref'])
    rec = {
        'moved_parts': e['moved_parts'], 'passes_used': e['passes_used'], 'stop': e['stop'],
        'solved_by_step': {k: sorted(v) for k, v in sorted(steps.items())},
        'solved_by_step_counts': {k: len(v) for k, v in sorted(steps.items())},
        'steps': e['steps'], 'shoved_neighbours': e['shoved_neighbours'], 'front_ic_blocks': e['front_ic_blocks'],
        'front_single_parts': e['front_single_parts'], 'face_changes': e['face_changes'],
        'recomputed_with_held_parts': e.get('recomputed_with_fixed'),
        'stuck': e['stuck'], 'remaining_in_the_way': e['remaining_in_the_way'],
        'resite_candidates_not_applied': [dict({k: x[k] for k in ('link', 'long_axis', 'stuck_parts', 'smallest_clear_shift_mm',
                                                                  'clear_shifts_mm')}, **_fewest(x)) for x in rc['links']],
        'moves': e['moves'],
        'voided_copper': {k: vo[k] for k in ('copper_before', 'voided', 'voided_total', 'other_net_copper_under_moved_pads',
                                             'other_net_copper_under_moved_pads_total', 'note')},
        'drc_before': da, 'drc_after': db, 'metrics': m,
        'link_check': {'links_failing_on_this_board': [x['id'] for x in mine if x['fails']],
                       'hard_failures': {x['id']: [f for f in x['fails'] if not f.startswith('nets')] for x in mine
                                         if any(not f.startswith('nets') for f in x['fails'])},
                       'goal_beyond_slot': {x['id']: x['goals']['front_beyond_slot'] for x in mine if x['goals']['front_beyond_slot']},
                       'goal_short_ends': {x['id']: x['goals']['front_short_ends'] for x in mine if x['goals']['front_short_ends']},
                       'leads_to_trim': sorted({r for x in mine for r in x['front_end']['leads_to_trim']})},
        'acceptance': acc, 'failed': [a['item'] for a in acc if not a['pass']],
    }
    if b == 'P':
        rec['c122_shove_try'] = e['c122_shove_try']
        if e['c122_shove_try']['result'].startswith('fails') and m['M1']['lost'] == ['C122'] and rec['failed'] == ['M1 not below its baseline']:
            rec['ruling'] = ('DS-270 (2): P is the P candidate; C122/U102 at %.2f mm (M1 15 of 16) is a recorded compromise; '
                             'L10 and L12 are not re-sited' % e['c122_shove_try']['after_mm'])
        rec['p_connector_shifts'] = jl(R / 'base' / 'link-resite-ds269.json')['ds269']['shifted']
    pic = HERE / 'pictures'
    pic.mkdir(exist_ok=True)
    for side in ('rear', 'front'):
        shutil.copy(R / b / f'{side}.png', pic / f'ds270-{b}-{side}-after.png')
    return rec


def main(run='.circuit-cache/front-evict/run270', repro='.circuit-cache/front-evict/repro-run270.json',
         checks='.circuit-cache/front-evict/repro-checks-ds270.json'):
    R = F.ROOT / run
    inputs = jl(R / 'inputs.json')
    shas = {f['path']: f['sha256'] for f in inputs['files']}
    lk = jl(R / 'link-check-all.json')
    boards = {b: board_rec(R, b, shas, lk) for b in ('JL', 'JR', 'P')}
    hard_all = [x['id'] for x in lk['links'] if any(not f.startswith('nets') for f in x['fails'])]
    net_only = [x['id'] for x in lk['links'] if x['fails'] and all(f.startswith('nets') for f in x['fails'])]
    rp = jl(F.ROOT / repro) if (F.ROOT / repro).exists() else None
    ck = jl(F.ROOT / checks) if (F.ROOT / checks).exists() else None
    stuck = {b: [s['ref'] for s in v['stuck']] for b, v in boards.items()}
    res = {
        'decision': 'DS-270 (DS-248 step 5, second pass)',
        'status': None,
        'inputs': inputs['files'], 'boards': boards,
        'all_62_links_after': {'note': 'K run 2h with the JL, JR and P candidates in place',
                               'links_with_body_latch_tail_or_loop_failures': hard_all, 'net_only_failures': net_only,
                               'net_only_at_most_7': len(net_only) <= 7,
                               **{k: lk['summary'][k] for k in ('links_failing', 'loop_under_2mm', 'front_body', 'front_latch_margin',
                                                                 'front_tail_zone', 'nets', 'front_board_failures_by_board', 'goal_misses')}},
        'reproducibility': {'tool': 'scripts/stack/studies/mc04_k_replace/repro_compare.py',
                            'how': 'run_all_270.sh into .circuit-cache/front-evict/run270, moved to run270-A, run again, compared',
                            'result': {k: rp[k] for k in ('files', 'identical', 'differing', 'only_in_one', 'byte_identical')} if rp else None,
                            'earlier_runs_still_reproduce': ck,
                            'drc_note': 'raw DRC reports kept in run270.raw (KiCad names a different touching item in some copper '
                                        'violations from run to run); the compared summaries are equal'},
        'not_run': ['routing of the voided and overlapped copper', 'zone refill', 'ERC', 'physical fit',
                    'front-face height of the face-changed parts against the panel (NOT ESTABLISHED)',
                    'the independent review covering JL, JR and P (DS-270 (3))',
                    'the re-site candidates (reported for the design authority, not applied)'],
    }
    acc_ok = {b: not v['failed'] or 'ruling' in v for b, v in boards.items()}
    res['status'] = ('NOT ACCEPTED: ' if not all(acc_ok.values()) else 'ACCEPTANCE MET: ') + '; '.join(
        f"{b} {'stuck ' + str(len(stuck[b])) + ' parts' if stuck[b] else 'no stuck part'}, failed: {', '.join(v['failed']) or 'none'}"
        + (' (recorded compromise, DS-270 (2))' if 'ruling' in v else '')
        for b, v in boards.items()) + '. Unvalidated draft; nothing adopted; #318 stays HOLD; limits ASSUMED'
    F.write(HERE / 'result-ds270.json', res)
    print(res['status'])


if __name__ == '__main__':
    main(*sys.argv[1:4])
