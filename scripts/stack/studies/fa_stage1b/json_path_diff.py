"""FA stage 1b: list the JSON leaf paths that differ between a tracked file at a commit and the worktree (records only).
  python3 scripts/stack/studies/fa_stage1b/json_path_diff.py REV FILE [FILE ...]
"""
import json
import subprocess
import sys


def leaves(v, p=''):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from leaves(x, f'{p}/{k}')
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from leaves(x, f'{p}/{i}')
    else:
        yield p, v


def diff(rev, path):
    old = json.loads(subprocess.run(['git', 'show', f'{rev}:{path}'], capture_output=True, check=True, text=True).stdout)
    new = json.load(open(path))
    a, b = dict(leaves(old)), dict(leaves(new))
    return {'changed': sorted(k for k in a.keys() & b.keys() if a[k] != b[k]), 'removed': sorted(a.keys() - b.keys()),
            'added': sorted(b.keys() - a.keys())}


if __name__ == '__main__':
    rev = sys.argv[1]
    print(json.dumps({f: diff(rev, f) for f in sys.argv[2:]}, indent=1))
