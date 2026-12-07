#!/usr/bin/env python3
"""Write retained-placement pose files from the durable FA candidates (FA stage 1a, DS-350).

Reads `design/partition/retained-placement-sources.json`. For each board it checks the SHA-256 of the target board
and of its placement source, reads every footprint's reference, position, face and angle from the target's text,
leaves out the generator-owned NPTH holes (`MH_*`) and the fixed panel hardware of the tracked definition and lock,
and writes `<out-dir>/<board-id>.json` in the `scripts/pcbgen/retained_placement.py` schema. It also writes
`<out-dir>/extract-record.json`: per board the counts, the left-out references with their candidate and lock poses,
and the common references whose pose differs between target and placement source (expected 0).

Pure Python, no KiCad. The default output is a scratch folder; FA stage 1a tracks no pose file.
Usage: python3 scripts/pcbgen/extract_retained_placement.py [--durable-root DIR] [--out-dir DIR] [BOARD_ID ...]
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.geometry.panel_frame import KICAD_OX, KICAD_OY  # noqa: E402
from scripts.pcbgen.definition import load_definition, load_lock, selected_hardware  # noqa: E402
from scripts.pcbgen.retained_placement import KIND, sha256  # noqa: E402

SOURCES = ROOT / 'design/partition/retained-placement-sources.json'
FOOTPRINT = re.compile(r'^\t\(footprint "([^"]*)"')
LAYER = re.compile(r'^\t\t\(layer "([^"]+)"\)')
AT = re.compile(r'^\t\t\(at (-?[\d.]+) (-?[\d.]+)(?: (-?[\d.]+))?\)')
REFERENCE = re.compile(r'^\t\t\(property "Reference" "([^"]*)"')


def read_poses(path: Path) -> dict:
    """{ref: {'x_mm', 'y_mm', 'side', 'kicad_orientation_deg', 'footprint'}} in the panel frame, from board text."""
    out, cur = {}, None
    with open(path) as f:
        for line in f:
            m = FOOTPRINT.match(line)
            if m:
                cur = {'footprint': m[1], 'layer': None, 'at': None}
                continue
            if cur is None:
                continue
            m = LAYER.match(line)
            if m and cur['layer'] is None:
                cur['layer'] = m[1]
            m = AT.match(line)
            if m and cur['at'] is None:
                cur['at'] = (float(m[1]), float(m[2]), float(m[3] or 0))
            m = REFERENCE.match(line)
            if m:
                ref = m[1]
                if ref in out:
                    raise ValueError(f'{path}: repeated reference {ref}')
                if cur['layer'] not in ('F.Cu', 'B.Cu') or cur['at'] is None:
                    raise ValueError(f'{path}: {ref} has no copper face or position before its reference')
                x, y, angle = cur['at']
                out[ref] = {'x_mm': round(x - KICAD_OX, 6), 'y_mm': round(y - KICAD_OY, 6), 'side': cur['layer'],
                            'kicad_orientation_deg': angle, 'footprint': cur['footprint']}
                cur = None
    return out


def fixed_hardware(board_id: str, root: Path = ROOT) -> dict:
    definition = load_definition(root / 'design/boards' / f'{board_id}.json')
    lock_path = root / 'design/grid/placements.lock.json'
    lock = load_lock(lock_path)
    return {p['ref']: p for p in selected_hardware(definition, lock, root / 'design/grid/lock-exceptions.json', lock_path)}


def pose_key(p):
    return (p['x_mm'], p['y_mm'], p['side'], p['kicad_orientation_deg'] % 360)


def extract(board_id: str, entry: dict, durable_root: Path, root: Path = ROOT) -> tuple[dict, dict]:
    target = durable_root / entry['target']['path']
    source = durable_root / entry['placement_source']['path']
    for path, want in ((target, entry['target']['sha256']), (source, entry['placement_source']['sha256'])):
        if not path.is_file():
            raise FileNotFoundError(f'{board_id}: durable board absent: {path}')
        got = sha256(path)
        if got != want:
            raise ValueError(f'{board_id}: {path} has SHA-256 {got}, not {want}')
    poses, placed = read_poses(target), read_poses(source)
    fixed = fixed_hardware(board_id, root)
    holes = sorted(r for r in poses if r.startswith('MH_'))
    left_fixed = sorted(r for r in poses if r in fixed)
    kept = {r: {k: p[k] for k in ('x_mm', 'y_mm', 'side', 'kicad_orientation_deg')}
            for r, p in sorted(poses.items()) if r not in fixed and not r.startswith('MH_')}
    common = sorted(set(poses) & set(placed))
    differs = [r for r in common if pose_key(poses[r]) != pose_key(placed[r])]
    lock_rows = []
    for r in left_fixed:
        lock = fixed[r]
        cand = poses[r]
        lock_rows.append({'ref': r, 'candidate': [cand['x_mm'], cand['y_mm'], cand['side'], cand['kicad_orientation_deg']],
                          'lock': [lock['x_mm'], lock['y_mm'], 'F.Cu', lock['rot_deg']],
                          'xy_equal': abs(cand['x_mm'] - lock['x_mm']) < 1e-6 and abs(cand['y_mm'] - lock['y_mm']) < 1e-6,
                          'rotation_equal': cand['kicad_orientation_deg'] % 360 == lock['rot_deg'] % 360,
                          'face_equal': cand['side'] == 'F.Cu', 'lock_exception': lock.get('lock_exception', [])})
    doc = {'schema_version': 1, 'kind': KIND, 'board_id': board_id,
           'source': {'path': entry['target']['path'], 'sha256': entry['target']['sha256'],
                      'durable_root': str(durable_root)},
           'placement_source': {'path': entry['placement_source']['path'], 'sha256': entry['placement_source']['sha256']},
           'note': 'retained placement; poses from the durable candidate, not from a placement generator; unvalidated draft',
           'poses': kept}
    record = {'board_id': board_id, 'footprints': len(poses), 'poses': len(kept), 'holes_left_out': holes,
              'fixed_left_out': lock_rows, 'fixed_not_on_candidate': sorted(set(fixed) - set(poses)),
              'common_with_placement_source': len(common), 'common_pose_differs': differs,
              'only_target': len(set(poses) - set(placed)), 'only_placement_source': sorted(set(placed) - set(poses))}
    return doc, record


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument('--durable-root', type=Path)
    p.add_argument('--out-dir', type=Path, default=ROOT / '.circuit-cache/retained-placement')
    p.add_argument('boards', nargs='*')
    a = p.parse_args(argv)
    spec = json.loads(SOURCES.read_text())
    durable = a.durable_root or Path(spec['durable_root'])
    boards = a.boards or sorted(spec['boards'])
    a.out_dir.mkdir(parents=True, exist_ok=True)
    records = {}
    for board_id in boards:
        if board_id not in spec['boards']:
            raise SystemExit(f'{board_id}: not in {SOURCES.relative_to(ROOT)}')
        doc, record = extract(board_id, spec['boards'][board_id], durable)
        out = a.out_dir / f'{board_id}.json'
        out.write_text(json.dumps(doc, indent=1, sort_keys=False) + '\n')
        record['file'] = {'path': str(out), 'sha256': sha256(out)}
        records[board_id] = record
        print(f"{board_id}: {record['poses']} poses, {len(record['fixed_left_out'])} fixed and "
              f"{len(record['holes_left_out'])} holes left out, {len(record['common_pose_differs'])} common poses differ")
    (a.out_dir / 'extract-record.json').write_text(json.dumps({'sources': str(SOURCES.relative_to(ROOT)),
                                                               'sources_sha256': sha256(SOURCES),
                                                               'boards': records}, indent=1) + '\n')
    return 1 if any(r['common_pose_differs'] for r in records.values()) else 0


if __name__ == '__main__':
    sys.exit(main())
