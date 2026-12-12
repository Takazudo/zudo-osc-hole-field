"""JR pilot 2: mark the stage 2 M2 requests with branch B's outcome (result review R2, 2026-12-01). Host python.

Usage: s3_m2_after_b.py CRITICAL.json BRANCH_B.json
Adds (or replaces) one key, `m2_after_branch_b`, in CRITICAL.json and leaves every other key as it is. Each rung 4
pad and each M2 placement request gets the status of its pad on branch B's board: joined to its inverting-input pin,
joined only to other node pads, or open. Branch B's class 3 joined these nodes with no rung limit and no rail plan
keep-out; the stage 2 diagnostic (s2_m2diag.py) found no path only under its own bounds. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

DIAG_BOUNDS = ('search_exhausted under the diagnostic\'s bounds, not proof that no path exists: the rail tracks as plan-view '
               'keep-outs outside the rail pads\' area grown by 0.25 mm, a 40 mm window, 6,000,000 expansions, and the grid '
               'router\'s raster with its clearance margins (0.2 mm track, 0.21 mm clearance, 0.6 mm vias), on the stage 2 board')


def clusters(join):
    """Union of each completed connection's two end clusters; returns pad -> cluster id."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for c in join['connections']:
        a, b = c['ends']
        for x in a + b:
            find(x)
        for x in a[1:]:
            parent[find(x)] = find(a[0])
        for x in b[1:]:
            parent[find(x)] = find(b[0])
        if c['ok']:
            parent[find(b[0])] = find(a[0])
    return find


def main(crit_p, bb_p):
    crit = json.loads(Path(crit_p).read_text())
    bb = json.loads(Path(bb_p).read_text())
    joins = {j['amp_pin']: j for j in bb['m2_joins']}
    m2 = crit['class_records']['m2']

    def status(node, pad):
        j = joins.get(node)
        if j is None:
            return 'not a stage 2 leftover'
        if j['node_complete_on_branch_b']:
            return 'joined in branch B'
        find = clusters(j)
        if find(pad) == find(node):
            return 'joined to its pin in branch B; the node stays open'
        mates = [p for c in j['connections'] for e in c['ends'] for p in e if p != pad and p != node and find(p) == find(pad)]
        return f"joined in branch B only to {', '.join(sorted(set(mates)))}; open from {node}" if mates else 'open on the result board'
    rung4 = [{'node': x['node'], 'pad': x['pad'], 'distance_mm': x['distance_mm'], 'branch_b': status(x['node'], x['pad'])} for x in m2['rung4_pads']]
    req = [{'amp_pin': r['amp_pin'], 'pads_over_10mm': [p | {'branch_b': status(r['amp_pin'], p['pad'])} for p in r['pads_over_10mm']]}
           for r in m2['placement_requests']]
    crit['m2_after_branch_b'] = {
        'source': 'branch-b.json m2_joins (class 3, no rung limit, no rail plan keep-out)',
        'diagnostic_result': DIAG_BOUNDS,
        'nodes_joined_in_branch_b': sorted(k for k, j in joins.items() if j['node_complete_on_branch_b']),
        'nodes_open_on_result_board': sorted(k for k, j in joins.items() if not j['node_complete_on_branch_b']),
        'joins': [{k: j[k] for k in ('amp_pin', 'net', 'node_complete_on_branch_b', 'segments', 'vias', 'layers', 'routed_length_mm',
                                     'crosses_rail_copper_in_plan', 'rail_plan_crossings')} for j in bb['m2_joins']],
        'rung4_pads': rung4, 'placement_requests': [r for r in req if any(p['branch_b'] != 'not a stage 2 leftover' for p in r['pads_over_10mm'])]}
    items = crit.pop('items')
    head = json.dumps(crit, indent=1)   # the layout of s2_publish.py: items last, one per line
    body = ',\n'.join('  ' + json.dumps(i, sort_keys=True, separators=(',', ':')) for i in items)
    Path(crit_p).write_text(head[:-2] + ',\n "items": [\n' + body + '\n ]\n}\n')
    json.loads(Path(crit_p).read_text())
    print(json.dumps({'joined': crit['m2_after_branch_b']['nodes_joined_in_branch_b'], 'open': crit['m2_after_branch_b']['nodes_open_on_result_board'],
                      'rung4': [(x['pad'], x['branch_b']) for x in rung4]}, indent=0))


if __name__ == '__main__':
    main(*sys.argv[1:3])
