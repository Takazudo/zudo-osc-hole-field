"""JR relaxed-guard relief study (DS-337) stage 4: the result table, the owner sentence, attempts and run time.

Usage: result.py OUT_DIR   (host python; reads .circuit-cache/jr-relief-guard/run/R*/ and the run logs)
Writes OUT_DIR/result.json and OUT_DIR/attempts.json. Per run: the settings; level search wall seconds (step 1) and its
cap state; the stage 1 figures (cost.json); the stage 2 figures (proof-jr.json level 2: geometry, guards at the run's
slack, native DRC against the base); the stage 3 trial figures (escapes, M1, M2 nodes, class 6, unsited pins by class,
DRC after each class); the heavy-guard run seconds and queue wait seconds taken from the run logs. Run time is the level
search plus the heavy-guard run seconds; wait time is reported apart. The owner sentence uses the largest slack whose
run completed its trial. Unsited pins are class 6 pins with no via site, not open connections.
Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
G = ROOT / '.circuit-cache/jr-relief-guard'
RUNS = [('R0', 0.0, False), ('R1', 0.0, True), ('R2', 0.5, True), ('R3', 1.0, True), ('R4', 2.0, True)]
BASE_UNSITED, L2_UNSITED = 229, 222


def log_sections():
    """heavy-guard run and wait seconds per run, from the three run logs."""
    out = {r: {'heavy_run_sec': 0, 'heavy_wait_sec': 0, 'heavy_steps': []} for r, _, _ in RUNS}
    for name in ('R0.log', 'search-R1-R4.log', 'chain.log'):
        p = G / 'logs' / name
        if not p.exists():
            continue
        cur, wait = None, 0
        for ln in p.read_text().splitlines():
            m = re.match(r'run (R\d) slack', ln)
            if m:
                cur, wait = m.group(1), 0
                continue
            m = re.search(r'still waiting \((\d+)s so far\)', ln)
            if m:
                wait = int(m.group(1))
                continue
            m = re.search(r'heavy-guard: verdict=(\S+) exit=(\d+) secs=(\d+)', ln)
            if m and cur:
                out[cur]['heavy_run_sec'] += int(m.group(3))
                out[cur]['heavy_wait_sec'] += wait
                out[cur]['heavy_steps'].append({'verdict': m.group(1), 'exit': int(m.group(2)), 'run_sec': int(m.group(3)), 'wait_sec_at_least': wait})
                wait = 0
    return out


def j(p):
    return json.loads(p.read_text()) if p.exists() else None


def main(out_dir):
    out_dir = Path(out_dir)
    logs = log_sections()
    rows, attempts = [], []
    for run, slack, other in RUNS:
        R = G / 'run' / run
        lt = j(R / 'levels-time.json') or {}
        cost = j(R / 'cost.json')
        pj = j(R / 'proof-jr.json')
        l2 = (pj or {}).get('levels', {}).get('2', {})
        tr = l2.get('trial', {})
        notes = {n: (R / n).read_text().strip() for n in ('NOT-RUN-search-time.txt', 'trial-gate-failed.txt', 'trial-failed.txt', 'trial-skipped.txt') if (R / n).exists()}
        drc_classes = tr.get('drc_after_class', {})
        trial_ok = tr.get('status') == 'COMPLETE' and len(drc_classes) == 6 and all(v.get('error_items') == 0 and v.get('parity_items') == 0 for v in drc_classes.values())
        dc = (cost or {}).get('distance_cost', {})
        row = {'run': run, 'guard_slack_mm': slack, 'search_other_instances': other,
               'level_search': {'rc': lt.get('rc'), 'wall_sec': lt.get('wall_sec'), 'cap_sec': 2700, 'within_cap': lt.get('rc') == 0},
               'parts_moved': (cost or {}).get('parts_moved'), 'face_changes': (cost or {}).get('face_changes'),
               'other_instance_parts_moved': len((cost or {}).get('other_instance_parts_moved', [])),
               'without_seat': (cost or {}).get('without_seat'),
               'searched_no_seat_guard_only': {k: v for k, v in ((cost or {}).get('searched_no_seat_guard_only') or {}).items() if k != 'rule'},
               'courtyard_area_searched_no_seat_mm2': (cost or {}).get('courtyard_area_searched_no_seat_mm2'),
               'distance_cost': {k: v for k, v in dc.items() if not k.endswith('_rows')},
               'met_flags_lost': len((cost or {}).get('met_flags_lost', [])), 'm3_changes': len((cost or {}).get('m3_changes', [])),
               'stage2': {'geometry_new_overlaps': len(l2.get('geometry', {}).get('new_courtyard_overlaps', [])) if l2 else None,
                          'fixed_parts_in_move_list': l2.get('geometry', {}).get('fixed_parts_in_move_list') if l2 else None,
                          'unmoved_parts_changed': l2.get('geometry', {}).get('unmoved_parts_changed') if l2 else None,
                          'fh12_identical_to_base': l2.get('geometry', {}).get('fh12_identical_to_base') if l2 else None,
                          'drc_new_error_items': len(l2.get('geometry', {}).get('drc', {}).get('new_error_items', [])) if l2 else None,
                          'drc_parity_items': l2.get('geometry', {}).get('drc', {}).get('parity_items') if l2 else None,
                          'guards_pass_at_slack': l2.get('guards', {}).get('pass') if l2 else None,
                          'guards_figures': l2.get('guards', {}).get('figures') if l2 else None,
                          'guards_failures': l2.get('guards', {}).get('failures') if l2 else None},
               'trial': {k: tr.get(k) for k in ('status', 'escapes', 'm1', 'm2_nodes', 'm2_nodes_complete', 'class6_connections', 'class6_completed',
                                                'unsited_by_class', 'unsited_signal_pins', 'unsited_by_cause')} if tr else None,
               'trial_drc_0_errors_0_parity_each_class': trial_ok if tr else None,
               'unsited_signal_change_vs_229': (tr.get('unsited_signal_pins') - BASE_UNSITED) if tr.get('unsited_signal_pins') is not None else None,
               'run_time_sec': (lt.get('wall_sec') or 0) + logs[run]['heavy_run_sec'], 'wait_sec': logs[run]['heavy_wait_sec'],
               'heavy_steps': logs[run]['heavy_steps'], 'notes': notes}
        rows.append(row)
        attempts.append({'run': run, 'attempt': 1, 'guard_slack_mm': slack, 'search_other_instances': other,
                         'outcome': ('NOT RUN (search time)' if 'NOT-RUN-search-time.txt' in notes else
                                     'trial gate failed' if 'trial-gate-failed.txt' in notes else
                                     'trial failed' if 'trial-failed.txt' in notes else
                                     'complete' if trial_ok else 'incomplete'),
                         'run_time_sec': row['run_time_sec'], 'wait_sec': row['wait_sec'], 'notes': notes})
    done = [r for r in rows if r['trial_drc_0_errors_0_parity_each_class']]
    pick = max((r for r in done if r['guard_slack_mm'] > 0), key=lambda r: r['guard_slack_mm'], default=None)
    sentence = None
    if pick:
        d = pick['distance_cost']
        sentence = (f"With bypass and node distances allowed to grow by up to {pick['guard_slack_mm']:g} mm, {pick['trial']['unsited_signal_pins']} signal "
                    f"pins still have no via site ({BASE_UNSITED} on the base, on a different connection set); {d['grown_total']} pairs grew, the largest by "
                    f"{d['largest_growth_mm']:g} mm.")
    table = [{'run': r['run'], 'slack_mm': r['guard_slack_mm'], 'other_instances': r['search_other_instances'], 'parts_moved': r['parts_moved'],
              'without_seat_entries': (r['without_seat'] or {}).get('entries'), 'without_seat_distinct': (r['without_seat'] or {}).get('distinct_parts'),
              'unsited_signal_pins': (r['trial'] or {}).get('unsited_signal_pins'), 'change_vs_229': r['unsited_signal_change_vs_229'],
              'm1_grown': r['distance_cost'].get('m1_grown'), 'm2_grown': r['distance_cost'].get('m2_grown'),
              'largest_growth_mm': r['distance_cost'].get('largest_growth_mm')} for r in rows]
    res = {'status': 'UNVALIDATED DRAFT; scratch boards, not candidates', 'brief': 'DS-337 Revision 2, JR relaxed-guard relief study',
           'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'base_unsited_signal_pins': BASE_UNSITED, 'level2_unsited_signal_pins': L2_UNSITED,
           'connection_set_note': 'class 6 works on a different connection count when parts move, so the unsited figures are not on one set',
           'figure_is': 'unsited signal pins (class 6 pins with no via site), not open connections',
           'table': table, 'owner_sentence': sentence, 'owner_sentence_run': pick['run'] if pick else None,
           'run_time_total_sec': sum(r['run_time_sec'] for r in rows), 'wait_total_sec': sum(r['wait_sec'] for r in rows),
           'budget_sec': 21600, 'runs': rows}
    (out_dir / 'result.json').write_text(json.dumps(res, indent=1) + '\n')
    (out_dir / 'attempts.json').write_text(json.dumps({'status': 'UNVALIDATED DRAFT', 'one_attempt_per_run': True, 'attempts': attempts}, indent=1) + '\n')
    for t in table:
        print(t)
    print(sentence)
    print('run time', res['run_time_total_sec'], 'wait', res['wait_total_sec'])


if __name__ == '__main__':
    main(sys.argv[1])
