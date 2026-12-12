"""JR pilot 6 (DS-317): the copper of classes 1 to 5 against pilot 5's 8L records, item by item. Host python.

Usage: s2_equal5.py STAGE2_DIR PILOT5_STAGE2_DIR OUT.json
For each class 1 to 5, the copper rows of prop-<n>-*.json against pilot 5's durable copy of the same file (checked
against pilot 5's durable hash list at d583550e). Rows are compared whole (kind, net, layer, ends or centre, width or
diameter, uuid); every row only in one of them is listed. Equality is expected (the neck-down term is not used before
class 6); a difference is recorded, not a STOP. Unvalidated draft tooling.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
NAMES = {1: 'escapes', 2: 'm1', 3: 'm2', 4: 'm3', 5: 'local'}


def main(s2, p5, out):
    lst = subprocess.run(['git', 'show', 'd583550e:scripts/stack/studies/jr_pilot5/durable-files.sha256'], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    want = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in lst.splitlines() if '  ' in ln}
    res = {'classes': {}}
    for n, c in NAMES.items():
        f = f'prop-{n}-{c}.json'
        a = json.loads((Path(s2) / f).read_text())['copper']
        bp = Path(p5) / f
        bb = bp.read_bytes()
        ok_hash = hashlib.sha256(bb).hexdigest() == want.get(f'8l/stage2/{f}')
        b = json.loads(bb)['copper']
        key = lambda r: json.dumps(r, sort_keys=True)
        ka, kb = {key(r) for r in a}, {key(r) for r in b}
        res['classes'][f'{n} {c}'] = {'rows': len(a), 'pilot5_rows': len(b), 'pilot5_copy_matches_its_hash_list': ok_hash,
                                     'equal': a == b, 'only_here': [json.loads(k) for k in sorted(ka - kb)][:40],
                                     'only_in_pilot5': [json.loads(k) for k in sorted(kb - ka)][:40],
                                     'differing_rows': len(ka ^ kb)}
    res['all_equal'] = all(v['equal'] and v['pilot5_copy_matches_its_hash_list'] for v in res['classes'].values())
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('classes 1 to 5 equal to pilot 5:', res['all_equal'], {k: v['differing_rows'] for k, v in res['classes'].items()})
    sys.exit(0 if res['all_equal'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
