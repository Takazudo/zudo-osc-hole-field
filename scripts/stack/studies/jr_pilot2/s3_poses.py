"""JR pilot: footprint poses of a result board against the stage 3 JR copy (Placement row). Oracle.

Usage: python3 s3_poses.py REFERENCE_BOARD BOARD OUT.json   (through scripts/kicad/run.sh)
Compares every footprint's UUID, position, side, orientation and lock flag by reference. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

import pcbnew


def poses(path):
    b = pcbnew.LoadBoard(str(path))
    return {fp.GetReference(): [fp.m_Uuid.AsString(), fp.GetPosition().x, fp.GetPosition().y, b.GetLayerName(fp.GetLayer()),
                                round(fp.GetOrientationDegrees(), 6), fp.IsLocked()] for fp in b.GetFootprints()}


def main(ref, board, out):
    a, b = poses(ref), poses(board)
    moved = sorted(r for r in a if r in b and a[r][1:5] != b[r][1:5])
    res = {'reference': ref, 'board': board, 'footprints': len(a), 'missing': sorted(set(a) - set(b)), 'added': sorted(set(b) - set(a)),
           'moved_rotated_or_flipped': moved, 'uuid_changed': sorted(r for r in a if r in b and a[r][0] != b[r][0]),
           'lock_changed': sorted(r for r in a if r in b and a[r][5] != b[r][5])}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in res.items()}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
