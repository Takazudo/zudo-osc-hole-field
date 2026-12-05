"""JR pilot 7 branch A, DS-333 (brief addendum 1): count the router's new copper inside the neck-down areas, by width
and by clearance to Default-class copper.

Host python (shapely). New copper = tracks and vias of the imported board's dump whose UUID is not in the common start's
dump. A new track counts when its copper (segment buffered by half its width) intersects a neck-down area polygon on its
own layer; a new via counts when its disc intersects an area on any of the area's layers. Clearance = the smallest
edge-to-edge distance from that item to copper of another net in the Default net class on a shared layer (tracks, vias,
pads of the imported board; vias span every copper layer, a through pad spans every layer). Net classes from the
project's netclass_patterns (unmatched nets are Default). Buckets: width in mm; clearance < 0.15, 0.15 to < 0.20,
>= 0.20 mm.
Usage: a_neckcopper.py IMPORT_DUMP.json COMMON_DUMP.json BOARD.kicad_pcb PROJECT.kicad_pro OUT.json
Unvalidated draft tooling.
"""
import json
import sys
from collections import Counter
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from a_dsnfilter import neckdown_areas  # noqa: E402

NM = 1e-6


def main(imp_p, com_p, board_p, pro_p, out_p):
    imp = json.loads(Path(imp_p).read_text())
    com = json.loads(Path(com_p).read_text())
    pro = json.loads(Path(pro_p).read_text())
    pat = {x['pattern']: x['netclass'] for x in pro['net_settings'].get('netclass_patterns') or []}
    cls = lambda n: pat.get(n, 'Default')  # noqa: E731
    old = {t['uuid'] for t in com['tracks']} | {v['uuid'] for v in com['vias']}
    all_layers = imp['layers']
    areas = [(l, Polygon(a['points']), a['uuid']) for a in neckdown_areas(board_p) for l in a['layers']]
    items = []   # (geom, net, layers, kind, uuid, width_mm)
    for t in imp['tracks']:
        g = LineString([(t['a'][0] * NM, t['a'][1] * NM), (t['b'][0] * NM, t['b'][1] * NM)]).buffer(t['width'] * NM / 2)
        items.append((g, t['net'], {t['layer']}, 'track', t['uuid'], round(t['width'] * NM, 4)))
    for v in imp['vias']:
        g = Point(v['xy'][0] * NM, v['xy'][1] * NM).buffer(v['diameter'] * NM / 2)
        items.append((g, v['net'], set(all_layers), 'via', v['uuid'], round(v['diameter'] * NM, 4)))
    for p in imp['pads']:
        g = Polygon([(x * NM, y * NM) for x, y in p['poly']]) if p.get('poly') else Point(p['xy'][0] * NM, p['xy'][1] * NM)
        lys = set(all_layers) if p.get('drill') else set(p['layers'])
        items.append((g, p['net'], lys, 'pad', p['uuid'], None))
    default = [it for it in items if cls(it[1]) == 'Default']
    tree = STRtree([it[0] for it in default])
    rows = []
    for g, net, lys, kind, uid, w in items:
        if kind == 'pad' or uid in old:
            continue
        hit = [a for a in areas if a[0] in lys and g.intersects(a[1])]
        if not hit:
            continue
        best, other = None, None
        for i in tree.query(g.buffer(1.0)):
            o = default[i]
            if o[1] == net or not (o[2] & lys) or o[4] == uid:
                continue
            d = g.distance(o[0])
            if best is None or d < best:
                best, other = d, o
        rows.append({'kind': kind, 'uuid': uid, 'net': net, 'net_class': cls(net), 'size_mm': w, 'layers': sorted(lys & {a[0] for a in hit}),
                     'area_uuids': sorted({a[2] for a in hit}),
                     'clearance_to_default_mm': None if best is None else round(best, 4),
                     'nearest': None if other is None else {'kind': other[3], 'net': other[1]}})
    bucket = lambda c: 'none within 1 mm' if c is None else ('< 0.15' if c < 0.15 - 1e-9 else ('0.15 to < 0.20' if c < 0.20 - 1e-9 else '>= 0.20'))  # noqa: E731
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('\nUsage')[0].strip(),
           'new_items_total': sum(1 for it in items if it[3] != 'pad' and it[4] not in old),
           'new_items_in_neckdown_areas': len(rows),
           'tracks_by_width_mm': dict(sorted(Counter(str(r['size_mm']) for r in rows if r['kind'] == 'track').items())),
           'vias_by_diameter_mm': dict(sorted(Counter(str(r['size_mm']) for r in rows if r['kind'] == 'via').items())),
           'by_clearance_to_default_mm': dict(sorted(Counter(bucket(r['clearance_to_default_mm']) for r in rows).items())),
           'items': rows}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({k: out[k] for k in ('new_items_total', 'new_items_in_neckdown_areas', 'tracks_by_width_mm', 'vias_by_diameter_mm', 'by_clearance_to_default_mm')}))


if __name__ == '__main__':
    main(*sys.argv[1:6])
