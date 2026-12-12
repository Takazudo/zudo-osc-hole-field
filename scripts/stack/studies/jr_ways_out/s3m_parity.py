"""JR ways out (DS-343, brief Addendum 1) stage 3: schematic parity against a scratch netlist with the set removed. Host
python.

Usage: s3m_parity.py DRC_SUMMARY.json PLAN.json [OUT.json]   (exit 0 when every parity item is explained, 1 otherwise)
The DRC compares the board with the unchanged JR schematic, which still holds S3. The scratch netlist is that schematic's
netlist with the plan applied: the 357 removed parts absent, the planned FH12 lands on their planned nets, and J702001 (the
added link) present. A parity item is explained only when it is one of those differences: "missing footprint" of a removed
part, "net conflict" on a planned land whose pad net is the planned net, or "extra footprint" J702001. Any other parity
item is unexplained and counts as a parity item of the gate. The native report lists at most 199 items of one type (the
removed parts give 357 "missing footprint" items, so that type is always cut); the plan's own board comparison
(s3m_make.py add, every other footprint and pad net unchanged against the base, whose parity is 0) covers what the cut hides.
Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

CAP = 199


def check(summary, plan):
    gone = set(plan['removed_refs'])
    lands = {f'{ref}.{p}': n for ref, c in plan['connectors'].items() for p, n in c['pads'].items() if not c['added']}
    changed = {f'{ref}.{p}' for ref, c in plan['connectors'].items() if not c['added'] for p in c['changed_lands']}
    par = summary['parity'] if isinstance(summary['parity'], list) else []
    seen = {'missing_footprint': 0, 'net_conflict': 0, 'extra_footprint': 0}
    bad = []
    for it in par:
        t, d = it['type'], it['description']
        ok = False
        if t == 'missing_footprint':
            m = re.match(r'Missing footprint (\S+)', d)
            ok = bool(m) and m.group(1) in gone
        elif t == 'net_conflict' and len(it['items']) == 1:
            m = re.match(r'Pad (\S+) \[([^\]]*)\] of (\S+) on ', it['items'][0]['description'])
            if m:
                k = f'{m.group(3)}.{m.group(1)}'
                ok = k in changed and lands.get(k) == m.group(2)
        elif t == 'extra_footprint' and len(it['items']) == 1:
            ok = it['items'][0]['description'] == f"Footprint {plan['new_ref']}"
        if ok:
            seen[t] += 1
        else:
            bad.append({'type': t, 'description': d, 'items': [i.get('description') if isinstance(i, dict) else i for i in it['items']]})
    exp = {'missing_footprint': min(len(gone), CAP), 'net_conflict': len(changed), 'extra_footprint': 1}
    return {'basis': 'parity against a scratch netlist with the set removed (the JR schematic netlist with plan applied)',
            'native_parity_items': len(par), 'explained': seen, 'expected': exp, 'all_expected_seen': seen == exp,
            'unexplained': bad, 'parity_items_against_scratch_netlist': len(bad) + (0 if seen == exp else 1)}


def main(sum_p, plan_p, out_p=None):
    r = check(json.loads(Path(sum_p).read_text()), json.loads(Path(plan_p).read_text()))
    r['rule_errors'] = json.loads(Path(sum_p).read_text())['rule_errors']
    if out_p:
        Path(out_p).write_text(json.dumps(r, indent=1) + '\n')
    print('scratch-netlist parity', r['parity_items_against_scratch_netlist'], 'explained', r['explained'], 'native', r['native_parity_items'])
    for b in r['unexplained'][:10]:
        print('UNEXPLAINED', b)
    sys.exit(1 if r['parity_items_against_scratch_netlist'] else 0)


if __name__ == '__main__':
    main(*sys.argv[1:4])
