#!/usr/bin/env python3
"""FA3 link re-check on the FA stage 1c boards (DS-375): the step 7 re-check of `link_recheck/check.py`, pointed at
one directory of synced boards.

  fa3_links.py BOARD_DIR EXTRACT_DIR OUT.json [--mutations MUT.json]

EXTRACT_DIR holds extract-<key>.json files written by `link_recheck/extract.py` (KiCad 10.0.6 through
scripts/kicad/run.sh) from the BOARD_DIR boards. Differences from the stage 3 run, each for a stated cause:
- boards: BOARD_DIR/<board-id>.kicad_pcb instead of the `.circuit-cache/fh12s3-*` copies;
- netlists: the tracked `schematic/boards/<board-id>.net` that the FA boards are synced from;
- allocation: the tracked `design/stack/geometry/links/fh12-allocation-candidate-sub.json` (DS-363), which carries the
  four SUB_SEL nets on P-K-P-L08 positions 26, 27, 29 and 30 that the stage 3 study allocation still lists as spares;
- link geometry: the tracked `link-gate.json` first, since DS-367 made it the source of the rebound positions; the
  older run2e and DS-269 records are used only for links the gate does not hold;
- mutation case 3 ("spare position off AGND"): the current allocation has no spare left, so the mutation run reads
  the first ground position of the first link as that case (a ground and a spare both must be AGND on the boards);
- input-hash and durable-copy terms of the stage 3 run are not applied (they pin the stage 3 inputs); this run
  records its own input hashes instead.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/link_recheck'))
sys.path.insert(0, str(ROOT))
import check as C  # noqa: E402


def main(board_dir, extract_dir, out, mut_out=None):
    bd = Path(board_dir).resolve().relative_to(ROOT)
    C.board_path = lambda key: f'{bd}/{C.KEYS[key]}.kicad_pcb'
    C.NETLISTS = 'schematic/boards'
    C.ALLOC = 'design/stack/geometry/links/fh12-allocation-candidate-sub.json'

    def record_of(lid, gate, run2e, ds269):
        if lid in gate:
            return 'link-gate', gate[lid]
        if lid in ds269:
            return 'DS-269', ds269[lid]
        return 'run2e', run2e[lid]
    C.record_of = record_of
    C.EXTRACT = extract_dir
    C.BH = (C.H.bundle_heights(), C.HC.jload(C.HC.ROOT / C.HC.EVIDENCE)['heights'])
    C.JOINT_MODE, found = C.read_joint_mode(extract_dir)
    files = [C.GATE, C.VGATE, C.ALLOC, C.STACK, C.LOCK] + [f'{C.NETLISTS}/{C.KEYS[k]}.net' for k in C.KEYS] + \
        [C.board_path(k) for k in C.KEYS]
    before = {f: C.sha(f) for f in files}
    data = C.collect()
    C.MOUNT_NET = C.read_mount_net(data['netlists'])
    res = C.run(data)
    after = {f: C.sha(f) for f in files}
    res['inputs'] = {'sha256': before, 'equal_before_and_after': before == after}
    res['harness'] = __doc__
    if before != after:
        res['stop'] = (res['stop'] or []) + ['an input changed during the run']
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=False) + '\n')
    rc = 1 if res['stop'] or not all(res['acceptance'].values()) else 0
    if mut_out:
        load = C.load

        def load_for_mutations(p):
            d = load(p)
            if p == C.ALLOC and not any(q['kind'] == 'spare' for l in d['links'] for q in l['positions']):
                first = sorted(d['links'], key=lambda l: l['id'])[0]
                next(q for q in first['positions'] if q['kind'] == 'ground')['kind'] = 'spare'
            return d
        C.load = load_for_mutations
        try:
            m = C.mutations(data)
        finally:
            C.load = load
        Path(mut_out).write_text(json.dumps(m, indent=1) + '\n')
        print(f"mutations: {sum(x['fails'] for x in m['rows'])} of {m['cases']} fail as required")
        rc = rc or (0 if m['all_fail'] else 1)
    print(json.dumps(res['acceptance']), 'STOP: ' + '; '.join(res['stop'][:8]) if res['stop'] else 'no STOP')
    return rc


if __name__ == '__main__':
    a = sys.argv[1:]
    m = a[a.index('--mutations') + 1] if '--mutations' in a else None
    sys.exit(main(a[0], a[1], a[2], m))
