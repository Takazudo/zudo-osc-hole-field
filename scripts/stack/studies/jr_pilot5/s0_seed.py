"""JR pilot 5 inputs (brief Revision 1, DS-315): seed and check the base copy against the durable mount-AGND hash list.
Host python.

Usage: s0_seed.py seed|check OUT.json
  seed   copy mount-agnd/boards/mnta-osc-jack-right/ to .circuit-cache/jr-pilot5-base/ when absent (never over an
         existing copy); then check
  check  every file of the copy against its line of mount-agnd-boards.sha256 and no extra file; the allocation, the
         lock, and the pinned records (pilot 2 at 605351c0, pilot 4 with its record fixes at ac4c326b, the relief
         analysis at c01732d1; git show) byte-equal to the working tree
Unvalidated draft tooling.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DUR = Path('/mnt/project-files/osc-fh12-variant')
LIST = DUR / 'mount-agnd/mount-agnd-boards.sha256'
NAME = 'mnta-osc-jack-right'
BASE = ROOT / '.circuit-cache/jr-pilot5-base'
PINS = {'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json': '8c1bee03e6ac',
        'design/grid/placements.lock.json': '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'}
AT_COMMIT = {'ac4c326b': ['scripts/stack/studies/jr_pilot4/' + f for f in
                          ('stage0.json', 'prep.json', 'route-6l.json', 'route-8l.json', 'open-edges-6l.json', 'open-edges-8l.json',
                           'copper-use-6l.json', 'copper-use-8l.json', 'result.json', 'durable-files.sha256')],
             'c01732d1': ['scripts/stack/studies/jr_relief_analysis/' + f for f in ('analysis.json', 'pins-6l.json', 'pins-8l.json')],
             '605351c0': ['scripts/stack/studies/jr_pilot2/' + f for f in ('stage0.json', 'prep.json')]}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def lines(path, prefix):
    out = {}
    for ln in Path(path).read_text().splitlines():
        h, _, f = ln.partition('  ')
        if f.startswith(prefix + '/'):
            out[f[len(prefix) + 1:]] = h
    return out


def check():
    want = lines(LIST, NAME)
    have = {str(p.relative_to(BASE)): sha(p.read_bytes()) for p in sorted(BASE.rglob('*')) if p.is_file()}
    bad = sorted(f for f in want if have.get(f) != want[f])
    extra = sorted(f for f in have if f not in want)
    res = {'hash_list': str(LIST), 'hash_list_sha256': sha(LIST.read_bytes()), 'source': f'mount-agnd/boards/{NAME}/',
           'copy': str(BASE.relative_to(ROOT)), 'lines': len(want), 'files': len(have), 'mismatched': bad, 'extra': extra,
           'base_board_sha256': have.get('osc-jack-right.kicad_pcb'), 'base_equal': not bad and not extra}
    res['pins'] = {f: {'sha256': sha((ROOT / f).read_bytes()), 'pin': p, 'equal': sha((ROOT / f).read_bytes()).startswith(p)} for f, p in PINS.items()}
    rec = {}
    for c, fs in AT_COMMIT.items():
        for f in fs:
            blob = subprocess.run(['git', 'show', f'{c}:{f}'], cwd=ROOT, capture_output=True, check=True).stdout
            rec[f] = {'commit': c, 'sha256': sha(blob), 'working_tree_equal': sha((ROOT / f).read_bytes()) == sha(blob)}
    res['records'] = rec
    res['all_equal'] = res['base_equal'] and all(v['equal'] for v in res['pins'].values()) and all(v['working_tree_equal'] for v in rec.values())
    return res


def main(mode, out):
    if mode == 'seed' and not BASE.exists():
        shutil.copytree(DUR / 'mount-agnd/boards' / NAME, BASE)
    r = check()
    Path(out).write_text(json.dumps(r, indent=1) + '\n')
    print('base', r['base_equal'], r['base_board_sha256'][:12] if r['base_board_sha256'] else None, 'all', r['all_equal'])
    sys.exit(0 if r['all_equal'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
