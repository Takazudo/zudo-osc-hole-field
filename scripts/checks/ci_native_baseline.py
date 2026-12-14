"""DS-384 (4): CI native steps registered as baseline failures fail with exactly their registered signature."""
import argparse
from contextlib import contextmanager
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / 'design/partition/fa-test-register.json'
# The native checks keep a failed run's evidence and print where; inside scripts/kicad/run.sh the repository is /work.
RETAINED = re.compile(r'evidence retained at (\S+)')
CONTAINER_ROOT = '/work/'


def rows(register=REGISTER):
    return json.loads(Path(register).read_text())['baseline_native_steps']


def last_line(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return lines[-1] if lines else ''


def verdict(row, returncode, output):
    """Raise unless the step failed and its last output line is the registered signature."""
    if returncode == 0:
        raise ValueError(f'{row["step"]}: passes; the baseline row is closed and must be retired by ruling')
    got = last_line(output)
    if got != row['signature']:
        raise ValueError(f'{row["step"]}: signature changed: {got!r} != {row["signature"]!r}')
    return got


def announced_evidence(output, existing, root=ROOT):
    """Evidence directories that this run's output announced and that did not exist before it."""
    cache = (root / '.circuit-cache').resolve()
    found = []
    for raw in RETAINED.findall(output):
        path = Path(root / raw[len(CONTAINER_ROOT):]) if raw.startswith(CONTAINER_ROOT) else Path(raw)
        path = path.resolve()
        if path.parent == cache and path.name not in existing and path.is_dir():
            found.append(path)
    return found


@contextmanager
def removes_created_evidence(root=ROOT):
    """DS-398 (6): remove only the evidence directories that the baseline step itself created and announced."""
    cache = root / '.circuit-cache'
    existing = {p.name for p in cache.iterdir()} if cache.is_dir() else set()
    outputs = []
    try:
        yield outputs
    finally:
        for path in announced_evidence(''.join(outputs), existing, root):
            shutil.rmtree(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', required=True)
    parser.parse_args(argv)
    for row in rows():
        with removes_created_evidence() as outputs:
            run = subprocess.run(shlex.split(row['command']), cwd=ROOT, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            outputs.append(run.stdout)
        print(f'BASELINE {row["step"]}: rc={run.returncode} {verdict(row, run.returncode, run.stdout)}')
    print(f'PASS: {len(rows())} registered baseline native step(s) fail with their registered signature')
    return 0


if __name__ == '__main__':
    sys.exit(main())
