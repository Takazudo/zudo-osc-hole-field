"""K link slot preparation, step S2 (DS-345 addendum 3): the B3 census rerun on the recorded rectangles with corner fillets.

Host python with shapely. Read only, except OUT.json and OUT_DEF_SLOTS.json.
Usage: s2_slots.py EXTRACT.json OUT.json OUT_DEF_SLOTS.json   (repository root)

Inputs: the 62 recorded slot rectangles of scripts/stack/studies/k_link_slots/b0-slots.json (link-gate.json with the run 2e
re-sites, panel frame; cable width + 1.0 mm long, 1.5 mm wide) and their K connector boxes; the K candidate's oracle extract
(k_extract.py: outline, courtyards, pads, holes); design/boards/osc-core.json keep-outs.

Terms (DS-345; values ASSUMED as ruled):
- no lengthening (the DS-340 term is withdrawn): each slot is its recorded rectangle with four corner fillets r 0.5 mm
  inside it;
- recorded length at least cable width + 1.0 mm; end flat (width - 2 r) at least the upper-tolerance cable thickness
  + 0.1 mm (DS-347; DS-345 had nominal + 0.2 mm), with the cable end thickness 0.3 +/- 0.05 mm of the FH12 owner bundle (fact-fh12-*-ffc, verdict UNSOURCED); the cable width
  (n + 1) x 0.5 mm is the link-gate tail width (the bundle gives no FFC width);
- web at least 2.0 mm to every other slot, to the board edge and to every hole; JL-K-JL-L05 is a notch into the DS-256
  cut-out (its open half reaches the edge x = 98 mm; its far corners keep r 0.5 mm);
- fixed items: the outline, holes, other slots and every K link connector box (b0); a slot meeting one returns for a
  ruling. Every candidate part is movable (none is in placements.lock): a courtyard met, a pad within the 0.5 mm board
  copper-to-edge rule, or a courtyard or pad inside the slot grown by 0.5 mm (the step 5 placer keep-out, gate G3) is
  listed for the placer;
- the nine keep-out cuts are listed exceptions (DS-340, DS-345).
Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[4]
R, WIDTH, LEN_MARGIN, MIN_WEB, EDGE_RULE, GROW = 0.5, 1.5, 1.0, 2.0, 0.5, 0.5
THICK, THICK_TOL, FLAT_MARGIN = 0.3, 0.05, 0.1
NOTCH = 'JL-K-JL-L05'
CUTOUT_EDGE_X = 98.0


def cable_width(size):
    n = int(size.split('-N')[1])
    return (n - 1) * 0.5 + 1.0


def poly(p):
    return Polygon(p['outer'], p['holes']).buffer(0)


def main(extract_p, out_p, def_p):
    b0 = json.loads((ROOT / 'scripts/stack/studies/k_link_slots/b0-slots.json').read_text())
    ex = json.loads(Path(extract_p).read_text())
    defn = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
    assert len(ex['outline']) == 1 and not ex['outline'][0]['holes'], 'candidate outline must be one loop'
    board = poly(ex['outline'][0])
    edge = board.exterior
    keepouts = [(k['id'], Polygon(k['polygon'])) for k in defn['keepouts']]
    crt, pads = [], []
    for fp in ex['footprints']:
        for side, ps in fp['courtyard'].items():
            for p in ps:
                crt.append((fp['ref'], side, poly(p)))
        for pd in fp['pads']:
            if pd['poly'] and pd['layers']:
                for p in pd['poly']:
                    pads.append((f"{fp['ref']}.{pd['pad']}", pd['layers'], poly(p)))
    holes = [(h['id'], Point(h['center']).buffer(h['diameter_mm'] / 2, quad_segs=64)) for h in ex['mounting_holes']]
    conns = [(s['link'], box(*s['K_connector'])) for s in b0['slots']]
    slots = []
    for s in b0['slots']:
        x0, y0, x1, y1 = s['slot']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        along_x = (x1 - x0) >= (y1 - y0)
        long_, narrow = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
        assert abs(narrow - WIDTH) < 1e-6, s['link']
        cw = cable_width(s['size'])
        shape = box(x0 + R, y0 + R, x1 - R, y1 - R).buffer(R, quad_segs=64)
        kind = 'notch' if s['link'] == NOTCH else 'slot'
        if kind == 'notch':
            assert not along_x and x0 > CUTOUT_EDGE_X and x0 - CUTOUT_EDGE_X < MIN_WEB
            shape = unary_union([shape, box(CUTOUT_EDGE_X, y0, cx, y1)])
        a = (cx - long_ / 2, cy) if along_x else (cx, cy - long_ / 2)
        b = (cx + long_ / 2, cy) if along_x else (cx, cy + long_ / 2)
        slots.append({'link': s['link'], 'joint': s['joint'], 'size': s['size'], 'kind': kind, 'rect': s['slot'],
                      'axis': 'x' if along_x else 'y', 'cable_width_mm': cw, 'length_mm': round(long_, 4),
                      'length_needed_mm': cw + LEN_MARGIN, 'width_mm': WIDTH, 'end_flat_mm': round(WIDTH - 2 * R, 4),
                      'centre_line': [[round(v, 4) for v in a], [round(v, 4) for v in b]], '_shape': shape})
    others = [(t['link'], t['_shape']) for t in slots]
    cut_edge = Polygon([(CUTOUT_EDGE_X - 1e-6, 8.0), (CUTOUT_EDGE_X + 1e-6, 8.0), (CUTOUT_EDGE_X + 1e-6, 118.5), (CUTOUT_EDGE_X - 1e-6, 118.5)])
    for t in slots:
        g = t['_shape']
        grown = g.buffer(GROW, quad_segs=64)
        webs = sorted((g.distance(o), l) for l, o in others if l != t['link'])
        t['nearest_slot'], t['web_mm'] = webs[0][1], round(webs[0][0], 4)
        if t['kind'] == 'notch':
            t['edge_mm'] = round(g.distance(edge.difference(cut_edge)), 4)
            t['opens_onto'] = 'DS-256 cut-out edge x = 98.0 mm, y 8.0 to 118.5'
            t['inside_board'] = board.buffer(1e-6).union(box(CUTOUT_EDGE_X - 1, 8.0, CUTOUT_EDGE_X, 118.5)).contains(g)
        else:
            t['edge_mm'] = round(g.distance(edge), 4)
            t['inside_board'] = board.contains(g)
        hd = sorted((g.distance(h), i) for i, h in holes)
        t['nearest_hole'], t['hole_web_mm'] = hd[0][1], round(hd[0][0], 4)
        cd = sorted((g.distance(c), l) for l, c in conns)
        t['own_connector_mm'] = round(next(d for d, l in cd if l == t['link']), 4)
        t['connectors_met'] = [l for d, l in cd if d <= 1e-9]
        t['nearest_other_connector'] = next(({'link': l, 'mm': round(d, 4)} for d, l in cd if l != t['link']), None)
        t['courtyards'] = sorted({f'{r} ({side})' for r, side, c in crt if c.intersects(g)})
        t['pads_within_0p5'] = sorted({f'{r} ({", ".join(ls)}) {round(p.distance(g), 4)}' for r, ls, p in pads if p.distance(g) < EDGE_RULE - 1e-9})
        t['nearest_pad_mm'] = round(min(p.distance(g) for r, ls, p in pads), 4)
        t['placer_keepout_courtyards'] = sorted({f'{r} ({side})' for r, side, c in crt if c.intersects(grown)})
        t['placer_keepout_pads'] = sorted({r for r, ls, p in pads if p.intersects(grown)})
        t['keepouts'] = [{'id': k, 'area_mm2': round(g.intersection(p).area, 4)} for k, p in keepouts if g.intersects(p)]
        t['area_mm2'] = round(g.area, 4)
        t['board_area_lost_mm2'] = round(g.intersection(board).area, 4)
        fixed, movable = [], []
        if t['web_mm'] < MIN_WEB - 1e-9:
            fixed.append(f"web {t['web_mm']} mm to slot {t['nearest_slot']}")
        if t['edge_mm'] < MIN_WEB - 1e-9:
            fixed.append(f"edge web {t['edge_mm']} mm")
        if t['hole_web_mm'] < MIN_WEB - 1e-9:
            fixed.append(f"web {t['hole_web_mm']} mm to hole {t['nearest_hole']}")
        if t['connectors_met']:
            fixed.append('meets K connector ' + ', '.join(t['connectors_met']))
        if not t['inside_board']:
            fixed.append('not inside the board')
        if t['length_mm'] < t['length_needed_mm'] - 1e-9:
            fixed.append(f"length {t['length_mm']} mm under {t['length_needed_mm']} mm")
        if t['courtyards']:
            movable.append('meets courtyards ' + ', '.join(t['courtyards']))
        if t['pads_within_0p5']:
            movable.append('pads within 0.5 mm: ' + ', '.join(t['pads_within_0p5']))
        t['returns_for_ruling'] = fixed
        t['for_placer'] = movable
        t['for_placer_g3'] = sorted(set(r.split(' ')[0] for r in t['placer_keepout_courtyards']) | {p.split('.')[0] for p in t['placer_keepout_pads']})
    ko = {}
    for t in slots:
        for k in t['keepouts']:
            ko[k['id']] = round(ko.get(k['id'], 0) + k['area_mm2'], 4)
    flat = WIDTH - 2 * R
    summary = {
        'slots': len(slots) - sum(t['kind'] == 'notch' for t in slots), 'notches': sum(t['kind'] == 'notch' for t in slots),
        'lengthened': 0,
        'length_short': sum(t['length_mm'] < t['length_needed_mm'] - 1e-9 for t in slots),
        'end_flat_mm': flat, 'end_flat_needed_mm': round(THICK + THICK_TOL + FLAT_MARGIN, 4),
        'min_web_mm': min(t['web_mm'] for t in slots), 'min_edge_mm': min(t['edge_mm'] for t in slots),
        'min_hole_web_mm': min(t['hole_web_mm'] for t in slots), 'min_own_connector_mm': min(t['own_connector_mm'] for t in slots),
        'connectors_met': sum(bool(t['connectors_met']) for t in slots),
        'nearest_pad_mm': min(t['nearest_pad_mm'] for t in slots),
        'with_courtyard': sum(bool(t['courtyards']) for t in slots),
        'with_pad_within_0p5': sum(bool(t['pads_within_0p5']) for t in slots),
        'placer_g3_slots': sum(bool(t['for_placer_g3']) for t in slots),
        'placer_g3_parts': sorted({r for t in slots for r in t['for_placer_g3']}),
        'keepout_cuts': {k: sum(any(x['id'] == k for x in t['keepouts']) for t in slots) for k in ko},
        'keepout_area_lost_mm2': ko,
        'k_area_lost_mm2': round(sum(t['board_area_lost_mm2'] for t in slots), 3),
        'k_area_lost_notch_mm2': round(sum(t['board_area_lost_mm2'] for t in slots if t['kind'] == 'notch'), 3),
        'returns_for_ruling': [{'link': t['link'], 'why': t['returns_for_ruling']} for t in slots if t['returns_for_ruling']],
        'for_placer': [{'link': t['link'], 'why': t['for_placer']} for t in slots if t['for_placer']],
    }
    rec = {'status': 'UNVALIDATED DRAFT; desk geometry, nothing drawn on a board',
           'rule': __doc__.split('\n\n', 1)[1].strip(),
           'inputs': {'b0': 'scripts/stack/studies/k_link_slots/b0-slots.json', 'link_gate': 'design/stack/geometry/links/link-gate.json',
                      'extract': str(extract_p), 'definition_keepouts': 'design/boards/osc-core.json',
                      'cable_thickness': '.claude/skills/component-hirose-fh12-0-5sh/facts.json fact-fh12-*-ffc (0.3 +/- 0.05 mm, UNSOURCED)'},
           'terms': {'fillet_radius_mm': R, 'width_mm': WIDTH, 'length_over_cable_mm': LEN_MARGIN, 'cable_thickness_mm': THICK,
                     'cable_thickness_tolerance_mm': THICK_TOL, 'end_flat_over_thickness_mm': FLAT_MARGIN, 'min_web_mm': MIN_WEB, 'copper_edge_rule_mm': EDGE_RULE,
                     'placer_keepout_growth_mm': GROW, 'status': 'ASSUMED (DS-345, DS-347)'},
           'candidate_area_mm2': round(board.area, 4), 'summary': summary,
           'slots': [{k: v for k, v in t.items() if not k.startswith('_')} for t in slots]}
    Path(out_p).write_text(json.dumps(rec, indent=1) + '\n')
    items = []
    for t in slots:
        it = {'id': t['link'], 'kind': t['kind'], 'start': t['centre_line'][0], 'end': t['centre_line'][1], 'width_mm': WIDTH,
              'cable_width_mm': t['cable_width_mm']}
        if t['kind'] == 'notch':
            it['open_side'] = '-x'
        if t['keepouts']:
            it['keepout_exceptions'] = [k['id'] for k in t['keepouts']]
        items.append(it)
    Path(def_p).write_text(json.dumps({'form': 'corner_fillet', 'end_radius_mm': R, 'min_web_mm': MIN_WEB,
                                       'straight_over_cable_mm': LEN_MARGIN, 'cable_thickness_mm': THICK,
                                       'cable_thickness_tolerance_mm': THICK_TOL,
                                       'end_flat_over_thickness_mm': FLAT_MARGIN, 'items': items}, indent=1) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('placer_g3_parts',)}, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:4])
