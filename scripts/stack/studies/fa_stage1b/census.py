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


class Recorder(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows = {}

    def addSuccess(self, test):
        self.rows[test.id()] = {'outcome': 'pass'}

    def addFailure(self, test, err):
        self.rows[test.id()] = {'outcome': 'fail', 'signature': signature(err)}

    def addError(self, test, err):
        self.rows[test.id()] = {'outcome': 'error', 'signature': signature(err)}

    def addSkip(self, test, reason):
        self.rows[test.id()] = {'outcome': 'skip', 'signature': f'skip: {reason}'[:400]}

    def addExpectedFailure(self, test, err):
        self.rows[test.id()] = {'outcome': 'expected_failure'}

    def addUnexpectedSuccess(self, test):
        self.rows[test.id()] = {'outcome': 'unexpected_success'}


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
            suite = frozen_studies.CurrentLoader(pinned).discover(str(target), pattern='test_*.py',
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
    return group, directory, rows, time.time() - start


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
