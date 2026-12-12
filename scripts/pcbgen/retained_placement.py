"""Retained placement (FA stage 1a, DS-350): poses imported from a durable candidate board, pinned by SHA-256.

`design/partition/retained-placement/<board-id>.json` sets x, y, face and angle of the footprints it names. With
no file, nothing happens. The schema and field names are those of `scripts/pcbgen/pose_file.py` (DS-346), with
three differences:
- the face and the angle are the retained values and are not checked against the source `BoardSide` and
  `KiCadOrientationDeg`;
- a pose also applies to a footprint that the same sync run creates;
- every pose is required, and the file records its source board path and SHA-256.
A board takes poses from one mechanism only: both files, or a retained file with an explicit `--poses`, is an
error (`load()` and the guard in `sync.py`). Pure Python; the apply step takes
pcbnew and the frame transform as arguments, so the checks run without KiCad.
"""
from __future__ import annotations
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIDES = ('F.Cu', 'B.Cu')
KIND = 'retained placement'
FIELDS = ('x_mm', 'y_mm', 'side', 'kicad_orientation_deg')


def default_path(board_id: str, root: Path = ROOT) -> Path:
    return root / 'design/partition/retained-placement' / f'{board_id}.json'


def pose_file_path(board_id: str, root: Path = ROOT) -> Path:
    """The DS-346 pose file of the same board."""
    from scripts.pcbgen.pose_file import default_path as pose_file_default
    return pose_file_default(board_id, root)


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'retained placement: {what} is not a finite number')
    return float(value)


def load(board_id: str, path: Path | None = None, root: Path = ROOT) -> dict:
    """{ref: {'x_mm', 'y_mm', 'side', 'kicad_orientation_deg'}}; {} when the file is absent."""
    path = default_path(board_id, root) if path is None else Path(path)
    if not path.exists():
        return {}
    if pose_file_path(board_id, root).exists():
        raise ValueError(f'{board_id}: both a retained placement and a design/poses file; one pose source per board')
    data = json.loads(path.read_text())
    if data.get('schema_version') != 1:
        raise ValueError('retained placement: schema_version must be 1')
    if data.get('kind') != KIND:
        raise ValueError(f'retained placement: kind must be {KIND!r}')
    if data.get('board_id') != board_id:
        raise ValueError(f"retained placement is for {data.get('board_id')!r}, not {board_id!r}")
    source = data.get('source')
    if not isinstance(source, dict) or not source.get('path') or not re.fullmatch(r'[0-9a-f]{64}', str(source.get('sha256'))):
        raise ValueError('retained placement: source needs a path and a SHA-256')
    poses = data.get('poses')
    if not isinstance(poses, dict) or not poses:
        raise ValueError('retained placement: poses must be a non-empty object keyed by reference')
    out = {}
    for ref, pose in poses.items():
        if not isinstance(pose, dict) or set(pose) != set(FIELDS):
            raise ValueError(f'retained placement {ref}: needs exactly {", ".join(FIELDS)}')
        if pose['side'] not in SIDES:
            raise ValueError(f'retained placement {ref}: side must be F.Cu or B.Cu')
        out[ref] = {'x_mm': _number(pose['x_mm'], ref + ' x_mm'), 'y_mm': _number(pose['y_mm'], ref + ' y_mm'),
                    'side': pose['side'],
                    'kicad_orientation_deg': _number(pose['kicad_orientation_deg'], ref + ' kicad_orientation_deg')}
    return out


def check_refs(poses: dict, component_refs: set, fixed_refs: set):
    """Every pose names a netlisted footprint that is not fixed panel hardware (that keeps its lockfile pose)."""
    for ref in sorted(poses):
        if ref not in component_refs:
            raise ValueError(f'retained placement {ref}: not in the board netlist')
        if ref in fixed_refs:
            raise ValueError(f'retained placement {ref}: fixed hardware keeps its lockfile pose')


def apply(board, poses: dict, pcbnew, vec, to_kicad) -> list:
    """Set each named footprint's face, position and angle, in that order (a flip changes the angle). Returns the
    references whose pose changed."""
    by_ref = {fp.GetReference(): fp for fp in board.GetFootprints()}
    missing = sorted(set(poses) - set(by_ref))
    if missing:
        raise ValueError('retained placement: not on the board after sync: ' + ', '.join(missing[:10]))
    changed = []
    for ref in sorted(poses):
        fp, pose = by_ref[ref], poses[ref]
        before = (fp.GetPosition(), fp.GetLayer(), fp.GetOrientationDegrees())
        layer = pcbnew.F_Cu if pose['side'] == 'F.Cu' else pcbnew.B_Cu
        if fp.GetLayer() != layer:
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(vec(*to_kicad(pose['x_mm'], pose['y_mm'])))
        fp.SetOrientationDegrees(pose['kicad_orientation_deg'])
        if (fp.GetPosition(), fp.GetLayer(), fp.GetOrientationDegrees()) != before:
            changed.append(ref)
    return changed


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
