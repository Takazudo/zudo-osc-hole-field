"""Via-site census (DS-311): every seeded copy against its hash line, and the placement lock. Host python.

Usage: verify_inputs.py OUT.json
Each copy .circuit-cache/via-census-<board>/ must hold exactly the files its hash list names under its prefix, each with
the listed SHA256. The lock design/grid/placements.lock.json must have its recorded hash. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
F = Path('/mnt/project-files/osc-fh12-variant')
LOCK = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
COPIES = {
    'jr': ('mount-agnd/mount-agnd-boards.sha256', 'mnta-osc-jack-right'),
    'jl': ('mount-agnd/mount-agnd-boards.sha256', 'mnta-osc-jack-left'),
    'k': ('mount-agnd/mount-agnd-boards.sha256', 'mnta-osc-core'),
    'p': ('mount-agnd/mount-agnd-boards.sha256', 'mnta-osc-control'),
    'el': ('clt-pad-trim/clt-pad-trim.sha256', 'boards/cltptm-osc-stage-optical'),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(out):
    res = {'copies': {}, 'lock': {}}
    ok = True
    for b, (lst, pre) in sorted(COPIES.items()):
        lp = F / lst
        want = {}
        for line in lp.read_text().splitlines():
            h, p = line.split(None, 1)
            if p.startswith(pre + '/'):
                want[p[len(pre) + 1:]] = h
        d = ROOT / '.circuit-cache' / f'via-census-{b}'
        have = {str(q.relative_to(d)): sha(q) for q in sorted(d.rglob('*')) if q.is_file()}
        diff = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
        dur = lp.parent / pre if (lp.parent / pre).is_dir() else lp.parent / 'boards' / pre
        board = next(k for k in want if k.endswith('.kicad_pcb'))
        res['copies'][b] = {'hash_list': str(lp), 'hash_list_sha256': sha(lp), 'prefix': pre, 'durable_folder': str(dur),
                            'entries': len(want), 'files_in_copy': len(have), 'differing_or_missing': diff, 'equal': not diff,
                            'board_hash_line': f'{want[board]}  {pre}/{board}'}
        ok &= not diff
    lh = sha(ROOT / 'design/grid/placements.lock.json')
    res['lock'] = {'path': 'design/grid/placements.lock.json', 'sha256': lh, 'expected': LOCK, 'equal': lh == LOCK}
    ok &= lh == LOCK
    res['all_equal'] = ok
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('inputs equal' if ok else 'INPUT DIFFERENCE', json.dumps({b: c['equal'] for b, c in res['copies'].items()}), 'lock', res['lock']['equal'])
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(sys.argv[1])
