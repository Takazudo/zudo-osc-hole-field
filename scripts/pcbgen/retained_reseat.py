"""Addendum 11 T4 (DS-391 (2), DS-393): recorded re-seat steps on top of the retained placement.

A retained-placement file is the durable extraction minus the withdrawals (`retained_withdraw.py`). A re-seat step is
a tracked moves file in `design/partition/retained-reseat/`, applied after the withdrawal in file-name order:

    pose file = extraction - withdrawals + re-seat steps

A moves file names its decision, its cause and, per board id, the new pose of each part it moves. It may cite a
study record as its source, by path and SHA-256. Applying the steps records in the retained file, under `reseated`:
- each step's file, SHA-256, decision, cause and references;
- the poses the steps replaced, unchanged, so the pre-step file is recoverable (`unseat`);
- the canonical SHA-256 of the poses before and after the steps.
Poses the steps do not name are not touched. A step must not add or remove a reference, and must not name fixed
panel hardware (the lock rows); `check_refs` in `sync.py` still applies.
Unvalidated draft tooling; nothing is adopted.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEPS_DIR = ROOT / 'design/partition/retained-reseat'
KIND = 'retained re-seat step'
FIELDS = ('x_mm', 'y_mm', 'side', 'kicad_orientation_deg')


def canonical(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def load_steps(root: Path = ROOT) -> list:
    """[(relative path, sha256, document)] in file-name order; [] with no folder."""
    folder = Path(root) / 'design/partition/retained-reseat'
    if not folder.exists():
        return []
    out = []
    for path in sorted(folder.glob('*.json')):
        raw = path.read_bytes()
        doc = json.loads(raw)
        if doc.get('schema_version') != 1 or doc.get('kind') != KIND:
            raise ValueError(f'{path.name}: not a {KIND!r} schema 1 file')
        for key in ('step', 'decision', 'cause', 'boards'):
            if not doc.get(key):
                raise ValueError(f'{path.name}: needs {key}')
        for board_id, poses in doc['boards'].items():
            for ref, pose in poses.items():
                if set(pose) != set(FIELDS):
                    raise ValueError(f'{path.name} {board_id} {ref}: needs exactly {", ".join(FIELDS)}')
        out.append((str(path.relative_to(root)), hashlib.sha256(raw).hexdigest(), doc))
    return out


def unseat(data: dict) -> dict:
    """The retained-placement document before any re-seat step."""
    if 'reseated' not in data:
        return data
    out = {k: v for k, v in data.items() if k != 'reseated'}
    out['poses'] = {**data['poses'], **data['reseated']['replaced_poses']}
    out['poses'] = {ref: out['poses'][ref] for ref in data['poses']}
    return out


def reseat(data: dict, board_id: str, steps: list) -> dict:
    """The document with every step's poses for `board_id` applied, on top of `unseat(data)`."""
    base = unseat(data)
    poses = dict(base['poses'])
    replaced, rows = {}, []
    lock_refs = _lock_refs()
    for rel, sha, doc in steps:
        moves = doc['boards'].get(board_id)
        if not moves:
            continue
        for ref in sorted(moves):
            if ref not in poses:
                raise ValueError(f'{rel}: {board_id} {ref} has no retained pose; a re-seat step adds no reference')
            if ref in lock_refs:
                raise ValueError(f'{rel}: {ref} is a lock row; fixed hardware keeps its lockfile pose')
            replaced.setdefault(ref, base['poses'][ref])
            poses[ref] = dict(moves[ref])
        rows.append({'step': doc['step'], 'file': rel, 'sha256': sha, 'decision': doc['decision'], 'cause': doc['cause'],
                     'refs': sorted(moves)})
    if not rows:
        return base
    out = {k: v for k, v in base.items() if k != 'poses'}
    out['reseated'] = {
        'steps': rows,
        'count': len(replaced),
        'poses_sha256_before': canonical(base['poses']),
        'poses_sha256_after': canonical(poses),
        'poses_sha256_form': 'sha256 of the poses object as compact sorted-key JSON',
        'replaced_poses': dict(sorted(replaced.items())),
    }
    out['poses'] = poses
    return out


def _lock_refs(root: Path = ROOT) -> set:
    lock = json.loads((Path(root) / 'design/grid/placements.lock.json').read_text())
    return {row['ref'] for row in lock['placements']}
