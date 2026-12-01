"""SUB toggle source task, stage 3 (brief D Revision 5, DS-300): the whole link_recheck study on the new K and P copies.

The study's check.py is imported unchanged; only its input constants are pointed at the SUB stage 3 inputs:
- boards K and P: the new copies .circuit-cache/subs3-osc-core/ and .circuit-cache/subs3-osc-control/; JL, JR, EL,
  O1, O3 and O5 stay the unchanged stage 3 copies .circuit-cache/fh12s3-<id>/ (their durable boards.sha256 check is
  kept);
- netlists, variant link gate and master: the SUB variant (.circuit-cache/sub-toggle/run/, .circuit-cache/sub-master/);
- allocation: link-net-allocation-candidate-sub.json (L08 positions 26, 27, 29 and 30 as signals);
- the DS-269 re-site record is read from the first worktree (read only), where it was written.
Host python with shapely, repository root. Read only.

The mutation record: check.py's third mutation takes the first allocation position of kind 'spare'. The SUB
allocation has none (its only four spares, on P-K-P-L08, became the SUB_SEL signals), so for the mutation run alone the
first ground position of P-K-P-L08 stands in for it (check.py compares every non-signal position with AGND in the
same way); the stand-in is named in the mutation record. The gate run itself reads the allocation unchanged.
With SUB_RECHECK_BASE=1 (control run, DS-301) the study reads the unmodified K and tabbed P copies with the inputs of
the variant before task D: the EL joint variant netlists and link gate (.circuit-cache/el-joint/run/), the tracked
allocation candidate (L08 positions 26, 27, 29 and 30 spare) and the tracked master.

Usage: recheck_sub.py EXTRACT_DIR OUT.json OUT_MUT.json"""
import copy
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
check.DS269 = '/home/user/wt-a/.circuit-cache/front-evict/run270/base/link-resite-ds269.json'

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
    sys.exit(check.main(a[0], a[1], a[2]))
