#!/usr/bin/env python3
"""FA4: compare two kicad-cli DRC JSON reports as multisets (violation types, courtyard items, unconnected, parity).

  drc_compare.py RUN.json TARGET.json [DURABLE.json]
  drc_compare.py --pairs RUN.json TARGET.json        DS-376 (3): pair equality for EL and the O boards
  drc_compare.py --no-copper RUN.json TARGET.json NETLIST.net UNCONNECTED.json RUN_BOARD
                                                     DS-376 (2): P, only the DRC types that do not depend on copper

Every mode prints its verdict as JSON and exits 1 when the verdict fails (review of e1b21029 item B).

--pairs takes the copper conflict violations (PAIR_TYPES), keys each by the sorted descriptions of its two items (the
item UUIDs, which differ between the run and the target footprints, are not part of the key; a pad item (copper or NPTH) is
keyed by its footprint reference alone: the pad number and net name differ between the two netlists, and KiCad names
one conflict through the NPTH hole or the copper pad depending on item order) and compares the two
multisets of keys; each key lists its run and target type names. It also requires run parity 0, a target with at
least one pair (a pair comparison of two empty sets is vacuous; such a board takes the plain mode), and equal counts
of every type outside COPPER_TYPES with an equal courtyard item multiset, as --no-copper compares them.
--no-copper compares the type counts outside COPPER_TYPES, requires run parity 0, and asserts that the exact
unconnected count of the run board (UNCONNECTED.json, written by unconnected.py; the DRC JSON caps its list) equals the
netlist connection count of NETLIST.net: the sum over the nets with two or more nodes of (nodes - 1).
"""
import collections
import json
import re
import sys

PAD = re.compile(r'^(?:Pad \S+ \[[^\]]*\] of (\S+) on .+|NPTH pad of (\S+))$')


def summary(path):
    d = json.load(open(path))
    v = d['violations']
    court = collections.Counter(v_['type'] for v_ in v if 'courtyard' in v_['type'])
    items = collections.Counter(tuple(sorted(i['description'] for i in v_['items'])) for v_ in v if 'courtyard' in v_['type'])
    return {'types': dict(sorted(collections.Counter(x['type'] for x in v).items())),
            'courtyard_types': dict(court), 'courtyard_items': sum(items.values()),
            'courtyard_item_multiset': sorted(map(list, items.elements())),
            'unconnected': len(d['unconnected_items']), 'parity': len(d['schematic_parity']),
            'parity_types': dict(collections.Counter(x['type'] for x in d['schematic_parity']))}


# DS-376 (2): DRC types whose count follows the routed copper of the P target (the P run is placement only).
COPPER_TYPES = ('clearance', 'hole_clearance', 'shorting_items', 'solder_mask_bridge', 'track_dangling',
                'via_dangling', 'copper_edge_clearance', 'starved_thermal', 'isolated_copper', 'tracks_crossing',
                'track_width', 'via_diameter', 'annular_width', 'connection_width', 'zones_intersect')


# DS-376 (3): the copper conflicts of the DS-305 copper; KiCad names one conflict by any of these three types.
PAIR_TYPES = ('clearance', 'hole_clearance', 'shorting_items')


def pair_keys(path):
    v = [x for x in json.load(open(path))['violations'] if x['type'] in PAIR_TYPES]
    keys = collections.defaultdict(list)
    for x in v:
        keys[tuple(sorted(PAD.sub(lambda m: 'footprint ' + (m.group(1) or m.group(2)), i['description']) for i in x['items']))].append(x['type'])
    return keys


def non_copper(sa, sb):
    keep = lambda s: {k: n for k, n in s['types'].items() if k not in COPPER_TYPES}
    return keep(sa), keep(sb)


def netlist_connections(path):
    """Sum over the nets with two or more nodes of (nodes - 1), from a KiCad S-expression netlist."""
    text = open(path).read()
    nets = re.split(r'\n\t\t\(net\n', text[text.index('\t(nets'):])[1:]
    return sum(n - 1 for n in (x.count('(node') for x in nets) if n >= 2)


def pairs(run, target):
    a, b = pair_keys(run), pair_keys(target)
    rows = [{'items': list(k), 'run_types': sorted(a.get(k, [])), 'target_types': sorted(b.get(k, []))}
            for k in sorted(set(a) | set(b))]
    equal = all(len(r['run_types']) == len(r['target_types']) for r in rows)
    sa, sb = summary(run), summary(target)
    nca, ncb = non_copper(sa, sb)
    out = {'key': 'sorted item descriptions of each ' + '/'.join(PAIR_TYPES) + ' violation; a pad (copper or NPTH) as its footprint reference (type, UUIDs, pad number, layer and net ignored)',
           'run_pairs': sum(map(len, a.values())), 'target_pairs': sum(map(len, b.values())),
           'pairs_equal': equal, 'type_names': sorted({(tuple(r['run_types']), tuple(r['target_types'])) for r in rows}),
           'parity_run': sa['parity'], 'parity_zero': sa['parity'] == 0,
           'non_copper_run': nca, 'non_copper_target': ncb, 'non_copper_equal': nca == ncb,
           'courtyard_items_equal': sa['courtyard_item_multiset'] == sb['courtyard_item_multiset'],
           'rows': rows}
    out['target_has_pairs'] = out['target_pairs'] > 0
    out['FA4'] = all(out[k] for k in ('pairs_equal', 'parity_zero', 'non_copper_equal', 'courtyard_items_equal',
                                      'target_has_pairs'))
    return out


def no_copper(run, target, netlist, unconnected, run_board):
    a, b = summary(run), summary(target)
    ka, kb = non_copper(a, b)
    exact = json.load(open(unconnected))[run_board]['unconnected']
    out = {'compared_types': sorted(set(ka) | set(kb)),
           'excluded_types': list(COPPER_TYPES),
           'run': ka, 'target': kb, 'parity_run': a['parity'], 'parity_target': b['parity'],
           'unconnected_run_exact': exact, 'netlist_connections': netlist_connections(netlist),
           'unconnected_run_capped': a['unconnected'], 'unconnected_target_capped': b['unconnected'],
           'excluded_run': {k: n for k, n in a['types'].items() if k in COPPER_TYPES},
           'excluded_target': {k: n for k, n in b['types'].items() if k in COPPER_TYPES}}
    out['unconnected_equals_netlist'] = exact == out['netlist_connections']
    out['equal'] = out['run'] == out['target'] and a['parity'] == 0
    out['FA4'] = out['equal'] and out['unconnected_equals_netlist']
    return out


def main(argv):
    if argv[:1] == ['--pairs']:
        out = pairs(*argv[1:3])
        print(json.dumps(out, indent=1)); return 0 if out['FA4'] else 1
    if argv[:1] == ['--no-copper']:
        out = no_copper(*argv[1:6])
        print(json.dumps(out, indent=1)); return 0 if out['FA4'] else 1
    a, b = summary(argv[0]), summary(argv[1])
    out = {'run': {k: v for k, v in a.items() if k != 'courtyard_item_multiset'},
           'target': {k: v for k, v in b.items() if k != 'courtyard_item_multiset'}}
    out['types_equal'] = a['types'] == b['types']
    out['courtyard_items_equal'] = a['courtyard_item_multiset'] == b['courtyard_item_multiset']
    out['unconnected_equal'] = a['unconnected'] == b['unconnected']
    out['parity_zero'] = a['parity'] == 0
    if len(argv) > 2:
        c = summary(argv[2])
        out['durable'] = {k: v for k, v in c.items() if k != 'courtyard_item_multiset'}
        out['target_equals_durable'] = (c['types'], c['unconnected'], c['courtyard_item_multiset']) == (
            b['types'], b['unconnected'], b['courtyard_item_multiset'])
    out['FA4'] = out['types_equal'] and out['courtyard_items_equal'] and out['unconnected_equal'] and out['parity_zero']
    print(json.dumps(out, indent=1))
    return 0 if out['FA4'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
