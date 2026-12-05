"""JR relaxed-guard relief study (DS-337) stage 0 item 2: R0 against level 2 of the block relief study (1d8e7f4b).

Usage: compare_r0.py OUT.json   (repository root or anywhere; host python)
Compares by SHA-256 with the durable copy jr-block-relief/ (each durable file is first checked against its SHA256SUMS
line): the level 2 move list, the level 2 scratch board, the jr-L2 class 6 proposal; and the level record's level 2
section (canonical JSON) and its board, board_sha256 and grid_mm fields. The rule text, status and brief fields and
levels 1 and 3 are listed apart: R0 does not run level 1, and its rule text names this study. Exit 1 on any difference
(a STOP), naming the first differing item.
Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
G = ROOT / '.circuit-cache/jr-relief-guard'
DUR = Path('/mnt/project-files/osc-fh12-variant/jr-block-relief/')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(',', ':')).encode()


def first_diff(a, b, path=''):
    if type(a) is not type(b):
        return path or '/'
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f'{path}/{k}'
            d = first_diff(a[k], b[k], f'{path}/{k}')
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f'{path} (length {len(a)} against {len(b)})'
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f'{path}[{i}]')
            if d:
                return d
        return None
    return None if a == b else path


def main(out):
    sums = {}
    for ln in (DUR / 'SHA256SUMS').read_text().splitlines():
        h, p = ln.split('  ', 1)
        sums[p[2:] if p.startswith('./') else p] = h
    pairs = [('moves-L2.json', 'records/moves-jr/moves-L2.json', G / 'run/R0/moves-jr/moves-L2.json'),
             ('scratch board', 'scratch/jr-L2/osc-jack-right.kicad_pcb', G / 'scratch/R0/jr-L2/osc-jack-right.kicad_pcb'),
             ('class 6 proposal', 'trials/jr-L2/stage2/prop-6-fanout.json', G / 'trial/R0/jr-L2/route/stage2/prop-6-fanout.json')]
    rows, first = [], None
    for name, dp, rp in pairs:
        db = (DUR / dp).read_bytes()
        dh = sha(db)
        rh = sha(rp.read_bytes()) if rp.is_file() else None
        eq = rh == dh and dh == sums.get(dp)
        rows.append({'item': name, 'durable': dp, 'durable_sha256': dh, 'durable_equals_hash_list': dh == sums.get(dp),
                     'r0': str(rp.relative_to(ROOT)), 'r0_sha256': rh, 'equal': eq})
        if not eq and first is None:
            first = name
    dl = json.loads((DUR / 'records/levels.json').read_bytes())
    rl = json.loads((G / 'run/R0/levels.json').read_bytes())
    lrow = {'item': 'levels.json level 2 section', 'durable_sha256': sha((DUR / 'records/levels.json').read_bytes()),
            'durable_equals_hash_list': sha((DUR / 'records/levels.json').read_bytes()) == sums.get('records/levels.json'),
            'durable_l2_canonical_sha256': sha(canon(dl['levels']['2'])), 'r0_l2_canonical_sha256': sha(canon(rl['levels']['2']))}
    lrow['equal'] = lrow['durable_l2_canonical_sha256'] == lrow['r0_l2_canonical_sha256']
    lrow['first_difference'] = None if lrow['equal'] else first_diff(dl['levels']['2'], rl['levels']['2'])
    rows.append(lrow)
    if not lrow['equal'] and first is None:
        first = f"levels.json level 2 at {lrow['first_difference']}"
    for k in ('board', 'board_sha256', 'grid_mm'):
        eq = dl.get(k) == rl.get(k)
        rows.append({'item': f'levels.json {k}', 'durable': dl.get(k), 'r0': rl.get(k), 'equal': eq})
        if not eq and first is None:
            first = f'levels.json {k}'
    apart = {k: {'durable': dl.get(k), 'r0': rl.get(k)} for k in ('schema_version', 'brief', 'status')}
    apart['levels_1_and_3'] = {'durable_keys': sorted(dl['levels']), 'r0_keys': sorted(rl['levels']),
                               'r0_level_1': rl['levels'].get('1') if not isinstance(rl['levels'].get('1'), dict) or 'detail' not in rl['levels'].get('1', {}) else 'present',
                               'note': 'level 1 is not run in this study (JRG_SKIP_LEVEL1); level 3 is not part of the control'}
    apart['rule_text_equal'] = dl.get('rule') == rl.get('rule')
    res = {'status': 'UNVALIDATED DRAFT', 'control': 'R0 (slack 0, other-instance search off) against level 2 of 1d8e7f4b',
           'reproduces': first is None, 'first_difference': first, 'rows': rows, 'listed_apart': apart}
    Path(out).write_text(json.dumps(res, indent=1, default=str) + '\n')
    print('R0 reproduces level 2' if first is None else f'STOP: R0 differs first at {first}')
    sys.exit(0 if first is None else 1)


if __name__ == '__main__':
    main(sys.argv[1])
