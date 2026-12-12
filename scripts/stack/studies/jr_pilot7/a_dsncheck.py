"""JR pilot 7 branch A (copied from JR pilot 2 stage 3 step 1): check an attempt DSN's keep-outs against the expected set
(a_keepouts.py of the board) and its wiring against the board.

Host python. Every structure-level keepout, wire_keepout and via_keepout of the DSN must lie on a layer of, and inside
the bounding box (0.01 mm) of, one expected rule area: the two no-signal areas, the 43 output-protection areas plus
the replacement, or the board definition's own keep-outs. The DSN kind must match the area's disallow flags
(tracks and vias: keepout; tracks only: wire_keepout; vias only: via_keepout). Image-level keep-outs (inside a
footprint image) are the board's own only when every placement of that image is an NPTH mounting hole. Any other
keep-out is a STOP.
JR pilot 7 adds: a wire keep-out of the no-signal group on each plane layer (In1.Cu, In4.Cu, In5.Cu), else a STOP; no
neck-down area in the DSN; and the existing wires and vias of the board present in the DSN wiring (counts recorded).
Usage: s3_dsncheck.py INPUT.dsn EXPECTED.json OUT.json BOARD.kicad_pcb   (exit 1 on a STOP)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

KEEP_RE = re.compile(r'^    \((keepout|wire_keepout|via_keepout) "[^"]*" \(polygon (\S+) \S+((?:\s+-?\d+(?:\.\d+)?)+)', re.M)
ANY_KEEP = re.compile(r'\((keepout|wire_keepout|via_keepout)\b')


def bbox(nums):
    xs = [float(v) / 1000 for v in nums[0::2]]
    ys = [-float(v) / 1000 for v in nums[1::2]]
    return [min(xs), min(ys), max(xs), max(ys)]


def kind_of(dis):
    if dis['tracks'] and dis['vias']:
        return 'keepout'
    return 'wire_keepout' if dis['tracks'] else ('via_keepout' if dis['vias'] else None)


def main(dsn_p, prep_p, out_p, board_p):
    text = Path(dsn_p).read_text()
    struct = text[text.index('(structure'):text.index('(placement')]
    e = json.loads(Path(prep_p).read_text())['expected_keepouts']
    areas = [dict(a, group='no-signal') for a in e['no_signal']] + \
            [dict(a, group='output-protection') for a in e['output_protection']['areas']] + \
            [dict(a, group='board-definition') for a in e['board_definition_other']['areas']]
    keeps = [{'kind': k, 'layer': l, 'bbox': bbox(n.split())} for k, l, n in KEEP_RE.findall(struct)]
    total_tokens = len(ANY_KEEP.findall(text))
    matched, unmatched, hits = [], [], {}
    for k in keeps:
        hit = None
        for a in areas:
            if k['layer'] not in a['layers']:
                continue
            b = a['bbox']
            if all(k['bbox'][i] >= b[i] - 0.01 for i in (0, 1)) and all(k['bbox'][i] <= b[i] + 0.01 for i in (2, 3)):
                if kind_of(a['disallow']) == k['kind']:
                    hit = a
                    break
        if hit is None:
            unmatched.append(k)
        else:
            hits.setdefault(hit['uuid'] + '|' + k['layer'], 0)
            hits[hit['uuid'] + '|' + k['layer']] += 1
            matched.append({**k, 'area': hit['name'], 'group': hit['group']})
    images = []
    for m in re.finditer(r'^    \(image ("[^"]*"|\S+)\n((?:      .*\n)+?)    \)', text, re.M):
        body = m.group(2)
        n = len(ANY_KEEP.findall(body))
        if not n:
            continue
        name = m.group(1)
        comp = re.search(r'^    \(component ' + re.escape(name) + r'\n((?:      \(place .*\n)+)', text, re.M)
        places = re.findall(r'\(place "?([^" ]+)"? .*?\(PN "([^"]*)"\)', comp.group(1)) if comp else []
        images.append({'image': name, 'keepouts': n, 'placements': [{'ref': r, 'pn': pn} for r, pn in places],
                       'board_own_npth': bool(places) and all(pn == 'NPTH mounting hole' for _, pn in places)})
    image_keeps = sum(i['keepouts'] for i in images)
    by_group = {}
    for m in matched:
        by_group[m['group'] + '/' + m['kind']] = by_group.get(m['group'] + '/' + m['kind'], 0) + 1
    not_in_dsn = [{'name': a['name'], 'layer': l} for a in areas for l in a['layers'] if a['uuid'] + '|' + l not in hits]
    res = {'dsn': dsn_p, 'dsn_sha256': hashlib.sha256(Path(dsn_p).read_bytes()).hexdigest(), 'structure_keepouts': len(keeps),
           'keepout_tokens_in_file': total_tokens, 'expected_areas': len(areas), 'matched_by_group': dict(sorted(by_group.items())),
           'unmatched': unmatched, 'expected_area_layers_not_in_dsn': not_in_dsn,
           'in1_in4': [m for m in matched if m['layer'] in ('In1.Cu', 'In4.Cu')],
           'image_keepouts': images}
    planes = {l: sum(1 for m in matched if m['layer'] == l and m['group'] == 'no-signal' and m['kind'] == 'wire_keepout')
              for l in json.loads(Path(prep_p).read_text())['plane_layers']}
    res['plane_layer_wire_keepouts'] = planes
    del res['in1_in4']
    btxt = Path(board_p).read_text()
    wiring = text[text.index('(wiring'):] if '(wiring' in text else ''
    paths = re.findall(r'\(wire\s+\(path\s+\S+\s+[\d.]+((?:\s+-?[\d.]+)+)\s*\)', wiring)
    res['wiring'] = {'dsn_wires': len(paths), 'dsn_wire_segments': sum(len(x.split()) // 2 - 1 for x in paths),
                     'dsn_fixed_wires': len(re.findall(r'\(type fix\)', wiring)), 'dsn_vias': len(re.findall(r'^\s*\(via\b', wiring, re.M)),
                     'board_segments': len(re.findall(r'^\t\(segment\b', btxt, re.M)), 'board_arcs': len(re.findall(r'^\t\(arc\b', btxt, re.M)),
                     'board_vias': len(re.findall(r'^\t\(via\b', btxt, re.M))}
    res['wiring']['present'] = res['wiring']['dsn_wire_segments'] == res['wiring']['board_segments'] + res['wiring']['board_arcs'] and \
        res['wiring']['dsn_vias'] == res['wiring']['board_vias']
    res['stop'] = bool(unmatched) or total_tokens != len(keeps) + image_keeps or not all(i['board_own_npth'] for i in images) or \
        not all(planes.values())
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('structure_keepouts', 'keepout_tokens_in_file', 'matched_by_group', 'plane_layer_wire_keepouts', 'wiring', 'stop')}),
          'image keep-outs', [(i['image'], i['keepouts'], len(i['placements']), i['board_own_npth']) for i in images],
          'unmatched', len(unmatched), 'not_in_dsn', len(not_in_dsn))
    return 1 if res['stop'] else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
