"""JR pilot 5 stage 1 record (brief Revision 1, DS-315): pilot 2's preparation, unchanged. Host python.

Usage: s1_record.py PREP_DIR OUT.json
The stage 1 board must equal pilot 2's prep.json board hash (aaea92b8...), with 0 parity and 0 error-severity items.
Exit 1 otherwise (a STOP). Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def main(prep, out):
    p = Path(prep)
    p2 = json.loads((ROOT / 'scripts/stack/studies/jr_pilot2/prep.json').read_text())
    h = hashlib.sha256((p / 'stage1/board-stage1.kicad_pcb').read_bytes()).hexdigest()
    drc = json.loads((p / 'stage1/drc-summary.json').read_text())
    rat = json.loads((p / 'stage1/ratsnest.json').read_text())
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot5-ground-fanout-brief-20261202.md Revision 1 (DS-315)', 'status': 'unvalidated draft',
           'steps': 'pilot 2 stage 1 unchanged: s1_drop_neckdown.py (44 neck-down rule areas removed as text), s1_prep_edit.py '
                    '(clean base, BCu-1/19/31 trimmed by the FH12 courtyards with one replacement keep-out, no-signal rule areas on '
                    'In1.Cu and In4.Cu)',
           'board_sha256': h, 'pilot2_board_sha256': p2['board_sha256'], 'equal_to_pilot2': h == p2['board_sha256'],
           'drc': {k: drc[k] for k in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues', 'per_type')},
           'native_open_edges_as_saved': rat.get('native_unconnected_edges'),
           'neckdown_removed': json.loads((p / 'stage1/neckdown-removed.json').read_text()).get('removed_count')
           if isinstance(json.loads((p / 'stage1/neckdown-removed.json').read_text()), dict) else None}
    res['pass'] = res['equal_to_pilot2'] and drc['rule_errors'] == 0 and drc['schematic_parity_issues'] == 0
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('stage 1', 'PASS' if res['pass'] else 'STOP', h[:12])
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
