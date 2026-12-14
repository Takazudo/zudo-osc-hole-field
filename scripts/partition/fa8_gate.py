"""DS-361: the path-scoped FA8 gate for design/partition/partition.json.

  python3 scripts/partition/fa8_gate.py --pin       record the pre-FA path digests (from git, once) in fa8-gate.json
  python3 scripts/partition/fa8_gate.py             print the paths that differ from the pre-FA file and their tier

partition.json may change in FA steps 2, 3, 5 and 6 only through partition-input.json, the SUB spec and the
specification via partition35. Tier A paths may change; tier B paths may follow, each listed with its tier A cause;
every other path (tier C) must keep the pre-FA value. The gate record holds the pre-FA commit and file sha256, the
digest of every path at that commit, and one record per step that lists each changed path with its cause.
scripts/partition/test_fa8_gate.py enforces it without git.
"""
import fnmatch
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTITION = 'design/partition/partition.json'
GATE = 'design/partition/fa8-gate.json'
PRE_FA_COMMIT = 'ff82869c'
TIER_A = ('assignment/components/*',
          *(f'boards/{b}/{f}' for b in ('K', 'P', 'EL', 'O2', 'O4')
            for f in ('outline', 'supports_mm', 'reserves', 'board_bulk_reserve', 'physical_package_count',
                      'fitted_package_count')),
          'supports/*',
          # DS-403 (DS-402): EL's layer count, layer reason and stack basis (inner copper and the ASSUMED 0.4 mm row)
          'boards/EL/layers', 'boards/EL/layer_reason', 'boards/EL/inner_copper_oz', 'boards/EL/stack_basis',
          # DS-387 (Addendum 11 T2): the JR package counts follow the S3 move, 357 parts JR to K
          'boards/JR/physical_package_count', 'boards/JR/fitted_package_count',
          # DS-393 (1) (Addendum 11 T4): the JR reserves follow the JR post lands, +0.5 mm in x
          'boards/JR/reserves',
          # DS-391 (1) (corrects DS-361 for this section): the position fields of the ten re-sited posts, both ends;
          # every other field and row keeps its pre-FA value (test_fa8_gate.py, step record load_side_terminals_rows)
          'load_side_terminals')
TIER_B = ('counts/physical_rows', 'counts/fitted_rows', 'counts/fitted_ICs', 'counts/fixed_UIDs', 'checks',
          'mechanical_datum_table', 'mechanical_report', 'power', 'downstream_dispositions', 'status',
          # DS-382 (corrects DS-361): the jack reservation receipt follows the placed FH12 link fields on JL and JR
          'jack_reservation_receipt')


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def paths(doc):
    """Gate granularity: board fields per board, assignment components per ref, supports per id, counts per row,
    other keys whole."""
    out = {}
    for key, value in doc.items():
        if key == 'boards':
            for b in value:
                for f, v in b.items():
                    out[f'boards/{b["board_key"]}/{f}'] = canonical(v)
        elif key == 'assignment':
            for sub, v in value.items():
                if sub == 'components':
                    for c in v:
                        out[f'assignment/components/{c["ref"]}'] = canonical(c)
                else:
                    out[f'assignment/{sub}'] = canonical(v)
        elif key == 'supports':
            for s in value:
                out[f'supports/{s["id"]}'] = canonical(s)
        elif key == 'counts':
            for row, v in value.items():
                out[f'counts/{row}'] = canonical(v)
        else:
            out[key] = canonical(value)
    return out


def tier(path):
    if any(fnmatch.fnmatchcase(path, p) for p in TIER_A):
        return 'A'
    if any(fnmatch.fnmatchcase(path, p) for p in TIER_B):
        return 'B'
    return 'C'


def changed(current, pinned):
    return sorted(p for p in set(current) | set(pinned) if current.get(p) != pinned.get(p))


def pin():
    blob = subprocess.check_output(['git', 'show', f'{PRE_FA_COMMIT}:{PARTITION}'], cwd=ROOT)
    path = ROOT / GATE
    gate = json.loads(path.read_text()) if path.exists() else {'steps': []}
    gate = {'decision': 'DS-361', 'partition': PARTITION,
            'pre_fa': {'commit': PRE_FA_COMMIT, 'sha256': hashlib.sha256(blob).hexdigest(),
                       'path_digests': paths(json.loads(blob))},
            'tier_A': list(TIER_A), 'tier_B': list(TIER_B),
            'tier_C': 'every other path; must keep its pre-FA digest',
            'generator': 'scripts/partition/fa8_gate.py', 'test': 'scripts/partition/test_fa8_gate.py',
            'steps': gate['steps']}
    path.write_text(json.dumps(gate, indent=1, ensure_ascii=False) + '\n')


def main(argv):
    if '--pin' in argv:
        pin()
        return 0
    gate = json.loads((ROOT / GATE).read_text())
    current = paths(json.loads((ROOT / PARTITION).read_text()))
    for p in changed(current, gate['pre_fa']['path_digests']):
        print(tier(p), p)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
