"""JR pilot 3: every item of the earlier classes present and unchanged (brief Revision 1, DS-312). Host python.

Usage: s2_keep.py DUMP.json OUT.json PROPOSAL.json [PROPOSAL.json ...]
Every track and via of each earlier proposal must be in DUMP (grid_dump of the current board) with the same UUID, net,
layer, geometry and width or diameter. Exit 1 otherwise. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path


def key_row(r):
    if r['kind'] == 'segment':
        return ('segment', r['net'], r['layer'], tuple(r['start_nm']), tuple(r['end_nm']), r['width_nm'])
    return ('via', r['net'], tuple(r['at_nm']), r['diameter_nm'], r['drill_nm'])


def main(dump_p, out_p, *props):
    d = json.loads(Path(dump_p).read_text())
    have = {t['uuid']: ('segment', t['net'], t['layer'], tuple(t['a']), tuple(t['b']), t['width']) for t in d['tracks']}
    have.update({v['uuid']: ('via', v['net'], tuple(v['xy']), v['diameter'], v['drill']) for v in d['vias']})
    per, missing, changed = {}, [], []
    for p in props:
        rows = json.loads(Path(p).read_text())['copper']
        m = [r['uuid'] for r in rows if r['uuid'] not in have]
        c = [r['uuid'] for r in rows if r['uuid'] in have and have[r['uuid']] != key_row(r)]
        per[Path(p).name] = {'items': len(rows), 'missing': len(m), 'changed': len(c)}
        missing += m
        changed += c
    res = {'proposals': per, 'items': sum(v['items'] for v in per.values()), 'missing': missing, 'changed': changed,
           'unchanged': not missing and not changed}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print('earlier copper', res['items'], 'missing', len(missing), 'changed', len(changed))
    sys.exit(0 if res['unchanged'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:])
