"""DS-384 (4): CI native steps registered as baseline failures fail with exactly their registered signature."""
import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / 'design/partition/fa-test-register.json'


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', required=True)
    parser.parse_args(argv)
    for row in rows():
        run = subprocess.run(shlex.split(row['command']), cwd=ROOT, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(f'BASELINE {row["step"]}: rc={run.returncode} {verdict(row, run.returncode, run.stdout)}')
    print(f'PASS: {len(rows())} registered baseline native step(s) fail with their registered signature')
    return 0


if __name__ == '__main__':
    sys.exit(main())
