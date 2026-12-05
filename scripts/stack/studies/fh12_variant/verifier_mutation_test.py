"""FH12 source task (DS-285): mutation test of the pass-through checks in verify_cross_board.verify_variant.

Reads a stage 2 run directory (variant-partition.json, the board netlists and the EL/P joint view). The expected
pass-through set is derived here from the allocation candidate: the 8 K pass-through pairs (JL to P) and the 18 P
pass-throughs (EL to K), 26 in all. The check must pass on the run as built, and must fail when any one pass-through
is removed from the declaration, or from the expected set.

Usage: verifier_mutation_test.py RUN_DIR OUT.json   (exit 1 on any failure)"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.schgen import verify_cross_board as vcb  # noqa: E402

ALLOC = ROOT / 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
MASTER = ROOT / '.circuit-cache/partition/master.net'


def expected_from_allocation():
    a = json.loads(ALLOC.read_text())
    k = {('K', pr['net']) for pr in a['pass_through_pairs']}
    p = {('P', e['net']) for e in a['el_pass_through_via_P']}
    if len(k) != 8 or len(p) != 18:
        raise SystemExit(f'allocation candidate gives {len(k)} K and {len(p)} P pass-throughs, not 8 and 18')
    return k | p


def passes(variant, view, master, expected):
    try:
        vcb.verify_variant(variant, view, master, expected_pass_throughs=expected)
        return True, None
    except ValueError as e:
        return False, str(e)[:300]


def main(run, out):
    run = Path(run)
    variant = json.loads((run / 'variant-partition.json').read_text())
    view = {f.stem: f.read_text() for f in sorted((run / 'netlists').glob('*.net'))}
    view.update({f.stem: f.read_text() for f in sorted((run / 'joint-view/netlists').glob('*.net'))})
    master = MASTER.read_text()
    expected = expected_from_allocation()
    rows = []
    ok, why = passes(variant, view, master, expected)
    rows.append({'mutation': 'none', 'expect': 'pass', 'passes': ok, 'error': why, 'good': ok})
    ok, why = passes(variant, view, master, None)
    rows.append({'mutation': 'none, no expected set', 'expect': 'pass', 'passes': ok, 'error': why, 'good': ok})
    for i, pt in enumerate(variant['pass_throughs']):
        v = copy.deepcopy(variant)
        del v['pass_throughs'][i]
        for exp, label in ((expected, 'with expected set'), (None, 'netlist check only')):
            ok, why = passes(v, view, master, exp)
            rows.append({'mutation': f'{pt["board"]} {pt["net"]} removed from the declaration, {label}',
                         'expect': 'fail', 'passes': ok, 'error': why, 'good': not ok})
    for pair in sorted(expected)[:2]:
        ok, why = passes(variant, view, master, expected - {pair})
        rows.append({'mutation': f'{pair} removed from the expected set', 'expect': 'fail', 'passes': ok, 'error': why,
                     'good': not ok})
    bad = [r for r in rows if not r['good']]
    res = {'test': 'verify_variant pass-through mutations, DS-285', 'expected_pass_throughs': len(expected),
           'declared_pass_throughs': len(variant['pass_throughs']), 'cases': len(rows), 'good': len(rows) - len(bad),
           'failures': bad, 'rows': rows}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(f'verifier mutations: {res["good"]} of {res["cases"]} as expected; failures {len(bad)}')
    return 1 if bad or len(expected) != 26 else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
