"""Named shards of the current-tree unit run; every discovery root belongs to exactly one (DS-399 CI split).

Each CI worker job runs one shard with its own 30-minute budget. Membership is by path prefix (a root equal to
or below a listed folder), minus the listed exclusions. A root that matches no shard, or more than one, is an
error, so a new test folder cannot fall out of CI unseen.

  python3 scripts/checks/python_test_shards.py roots SHARD   read discovery roots on stdin, print SHARD's roots
"""
import sys

# Local census seconds at 737920c0 (scripts/stack/studies/fa_stage1b/census.py, --jobs 2): checks 388,
# stack 430, stack-s8 1046, other 309.
SHARDS = {
    'checks': {'include': ('scripts/checks',), 'exclude': ()},
    'stack': {'include': ('scripts/stack',), 'exclude': ('scripts/stack/studies/mc04_s8_replacement',)},
    'stack-s8': {'include': ('scripts/stack/studies/mc04_s8_replacement',), 'exclude': ()},
    'other': {'include': ('design/architecture-278', 'design/spec', 'design/standard', 'scripts/architecture278', 'scripts/ci',
                          'scripts/geometry', 'scripts/libgen', 'scripts/panel', 'scripts/partition',
                          'scripts/pcbgen', 'scripts/schgen'), 'exclude': ()},
}


def under(root, folder):
    return root == folder or root.startswith(folder + '/')


def owners(root, shards=SHARDS):
    return [name for name, rule in shards.items()
            if any(under(root, f) for f in rule['include']) and not any(under(root, f) for f in rule['exclude'])]


def assign(roots, shards=SHARDS):
    """{shard: [roots in input order]}; refuses a root in no shard or in several."""
    result = {name: [] for name in shards}
    for root in roots:
        found = owners(root, shards)
        if len(found) != 1:
            raise ValueError(f'discovery root {root}/ belongs to {len(found)} shards: {found}')
        result[found[0]].append(root)
    return result


def main(argv):
    if len(argv) != 2 or argv[0] != 'roots' or argv[1] not in SHARDS:
        raise SystemExit(__doc__)
    roots = [line.strip().rstrip('/') for line in sys.stdin if line.strip()]
    for root in assign(roots)[argv[1]]:
        print(root)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
