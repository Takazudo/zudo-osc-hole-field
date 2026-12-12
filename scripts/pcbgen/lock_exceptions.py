"""Recorded exceptions to the placement lock (DS-355): a board may carry a listed locked part with one field changed.

The lock file is never edited. Each exception names the reference, lock UID, board, field, the lock's value and the
carried value, and cites its decision. Only SW201 and SW401 may be listed: rotation (DS-355), and the board P domain,
SUB toggle part, board-P mounting depth, group and kind (owner decision DS-365, recorded first under DS-363).
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / 'design/grid/lock-exceptions.json'
LOCK = ROOT / 'design/grid/placements.lock.json'
ALLOWED = {('SW201', 'rot_deg'): 'DS-355', ('SW401', 'rot_deg'): 'DS-355',
           **{(ref, f): 'DS-365' for ref in ('SW201', 'SW401')
              for f in ('domain', 'component', 'assembly_pcb_z_mm', 'assembly_group', 'kind')}}


def load(path: Path = PATH, lock_path: Path = LOCK) -> list[dict]:
    data = json.loads(path.read_text())
    if data.get('schema_version') != 1:
        raise ValueError('lock exceptions: unexpected schema')
    if data['lock_sha256'] != hashlib.sha256(lock_path.read_bytes()).hexdigest():
        raise ValueError('lock exceptions: recorded for a different placements.lock.json')
    lock = {p['uid']: p for p in json.loads(lock_path.read_text())['placements']}
    seen = set()
    for e in data['exceptions']:
        key = (e['ref'], e['field'])
        if ALLOWED.get(key) != e['decision']:
            raise ValueError(f"lock exceptions: {e['ref']} {e['field']} is not an allowed exception")
        if key in seen:
            raise ValueError(f"lock exceptions: {e['ref']} {e['field']} listed twice")
        seen.add(key)
        row = lock.get(e['uid'])
        if row is None or row['ref'] != e['ref'] or row[e['field']] != e['lock_value']:
            raise ValueError(f"lock exceptions: {e['ref']} does not match its lock row")
    return data['exceptions']


def for_board(board_id: str, lock: dict, path: Path = PATH, lock_path: Path = LOCK) -> list[dict]:
    """The exceptions of one board, validated against the lock rows the caller passed (uid -> row). A board without
    exceptions gets none and is not affected by a stale exception file; for a board with exceptions the file must be
    recorded for lock_path and every exception must match its row in the passed lock."""
    data = json.loads(path.read_text())
    if data.get('schema_version') != 1:
        raise ValueError('lock exceptions: unexpected schema')
    mine = [e for e in data['exceptions'] if e['board_id'] == board_id]
    if not mine:
        return []
    if data['lock_sha256'] != hashlib.sha256(lock_path.read_bytes()).hexdigest():
        raise ValueError(f'lock exceptions for {board_id}: recorded for a different placements.lock.json')
    seen = set()
    for e in mine:
        key = (e['ref'], e['field'])
        if ALLOWED.get(key) != e['decision']:
            raise ValueError(f"lock exceptions: {e['ref']} {e['field']} is not an allowed exception")
        if key in seen:
            raise ValueError(f"lock exceptions: {e['ref']} {e['field']} listed twice")
        seen.add(key)
        row = lock.get(e['uid'])
        if row is None or row['ref'] != e['ref'] or row[e['field']] != e['lock_value']:
            raise ValueError(f"lock exceptions: {e['ref']} does not match its row in the given lock")
    return mine


def apply(board_id: str, rows: list[dict], exceptions: list[dict]) -> list[dict]:
    """The lock rows a board uses, with that board's exceptions carried; rows of other boards are returned as they are."""
    mine = {(e['uid'], e['field']): e for e in exceptions if e['board_id'] == board_id}
    out = []
    for row in rows:
        changed = {f: e['value'] for (uid, f), e in mine.items() if uid == row['uid']}
        if changed:
            row = {**row, **changed, 'lock_exception': sorted({mine[(row['uid'], f)]['decision'] for f in changed})}
        out.append(row)
    return out
