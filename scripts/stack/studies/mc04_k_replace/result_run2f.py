"""Record run 2f (DS-262 re-balance pass) against its acceptance list and against run 2e. Run 2f replaces run 2e only
when every item holds; otherwise run 2e stands and the shortage is recorded as a compromise.
Host python, repository root. Usage: result_run2f.py"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
C = ROOT / '.circuit-cache/mc04-k-replace/run2f'
LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'


def jl(p):
    return json.loads(Path(p).read_text())


def main():
    s = jl(C / 'fixed/summary.json')
    m = jl(C / 'fixed/board/metrics.json')
    p = jl(C / 'fixed/plan-draft.json')
    lk = jl(C / 'link-check-ds249.json')['summary']
    log = jl(C / 'run2c-log.json')
    e = jl(HERE / 'result-run2e.json')
    k_side = sum(len(lk[k]) for k in ('K_body', 'K_latch_margin', 'K_tail_zone', 'K_tail_zone_in_cut_out', 'K_front_over_slot'))
    lock = hashlib.sha256((ROOT / 'design/grid/placements.lock.json').read_bytes()).hexdigest()
    c8 = min(m['PD20']['nearest_ds97_package']['distance_mm'], m['PD20']['nearest_protected_net_pad']['distance_mm'])
    acc = [
        {'item': 'spilled passives at most 15', 'value': len(p['spilled_passives']), 'pass': len(p['spilled_passives']) <= 15},
        {'item': 'M2 at least 681', 'value': m['C6']['M2']['met'], 'pass': m['C6']['M2']['met'] >= 681},
        {'item': 'M1 at least 620', 'value': m['C6']['M1']['met'], 'pass': m['C6']['M1']['met'] >= 620},
        {'item': 'C8 at least 15 mm', 'value': c8, 'pass': c8 >= 15.0},
        {'item': 'zero K-side link failures', 'value': k_side, 'pass': k_side == 0},
        {'item': 'lock byte-equal', 'value': lock[:16], 'pass': lock == LOCK_SHA},
        {'item': 'two byte-identical runs', 'value': 'NOT RUN: the first run already fails the spill limit, so run 2f cannot replace run 2e',
         'pass': None},
    ]
    failed = [a['item'] for a in acc if a['pass'] is False]
    area = jl(HERE / 'run2f-area-step.json')
    plan = jl(C / 'area-plan-r3.json')
    res = {
        'status': ('RUN 2F (DS-262 re-balance pass): NOT ADOPTED, fails ' + ', '.join(failed) + '; run 2e stands as the K candidate; '
                   'unvalidated draft; #318 stays HOLD; physical fit NOT RUN') if failed else 'RUN 2F meets its acceptance list',
        'decision': 'DS-262',
        'switch': 'KR_RUN2F=1 with KR_RUN2E (run2c.py reads area-plan-run2f-layout.json); the pipeline is run2f.sh',
        'area_step': {'file': 'scripts/stack/studies/mc04_k_replace/run2f-area-step.json', 'chosen': area['chosen'],
                      'band_changes': jl(HERE / 'area-plan-run2f-layout.json')['run2f_band_changes'], 'fill': area['chosen_fill'],
                      'fell_below_1': area['fell_below_1'], 'below_1_after': area['below_1_after'],
                      'every_function_at_1_00': not area['below_1_after'],
                      'why_not_all_at_1_00': ('infeasible under DS-262: on the front the F-corner hangs from the row 2 lower edge, so any drop beyond '
                                              '2 mm takes A04/A05 (and with 4 mm O3) below 1.00, and F-upper (E1, H2) cannot change; on the rear '
                                              'the rows below row 1 together need more than their usable free area, and no allowed edge reaches '
                                              'the surplus in B-upper or B-right')},
        'acceptance': acc, 'failed': failed,
        'run2f': {'placed': s['parts_posed'], 'unplaced': len(s['unplaced']), 'courtyard_overlaps': len(s['courtyards_overlap']),
                  'rounds': [{'round': r['round'], 'returncode': r['returncode'], 'ics': [x['ic'] for x in (r['stop'] or {}).get('ics', [])]} for r in log['rounds']],
                  'edge_overlaps': p['edge_overlaps'], 'spilled_passives': sorted(p['spilled_passives']),
                  'M1': m['C6']['M1']['met'], 'M2': m['C6']['M2']['met'], 'C7_signals_mm': m['C7']['after']['signals_mm'], 'C8': m['PD20'],
                  'C1': m['C1'].get('pass'), 'C3': m['C3']['pass'], 'C4': m['C4']['pass'], 'drc_violation_types': s['drc_violation_types'],
                  'schematic_parity_items': s['drc_schematic_parity_items'], 'oracle': s['kicad_version'], 'links_failing': lk['links_failing'],
                  'k_side_link_failures': k_side,
                  'below_1_final_plan': {f"{a['function']} {a['face']}": a['free_over_need'] for a in plan['functions'] if a['free_over_need'] < 1.0}},
        'run2e': {'spilled_passives': len(e['spilled_passives']), 'M1': e['M1']['met'], 'M2': e['M2']['met'],
                  'C7_signals_mm': e['checks_c1_to_c8']['C7_ratsnest_signals_mm'], 'C8': e['pd20']},
        'compromise': ('Run 2e stands (DS-262): it carries 43 spilled passives (limit for a replacement 15), mostly F1 front and F2 rear, '
                       'and M2 666 of 988 against run 2d\'s 681. The one allowed re-balance pass lifts M2 to 704 and C8 to 28.28 mm but '
                       'leaves 22 spilled passives, 12 of them in F1 (U21xx), because F1 front gains only 2 mm before the front corner '
                       'band takes A04/A05 below 1.00. Recorded as the run 2e shortage for review.'),
        'bulk_outputs': '.circuit-cache/mc04-k-replace/run2f (not kept as a candidate)',
    }
    (HERE / 'result-run2f.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('status', 'acceptance')}, indent=1))


if __name__ == '__main__':
    main()
