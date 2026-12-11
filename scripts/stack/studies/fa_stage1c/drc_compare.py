#!/usr/bin/env python3
"""FA4: compare two kicad-cli DRC JSON reports as multisets (violation types, courtyard items, unconnected, parity).

  drc_compare.py RUN.json TARGET.json [DURABLE.json]
"""
import collections
import json
import sys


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


def main(argv):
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


if __name__ == '__main__':
    main(sys.argv[1:])
