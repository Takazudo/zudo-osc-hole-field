#!/usr/bin/env python3
"""DS-374 bridge: outcomes the fixed census recorder makes visible at one FA commit.

  python3 bridge.py RUN_AT_COMMIT.json RUN_AT_FF82869C.json [--rulings RULINGS.json] [--register REGISTER.json]
                    [--history REGISTER.json]

--register names the register as it stood at the bridged commit (`git show <commit>:design/partition/fa-test-register.json`);
the default is the working-tree register. --history names a later register whose history entries carry a `commit`
(DS-379 (a)): a row of exactly that commit, full test id, outcome and signature is classed `registered at this
commit (history)`. Such an entry never matches another commit, so it does not widen what the current row accepts.

Both inputs are `census.py run` outputs written with the DS-374 recorder. For the commit run, `census.before_ds374`
rebuilds what the earlier recorder wrote; a row is newly visible when it is absent from that rebuild or differs from
it. Passing subtest rows are counted, not listed. Each listed row gets one class:
- `baseline at ff82869c`: the same row (outcome, signature, `also`) is in the ff82869c run;
- `registered`: its full test id (discovery directory, dotted, before the census id) has a row in
  design/partition/fa-test-register.json with the same outcome and signature (or signature prefix, or registered
  subtest signature); a registered test whose outcome or signature differs from every registered one is not
  registered (review of e1b21029 item D: matching by Class.method alone let same-named tests collide);
- `retired, historical, DS-376`: a retired register history row whose module replays at its frozen-studies pin;
- a class from RULINGS (test id -> {class, cause}) for rows that fit a DS-372 or DS-373 closing rule or an FA cause;
- `UNCLASSIFIED`: none of these, which DS-374 makes a STOP.
Prints the JSON body of a bridge record. Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import census  # noqa: E402

REGISTER = ROOT / 'design/partition/fa-test-register.json'


def dotted(directory):
    return directory.strip('/').replace('/', '.')


def full_id(directory, test_id):
    """The repository-qualified id of a census test: its discovery directory, dotted, before the test id, the
    subtest suffix kept. A class fixture `setUpClass (module.Class)` qualifies its module."""
    base, _, sub = test_id.partition('[')
    suffix = '[' + sub if sub else ''
    head = dotted(directory)
    if ' (' in base:
        name, mod = base.split(' (', 1)
        mod = mod.rstrip(')')
        return '%s (%s)%s' % (name, mod if not head or mod.startswith(head + '.') else head + '.' + mod, suffix)
    return (base if not head or base.startswith(head + '.') else head + '.' + base) + suffix


WORKDIR = re.compile(r'^(\S+) as working directory')
PREFIX_DIR = re.compile(r'^(\S+) \(pinned in ')


def registered_rows(register=None):
    """Review of e1b21029 item D: the register as full test id -> the registered outcomes. Each value is a list of
    {outcome, signature} or {outcome, signature_prefix}; a test with registered subtest signatures also maps each
    `id[source='S']` to its subtest signature and the parent to any of them."""
    reg = json.loads(Path(register or REGISTER).read_text())
    out = {}

    def add(tid, outcome, signature=None, prefix=None):
        out.setdefault(tid, []).append({'outcome': outcome, 'signature': signature, 'signature_prefix': prefix})

    def module_head(m):
        mod = m['module']
        if '.' in mod:
            return mod.rsplit('.', 1)[0]
        hit = WORKDIR.match(m.get('discovery', ''))
        if not hit:
            raise ValueError('register module %s names no discovery directory' % mod)
        return dotted(hit.group(1))

    for m in reg['modules'] + reg.get('stale_after_cutout', {}).get('modules', []):
        head = module_head(m)
        for t, v in m['expected'].items():
            add(full_id(head.replace('.', '/'), t), v['outcome'], v.get('signature'))
    for m in reg.get('stale_study_evidence', []):
        hit = PREFIX_DIR.match(m['module'])
        head = dotted(hit.group(1)) if hit else m['module'].rsplit('.', 1)[0]
        add(full_id(head.replace('.', '/'), m['test']), m['outcome'], m.get('signature'), m.get('signature_prefix'))
    for r in reg.get('stale_pending_reevaluation', {}).get('rows', []):
        tid = full_id(r['directory'], r['test'])
        for source, sig in r['subtest_signatures'].items():
            add("%s[source='%s']" % (tid, source), 'fail', sig)
            add(tid, 'fail', sig)
    return out


def registered_match(entries, row):
    sig = row.get('signature') or ''
    for e in entries:
        if e['outcome'] != row['outcome']:
            continue
        if e['signature'] is not None and e['signature'] == sig:
            return True
        if e['signature_prefix'] is not None and sig.startswith(e['signature_prefix']):
            return True
    return False


def retired_tests(register=None):
    reg = json.loads(Path(register or REGISTER).read_text())
    return {h['test'] for h in reg['history'] if isinstance(h.get('new'), dict) and h['new'].get('status') == 'retired, historical, DS-376'}


def retired_match(retired, directory, test_id):
    """A retired history row names its test as module.Class.method; match it against the full id's tail."""
    fid = full_id(directory, test_id).split('[', 1)[0]
    return any(fid == r or fid.endswith('.' + r) for r in retired)


def history_rows(register, commit):
    """DS-379 (a): history entries bound to one commit, as full test id -> registered outcomes."""
    out = {}
    if not register:
        return out
    for h in json.loads(Path(register).read_text())['history']:
        if commit and h.get('commit') == commit:
            out.setdefault(h['test'], []).append({'outcome': h['outcome'], 'signature': h['signature'], 'signature_prefix': None})
    return out


def bridge(head, pre, rulings, register=None, history=None):
    reg = registered_rows(register)
    hist = history_rows(history, head['commit'])
    retired = retired_tests(register)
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
                elif registered_match(reg.get(full_id(directory, tid), []), row):
                    cls, cause = 'registered', 'full test id and outcome/signature in design/partition/fa-test-register.json'
                elif registered_match(hist.get(full_id(directory, tid), []), row):
                    cls, cause = 'registered at this commit (history)', 'commit-bound history entry in the register (DS-379 (a))'
                elif retired_match(retired, directory, tid):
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
    import argparse
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('head')
    ap.add_argument('pre')
    ap.add_argument('--rulings')
    ap.add_argument('--register')
    ap.add_argument('--history')
    a = ap.parse_args(argv)
    rulings = json.loads(Path(a.rulings).read_text()) if a.rulings else {}
    out = bridge(json.loads(Path(a.head).read_text()), json.loads(Path(a.pre).read_text()), rulings, a.register, a.history)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == '__main__':
    main(sys.argv[1:])
