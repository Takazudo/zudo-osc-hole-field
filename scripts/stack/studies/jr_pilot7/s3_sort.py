"""JR pilot 6 stage 3 (brief Revision 1, DS-317; as pilots 4 and 5): the sort of every open edge, and copper use per 5 mm cell. Host python
with shapely.

Usage: s3_sort.py ROUTE_DIR STAGE0.json OUT_OPEN_EDGES.json OUT_PICTURE.svgz OUT_COPPER_USE.json [STAGE3_NAME]
(JR pilot 6: STAGE3_NAME is stage3-after9 for the board after class 9 or stage3 for the final board; default stage3.)
Open edges are those of the complete native ratsnest after a refill (ROUTE_DIR/stage3/edges.json); the clusters at their
ends come from stage3/ends.json. Each edge is sorted by its ends (brief):
- "no via site": at least one end is an SMD pin with no track and no via (its cluster is SMD pads only);
- "no channel": both ends are fanned or routed, and the router found no path for that net: the latest of classes 9,
  8, 8a (6L), 7 and 3 that attempted the net gave a failed connection with cause no channel, no layer, rule or budget. The
  attribution is per net, not per edge: a failure on another edge of the same net counts, and an edge carries every
  such cause of its net (so cause totals can exceed the edge count);
- "other", with the cause.
Region: the net's instance (stage 0 item 4 net membership), else the instance of the first end that is a pad on a
footprint of one instance, else "no region". Cell: the 5 mm cell, counted from the board outline's lower-left
corner (minimum x, minimum y), that holds the edge's midpoint. Copper use per signal layer (F.Cu, In2.Cu, In3.Cu,
B.Cu) and 5 mm cell: the area of the union of track shapes (round ends) and via disks on that layer within the cell
over the cell's area inside the outline's bounding box. Unvalidated draft tooling.
"""
import gzip
import json
import math
import os
import re
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

CELL = 5.0
CHANNEL = ('no channel', 'no layer', 'rule', 'budget')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stack as S  # noqa: E402
SIGNAL_LAYERS = tuple(S.SIGNAL_LAYERS)
CLASS_FILES = (('9', 'rec-9-rest.json'), ('8', 'rec-8-dist.json'), ('8a', 'rec-8a-m12.json'), ('7', 'rec-7-link.json'), ('3', 'rec-3-m2.json'))
SHEET = re.compile(r'_([A-Za-z0-9]+)_JR(-p\d+)?\.kicad_sch$')
COLOURS = {'no via site': '#c0392b', 'no channel': '#2471a3', 'other': '#7d3c98'}


def failures(obj, out):
    """Every dict in a class record with a net and a failed result: (net, cause)."""
    if isinstance(obj, dict):
        if isinstance(obj.get('net'), str) and obj.get('ok') is False:
            out.append((obj['net'], obj.get('cause') or obj.get('reason') or 'no cause recorded'))
        for v in obj.values():
            failures(v, out)
    elif isinstance(obj, list):
        for v in obj:
            failures(v, out)
    return out


def attempted(obj, out):
    if isinstance(obj, dict):
        if isinstance(obj.get('net'), str) and 'ok' in obj:
            out.add(obj['net'])
        for v in obj.values():
            attempted(v, out)
    elif isinstance(obj, list):
        for v in obj:
            attempted(v, out)
    return out


def main(route_dir, st0_p, out_p, pic_p, use_p, s3name='stage3'):
    d = Path(route_dir)
    s2, s3 = d / 'stage2', d / s3name
    st0 = json.loads(Path(st0_p).read_text())
    edges = json.loads((s3 / 'edges.json').read_text())
    ends = json.loads((s3 / 'ends.json').read_text())['nets']
    dump = json.loads((s3 / 'dump.json').read_text())
    block_of = st0['item4_regions']['net_block']
    insts = [r['instance'] for r in st0['item4_regions']['instances_in_file_order']]
    fp_inst = {}
    for ref, sheet in st0['footprint_sheets'].items():
        m = SHEET.search(sheet or '')
        if m:
            fp_inst[ref] = m.group(1)
    xs = [c for e in dump['edges'] for c in (e[0], e[2])]
    ys = [c for e in dump['edges'] for c in (e[1], e[3])]
    x0, y0, x1, y1 = min(xs) / 1e6, min(ys) / 1e6, max(xs) / 1e6, max(ys) / 1e6
    # failed causes per net from the latest class that attempted it
    recs = {c: json.loads((s2 / f).read_text()) for c, f in CLASS_FILES if (s2 / f).exists()}
    fan = json.loads((s2 / 'rec-6-fanout.json').read_text()) if (s2 / 'rec-6-fanout.json').exists() else {'pins': []}
    fan_pin = {x['pin']: x for x in fan['pins'] if 'pin' in x}
    # JR pilot 7 branch B: JR7_EXTRA_RECS ("label:path,...", latest first) are class records attempted after pilot 6's and
    # take precedence; JR7_FANOUT_EXTRA is a later fan-out record whose handled (not skipped) pins replace pilot 6's rows
    order = [c for c, _ in CLASS_FILES]
    for item in reversed([x for x in os.environ.get('JR7_EXTRA_RECS', '').split(',') if x]):
        lab, pth = item.split(':', 1)
        recs[lab] = json.loads(Path(pth).read_text())
        order.insert(0, lab)
    if os.environ.get('JR7_FANOUT_EXTRA'):
        fan_pin.update({x['pin']: x for x in json.loads(Path(os.environ['JR7_FANOUT_EXTRA']).read_text())['pins'] if 'pin' in x and 'skipped' not in x})
    latest = {}
    for c in order:
        if c not in recs:
            continue
        att = attempted(recs[c], set())
        fails = failures(recs[c], [])
        for n in att:
            if n not in latest:
                latest[n] = (c, sorted({cause for nn, cause in fails if nn == n}, key=str))

    def cluster_of(net, end):
        key = [end['xy'][0], end['xy'][1], end['kind'], end['item']]
        for cl in ends.get(net, []):
            if key in cl['anchors']:
                return cl
        raise SystemExit(f'end not in any cluster: {net} {end}')

    out = []
    for e in edges['edges']:
        net = e['net']
        bare = []
        for end in (e['a'], e['b']):
            cl = cluster_of(net, end)
            if end['item'] not in ('track', 'via') and end['kind'] in ('F', 'B') and cl['tracks'] == 0 and cl['vias'] == 0 \
                    and all(p['smd'] for p in cl['pads']):
                fp = fan_pin.get(end['item'])
                bare.append({'pin': end['item'], 'fanout': ({'sited': fp.get('sited'), 'reason': fp.get('reason'), 'reach_mm': fp.get('reach_mm'),
                                                              'skipped': fp.get('skipped')} if fp else 'not in the fan-out set')})
        cls, causes = latest.get(net, (None, []))
        if bare:
            sort, cause = 'no via site', [b['pin'] for b in bare]
        elif causes and all(c in CHANNEL for c in causes):
            sort, cause = 'no channel', causes
        elif any(c in CHANNEL for c in causes):
            sort, cause = 'no channel', causes
        else:
            sort = 'other'
            cause = causes or ([f'class {cls} completed every connection it was given on this net; the edge is open after the refill'] if cls
                               else ['no router class attempted this net'])
        region = block_of.get(net)
        if not region:
            for end in (e['a'], e['b']):
                if end['item'] not in ('track', 'via'):
                    region = fp_inst.get(end['item'].split('.')[0])
                    if region:
                        break
        mx, my = (e['a']['xy'][0] + e['b']['xy'][0]) / 2, (e['a']['xy'][1] + e['b']['xy'][1]) / 2
        cx, cy = int((mx - x0) // CELL), int((my - y0) // CELL)
        out.append({'net': net, 'a': e['a'], 'b': e['b'], 'length_mm': e['length_mm'], 'sort': sort, 'cause': cause,
                    'latest_class': cls, 'bare_pins': bare, 'region': region or 'no region', 'cell': [cx, cy],
                    'cell_mm': [round(x0 + cx * CELL, 3), round(y0 + cy * CELL, 3), round(x0 + (cx + 1) * CELL, 3), round(y0 + (cy + 1) * CELL, 3)]})
    sorts = ('no via site', 'no channel', 'other')
    count = lambda xs: {s: sum(x['sort'] == s for x in xs) for s in sorts}
    by_region = [{'region': r, 'open_edges': sum(x['region'] == r for x in out), **count([x for x in out if x['region'] == r])}
                 for r in insts + ['no region']]
    cells = {}
    for x in out:
        cells.setdefault(tuple(x['cell']), []).append(x)
    by_cell = sorted(({'cell': list(c), 'cell_mm': v[0]['cell_mm'], 'open_edges': len(v), **count(v)} for c, v in cells.items()),
                     key=lambda r: (-r['open_edges'], r['cell']))
    sub_other = {}
    for x in out:
        if x['sort'] != 'no via site':
            for c in x['cause']:
                sub_other.setdefault(x['sort'], {}).setdefault(c, 0)
                sub_other[x['sort']][c] += 1
    no_site_reasons = {}
    for x in out:
        for b in x['bare_pins']:
            r = b['fanout']['reason'] if isinstance(b['fanout'], dict) else b['fanout']
            r = r or (b['fanout'].get('skipped') if isinstance(b['fanout'], dict) else None) or 'sited, then still bare'
            no_site_reasons[r] = no_site_reasons.get(r, 0) + 1
    res = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'board_sha256': edges['board_sha256'], 'basis': 'complete native ratsnest after an in-memory refill (s0_edges.py refill)',
           'open_edges': len(out), 'open_nets': len({x['net'] for x in out}), 'sort_counts': count(out),
           'causes_by_sort': {k: dict(sorted(v.items(), key=lambda kv: (-kv[1], str(kv[0])))) for k, v in sorted(sub_other.items())},
           'edges_with_more_than_one_cause': sum(1 for x in out if x['sort'] != 'no via site' and len(x['cause']) > 1),
           'cause_attribution': 'per net: the failed causes of the latest router class that attempted the edge\'s net',
           'no_via_site_pins_by_fanout_reason': dict(sorted(no_site_reasons.items(), key=lambda kv: (-kv[1], str(kv[0])))),
           'by_region': by_region, 'cell_mm': CELL, 'origin_mm': [round(x0, 3), round(y0, 3)], 'by_cell': by_cell, 'edges': out}
    head = json.dumps({k: v for k, v in res.items() if k != 'edges'}, indent=1)
    body = ',\n'.join(json.dumps(x, separators=(',', ':')) for x in out)
    Path(out_p).write_text(head[:-2] + ',\n "edges": [\n' + body + '\n ]\n}\n')
    json.loads(Path(out_p).read_text())
    picture(dump, out, by_cell, (x0, y0, x1, y1), pic_p, s3name)
    copper_use(dump, (x0, y0, x1, y1), use_p, edges['board_sha256'])
    print(json.dumps({'open_edges': len(out), 'sort': count(out), 'worst_regions': sorted(by_region, key=lambda r: -r['open_edges'])[:3],
                      'worst_cells': by_cell[:3]}))


def picture(dump, out, by_cell, bb, pic_p, s3name):
    x0, y0, x1, y1 = bb
    s = 6.0
    W, H = (x1 - x0) * s, (y1 - y0) * s
    X = lambda v: round((v - x0) * s, 2)
    Y = lambda v: round((v - y0) * s, 2)
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 260:.0f}" height="{H + 20:.0f}" viewBox="-10 -10 {W + 260:.0f} {H + 20:.0f}" '
         'font-family="sans-serif" font-size="11">', f'<rect x="-10" y="-10" width="{W + 270:.0f}" height="{H + 30:.0f}" fill="#ffffff"/>']
    mx = max((c['open_edges'] for c in by_cell), default=1)
    for c in by_cell:
        a = c['cell_mm']
        p.append(f'<rect x="{X(a[0])}" y="{Y(a[1])}" width="{CELL * s}" height="{CELL * s}" fill="#f5b041" fill-opacity="{0.08 + 0.5 * c["open_edges"] / mx:.3f}"/>')
    for e in dump['edges']:
        p.append(f'<line x1="{X(e[0] / 1e6)}" y1="{Y(e[1] / 1e6)}" x2="{X(e[2] / 1e6)}" y2="{Y(e[3] / 1e6)}" stroke="#000" stroke-width="1.2"/>')
    for x in out:
        col = COLOURS[x['sort']]
        p.append(f'<line x1="{X(x["a"]["xy"][0])}" y1="{Y(x["a"]["xy"][1])}" x2="{X(x["b"]["xy"][0])}" y2="{Y(x["b"]["xy"][1])}" '
                 f'stroke="{col}" stroke-width="1.6"/>')
        for b in x['bare_pins']:
            end = x['a'] if x['a']['item'] == b['pin'] else x['b']
            p.append(f'<circle cx="{X(end["xy"][0])}" cy="{Y(end["xy"][1])}" r="2.6" fill="none" stroke="{col}" stroke-width="1"/>')
    ly = 10
    for k, col in COLOURS.items():
        n = sum(x['sort'] == k for x in out)
        p.append(f'<line x1="{W + 20:.0f}" y1="{ly}" x2="{W + 45:.0f}" y2="{ly}" stroke="{col}" stroke-width="3"/>'
                 f'<text x="{W + 50:.0f}" y="{ly + 4}">{k}: {n}</text>')
        ly += 18
    p.append(f'<text x="{W + 20:.0f}" y="{ly + 4}">shading: open edges per 5 mm cell</text>')
    p.append(f'<text x="{W + 20:.0f}" y="{ly + 22}">(darkest {mx}); circles: bare SMD pins</text>')
    p.append(f'<text x="{W + 20:.0f}" y="{ly + 40}">JR pilot 6b ({s3name}), top view; unvalidated draft</text>')
    p.append('</svg>')
    Path(pic_p).write_bytes(gzip.compress(('\n'.join(p) + '\n').encode(), 9, mtime=0))


def copper_use(dump, bb, use_p, sha):
    x0, y0, x1, y1 = bb
    nx, ny = math.ceil((x1 - x0) / CELL), math.ceil((y1 - y0) / CELL)
    via_g = [Point(v['xy'][0] / 1e6, v['xy'][1] / 1e6).buffer(v['diameter'] / 2e6, 16) for v in dump['vias']]
    res = {'status': 'UNVALIDATED DRAFT', 'board_sha256': sha, 'cell_mm': CELL, 'origin_mm': [round(x0, 3), round(y0, 3)],
           'cells_x': nx, 'cells_y': ny, 'rule': 'track shapes (round ends) and via disks on the layer, unioned, within the cell, over the '
                                                   'cell area; cells of the outline bounding box', 'layers': {}}
    for L in SIGNAL_LAYERS:
        geo = [LineString([(t['a'][0] / 1e6, t['a'][1] / 1e6), (t['b'][0] / 1e6, t['b'][1] / 1e6)]).buffer(t['width'] / 2e6, 8)
               if t['a'] != t['b'] else Point(t['a'][0] / 1e6, t['a'][1] / 1e6).buffer(t['width'] / 2e6, 8)
               for t in dump['tracks'] if t['layer'] == L] + via_g
        tree = STRtree(geo)
        rows = []
        for j in range(ny):
            row = []
            for i in range(nx):
                c = box(x0 + i * CELL, y0 + j * CELL, x0 + (i + 1) * CELL, y0 + (j + 1) * CELL)
                hit = [geo[k] for k in tree.query(c)]
                a = unary_union(hit).intersection(c).area if hit else 0.0
                row.append(round(a / c.area, 4))
            rows.append(row)
        flat = sorted(((rows[j][i], i, j) for j in range(ny) for i in range(nx)), reverse=True)
        res['layers'][L] = {'max': flat[0][0], 'mean': round(sum(v for v, _, _ in flat) / len(flat), 4),
                            'cells_over_0_30': sum(v > 0.3 for v, _, _ in flat), 'top_cells': [{'cell': [i, j], 'use': v} for v, i, j in flat[:10]],
                            'grid': rows}
    Path(use_p).write_text(json.dumps(res, separators=(',', ':')) + '\n')
    print(json.dumps({L: {k: v for k, v in res['layers'][L].items() if k in ('max', 'mean', 'cells_over_0_30')} for L in SIGNAL_LAYERS}))


if __name__ == '__main__':
    main(*sys.argv[1:7])
