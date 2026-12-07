"""K link slot preparation, step B3 (DS-340 addendum 1): slot geometry with full round ends, lengthened where short.

Host python with shapely. Read only, except OUT.json and OUT_DEF_SLOTS.json.
Usage: b3_slots.py EXTRACT.json OUT.json OUT_DEF_SLOTS.json   (repository root)

Inputs: the 62 effective slot rectangles of scripts/stack/studies/k_link_slots/b0-slots.json (link-gate.json with the
run 2e re-sites, panel frame); the K candidate's oracle extract (k_extract.py: outline, courtyards, pads, holes);
design/boards/osc-core.json keep-outs.

Terms (DS-340; values ASSUMED as ruled):
- full round ends, r 0.75 mm on the 1.5 mm width: the slot is a stadium around a straight core;
- the straight part (core length) is at least cable width + 1.0 mm; the cable width of an FH12-Nn link is its tail width
  in link-gate.json, (n - 1) x 0.5 + 1.0 mm (N8 4.5, N14 7.5, N26 13.5, N40 20.5);
- a short slot is lengthened symmetrically about its centre along its long axis;
- web at least 2.0 mm to every other slot and to the board edge; copper (pads) at least 0.2 mm (fabricator capture);
- a lengthened slot under 2.0 mm web, or meeting a part (a courtyard on either face, or a pad within 0.2 mm), returns for
  a ruling;
- JL-K-JL-L05 becomes a notch into the DS-256 cut-out: its far wall keeps the slot's far side and rounds its two inside
  corners with r 0.75 mm; the near side opens onto the cut-out edge x = 98 mm.
Holes (the candidate's set) and keep-outs are reported per slot; the nine keep-out cuts are the listed exceptions of DS-340.
Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[4]
R_END, WIDTH, STRAIGHT_MARGIN, MIN_WEB, COPPER_CL = 0.75, 1.5, 1.0, 2.0, 0.2
NOTCH = 'JL-K-JL-L05'
CUTOUT_EDGE_X = 98.0


def cable_width(size):
    n = int(size.split('-N')[1])
    return (n - 1) * 0.5 + 1.0


def poly(p):
    g = Polygon(p['outer'], p['holes']).buffer(0)
    return g


def main(extract_p, out_p, def_p):
    b0 = json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())
    gate = {l['id']: l for l in json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())['links']}
    ex = json.loads(Path(extract_p).read_text())
    defn = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
    assert len(ex['outline']) == 1 and not ex['outline'][0]['holes'], 'candidate outline must be one loop'
    board = poly(ex['outline'][0])
    edge = board.exterior
    keepouts = [(k['id'], Polygon(k['polygon'])) for k in defn['keepouts']]
    crt = []
    pads = []
    for fp in ex['footprints']:
        for side, ps in fp['courtyard'].items():
            for p in ps:
                crt.append((fp['ref'], side, poly(p)))
        for pd in fp['pads']:
            if pd['poly'] and pd['layers']:
                for p in pd['poly']:
                    pads.append((f"{fp['ref']}.{pd['pad']}", pd['layers'], poly(p)))
    holes = [(h['id'], h['center'], h['diameter_mm']) for h in ex['mounting_holes']]
    slots = []
    for s in b0['slots']:
        x0, y0, x1, y1 = s['slot']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        along_x = (x1 - x0) >= (y1 - y0)
        long_, narrow = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
        assert abs(narrow - WIDTH) < 1e-6, s['link']
        cw = cable_width(s['size'])
        tail = gate[s['link']]['geometry']['K_tail']
        tail_w = (tail[2] - tail[0]) if along_x else (tail[3] - tail[1])
        straight0 = long_ - 2 * R_END
        need = cw + STRAIGHT_MARGIN
        grow = max(0.0, round(need - straight0, 6))
        core_half = (straight0 + grow) / 2
        a = (cx - core_half, cy) if along_x else (cx, cy - core_half)
        b = (cx + core_half, cy) if along_x else (cx, cy + core_half)
        a, b = tuple(round(v, 4) for v in a), tuple(round(v, 4) for v in b)
        stad = LineString([a, b]).buffer(R_END, quad_segs=64)
        kind = 'notch' if s['link'] == NOTCH else 'slot'
        if kind == 'notch':
            assert not along_x and x0 > CUTOUT_EDGE_X and x0 - CUTOUT_EDGE_X < MIN_WEB
            shape = unary_union([stad, box(CUTOUT_EDGE_X, a[1] - R_END, cx, b[1] + R_END)])
        else:
            shape = stad
        slots.append({'link': s['link'], 'joint': s['joint'], 'size': s['size'], 'kind': kind, 'rect_b0': s['slot'],
                      'axis': 'x' if along_x else 'y', 'cable_width_mm': cw, 'link_gate_tail_width_mm': round(tail_w, 4),
                      'tail_width_note': None if abs(tail_w - cw) < 1e-6 else 're-sited in run 2e: link-gate geometry holds the pre-re-site tail; cable width from the size',
                      'straight_before_mm': round(straight0, 4), 'straight_needed_mm': need, 'lengthened_by_mm': grow,
                      'straight_mm': round(2 * core_half, 4), 'length_mm': round(2 * core_half + 2 * R_END, 4), 'width_mm': WIDTH,
                      'core': [list(a), list(b)], '_shape': shape, '_core': LineString([a, b])})
    # checks
    others = [(t['link'], t['_shape']) for t in slots]
    cut_edge = LineString([(CUTOUT_EDGE_X, 8.0), (CUTOUT_EDGE_X, 118.5)])
    for t in slots:
        g = t['_shape']
        webs = sorted((g.distance(o), l) for l, o in others if l != t['link'])
        t['nearest_slot'], t['web_mm'] = webs[0][1], round(webs[0][0], 4)
        if t['kind'] == 'notch':
            far_edges = edge.difference(cut_edge.buffer(1e-6))
            t['edge_mm'] = round(g.distance(far_edges), 4)
            t['opens_onto'] = 'DS-256 cut-out edge x = 98.0 mm, y 8.0 to 118.5'
            t['inside_board'] = board.buffer(1e-6).union(box(CUTOUT_EDGE_X - 1, 8.0, CUTOUT_EDGE_X, 118.5)).contains(g)
        else:
            t['edge_mm'] = round(g.distance(edge), 4)
            t['inside_board'] = board.contains(g)
        t['courtyards'] = sorted({f'{r} ({side})' for r, side, c in crt if c.intersects(g)})
        t['pads_within_0p2'] = sorted({f'{r} ({", ".join(ls)})' for r, ls, p in pads if p.distance(g) < COPPER_CL})
        t['nearest_pad_mm'] = round(min(p.distance(g) for r, ls, p in pads), 4)
        hd = sorted((t['_core'].distance(__import__('shapely.geometry', fromlist=['Point']).Point(c)) - R_END - d / 2, i) for i, c, d in holes)
        t['nearest_hole'], t['hole_web_mm'] = hd[0][1], round(hd[0][0], 4)
        t['keepouts'] = [{'id': k, 'area_mm2': round(g.intersection(p).area, 4)} for k, p in keepouts if g.intersects(p)]
        t['area_mm2'] = round(g.area, 4)
        t['board_area_lost_mm2'] = round(g.intersection(board).area, 4)
        stop = []
        if t['web_mm'] < MIN_WEB - 1e-9:
            stop.append(f"web {t['web_mm']} mm to {t['nearest_slot']}")
        if t['edge_mm'] < MIN_WEB - 1e-9:
            stop.append(f"edge web {t['edge_mm']} mm")
        if t['courtyards']:
            stop.append('meets courtyards ' + ', '.join(t['courtyards']))
        if t['pads_within_0p2']:
            stop.append('copper within 0.2 mm: ' + ', '.join(t['pads_within_0p2']))
        if not t['inside_board']:
            stop.append('not inside the board')
        t['returns_for_ruling'] = stop
        if stop and t['kind'] == 'slot' and t['lengthened_by_mm'] > 0:
            # Information for the ruling, not applied: the same lengthening put wholly at one end.
            (ax, ay), (bx, by) = t['core']
            ux, uy = (1, 0) if t['axis'] == 'x' else (0, 1)
            g_ = t['lengthened_by_mm'] / 2
            alt = {}
            for name, (sa, sb) in (('toward start', (2 * g_, 0)), ('toward end', (0, 2 * g_))):
                c2 = LineString([(ax + ux * (g_ - sa), ay + uy * (g_ - sa)), (bx - ux * (g_ - sb), by - uy * (g_ - sb))])
                g2 = c2.buffer(R_END, quad_segs=64)
                w2 = min(g2.distance(o) for l, o in others if l != t['link'])
                why2 = []
                if w2 < MIN_WEB - 1e-9:
                    why2.append(f'web {round(w2, 4)} mm')
                if g2.distance(edge) < MIN_WEB - 1e-9:
                    why2.append(f'edge web {round(g2.distance(edge), 4)} mm')
                cy_ = sorted({f'{r} ({side})' for r, side, c in crt if c.intersects(g2)})
                pd_ = sorted({r for r, ls, p in pads if p.distance(g2) < COPPER_CL})
                if cy_:
                    why2.append('courtyards ' + ', '.join(cy_))
                if pd_:
                    why2.append('copper ' + ', '.join(pd_))
                alt[name] = why2 or 'clear'
            t['one_sided_lengthening_information'] = alt
    exact = sum(2 * R_END * t['straight_mm'] + math.pi * R_END ** 2 for t in slots if t['kind'] == 'slot')
    ko = {}
    for t in slots:
        for k in t['keepouts']:
            ko[k['id']] = round(ko.get(k['id'], 0) + k['area_mm2'], 4)
    summary = {
        'slots': len(slots), 'notches': sum(t['kind'] == 'notch' for t in slots),
        'lengthened': sum(t['lengthened_by_mm'] > 0 for t in slots), 'lengthened_by_mm': sorted({t['lengthened_by_mm'] for t in slots}),
        'straight_short_before': sum(t['straight_before_mm'] < t['straight_needed_mm'] - 1e-9 for t in slots),
        'min_web_mm': min(t['web_mm'] for t in slots), 'min_edge_mm': min(t['edge_mm'] for t in slots),
        'min_hole_web_mm': min(t['hole_web_mm'] for t in slots), 'holes_under_2p0_web': sum(t['hole_web_mm'] < MIN_WEB for t in slots),
        'nearest_pad_mm': min(t['nearest_pad_mm'] for t in slots),
        'with_courtyard': sum(bool(t['courtyards']) for t in slots), 'with_copper_within_0p2': sum(bool(t['pads_within_0p2']) for t in slots),
        'keepout_cuts': {k: sum(any(x['id'] == k for x in t['keepouts']) for t in slots) for k in ko},
        'keepout_area_lost_mm2': ko,
        'k_area_lost_mm2': round(sum(t['board_area_lost_mm2'] for t in slots), 3),
        'k_area_lost_exact_stadia_mm2': round(exact, 3),
        'k_area_lost_notch_mm2': round(sum(t['board_area_lost_mm2'] for t in slots if t['kind'] == 'notch'), 3),
        'one_sided_clear_information': sum(1 for t in slots if isinstance(t.get('one_sided_lengthening_information'), dict)
                                           and 'clear' in t['one_sided_lengthening_information'].values()),
        'returns_by_reason': {k: sum(any(w.startswith(k) for w in t['returns_for_ruling']) for t in slots)
                              for k in ('web', 'edge web', 'meets courtyards', 'copper within', 'not inside')},
        'returns_for_ruling': [{'link': t['link'], 'why': t['returns_for_ruling']} for t in slots if t['returns_for_ruling']],
    }
    summary['verdict'] = 'RETURNS FOR A RULING' if summary['returns_for_ruling'] else 'PASS'
    rec = {'status': 'UNVALIDATED DRAFT; desk geometry, nothing drawn on a board',
           'rule': __doc__.split('\n\n', 1)[1].strip(),
           'inputs': {'b0': 'scripts/stack/studies/k_link_slots/b0-slots.json', 'link_gate': 'design/stack/geometry/links/link-gate.json',
                      'extract': str(extract_p), 'definition_keepouts': 'design/boards/osc-core.json'},
           'terms': {'end_radius_mm': R_END, 'width_mm': WIDTH, 'straight_over_cable_mm': STRAIGHT_MARGIN, 'min_web_mm': MIN_WEB,
                     'copper_clearance_mm': COPPER_CL, 'status': 'ASSUMED (DS-340)'},
           'candidate_area_mm2': round(board.area, 4), 'summary': summary,
           'slots': [{k: v for k, v in t.items() if not k.startswith('_')} for t in slots]}
    Path(out_p).write_text(json.dumps(rec, indent=1) + '\n')
    exc = {}
    items = []
    for t in slots:
        it = {'id': t['link'], 'kind': t['kind'], 'start': t['core'][0], 'end': t['core'][1], 'width_mm': WIDTH, 'cable_width_mm': t['cable_width_mm']}
        if t['kind'] == 'notch':
            it['open_side'] = '-x'
        if t['keepouts']:
            it['keepout_exceptions'] = [k['id'] for k in t['keepouts']]
        items.append(it)
    Path(def_p).write_text(json.dumps({'end_radius_mm': R_END, 'min_web_mm': MIN_WEB, 'straight_over_cable_mm': STRAIGHT_MARGIN,
                                       'items': items}, indent=1) + '\n')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:4])
