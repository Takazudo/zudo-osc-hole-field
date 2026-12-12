"""JR pilot stage 0 item 9: what the exported Specctra DSN offers the router (brief Revision 2, DS-298).

Host python. Reads a DSN exported by route_kicad.py prepare and the oracle extract of the same prepared board, and
matches every structure-level keepout of the DSN to a board rule area by layer and bounding box (0.01 mm).
Usage: s0_dsn.py INPUT.dsn EXTRACT.json OUT.json
"""
import json
import re
import sys
from pathlib import Path

KEEP_RE = re.compile(r'^    \((keepout|wire_keepout|via_keepout) "[^"]*" \(polygon (\S+) \S+((?:\s+-?\d+(?:\.\d+)?)+)', re.M)
LAYER_RE = re.compile(r'\(layer (\S+)\s+\(type (\w+)\)')
PLANE_RE = re.compile(r'^    \(plane (\S+) \(polygon (\S+) ', re.M)


def bbox(nums):
    xs = [float(v) / 1000 for v in nums[0::2]]
    ys = [-float(v) / 1000 for v in nums[1::2]]
    return [min(xs), min(ys), max(xs), max(ys)]


def zbox(z):
    pts = [p for r in z['polygon'] for p in r['outline']]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def group(name):
    if name.endswith(':neckdown'):
        return 'neckdown'
    if name.startswith('jr-pilot:no-signal'):
        return name
    m = re.match(r'pcbgen:osc-jack-right:keepout:(.+?)-\d+:', name)
    return m.group(1) if m else name


def main(dsn_path, extract_path, out_path):
    text = Path(dsn_path).read_text()
    struct = text[text.index('(structure'):text.index('(placement')]
    layers = [{'layer': a, 'type': b} for a, b in LAYER_RE.findall(struct)]
    planes = [{'net': a, 'layer': b} for a, b in PLANE_RE.findall(struct)]
    keeps = []
    for kind, layer, nums in KEEP_RE.findall(struct):
        keeps.append({'kind': kind, 'layer': layer, 'bbox': bbox(nums.split())})
    ex = json.loads(Path(extract_path).read_text())
    areas = [z for z in ex['zones'] if z['rule_area']]
    used = set()
    rows = {}
    unmatched = []
    for k in keeps:
        hit = None
        for i, z in enumerate(areas):
            if k['layer'] not in z['layers'] or (i, k['layer']) in used:
                continue
            if all(abs(a - b) < 0.01 for a, b in zip(zbox(z), k['bbox'])):
                hit = i
                break
        if hit is None:
            unmatched.append(k)
            continue
        used.add((hit, k['layer']))
        z = areas[hit]
        g = group(z['name'])
        key = (g, k['kind'], json.dumps(z['disallow'], sort_keys=True))
        e = rows.setdefault(key, {'group': g, 'dsn_kind': k['kind'], 'board_disallow': z['disallow'], 'entries': 0, 'layers': {}})
        e['entries'] += 1
        e['layers'][k['layer']] = e['layers'].get(k['layer'], 0) + 1
    not_exported = [{'name': z['name'], 'layer': l} for i, z in enumerate(areas) for l in z['layers'] if (i, l) not in used]
    res = {'dsn': dsn_path, 'layers': layers, 'planes': planes, 'structure_keepouts': len(keeps),
           'by_group': sorted(rows.values(), key=lambda r: (r['group'], r['dsn_kind'])), 'unmatched_dsn_keepouts': unmatched,
           'rule_area_layers_not_exported': not_exported,
           'in1_in4_wire_keepouts': [k for k in keeps if k['layer'] in ('In1.Cu', 'In4.Cu')]}
    Path(out_path).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'layers': layers, 'keepouts': len(keeps), 'unmatched': len(unmatched), 'not_exported': len(not_exported),
                      'groups': [(r['group'], r['dsn_kind'], r['entries']) for r in res['by_group']],
                      'in1_in4': res['in1_in4_wire_keepouts']}))


if __name__ == '__main__':
    main(*sys.argv[1:4])
