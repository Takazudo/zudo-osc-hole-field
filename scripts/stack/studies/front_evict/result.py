"""DS-269: record the front-board eviction study (screen, per-board runs, acceptance, reproducibility) from a run folder.
Host python, repository root. Usage: result.py [RUN_DIR] [REPRO.json]"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402

HERE = F.HERE
K_RUN2H_SHA = 'c12c16161c26b7686b1bbc8baa32d5262c3a9cdd795ce68ebf8bf7b015e3f21f'
LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'


def jl(p):
    return json.loads(Path(p).read_text())


def main(run='.circuit-cache/front-evict/run', repro='.circuit-cache/front-evict/repro-front-evict.json'):
    R = F.ROOT / run
    sc = jl(R / 'screen.json')
    inputs = jl(R / 'inputs.json')
    shas = {f['path']: f['sha256'] for f in inputs['files']}
    boards = {}
    for b in ('JL', 'JR', 'P'):
        v = sc['boards'][b]
        no_room = [{'link': l['link'], 'ref': e['ref'], 'owner': e.get('owner'), 'rule': e.get('owner_rule'), 'how': e.get('how'),
                    'diagnosis': e.get('diagnosis_ic_alone_within_25mm') or e.get('diagnosis_within_15mm_of_owner')}
                   for l in v['links'] for e in l['evict'] if not e['room']]
        rec = {'screen': {'links_with_parts_in_the_way': v['links_with_parts_in_the_way'], 'distinct_parts': v['distinct_parts'],
                          'ics': v['ics'], 'verdict': v['verdict'], 'no_room': no_room}}
        if (R / b / 'metrics.json').exists():
            m = jl(R / b / 'metrics.json')
            e = jl(R / b / 'evict' / 'eviction.json')
            vo = jl(R / b / 'voided.json')
            da, db = jl(R / b / 'drc-before-summary.json'), jl(R / b / 'drc-after-summary.json')
            lk = jl(R / b / 'link-check.json')
            mine = [x for x in lk['links'] if x['front'] == b]
            hard = [x['id'] for x in lk['links'] if any(not f.startswith('nets') for f in x['fails']) and x['front'] == b]
            net_only = [x['id'] for x in lk['links'] if x['fails'] and all(f.startswith('nets') for f in x['fails'])]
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
                {'item': 'pose verification', 'value': m['pose_verify']['mismatches'], 'pass': m['pose_verify']['pass']},
            ]
            rec['run'] = {
                'moved_parts': e['moved_parts'], 'passes_used': e['passes_used'], 'stop': e['stop'], 'face_changes': e['face_changes'],
                'face_change_note': 'none possible on P: its front face carries no SMD package',
                'remaining_in_the_way': e['remaining_in_the_way'], 'moves': e['moves'],
                'p_connector_shifts': jl(R / 'base' / 'link-resite-ds269.json')['ds269']['shifted'] if b == 'P' else None,
                'voided_copper': {k: vo[k] for k in ('copper_before', 'voided', 'voided_total', 'other_net_copper_under_moved_pads',
                                                     'other_net_copper_under_moved_pads_total', 'note')},
                'drc_before': da, 'drc_after': db, 'metrics': m,
                'link_check': {'links_failing_on_this_board': [x['id'] for x in mine if x['fails']],
                               'goal_beyond_slot': {x['id']: x['goals']['front_beyond_slot'] for x in mine if x['goals']['front_beyond_slot']},
                               'goal_short_ends': {x['id']: x['goals']['front_short_ends'] for x in mine if x['goals']['front_short_ends']},
                               'leads_to_trim': sorted({r for x in mine for r in x['front_end']['leads_to_trim']}),
                               'summary': lk['summary'], 'net_only_failures_all_62': net_only},
                'acceptance': acc, 'failed': [a['item'] for a in acc if not a['pass']]}
            pic = HERE / 'pictures'
            pic.mkdir(exist_ok=True)
            shutil.copy(R / b / 'rear.png', pic / f'{b}-rear-after.png')
        boards[b] = rec
    rp = jl(F.ROOT / repro) if (F.ROOT / repro).exists() else None
    res = {
        'decision': 'DS-269 (DS-248 step 5)',
        'status': ('NOT ACCEPTED: JL and JR STOP in the screen (no free rear-face room for parts in the way within the DS-269 '
                   'limits); P clears every body, latch-margin, tail-zone and loop failure but fails M1 (16 to 15, C122/U102). '
                   'Unvalidated draft; nothing adopted; #318 stays HOLD; limits ASSUMED'),
        'inputs': inputs['files'], 'screen_rule': sc['rule'], 'screen_constants': sc['constants'], 'boards': boards,
        'all_62_links_after': {'note': 'P candidate in place, JL and JR unchanged (STOP)',
                               **({k: boards['P']['run']['link_check']['summary'][k] for k in ('links_failing', 'loop_under_2mm', 'front_body',
                                                                                               'front_latch_margin', 'front_tail_zone', 'nets',
                                                                                               'front_board_failures_by_board')}
                                  if 'run' in boards['P'] else {})},
        'reproducibility': {'tool': 'scripts/stack/studies/mc04_k_replace/repro_compare.py',
                            'how': 'run_all.sh into .circuit-cache/front-evict/run, moved to run-A, run again, compared',
                            'result': {k: rp[k] for k in ('files', 'identical', 'differing', 'only_in_one', 'byte_identical')} if rp else None,
                            'drc_note': 'raw DRC reports kept in run.raw (KiCad names a different touching item in some copper violations '
                                        'from run to run); the compared summaries are equal'},
        'not_run': ['routing of the voided and overlapped copper', 'zone refill', 'ERC', 'physical fit', 'the independent review (DS-269)',
                    'JL and JR placement runs (STOP in the screen)'],
    }
    F.write(HERE / 'result-ds269.json', res)
    print(res['status'])
    for b, v in boards.items():
        print(b, v['screen']['verdict'], v.get('run', {}).get('failed'))


if __name__ == '__main__':
    main(*sys.argv[1:3])
