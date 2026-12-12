#!/usr/bin/env python3
"""Write the generated block of `boards/<id>/<id>.kicad_dru` from `design/rules/board-dru-rules.json` (FA stage 1a,
DS-350).

The rule list names rule sets (a comment line and rule texts) and assigns them to board ids. For each board the
block between BEGIN and END is removed and, when the board has rule sets, written again at the end of the file.
A board with no block and no rule set is not touched, so an empty assignment leaves every file byte-identical.
A board with rule sets and no rule file gets a new file that starts with `(version 1)`. Everything outside the
block is hand-kept and stays byte-equal. A rule text may name `{board}`, replaced by the board folder name, so one
rule set can refer to a per-board rule area (DS-388).
Usage: python3 scripts/pcbgen/board_rules.py [--check] [--rules FILE] [--boards-dir DIR]
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / 'design/rules/board-dru-rules.json'
BEGIN = '# BEGIN generated rules: design/rules/board-dru-rules.json (scripts/pcbgen/board_rules.py)'
END = '# END generated rules'
HEADER = '(version 1)\n'


def load_rules(path: Path) -> tuple[dict, dict]:
    data = json.loads(Path(path).read_text())
    if data.get('schema_version') != 1:
        raise ValueError('rule list: schema_version must be 1')
    sets, assignments = data.get('rule_sets'), data.get('assignments')
    if not isinstance(sets, dict) or not isinstance(assignments, dict):
        raise ValueError('rule list: rule_sets and assignments must be objects')
    for name, rs in sets.items():
        if not isinstance(rs.get('comment'), str) or not rs['comment'].startswith('# ') or '\n' in rs['comment']:
            raise ValueError(f'rule set {name}: comment must be one line starting with "# "')
        if not rs.get('rules') or any(not isinstance(r, str) or not r.startswith('(rule ') or '\n' in r for r in rs['rules']):
            raise ValueError(f'rule set {name}: rules must be one-line "(rule ...)" texts')
    for board, names in assignments.items():
        unknown = [n for n in names if n not in sets]
        if unknown or len(set(names)) != len(names):
            raise ValueError(f'{board}: unknown or repeated rule sets {names}')
    return sets, assignments


def strip_block(text: str, where: str) -> str:
    lines = text.splitlines(keepends=True)
    begins = [i for i, l in enumerate(lines) if l.rstrip('\n') == BEGIN]
    ends = [i for i, l in enumerate(lines) if l.rstrip('\n') == END]
    if not begins and not ends:
        return text
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise ValueError(f'{where}: malformed generated block')
    return ''.join(lines[:begins[0]] + lines[ends[0] + 1:])


def block(names: list, sets: dict, board: str = '') -> str:
    body = [BEGIN]
    for name in names:
        body += [sets[name]['comment'], *(r.replace('{board}', board) for r in sets[name]['rules'])]
    return '\n'.join(body + [END]) + '\n'


def render(current: str | None, names: list, sets: dict, where: str, board: str = '') -> str | None:
    """The new file text, or None for no file."""
    if current is None:
        return HEADER + block(names, sets, board) if names else None
    kept = strip_block(current, where)
    if not names:
        return kept
    if kept and not kept.endswith('\n'):
        kept += '\n'
    return kept + block(names, sets, board)


def plan(boards_dir: Path, sets: dict, assignments: dict) -> dict:
    """{path: (current text or None, new text or None)} for every board with a rule file or an assignment."""
    ids = set(assignments) | {p.parent.name for p in boards_dir.glob('*/*.kicad_dru') if p.stem == p.parent.name}
    out = {}
    for board in sorted(ids):
        # `<folder>/<stem>` names a board file other than `<folder>/<folder>` (DS-350 (3): the P layout board).
        folder, stem = board.split('/', 1) if '/' in board else (board, board)
        if '/' in stem or not folder or not stem:
            raise ValueError(f'{board}: an assignment key is <board-id> or <board-id>/<file stem>')
        path = boards_dir / folder / f'{stem}.kicad_dru'
        if board in assignments and not path.parent.is_dir():
            raise FileNotFoundError(f'{board}: no board folder {path.parent}')
        current = path.read_text() if path.exists() else None
        out[path] = (current, render(current, list(assignments.get(board, [])), sets, str(path), folder))
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    p.add_argument('--rules', type=Path, default=RULES)
    p.add_argument('--boards-dir', type=Path, default=ROOT / 'boards')
    a = p.parse_args(argv)
    if not a.rules.is_file():
        raise SystemExit(f'rule list absent: {a.rules}')
    sets, assignments = load_rules(a.rules)
    drift = []
    for path, (current, new) in plan(a.boards_dir, sets, assignments).items():
        if new == current:
            continue
        drift.append(str(path))
        if not a.check:
            if new is None:
                raise ValueError(f'{path}: would remove a rule file; remove it by hand')
            path.write_text(new)
    if a.check and drift:
        print('rule files differ from the rule list: ' + ', '.join(drift))
        return 1
    print(('checked' if a.check else 'wrote') + f' rule files; {len(drift)} changed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
