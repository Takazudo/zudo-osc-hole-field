"""FA stage 1a: compare footprint poses of a synced board copy with a pose file and with the target board (text).

Usage: compare_poses.py BOARD POSE_FILE TARGET_BOARD [BEFORE_BOARD]
Prints JSON: poses equal to the file, poses that differ, other footprints moved against BEFORE_BOARD.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.extract_retained_placement import read_poses  # noqa: E402

KEYS = ('x_mm', 'y_mm', 'side', 'kicad_orientation_deg')


def key(p):
    return (round(p['x_mm'], 4), round(p['y_mm'], 4), p['side'], round(p['kicad_orientation_deg'] % 360, 4))


def main(board, pose_file, target, before=None):
    got, want = read_poses(Path(board)), json.loads(Path(pose_file).read_text())['poses']
    tgt = read_poses(Path(target))
    applied = [r for r in want if r in got]
    differ = sorted(r for r in applied if key(got[r]) != key(want[r]))
    differ_target = sorted(r for r in applied if key(got[r]) != key(tgt[r]))
    out = {'applied': len(applied), 'differ_from_file': differ[:20], 'n_differ_from_file': len(differ),
           'n_differ_from_target': len(differ_target)}
    if before:
        old = read_poses(Path(before))
        others = [r for r in got if r not in want and r in old and key(got[r]) != key(old[r])]
        out['other_footprints_moved'] = sorted(others)[:20]
        out['n_other_footprints_moved'] = len(others)
        out['n_applied_that_moved'] = sum(1 for r in applied if r in old and key(old[r]) != key(got[r]))
    print(json.dumps(out))


if __name__ == '__main__':
    main(*sys.argv[1:5])
