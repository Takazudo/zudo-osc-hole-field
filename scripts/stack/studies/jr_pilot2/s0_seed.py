"""JR pilot 2 inputs: seed and check the base and K copies against the durable mount-AGND hash list (host python).

Usage: s0_seed.py seed|check OUT.json
  seed   copy mount-agnd/boards/mnta-osc-jack-right/ to .circuit-cache/jr-pilot2-base/ and mnta-osc-core/ to
         .circuit-cache/jr-pilot2-k/ when absent (never over an existing copy), and pilot 1's durable result board to
         .circuit-cache/jr-pilot2-s0/p1/ (by its lines in jr-pilot/SHA256SUMS); then check
  check  every file of both copies against its line of mount-agnd-boards.sha256, no extra file, the rule and project
         files against fh12s3r-boards.sha256, the allocation and the lock
Unvalidated draft tooling.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DUR = Path('/mnt/project-files/osc-fh12-variant')
LIST = DUR / 'mount-agnd/mount-agnd-boards.sha256'
RULES = DUR / 'stage3-rules/fh12s3r-boards.sha256'
P1 = DUR / 'jr-pilot'
COPIES = {'base': ('mnta-osc-jack-right', ROOT / '.circuit-cache/jr-pilot2-base'), 'k': ('mnta-osc-core', ROOT / '.circuit-cache/jr-pilot2-k')}
P1DIR = ROOT / '.circuit-cache/jr-pilot2-s0/p1'
PINS = {'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json': '8c1bee03',
        'design/grid/placements.lock.json': '297300b0'}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lines(path, prefix):
    out = {}
    for ln in Path(path).read_text().splitlines():
        h, _, f = ln.partition('  ')
        if f.startswith(prefix + '/'):
            out[f[len(prefix) + 1:]] = h
    return out


def seed():
    for key, (name, dst) in COPIES.items():
        if dst.exists():
            continue
        shutil.copytree(DUR / 'mount-agnd/boards' / name, dst)
    want = {f: h for f, h in lines(P1 / 'SHA256SUMS', './board').items()}
    P1DIR.mkdir(parents=True, exist_ok=True)
    for f, h in want.items():
        shutil.copy2(P1 / 'board' / f, P1DIR / f)
        assert sha(P1DIR / f) == h, f


def check():
    res = {'hash_list': str(LIST), 'hash_list_sha256': sha(LIST), 'copies': {}}
    ok = True
    for key, (name, dst) in COPIES.items():
        want = lines(LIST, name)
        have = {str(p.relative_to(dst)): sha(p) for p in sorted(dst.rglob('*')) if p.is_file()}
        bad = sorted(f for f in want if have.get(f) != want[f])
        extra = sorted(f for f in have if f not in want)
        res['copies'][key] = {'source': f'mount-agnd/boards/{name}/', 'copy': str(dst.relative_to(ROOT)), 'lines': len(want),
                              'files': len(have), 'mismatched': bad, 'extra': extra, 'equal': not bad and not extra}
        ok &= not bad and not extra
    base = COPIES['base'][1]
    rl = lines(RULES, 'fh12s3r-osc-jack-right')
    res['rule_copy'] = {'list': str(RULES), 'entries': sum(1 for _ in RULES.read_text().splitlines()),
                        'kicad_dru_equal': sha(base / 'osc-jack-right.kicad_dru') == rl['osc-jack-right.kicad_dru'],
                        'kicad_pro_equal': sha(base / 'osc-jack-right.kicad_pro') == rl['osc-jack-right.kicad_pro']}
    ok &= res['rule_copy']['kicad_dru_equal'] and res['rule_copy']['kicad_pro_equal']
    res['base_board_sha256'] = sha(base / 'osc-jack-right.kicad_pcb')
    res['pins'] = {f: {'sha256': sha(ROOT / f), 'pin': p, 'equal': sha(ROOT / f).startswith(p)} for f, p in PINS.items()}
    ok &= all(v['equal'] for v in res['pins'].values())
    p1 = lines(P1 / 'SHA256SUMS', './board')
    res['pilot1_result_board'] = {'source': str(P1 / 'board'), 'equal': all(sha(P1DIR / f) == h for f, h in p1.items()), 'files': p1}
    res['all_equal'] = bool(ok)
    return res


def main(mode, out):
    if mode == 'seed':
        seed()
    r = check()
    Path(out).write_text(json.dumps(r, indent=1) + '\n')
    print(json.dumps({k: (v['equal'] if isinstance(v, dict) and 'equal' in v else v) for k, v in r['copies'].items()}), r['rule_copy'], r['all_equal'])
    if not r['all_equal']:
        sys.exit(1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
