"""Addendum 11 T2 (DS-387 (3)): withdraw relocated references from a board's retained placement.

The K block relocation (`design/partition/k-block-relocation.json`) moves parts off their front board. A pose for such
a part stays in that board's retained-placement file, so `retained_placement.check_refs` (strict) would fail on it.
This tool removes from each front board's file exactly the references the relocation file moves off that board, and
records in the file, under `withdrawn`:
- the decision, the relocation file, the count and the SHA-256 of the sorted withdrawn references;
- the withdrawn poses themselves, unchanged, as provenance of the file's `source` (the v8 durable origin);
- the canonical SHA-256 of the poses before and after the withdrawal.
The remaining poses are not touched. A second run is a no-op; `--check` fails when a file is stale.
Usage (repository root): python3 scripts/pcbgen/retained_withdraw.py [--check]
Unvalidated draft tooling; nothing is adopted.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RELOCATION = ROOT / 'design/partition/k-block-relocation.json'
PARTITION = ROOT / 'design/partition/partition.json'
DECISION = 'DS-387 (3)'


def canonical(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def refs_sha256(refs) -> str:
    return hashlib.sha256('\n'.join(sorted(refs)).encode()).hexdigest()


def moved_off(relocation: dict) -> dict:
    """{front board key: set of references the relocation file moves off it}."""
    out = {}
    for block in relocation['blocks']:
        out.setdefault(block['from_board'], set()).update(block['members'])
    return out


def withdraw(data: dict, refs: set) -> dict:
    """The retained-placement document with `refs` withdrawn; earlier withdrawals are kept."""
    poses = data['poses']
    prior = data.get('withdrawn', {}).get('poses', {})
    taken = {ref: poses[ref] for ref in sorted(refs) if ref in poses}
    all_taken = dict(sorted({**prior, **taken}.items()))
    remaining = {ref: pose for ref, pose in poses.items() if ref not in taken}
    before = {**remaining, **all_taken}
    if not all_taken:
        return data
    out = {k: v for k, v in data.items() if k not in ('poses', 'withdrawn')}
    out['withdrawn'] = {
        'decision': DECISION,
        'reason': 'the K block relocation moves these parts off this board; their poses return at the T5 re-seat',
        'relocation': str(RELOCATION.relative_to(ROOT)),
        'count': len(all_taken),
        'refs_sha256': refs_sha256(all_taken),
        'refs_sha256_form': 'sha256 of the sorted references joined by newline',
        'poses_sha256_before': canonical(before),
        'poses_sha256_after': canonical(remaining),
        'poses_sha256_form': 'sha256 of the poses object as compact sorted-key JSON',
        'provenance': 'withdrawn poses unchanged from source (the v8 durable origin of this file)',
        'poses': all_taken,
    }
    out['poses'] = remaining
    return out


def plan(root: Path = ROOT) -> dict:
    """{path: new text} for every retained-placement file the relocation file touches."""
    relocation = json.loads((root / 'design/partition/k-block-relocation.json').read_text())
    ids = {b['board_key']: b['id'] for b in json.loads((root / 'design/partition/partition.json').read_text())['boards']}
    out = {}
    for key, refs in sorted(moved_off(relocation).items()):
        path = root / 'design/partition/retained-placement' / f'{ids[key]}.json'
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        out[path] = json.dumps(withdraw(data, refs), indent=1, ensure_ascii=False) + '\n'
    return out


def main(argv) -> int:
    stale = []
    for path, text in plan().items():
        if path.read_text() == text:
            continue
        if '--check' in argv:
            stale.append(str(path.relative_to(ROOT)))
        else:
            path.write_text(text)
            data = json.loads(text)
            print(f"{path.relative_to(ROOT)}: withdrawn {data['withdrawn']['count']}, remaining {len(data['poses'])}, "
                  f"poses sha256 {data['withdrawn']['poses_sha256_after']}")
    if stale:
        print('FAIL - retained placement not withdrawn: ' + ' '.join(stale))
        return 1
    if '--check' in argv:
        print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
