#!/usr/bin/env python3
"""DS-374 bridge: outcomes the fixed census recorder makes visible at one FA commit.

  python3 bridge.py RUN_AT_COMMIT.json RUN_AT_FF82869C.json [--rulings RULINGS.json]

Both inputs are `census.py run` outputs written with the DS-374 recorder. For the commit run, `census.before_ds374`
rebuilds what the earlier recorder wrote; a row is newly visible when it is absent from that rebuild or differs from
it. Passing subtest rows are counted, not listed. Each listed row gets one class:
- `baseline at ff82869c`: the same row (outcome, signature, `also`) is in the ff82869c run;
- `registered`: its test is named in design/partition/fa-test-register.json;
- `retired, historical, DS-376`: a retired register history row whose module replays at its frozen-studies pin;
- a class from RULINGS (test id -> {class, cause}) for rows that fit a DS-372 or DS-373 closing rule or an FA cause;
- `UNCLASSIFIED`: none of these, which DS-374 makes a STOP.
Prints the JSON body of a bridge record. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import census  # noqa: E402

REGISTER = ROOT / 'design/partition/fa-test-register.json'


def registered_tests():
    reg = json.loads(REGISTER.read_text())
    names = set()
    for m in reg['modules']:
        names |= set(m['expected'])
    for m in reg['stale_study_evidence']:
        names.add(m['test'])
    for m in reg['stale_after_cutout']['modules']:
        names |= set(m['expected'])
    for r in reg.get('stale_pending_reevaluation', {}).get('rows', []):
        names.add(r['test'])
    return {n.split(' (')[0].rsplit('.', 2)[-2] + '.' + n.split(' (')[0].rsplit('.', 1)[-1] if ' (' not in n
            else n for n in names}


def retired_tests():
    reg = json.loads(REGISTER.read_text())
    return {short(h['test']) for h in reg['history'] if isinstance(h.get('new'), dict) and h['new'].get('status') == 'retired, historical, DS-376'}


def short(test_id):
    """Class.method of a test id, the subtest suffix dropped."""
    base = test_id.split('[', 1)[0]
    if ' (' in base:
        return base
    return '.'.join(base.rsplit('.', 2)[-2:])


def bridge(head, pre, rulings):
    reg = registered_tests()
    retired = retired_tests()
    pre_rows = census.flat(pre)
    listed, passing = [], {}
    counts = {}
    for group, dirs in head['results'].items():
        for directory, rows in dirs.items():
            before = census.before_ds374(rows)
            for tid, row in sorted(rows.items()):
                if before.get(tid) == row:
                    continue
                if row.get('subtest_of') and row['outcome'] == 'pass':
                    passing[f'{group}:{directory}'] = passing.get(f'{group}:{directory}', 0) + 1
                    continue
                if row.get('subtest_of') and row['outcome'] == 'skip' and before.get(row['old_id']) == {
                        'outcome': 'skip', 'signature': row['signature']}:
                    continue
                key = (group, directory, tid)
                if pre_rows.get(key) == row:
                    cls, cause = 'baseline at ff82869c', 'same row in the ff82869c run with the DS-374 recorder'
                elif short(tid) in reg or short(row.get('subtest_of', tid)) in reg:
                    cls, cause = 'registered', 'test named in design/partition/fa-test-register.json'
                elif short(tid) in retired or short(row.get('subtest_of', tid)) in retired:
                    cls, cause = 'retired, historical, DS-376', 'retired register row; replays at its frozen-studies pin'
                elif tid in rulings:
                    cls, cause = rulings[tid]['class'], rulings[tid]['cause']
                else:
                    cls, cause = 'UNCLASSIFIED', ''
                counts[cls] = counts.get(cls, 0) + 1
                listed.append({'group': group, 'directory': directory, 'test': tid, 'row': row,
                               'before_ds374': before.get(tid), 'at_ff82869c': pre_rows.get(key),
                               'class': cls, 'cause': cause})
    return {'commit': head['commit'], 'pre_fa_commit': pre['commit'], 'counts': dict(sorted(counts.items())),
            'passing_subtests_newly_listed': sum(passing.values()), 'rows': listed}


def main(argv):
    if len(argv) not in (2, 4):
        raise SystemExit(__doc__)
    rulings = json.loads(Path(argv[3]).read_text()) if len(argv) == 4 else {}
    out = bridge(json.loads(Path(argv[0]).read_text()), json.loads(Path(argv[1]).read_text()), rulings)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == '__main__':
    main(sys.argv[1:])
