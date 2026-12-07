#!/usr/bin/env python3
"""UNVALIDATED DRAFT. Summarise the B6 native DRC pair (base and slotted K candidate) and the outline extracts.

Usage: b6_summary.py B6_DIR OUT.json   (repository root; B6_DIR holds base/ and slots/ from b6_run.sh)
Read only, except OUT.json.
"""
import collections
import json
import re
import sys
from pathlib import Path


def drc_summary(path):
    d = json.loads(Path(path).read_text())
    by = collections.Counter((v['severity'], v['type']) for v in d['violations'])
    errors = [v for v in d['violations'] if v['severity'] == 'error']
    return d, {
        'kicad_version': d.get('kicad_version'),
        'schematic_parity': 'not run (no schematic beside the scratch board)',
        'errors': len(errors),
        'unconnected_items': len(d.get('unconnected_items', [])),
        'by_severity_type': {f'{s}/{t}': n for (s, t), n in sorted(by.items())},
    }, errors


def refs(v):
    out = set()
    for item in v.get('items', []):
        m = re.search(r'\b(?:of|on) ([A-Z]+[0-9]+)\b', item.get('description', ''))
        if m:
            out.add(m.group(1))
    return out


def main():
    b6, out = Path(sys.argv[1]), Path(sys.argv[2])
    _, base, _ = drc_summary(b6 / 'base' / 'drc.json')
    _, slots, errors = drc_summary(b6 / 'slots' / 'drc.json')
    edge_kind = collections.Counter()
    parts = set()
    rows = []
    for v in errors:
        descs = [i.get('description', '') for i in v.get('items', [])]
        edge = next((x for x in descs if 'Edge.Cuts' in x), '')
        edge_kind['arc' if edge.startswith('Arc') else 'segment' if edge.startswith('Segment') else 'other'] += 1
        parts |= refs(v)
        rows.append({'type': v['type'], 'description': v.get('description'), 'items': descs})
    ext = {k: json.loads((b6 / k / 'extract.json').read_text()) for k in ('base', 'slots')}
    result = {
        'status': 'UNVALIDATED DRAFT; scratch K candidate only, no tracked board changed',
        'base': base | {'outline_area_mm2': ext['base']['outline_area_mm2'], 'edge_cuts': ext['base']['edge_cuts_items']},
        'slots': slots | {'outline_area_mm2': ext['slots']['outline_area_mm2'], 'edge_cuts': ext['slots']['edge_cuts_items'],
                          'outer_loops': len(ext['slots']['outline']),
                          'inner_loops': sum(len(o['holes']) for o in ext['slots']['outline'])},
        'k_area_lost_mm2': round(ext['base']['outline_area_mm2'] - ext['slots']['outline_area_mm2'], 4),
        'error_edge_kind': dict(edge_kind),
        'error_parts': sorted(parts),
        'errors': rows,
    }
    out.write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'errors'}, indent=1)[:3000])


if __name__ == '__main__':
    main()
