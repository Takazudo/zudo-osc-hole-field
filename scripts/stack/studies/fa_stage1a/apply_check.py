"""FA stage 1a: the retained-placement hook of sync.py on a scratch copy of a tracked board (KiCad, through run.sh).

Usage: apply_check.py BOARD_ID BOARD_COPY POSE_FILE
The pose file is given by path (the tracked design/partition/retained-placement/ folder stays empty). Only the
poses whose reference is on the tracked netlist and is not fixed hardware are kept, since the tracked netlist has
no FH12 parts yet. sync.py then runs on BOARD_COPY with that file as the retained placement.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import retained_placement as rp  # noqa: E402
from scripts.pcbgen import sync as sy  # noqa: E402
from scripts.pcbgen.definition import load_definition  # noqa: E402
from scripts.pcbgen.netlist import read_netlist  # noqa: E402


def main(board_id, board_copy, pose_file):
    definition = load_definition(ROOT / 'design/boards' / f'{board_id}.json')
    refs = {c.ref for c in read_netlist(ROOT / definition.netlist)[0]}
    doc = json.loads(Path(pose_file).read_text())
    kept = {r: p for r, p in doc['poses'].items() if r in refs}
    doc['poses'] = kept
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f'{board_id}.json'
        path.write_text(json.dumps(doc))
        rp.default_path = lambda b, root=ROOT: path if b == board_id else Path(tmp) / 'absent.json'
        sy.sync(board_id, Path(board_copy))
    print(json.dumps({'board_id': board_id, 'poses_in_file': len(json.loads(Path(pose_file).read_text())['poses']),
                      'poses_applied': len(kept)}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
