"""Addendum 11 T4 (DS-393): the floorplan rows of parts that have a retained pose, held fixed by the floorplan step.

On K, JL, JR and P every part with a pose in `design/partition/retained-placement/<board-id>.json` keeps its
floorplan row (side, position, angle and courtyard) while T4 changes the load lands; the floorplan step
(`partition35_floorplan.build`) treats these rows as fixed obstacles and places only the parts without a pose
(the staged S3 parts on K). It also records the candidate's row order, which the floorplan step keeps. This tool
writes the lock from a floorplan candidate and records the commit and the SHA-256 of that candidate. The lock is not refreshed by T4 regeneration; `--check` only verifies that it is
well formed and covers exactly the posed parts the candidate holds on those boards.
Usage (repository root):
  python3 scripts/checks/floorplan_posed_lock.py --write FLOORPLAN.json COMMIT
  python3 scripts/checks/floorplan_posed_lock.py --note   (adds the scope and land baseline; rows unchanged)
  python3 scripts/checks/floorplan_posed_lock.py --check
Unvalidated draft tooling; nothing is adopted.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / 'design/partition/floorplan-posed-lock.json'
# DS-404 (3): the lock names its own scope, so it is not read as the panel hardware lock
SCOPE = ('the floorplan posed-part lock: the floorplan-candidate rows of the K, JL, JR and P parts that have a retained '
         'pose, held fixed by the floorplan step; it is not design/grid/placements.lock.json, the panel hardware lock, '
         'which stays byte-equal (SHA-256 prefix 297300b0)')
LAND_BASELINE = {'commit': '0c1a20381afa',
                 'old': 'the land-change test compared against the commit this lock records',
                 'new': 'the land-change test compares against 0c1a20381afa, the commit the T4 lock recorded before the '
                        'post lands',
                 'reason': 'T5 rewrote the lock at 1d9e05c8 to add the 357 seated S3 rows; that commit already carries '
                           'the T4 lands, and the earlier rows and their order are unchanged'}
BOARDS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control'}


def posed_refs(root: Path = ROOT) -> dict:
    """{board key: set of references with a retained pose}."""
    return {key: set(json.loads((root / 'design/partition/retained-placement' / f'{bid}.json').read_text())['poses'])
            for key, bid in BOARDS.items()}


def lock_rows(floorplan: dict, root: Path = ROOT) -> dict:
    posed = posed_refs(root)
    return {row['ref']: row for row in floorplan['placements']
            if row['board'] in posed and not row.get('fixed') and row['ref'] in posed[row['board']]}


def face_changes(root: Path = ROOT) -> dict:
    """DS-395 (2), DS-401 (4): {ref: (board key, side)} for every part a re-seat step poses (retained-placement
    reseated.replaced_poses and reseated.seated_refs) on a face other than its floorplan row's, the planned face that
    the floorplan rows and the posed lock keep. On JL every re-seated part's replaced pose was on its planned face, so
    there this is the face it re-seated from; on K a retained pose could already sit on the other face. The face must be
    one of the board's assembly_sides (STOP otherwise)."""
    boards = json.loads((root / 'design/partition/partition-input.json').read_text())['boards']
    planned = None
    out = {}
    for key, bid in BOARDS.items():
        data = json.loads((root / 'design/partition/retained-placement' / f'{bid}.json').read_text())
        rec = data.get('reseated') or {}
        refs = sorted(set(rec.get('replaced_poses') or {}) | set(rec.get('seated_refs') or []))
        if not refs:
            continue
        if planned is None:
            planned = {(r['board'], r['ref']): r['side'] for r in
                       json.loads((root / 'design/partition/floorplan-candidate.json').read_text())['placements']}
        for ref in refs:
            side = data['poses'][ref]['side']
            # a part with no floorplan row (a link connector) keeps the face of the pose it replaced
            was = planned.get((key, ref)) or rec['replaced_poses'][ref]['side']
            if side == was:
                continue
            if side not in boards[key]['assembly_sides']:
                raise ValueError('STOP (DS-395 (2)): %s on %s re-seated to %s, which assembly_sides %s does not permit'
                                 % (ref, key, side, boards[key]['assembly_sides']))
            out[ref] = (key, side)
    return out


def load(root: Path = ROOT) -> dict:
    """{ref: floorplan row}; {} when no lock is tracked."""
    path = root / 'design/partition/floorplan-posed-lock.json'
    if not path.exists():
        return {}
    return json.loads(path.read_text())['rows']


def load_order(root: Path = ROOT) -> dict:
    """{(board, ref): index} of the source floorplan's placement rows; {} when no lock is tracked."""
    path = root / 'design/partition/floorplan-posed-lock.json'
    if not path.exists():
        return {}
    return {(board, ref): i for i, (board, ref) in enumerate(json.loads(path.read_text())['order'])}


def write(floorplan_path: Path, commit: str) -> dict:
    data = Path(floorplan_path).read_bytes()
    rows = lock_rows(json.loads(data))
    doc = {'schema_version': 1,
           'scope': SCOPE,
           'land_change_baseline': LAND_BASELINE,
           'decision': 'DS-393 (1)',
           'rule': 'parts with a retained pose keep their floorplan row in T4; the floorplan step holds them as fixed '
                   'obstacles and decides only for parts without a pose',
           'source': {'floorplan': 'design/partition/floorplan-candidate.json', 'commit': commit,
                      'sha256': hashlib.sha256(data).hexdigest()},
           'boards': {key: sum(r['board'] == key for r in rows.values()) for key in BOARDS},
           'rows': dict(sorted(rows.items())),
           # the source floorplan's row order, so that holding the posed rows does not reorder the candidate
           'order': [[r['board'], r['ref']] for r in json.loads(data)['placements']]}
    LOCK.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
    return doc


def note() -> dict:
    """Add the scope and land-change baseline to the tracked lock without changing its rows, order or source."""
    doc = json.loads(LOCK.read_text())
    out = {'schema_version': doc['schema_version'], 'scope': SCOPE, 'land_change_baseline': LAND_BASELINE}
    out.update({k: v for k, v in doc.items() if k not in out})
    LOCK.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    return out


def check(root: Path = ROOT) -> list:
    errors = []
    doc = json.loads((root / 'design/partition/floorplan-posed-lock.json').read_text())
    if doc.get('scope') != SCOPE or doc.get('land_change_baseline') != LAND_BASELINE:
        errors.append('the lock does not state its scope (floorplan posed-part lock, not placements.lock.json) and land baseline')
    posed = posed_refs(root)
    for ref, row in doc['rows'].items():
        if row['ref'] != ref or row['board'] not in posed or ref not in posed[row['board']]:
            errors.append('lock row without a retained pose ' + ref)
    if len({tuple(k) for k in doc['order']}) != len(doc['order']):
        errors.append('the recorded row order repeats a row')
    floorplan = json.loads((root / 'design/partition/floorplan-candidate.json').read_text())
    held = {r['ref'] for r in floorplan['placements'] if r['board'] in posed and not r.get('fixed') and r['ref'] in posed[r['board']]}
    if held != set(doc['rows']):
        errors.append('posed parts in the floorplan differ from the lock: %d not locked, %d not placed'
                      % (len(held - set(doc['rows'])), len(set(doc['rows']) - held)))
    return errors


def main(argv) -> int:
    if argv[:1] == ['--write'] and len(argv) == 3:
        doc = write(Path(argv[1]), argv[2])
        print('wrote', LOCK.relative_to(ROOT), doc['boards'])
        return 0
    if argv == ['--note']:
        note()
        print('noted', LOCK.relative_to(ROOT))
        return 0
    if argv == ['--check']:
        errors = check()
        print('\n'.join(errors) if errors else 'PASS')
        return 1 if errors else 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
