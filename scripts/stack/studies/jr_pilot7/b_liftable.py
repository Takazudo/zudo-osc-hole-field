"""JR pilot 7 branch B step 3: the liftable connections for the swap pass on the branch B board. Host python.

Usage: b_liftable.py START_STAGE2_DIR B_CLASS9_RECORD.json DUMP.json OUT_DIR
The swap pass of pilot 6b lifts a whole class 7 or class 9 connection on a Default-class net (s2b_swap.py reads their
copper from rec-7-link.json and rec-9-rest.json). On the common start the class 7 and 9 connections are pilot 6's, except
the 11 that pilot 6b's swap pass lifted and rerouted: their copper is now that pass's copper on their net (their nets
are not edge nets of any kept swap; checked). Branch B's own class 9 connections are class 9 connections too and are
added under the names "class 9 #b<index> <net>". Copper of pilot 6b's swap edges and of branch B's fan-out is not
liftable (pilot 6b's interpretation). Writes OUT_DIR/rec-7-link.json and OUT_DIR/rec-9-rest.json (connections_list
only) and OUT_DIR/liftable.json; every copper UUID must be on the board (DUMP). Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path


def main(s2, b9_p, dump_p, out):
    s2, out = Path(s2), Path(out)
    d = json.loads(Path(dump_p).read_text())
    have = {t['uuid'] for t in d['tracks']} | {v['uuid'] for v in d['vias']}
    swap_rec = json.loads((s2 / 'rec-s-swap.json').read_text())
    swap_prop = json.loads((s2 / 'prop-s-swap.json').read_text())
    lifted = {s['lifted']['connection']: s['lifted']['net'] for s in swap_rec['swaps']}
    edge_nets = {s['edge']['net'] for s in swap_rec['swaps']}
    assert not set(lifted.values()) & edge_nets, 'a lifted net is also a kept swap edge net'
    assert len(set(lifted.values())) == len(lifted), 'two lifted connections on one net'
    new_cu = {n: [r['uuid'] for r in swap_prop['copper'] if r['net'] == n] for n in lifted.values()}
    rows = {}
    replaced = []
    for lab, f in (('7', 'rec-7-link.json'), ('9', 'rec-9-rest.json')):
        lst = []
        for x in json.loads((s2 / f).read_text())['connections_list']:
            x = dict(x)
            name = f"class {lab} #{x['index']} {x['net']}"
            if name in lifted:
                x['copper_uuids'] = new_cu[x['net']]
                x['relifted_by_pilot6b'] = True
                replaced.append(name)
            lst.append(x)
        rows[lab] = lst
    b9 = json.loads(Path(b9_p).read_text())['connections_list']
    for x in b9:
        x = dict(x)
        x['index'] = f"b{x['index']}"
        x['branch_b'] = True
        rows['9'].append(x)
    missing = sorted({u for lst in rows.values() for x in lst if x.get('ok') and x.get('copper_uuids') for u in x['copper_uuids'] if u not in have})
    for lab, f in (('7', 'rec-7-link.json'), ('9', 'rec-9-rest.json')):
        (out / f).write_text(json.dumps({'class': f, 'source': 'pilot 6 records with pilot 6b lifts applied' + (' and branch B class 9' if lab == '9' else ''),
                                         'connections_list': rows[lab]}) + '\n')
    rec = {'rule': __doc__.split('\n\n', 2)[1].strip(), 'lifted_by_pilot6b_replaced': sorted(replaced),
           'connections_with_copper': {lab: sum(1 for x in lst if x.get('ok') and x.get('copper_uuids')) for lab, lst in rows.items()},
           'branch_b_class9_with_copper': sum(1 for x in b9 if x.get('ok') and x.get('copper_uuids')),
           'copper_not_on_board': missing}
    (out / 'liftable.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: v for k, v in rec.items() if k != 'rule'}))
    assert len(replaced) == len(lifted), 'a pilot 6b lifted connection was not found'
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
