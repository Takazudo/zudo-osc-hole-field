"""FH12 mounting pads to AGND (DS-304), stage 2: the whole link_recheck study on the new copies.

The study's check.py is imported unchanged, through recheck_sub.py (its stand-in for the spare position of the third
mutation is kept); only the input constants are pointed at the stage 2 inputs:
- boards K, P, JL, JR, O1, O3, O5: the new copies .circuit-cache/mnta-<id>/; EL stays the stage 3 copy
  .circuit-cache/fh12s3-osc-stage-optical/ (it carries no FH12 part; the durable boards.sha256 check is kept);
- netlists and variant link gate: the AGND variant run of stage 1 (VARIANT_RUN, default .circuit-cache/mount-agnd/run);
  master .circuit-cache/sub-master/sub-master.net; allocation link-net-allocation-candidate-sub.json.
check.py reads the mounting net from the netlists (AGND), adds the mounting row (248 pads on it) and the mounting
mutation. Host python with shapely, repository root. Read only.
Usage: recheck_mount.py EXTRACT_DIR OUT.json OUT_MUT.json DS269_RECORD [VARIANT_RUN]"""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/sub_toggle_variant'))
os.environ.pop('SUB_RECHECK_BASE', None)
import recheck_sub  # noqa: E402  (sets check.mutations to its spare stand-in)

check = recheck_sub.check
NEW = {k: f'.circuit-cache/mnta-{v}/{v}.kicad_pcb' for k, v in check.KEYS.items() if k != 'EL'}
_orig = recheck_sub._orig_board_path


def board_path(key):
    return NEW.get(key) or _orig(key)


check.board_path = board_path

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) not in (4, 5):
        sys.exit('usage: recheck_mount.py EXTRACT_DIR OUT.json OUT_MUT.json DS269_RECORD [VARIANT_RUN]')
    run = a[4] if len(a) == 5 else '.circuit-cache/mount-agnd/run'
    check.NETLISTS = f'{run}/netlists'
    check.VGATE = f'{run}/link-gate-variant.json'
    check.MASTER = '.circuit-cache/sub-master/sub-master.net'
    check.ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json'
    check.DS269 = a[3]
    rc = check.main(a[0], a[1], a[2])
    out = Path(a[1])
    res = json.loads(out.read_text())
    res['ds269_record'] = {'path': a[3], 'sha256': hashlib.sha256(Path(a[3]).read_bytes()).hexdigest()}
    res['boards_read'] = {k: board_path(k) for k in check.KEYS}
    out.write_text(json.dumps(res, indent=1, sort_keys=False) + '\n')
    sys.exit(rc)
