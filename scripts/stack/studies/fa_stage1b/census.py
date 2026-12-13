"""DS-362 (2): outcome census of the Python test suite for FA stage 1b.

  python3 census.py run ROOT OUT.json [--jobs N]   run every discovery root of ROOT, write per-test outcomes
  python3 census.py compare BASE.json HEAD.json    print every test whose outcome or signature differs

Discovery follows scripts/checks/run-python-tests.sh `current`: one discovery per directory that holds a
test_*.py, through frozen_studies.CurrentLoader, so modules pinned in scripts/checks/frozen-studies.json are left
to their replay at the pinned commit. Those pinned modules are also run in the current tree as a separate group
(`pinned_current_tree`), because DS-362 registers one of them. A signature is the exception type and the first
line of its message; a passing or skipped test has none.
"""
import json
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ARCHIVED = 'design/architecture-278/implementation/stage17-native-x0x-001'
TIMEOUT_S = 5400


def signature(err):
    kind, value, _ = err
    first = str(value).strip().splitlines()[0] if str(value).strip() else ''
    return f'{kind.__name__}: {first}'[:400]


FAILED_IMPORT = 'unittest.loader._FailedTest.'


def subtest_id(test, subtest):
    """`test_id[subtest]`: the subtest message, then its parameters (DS-374)."""
    parts = []
    if subtest._message is not unittest.case._subtest_msg_sentinel:
        parts.append(str(subtest._message))
    if subtest.params:
        parts.append(', '.join(f'{k}={v!r}' for k, v in subtest.params.items()))
    return f'{test.id()}[{" ".join(parts)}]'


class Recorder(unittest.TestResult):
    """One row per test id. DS-374: each subtest is its own `test_id[subtest]` row, and a test with a failed or
    erroring subtest gets a `fail` row marked `from_subtests`; a second event on one id (a cleanup or tearDown error
    after a failure) is kept under `also` instead of replacing the first; an expected failure keeps its signature;
    an import failure keeps the underlying exception as `cause`. `before_ds374` rebuilds what the earlier recorder
    wrote from these rows."""

    def __init__(self):
        super().__init__()
        self.rows = {}

    def put(self, tid, row):
        if tid in self.rows:
            self.rows[tid].setdefault('also', []).append(row)
        else:
            self.rows[tid] = row

    def failed(self, test, outcome, err):
        row = {'outcome': outcome, 'signature': signature(err)}
        if test.id().startswith(FAILED_IMPORT):
            lines = [ln for ln in str(err[1]).strip().splitlines() if ln.strip()]
            row['cause'] = lines[-1].strip()[:400] if lines else ''
        return row

    def addSuccess(self, test):
        self.put(test.id(), {'outcome': 'pass'})

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.put(test.id(), self.failed(test, 'fail', err))

    def addError(self, test, err):
        super().addError(test, err)
        self.put(test.id(), self.failed(test, 'error', err))

    def addSkip(self, test, reason):
        row = {'outcome': 'skip', 'signature': f'skip: {reason}'[:400]}
        if isinstance(test, unittest.case._SubTest):
            row.update(subtest_of=test.test_case.id(), old_id=test.id())
            self.put(subtest_id(test.test_case, test), row)
        else:
            self.put(test.id(), row)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is None:
            self.put(subtest_id(test, subtest), {'outcome': 'pass', 'subtest_of': test.id()})
            return
        outcome = 'fail' if issubclass(err[0], test.failureException) else 'error'
        row = {'outcome': outcome, 'signature': signature(err), 'subtest_of': test.id()}
        self.put(subtest_id(test, subtest), row)
        parent = self.rows.get(test.id())
        if parent is None:
            self.rows[test.id()] = {'outcome': 'fail', 'signature': row['signature'], 'from_subtests': 1}
        elif parent.get('from_subtests'):
            parent['from_subtests'] += 1

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.put(test.id(), {'outcome': 'expected_failure', 'signature': signature(err)})

    def addUnexpectedSuccess(self, test):
        self.put(test.id(), {'outcome': 'unexpected_success'})


def before_ds374(rows):
    """The rows the recorder wrote before DS-374, rebuilt from DS-374 rows: no subtest rows except skipped ones
    under their old ids, no subtest-only parent rows, the last event of an id, no expected-failure signature and
    no import `cause`."""
    out = {}
    for tid, row in rows.items():
        if 'subtest_of' in row:
            if row['outcome'] == 'skip':
                out[row['old_id']] = {'outcome': 'skip', 'signature': row['signature']}
            continue
        events = ([] if row.get('from_subtests') else [row]) + row.get('also', [])
        if not events:
            continue
        last = {k: v for k, v in events[-1].items() if k not in ('cause', 'also')}
        if last['outcome'] == 'expected_failure':
            last.pop('signature', None)
        out[tid] = last
    return out


def child(directory, group):
    """Runs in ROOT as the working directory, like `frozen_studies.py discover DIR`."""
    root = Path.cwd()
    sys.path[0] = str(root)
    sys.path.insert(0, str((root / directory).resolve()))
    sys.path.insert(0, str(root / 'scripts/checks'))
    import frozen_studies
    entries = frozen_studies.load()
    pinned = {(root / e['path']).resolve() for e in entries if 'runner' not in e}
    target = (root / directory).resolve()
    if group == 'pinned_current_tree':
        loader = unittest.TestLoader()
        suite = unittest.TestSuite(loader.discover(str(p.parent), pattern=p.name, top_level_dir=str(target))
                                   for p in sorted(pinned) if p.parent == target)
    else:
        if any('runner' in e and (root / e['path']).resolve() == target for e in entries):
            suite = unittest.TestSuite()
        else:
            suite = frozen_studies.CurrentLoader(pinned, root=target).discover(str(target), pattern='test_*.py',
                                                                               top_level_dir=str(target))
    result = Recorder()
    suite.run(result)
    print('CENSUS-JSON ' + json.dumps(result.rows, sort_keys=True), flush=True)


def directories(root):
    out = set()
    for base in ('scripts', 'design'):
        for p in (root / base).rglob('test_*.py'):
            rel = p.relative_to(root).as_posix()
            if rel.startswith(ARCHIVED + '/'):
                continue
            out.add(p.parent.relative_to(root).as_posix())
    return sorted(out)


def pinned_directories(root):
    data = json.loads((root / 'scripts/checks/frozen-studies.json').read_text())
    return sorted({Path(e['path']).parent.as_posix() for e in data['studies']
                   if 'runner' not in e and (root / e['path']).exists()})


TEMP_DIR = re.compile(r'/tmp/tmp[A-Za-z0-9_]+')


def normalize(text, root):
    """Review of e1b21029 item G: the run root (a scratch worktree) as <ROOT> and tempfile directories as <TMP>, so a
    signature or subtest id does not carry the scratch path of one run. Census records written before this keep their
    paths (DS-374); a comparison against one lists those rows as known path noise."""
    return TEMP_DIR.sub('<TMP>', text.replace(str(root), '<ROOT>')) if isinstance(text, str) else text


def normalize_rows(rows, root):
    def row(r):
        out = {k: normalize(v, root) for k, v in r.items() if k != 'also'}
        if 'also' in r:
            out['also'] = [row(a) for a in r['also']]
        return out
    return {normalize(t, root): row(r) for t, r in rows.items()}


def run_one(root, directory, group):
    start = time.time()
    try:
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), '_child', directory, group],
                              cwd=root, capture_output=True, text=True, timeout=TIMEOUT_S,
                              env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    except subprocess.TimeoutExpired:
        return group, directory, {'__directory__': {'outcome': 'error', 'signature': f'timeout {TIMEOUT_S} s'}}, \
            time.time() - start
    rows = None
    for line in proc.stdout.splitlines():
        if line.startswith('CENSUS-JSON '):
            rows = json.loads(line[len('CENSUS-JSON '):])
    if rows is None:
        tail = (proc.stderr.strip().splitlines() or [''])[-1]
        rows = {'__directory__': {'outcome': 'error', 'signature': f'no result, exit {proc.returncode}: {tail}'[:400]}}
    return group, directory, normalize_rows(rows, root), time.time() - start


def run(root, out, jobs):
    root = Path(root).resolve()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    work = [(d, 'current') for d in directories(root)] + [(d, 'pinned_current_tree') for d in pinned_directories(root)]
    results = {'current': {}, 'pinned_current_tree': {}}
    seconds = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(run_one, root, *w) for w in work]
        for future in as_completed(futures):
            group, directory, rows, took = future.result()
            results[group][directory] = rows
            seconds[f'{group}:{directory}'] = round(took, 1)
            print(f'{group} {directory}: {len(rows)} tests, {took:.0f} s', flush=True)
    summary = {}
    for group, dirs in results.items():
        counts = {}
        for rows in dirs.values():
            for row in rows.values():
                counts[row['outcome']] = counts.get(row['outcome'], 0) + 1
        summary[group] = dict(sorted(counts.items()))
    Path(out).write_text(json.dumps({'commit': commit, 'summary': summary, 'seconds': seconds,
                                     'paths': 'normalized: run root <ROOT>, tempfile directories <TMP>',
                                     'results': results}, indent=1, sort_keys=True) + '\n')
    print(json.dumps(summary))


def flat(doc):
    return {(g, d, t): row for g, dirs in doc['results'].items() for d, rows in dirs.items()
            for t, row in rows.items()}


def compare(base, head):
    a, b = flat(json.loads(Path(base).read_text())), flat(json.loads(Path(head).read_text()))
    rows = []
    for key in sorted(set(a) | set(b)):
        x, y = a.get(key), b.get(key)
        if x != y:
            rows.append({'group': key[0], 'directory': key[1], 'test': key[2], 'base': x, 'head': y})
    return rows


def main(argv):
    if argv[:1] == ['_child']:
        child(argv[1], argv[2])
        return 0
    if argv[:1] == ['run'] and len(argv) in (3, 5):
        jobs = int(argv[4]) if len(argv) == 5 and argv[3] == '--jobs' else 2
        run(argv[1], argv[2], jobs)
        return 0
    if argv[:1] == ['compare'] and len(argv) == 3:
        print(json.dumps(compare(argv[1], argv[2]), indent=1))
        return 0
    raise SystemExit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
