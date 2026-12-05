"""SUB toggle source task, stage 3 (brief D Revision 5, DS-300): the whole link_recheck study on the new K and P copies.

The study's check.py is imported unchanged; only its input constants are pointed at the SUB stage 3 inputs:
- boards K and P: the new copies .circuit-cache/subs3-osc-core/ and .circuit-cache/subs3-osc-control/; JL, JR, EL,
  O1, O3 and O5 stay the unchanged stage 3 copies .circuit-cache/fh12s3-<id>/ (their durable boards.sha256 check is
  kept);
- netlists, variant link gate and master: the SUB variant (.circuit-cache/sub-toggle/run/, .circuit-cache/sub-master/);
- allocation: link-net-allocation-candidate-sub.json (L08 positions 26, 27, 29 and 30 as signals);
- the DS-269 re-site record is the path given as the fourth argument (DS-303: no path into another worktree's cache;
  the durable copy is /mnt/project-files/osc-fh12-variant/link-resite-ds269.json); its path and SHA-256 are written
  into the result as `ds269_record`.
Host python with shapely, repository root. Read only.

The mutation record: check.py's third mutation takes the first allocation position of kind 'spare'. The SUB
allocation has none (its only four spares, on P-K-P-L08, became the SUB_SEL signals), so for the mutation run alone the
first ground position of P-K-P-L08 stands in for it (check.py compares every non-signal position with AGND in the
same way); the stand-in is named in the mutation record. The gate run itself reads the allocation unchanged.
With SUB_RECHECK_BASE=1 (control run, DS-301) the study reads the unmodified K and tabbed P copies with the inputs of
the variant before task D: the EL joint variant netlists and link gate (.circuit-cache/el-joint/run/), the tracked
allocation candidate (L08 positions 26, 27, 29 and 30 spare) and the tracked master.

Usage: recheck_sub.py EXTRACT_DIR OUT.json OUT_MUT.json DS269_RECORD"""
import copy
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/link_recheck'))
import check  # noqa: E402

PRE = 'subs3base' if os.environ.get('SUB_RECHECK_BASE') == '1' else 'subs3'
NEW = {'K': f'.circuit-cache/{PRE}-osc-core/osc-core.kicad_pcb', 'P': f'.circuit-cache/{PRE}-osc-control/osc-control.kicad_pcb'}
_orig_board_path = check.board_path


def board_path(key):
    return NEW.get(key) or _orig_board_path(key)


check.board_path = board_path
if PRE == 'subs3':
    check.NETLISTS = '.circuit-cache/sub-toggle/run/netlists'
    check.VGATE = '.circuit-cache/sub-toggle/run/link-gate-variant.json'
    check.MASTER = '.circuit-cache/sub-master/sub-master.net'
    check.ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate-sub.json'
else:
    check.NETLISTS = '.circuit-cache/el-joint/run/netlists'
    check.VGATE = '.circuit-cache/el-joint/run/link-gate-variant.json'
    check.MASTER = '.circuit-cache/partition/master.net'
    check.ALLOC = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'

_orig_mutations = check.mutations
STAND_IN_LINK = 'P-K-P-L08'


def mutations(data):
    if any(p['kind'] == 'spare' for lk in check.load(check.ALLOC)['links'] for p in lk['positions']):
        return _orig_mutations(data)
    orig_load = check.load
    stand_in = {}

    def load(p):
        d = orig_load(p)
        if p == check.ALLOC:
            d = copy.deepcopy(d)
            lk = next(x for x in d['links'] if x['id'] == STAND_IN_LINK)
            q = next(x for x in lk['positions'] if x['kind'] == 'ground')
            q['kind'] = 'spare'
            stand_in['position'] = q['pos']
        return d
    check.load = load
    try:
        r = _orig_mutations(data)
    finally:
        check.load = orig_load
    r['spare_stand_in'] = (f'the SUB allocation has no spare position; {STAND_IN_LINK} ground position '
                           f'{stand_in.get("position")} stood in for the spare of the third mutation (mutation run only)')
    return r


check.mutations = mutations

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 4:
        sys.exit('usage: recheck_sub.py EXTRACT_DIR OUT.json OUT_MUT.json DS269_RECORD')
    check.DS269 = a[3]
    rc = check.main(a[0], a[1], a[2])
    out = Path(a[1])
    res = json.loads(out.read_text())
    res['ds269_record'] = {'path': a[3], 'sha256': hashlib.sha256(Path(a[3]).read_bytes()).hexdigest()}
    out.write_text(json.dumps(res, indent=1, sort_keys=False) + '\n')
    sys.exit(rc)
