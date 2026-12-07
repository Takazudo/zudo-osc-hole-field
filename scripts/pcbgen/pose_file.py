"""Optional per-board pose source for existing free footprints (DS-346, STOP item 2).

A generated file `design/poses/<board-id>.json` moves footprints that are already on the board, which the schematic
`FootprintOriginMm` field cannot do: sync only uses that field when it first creates a footprint. When the file is
absent, sync is unchanged. Pure Python; no pcbnew.
"""
from __future__ import annotations
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIDES = ('F.Cu', 'B.Cu')


def default_path(board_id: str, root: Path = ROOT) -> Path:
    return root / 'design/poses' / f'{board_id}.json'


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'pose file: {what} is not a finite number')
    return float(value)


def load_pose_file(path: Path | None, board_id: str, *, required: bool = False) -> dict:
    """{ref: {'x_mm', 'y_mm', 'side', 'kicad_orientation_deg'}}; {} when the file is absent and not required."""
    path = default_path(board_id) if path is None else Path(path)
    if not path.exists():
        if required:
            raise FileNotFoundError(f'pose file absent: {path}')
        return {}
    data = json.loads(path.read_text())
    if data.get('schema_version') != 1:
        raise ValueError('pose file: schema_version must be 1')
    if data.get('board_id') != board_id:
        raise ValueError(f"pose file is for {data.get('board_id')!r}, not {board_id!r}")
    poses = data.get('poses')
    if not isinstance(poses, dict):
        raise ValueError('pose file: poses must be an object keyed by reference')
    out = {}
    for ref, pose in poses.items():
        if not isinstance(pose, dict) or set(pose) - {'x_mm', 'y_mm', 'side', 'kicad_orientation_deg'}:
            raise ValueError(f'pose file {ref}: unknown or malformed fields')
        side = pose.get('side')
        if side not in SIDES:
            raise ValueError(f'pose file {ref}: side must be F.Cu or B.Cu')
        row = {'x_mm': _number(pose.get('x_mm'), ref + ' x_mm'), 'y_mm': _number(pose.get('y_mm'), ref + ' y_mm'),
               'side': side, 'kicad_orientation_deg': None}
        if 'kicad_orientation_deg' in pose:
            row['kicad_orientation_deg'] = _number(pose['kicad_orientation_deg'], ref + ' kicad_orientation_deg')
        out[ref] = row
    return out


def check_pose_refs(poses: dict, component_refs: set, fixed_refs: set, existing_refs: set, *, strict: bool = True) -> dict:
    """The poses that apply. A pose must name a netlisted, free footprint. With strict (an explicit --poses file) it
    must also already be on the board; otherwise (the default file) a footprint not yet on the board, as on a fresh
    board or a new --output, is skipped and takes its source origin."""
    for ref in sorted(poses):
        if ref not in component_refs:
            raise ValueError(f'pose file {ref}: not in the board netlist')
        if ref in fixed_refs:
            raise ValueError(f'pose file {ref}: fixed hardware keeps its lockfile pose')
        if strict and ref not in existing_refs:
            raise ValueError(f'pose file {ref}: not yet on the board; a new footprint takes its source origin')
    return {ref: pose for ref, pose in poses.items() if ref in existing_refs}


def check_pose_side(ref: str, pose: dict, source_side: str | None):
    if source_side and pose['side'] != source_side:
        raise ValueError(f"pose file {ref}: side {pose['side']} differs from source BoardSide {source_side}")


def check_pose_orientation(ref: str, pose: dict, source_orientation: float | None):
    """A pose angle may only restate a set source KiCadOrientationDeg (modulo 360)."""
    angle = pose.get('kicad_orientation_deg')
    if angle is None or source_orientation is None:
        return
    delta = (angle - source_orientation) % 360
    if not (math.isclose(delta, 0.0, abs_tol=1e-9) or math.isclose(delta, 360.0, abs_tol=1e-9)):
        raise ValueError(f'pose file {ref}: angle {angle} differs from source KiCadOrientationDeg {source_orientation}')
