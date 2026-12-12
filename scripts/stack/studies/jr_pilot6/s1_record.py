"""JR pilot 6 stage 1 record (brief Revision 1, DS-317): pilot 2's preparation with the 44 neck-down areas kept. Host python.

Usage: s1_record.py PREP_DIR OUT.json
The stage 1 board must equal pilot 5's (aaea92b8...) apart from the 44 neck-down areas (stage1/diff.json, s1_diff.py),
the rule and project files byte-equal to the base's, with 0 parity and 0 error-severity items. The 8L starting copy is
compared in the same way (s8/diff.json). Exit 1 otherwise (a STOP). Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def main(prep, out):
    p = Path(prep)
    h = hashlib.sha256((p / 'stage1/board-stage1.kicad_pcb').read_bytes()).hexdigest()
    drc = json.loads((p / 'stage1/drc-summary.json').read_text())
    rat = json.loads((p / 'stage1/ratsnest.json').read_text())
    d1 = json.loads((p / 'stage1/diff.json').read_text())
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot6-finishing-brief-20261202.md Revision 1 (DS-317)', 'status': 'unvalidated draft',
           'steps': 'pilot 2 stage 1 without its first step: the 44 neck-down rule areas are kept (s1_drop_neckdown.py not run); '
                    's1_prep_edit.py (clean base, BCu-1/19/31 trimmed by the FH12 courtyards with one replacement keep-out, '
                    'no-signal rule areas on In1.Cu and In4.Cu)',
           'board_sha256': h, 'against_pilot5': {k: d1[k] for k in ('pilot5_sha256', 'pilot5_copy_matches_its_hash_list', 'neckdown_areas',
                                                                     'equal_apart_from_the_areas', 'other_difference_count', 'other_differences')},
           'neckdown_areas': d1['areas'],
           'drc': {k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
           'native_open_edges_as_saved': rat.get('native_unconnected_edges')}
    s8 = p / 's8'
    if (s8 / 'diff.json').exists():
        d8 = json.loads((s8 / 'diff.json').read_text())
        res['copy_8l'] = {'sha256': d8['board_sha256'], 'against_pilot5': {k: d8[k] for k in ('pilot5_sha256', 'pilot5_copy_matches_its_hash_list',
                          'neckdown_areas', 'equal_apart_from_the_areas', 'other_difference_count', 'other_differences')},
                          'check': json.loads((s8 / 's8-check.json').read_text()) if (s8 / 's8-check.json').exists() else None,
                          'make': {k: v for k, v in json.loads((s8 / 's8-make.json').read_text()).items() if k in ('verdict',)}}
    res['pass'] = d1['pass'] and drc['rule_errors'] == 0 and drc['schematic_parity_issues'] == 0 and (
        'copy_8l' not in res or (res['copy_8l']['against_pilot5']['equal_apart_from_the_areas'] and res['copy_8l']['against_pilot5']['neckdown_areas'] == 44
                                 and (res['copy_8l']['check'] or {}).get('verdict') == 'PASS'))
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('stage 1', 'PASS' if res['pass'] else 'STOP', h[:12])
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
