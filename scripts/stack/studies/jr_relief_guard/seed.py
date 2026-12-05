"""JR block relief study (DS-327): seed the pinned inputs into .circuit-cache/jr-relief-guard/<name>/ and check them.

Usage: seed.py seed OUT.json | seed.py verify OUT.json
seed: copies each pinned durable input into its folder (never written afterwards) and then verifies; refuses to seed an
existing folder. verify: every seeded file equal to its pinned hash line, no extra file, and the lock byte-equal; the
tracked inputs at their pinned commits are read with git show, hashed and compared with the working tree. Exit 1 on any difference (a STOP).
Unvalidated draft tooling.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
C = ROOT / '.circuit-cache'
V = Path('/mnt/project-files/osc-fh12-variant')
LOCK = ROOT / 'design/grid/placements.lock.json'
LOCK_HEAD, LOCK_TAIL = '297300b0', '8dbe8'

# name: (hash list, prefix inside the list, source folder)
SEEDS = {
    'jr': (V / 'eight-layer/eight-layer-boards.sha256', 'v8-osc-jack-right/', V / 'eight-layer/boards'),
    'k': (V / 'eight-layer/eight-layer-boards.sha256', 'v8-osc-core/', V / 'eight-layer/boards'),
    'p6b': (V / 'jr-pilot6b/SHA256SUMS', 'swap/stage2/', V / 'jr-pilot6b'),
    'p6': (V / 'jr-pilot6/SHA256SUMS', '8l/stage2/', V / 'jr-pilot6'),
    'relief': (V / 'jr-relief/SHA256SUMS', '', V / 'jr-relief'),
    'sources': (V / 'stage3-sources/SHA256SUMS', './', V / 'stage3-sources'),
}
# only these files of each list are seeded (None: every file under the prefix)
PICK = {
    'p6b': ['board-after-swap.kicad_pcb', 'rec-s-swap.json', 'files-swap.sha256'],
    'p6': ['rec-6-fanout.json', 'prop-6-fanout.json', 'board-after-5.kicad_pcb', 'board-after-6.kicad_pcb', 'joins-6.json', 'vip-6.json',
           'drc-6/drc-summary.json', 'drc-1/drc-summary.json', 'drc-2/drc-summary.json', 'drc-3/drc-summary.json',
           'drc-4/drc-summary.json', 'drc-5/drc-summary.json'] + [f'rec-{n}-{c}.json' for n, c in
                                                                   ((1, 'escapes'), (2, 'm1'), (3, 'm2'), (4, 'm3'), (5, 'local'))],
    'relief': ['blocks.json', 'fp-8l.json', 'obstacles-8l.json', 'trace-8l.json', 'sizes-jr.json', 'sizes-k.json'],
    'sources': None,
}
SOURCES_KEEP = ('./JR-run282/', './K-run2h/')
# tracked inputs at their pinned commits (path, commit)
TRACKED = [
    ('scripts/stack/studies/jr_pilot6b/open-edges-final.json', 'd23e1bc1'),
    ('scripts/stack/studies/jr_pilot6b/result.json', 'd23e1bc1'),
    ('scripts/stack/studies/jr_pilot6b/swaps.json', 'd23e1bc1'),
    ('scripts/stack/studies/jr_pilot6b/copper-use.json', 'd23e1bc1'),
    ('scripts/stack/studies/jr_pilot6/stage0.json', 'd23e1bc1'),
    ('scripts/stack/studies/jr_relief_analysis/analysis.json', 'c01732d1'),
    ('scripts/stack/studies/jr_relief_analysis/pins-8l.json', 'c01732d1'),
    ('scripts/stack/studies/jr_relief_analysis/shifts.json', 'c01732d1'),
    ('scripts/stack/studies/jr_pilot6/result.json', 'd23e1bc1'),
    ('scripts/stack/studies/front_replace/metrics.py', 'd23e1bc1'),
    ('design/boards/osc-jack-right.json', 'dc054ef9'),
    ('design/boards/osc-core.json', 'dc054ef9'),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lines_of(name):
    lst, pre, _ = SEEDS[name]
    out = []
    for ln in lst.read_text().splitlines():
        h, p = ln.split('  ', 1)
        if not p.startswith(pre):
            continue
        rel = p[len(pre):]
        if name == 'sources' and not p.startswith(SOURCES_KEEP):
            continue
        if PICK.get(name) is not None and rel not in PICK[name]:
            continue
        out.append((h, p, rel if name != 'sources' else p[2:]))
    return out


def verify():
    rows, ok = {}, True
    for name, (lst, pre, src) in SEEDS.items():
        dst = C / f'jr-relief-guard/{name}'
        ls = lines_of(name)
        bad = [rel for h, p, rel in ls if not (dst / rel).is_file() or sha(dst / rel) != h]
        have = sorted(str(f.relative_to(dst)) for f in dst.rglob('*') if f.is_file()) if dst.exists() else []
        extra = sorted(set(have) - {rel for _, _, rel in ls})
        if PICK.get(name) is not None:
            missing_pick = sorted(set(PICK[name]) - {rel for _, _, rel in ls})
        else:
            missing_pick = []
        rows[name] = {'copy': str(dst.relative_to(ROOT)), 'hash_list': str(lst), 'hash_list_sha256': sha(lst), 'prefix': pre,
                      'files': len(ls), 'mismatched': bad, 'extra': extra, 'not_in_list': missing_pick}
        ok &= not bad and not extra and not missing_pick and bool(ls)
    tr = []
    for p, c in TRACKED:
        b = subprocess.run(['git', 'show', f'{c}:{p}'], cwd=ROOT, capture_output=True).stdout
        wt = ROOT / p
        weq = wt.is_file() and wt.read_bytes() == b
        tr.append({'path': p, 'commit': c, 'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b), 'worktree_equal': weq})
        ok &= bool(b) and weq
    lk = sha(LOCK)
    lock_ok = lk.startswith(LOCK_HEAD) and lk.endswith(LOCK_TAIL)
    return {'copies': rows, 'tracked_at_pins': tr, 'lock_sha256': lk, 'lock_ok': lock_ok, 'all_equal': ok and lock_ok}


def main(mode, out):
    if mode == 'seed':
        for name, (lst, pre, src) in SEEDS.items():
            dst = C / f'jr-relief-guard/{name}'
            if dst.exists():
                raise SystemExit(f'refusing: {dst} exists (seeded once, never written)')
            for h, p, rel in lines_of(name):
                s = src / (p[2:] if p.startswith('./') else p)
                (dst / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, dst / rel)
    res = verify()
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('inputs equal to their pins' if res['all_equal'] else 'STOP: an input differs from its pin',
          {k: v['files'] for k, v in res['copies'].items()})
    sys.exit(0 if res['all_equal'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
