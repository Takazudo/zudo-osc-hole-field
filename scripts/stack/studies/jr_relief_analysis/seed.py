"""JR relief analysis (DS-314): seed the input copies and check every copy against its hash line. Host python.

Usage: seed.py seed|verify OUT.json
seed   copies each named file from its durable folder into .circuit-cache/jr-relief-<name>/ (only when the copy is
       absent), then verifies; verify only verifies. A copy must hold exactly the files named for it, each equal to
       its hash line. The placement lock must have its recorded hash. Exit 1 on any difference (a STOP).
Copies are never written after seeding. Unvalidated draft tooling.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
F = Path('/mnt/project-files/osc-fh12-variant')
LOCK = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
P4 = ['stage2/board-after-5.kicad_pcb', 'stage2/board-after-6.kicad_pcb', 'stage2/board-stage2.kicad_pcb', 'stage2/islands-5.json',
      'stage2/prop-1-escapes.json', 'stage2/prop-2-m1.json', 'stage2/prop-3-m2.json', 'stage2/prop-4-m3.json', 'stage2/prop-5-local.json',
      'stage2/prop-6-fanout.json', 'stage2/rec-6-fanout.json']
# name: (hash list, durable root of the listed paths, [listed paths] or a prefix ending in '/')
COPIES = {
    'p4-6l': ('jr-pilot4/SHA256SUMS', 'jr-pilot4', [f'6l/{p}' for p in P4]),
    'p4-8l': ('jr-pilot4/SHA256SUMS', 'jr-pilot4', [f'8l/{p}' for p in P4]),
    'p4-top': ('jr-pilot4/SHA256SUMS', 'jr-pilot4', ['open-edges-6l.json', 'open-edges-8l.json', 'stage0.json']),
    'jr': ('mount-agnd/mount-agnd-boards.sha256', 'mount-agnd/boards', 'mnta-osc-jack-right/'),
    'jl': ('mount-agnd/mount-agnd-boards.sha256', 'mount-agnd/boards', 'mnta-osc-jack-left/'),
    'k': ('mount-agnd/mount-agnd-boards.sha256', 'mount-agnd/boards', 'mnta-osc-core/'),
    'census': ('via-census/SHA256SUMS', 'via-census', ['jr.json', 'jl.json', 'k.json']),
}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def lines(lst):
    out = {}
    for ln in (F / lst).read_text().splitlines():
        h, p = ln.split(None, 1)
        out[p.strip()] = h
    return out


def main(mode, out):
    res = {'copies': {}, 'lock': {}}
    ok = True
    for name, (lst, root, sel) in COPIES.items():
        hl = lines(lst)
        if isinstance(sel, str):
            want = {p: h for p, h in hl.items() if p.startswith(sel)}
        else:
            missing = [p for p in sel if p not in hl]
            if missing:
                raise SystemExit(f'STOP: {lst} has no line for {missing}')
            want = {p: hl[p] for p in sel}
        d = ROOT / '.circuit-cache' / f'jr-relief-{name}'
        if mode == 'seed' and not d.exists():
            for p in sorted(want):
                src = F / root / p
                if not src.is_file():
                    raise SystemExit(f'STOP: durable file missing: {src}')
                dst = d / p
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        have = {str(q.relative_to(d)): sha(q) for q in sorted(d.rglob('*')) if q.is_file()} if d.exists() else {}
        diff = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
        res['copies'][name] = {'copy': f'.circuit-cache/jr-relief-{name}', 'hash_list': str(F / lst), 'hash_list_sha256': sha(F / lst),
                               'durable_root': str(F / root), 'entries': len(want), 'differing_or_missing': diff, 'equal': not diff,
                               'hash_lines': {p: want[p] for p in sorted(want) if not isinstance(sel, str) or p.endswith('.kicad_pcb')}}
        ok &= not diff
    lh = sha(ROOT / 'design/grid/placements.lock.json')
    res['lock'] = {'path': 'design/grid/placements.lock.json', 'sha256': lh, 'expected': LOCK, 'equal': lh == LOCK}
    ok &= lh == LOCK
    res['all_equal'] = ok
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=True) + '\n')
    print('inputs equal' if ok else 'STOP: INPUT DIFFERENCE', json.dumps({n: c['equal'] for n, c in res['copies'].items()}), 'lock', res['lock']['equal'])
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
