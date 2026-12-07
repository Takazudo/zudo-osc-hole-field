"""K link slot preparation, step S1 (DS-345 addendum 3): checks of the corner-fillet slot form.

Host python with shapely (reference geometry only). Read only. Usage: s1_form_check.py S2_SCRATCH_OSC_CORE.json B5_OSC_CORE.json
(repository root). Exit 1 on any failed expectation. Unvalidated draft tooling.

- Drawn loops (slot_segments, edge_segments with a notch) are closed, and their areas equal the shapely rounded
  rectangle (inner rectangle inset by r, buffered by r) and the exact formula.
- Point, slot-to-slot and edge distances equal shapely.
- The S2 scratch definition gives 0 findings (end flat 0.5 mm against upper-tolerance thickness 0.35 + 0.1 mm, DS-347);
  a cable thickness of 0.36 mm (need 0.51 mm) gives one end-flat finding per item, and 0.35 mm none; a slot shortened by 0.1 mm gives a length finding; a full-round definition carrying the fillet keys,
  an unknown form, and a filleted width under 2 r are refused.
- The B5 full-round scratch definition still gives its two edge-web findings.
"""
import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from shapely.geometry import Point, Polygon, box  # noqa: E402

from scripts.pcbgen import geometry as g  # noqa: E402
from scripts.pcbgen.definition import slot_findings, validate_slots  # noqa: E402

FAIL = []


def expect(cond, what):
    print(('ok   ' if cond else 'FAIL ') + what)
    if not cond:
        FAIL.append(what)


def loop_polygon(segs, n=256):
    pts = []
    for s in segs:
        if s[0] == 'line':
            pts.append(s[1])
            continue
        (ax, ay), (bx, by), (cx, cy) = s[1:]
        d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
        uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        t0, tm, t1 = (math.atan2(y - uy, x - ux) for x, y in ((ax, ay), (bx, by), (cx, cy)))
        sweep = (t1 - t0) % (2 * math.pi)
        if (tm - t0) % (2 * math.pi) > sweep:
            sweep -= 2 * math.pi
        pts += [(ux + r * math.cos(t0 + sweep * k / n), uy + r * math.sin(t0 + sweep * k / n)) for k in range(n)]
    return Polygon(pts)


def closed(segs):
    return all(math.dist(x[-1], y[1]) < 1e-9 for x, y in zip(segs, segs[1:] + segs[:1]))


def main(s2_p, b5_p):
    r = 0.5
    for item in ({'id': 'y', 'kind': 'slot', 'start': [10, 5], 'end': [10, 11], 'width_mm': 1.5},
                 {'id': 'x', 'kind': 'slot', 'start': [20, 7], 'end': [41.5, 7], 'width_mm': 1.5}):
        segs = g.slot_segments(item, r, 'corner_fillet')
        (x0, y0), (x1, y1) = item['start'], item['end']
        w = item['width_mm'] / 2
        rect = box(min(x0, x1) - (w if x0 == x1 else 0), min(y0, y1) - (w if y0 == y1 else 0),
                   max(x0, x1) + (w if x0 == x1 else 0), max(y0, y1) + (w if y0 == y1 else 0))
        ref = box(*(v + d for v, d in zip(rect.bounds, (r, r, -r, -r)))).buffer(r, quad_segs=256)
        poly = loop_polygon(segs)
        exact = rect.area - (4 - math.pi) * r * r
        expect(closed(segs) and len(segs) == 8, f'{item["id"]}: fillet loop closed, 4 lines and 4 arcs')
        expect(abs(poly.area - exact) < 1e-4 and poly.symmetric_difference(ref).area < 1e-3, f'{item["id"]}: area {poly.area:.5f} = exact {exact:.5f} = shapely')
        parts = g.cutout_parts(item, r, [(0, 0), (100, 0), (100, 100), (0, 100)], 'corner_fillet')
        for pt in ((12, 8), (10, 13), (11.5, 12), (19, 6), (42.5, 8.5)):
            expect(abs(g.cutout_point_distance(parts, pt) - ref.distance(Point(pt))) < 1e-4,
                   f'{item["id"]}: point distance {pt}')
        bx0, by0, bx1, by1 = ref.bounds
        expect(abs(g.cutout_edge_distance(parts, [(0, 0), (100, 0), (100, 100), (0, 100)]) - min(bx0, by0, 100 - bx1, 100 - by1)) < 1e-6,
               f'{item["id"]}: edge web')
    a = {'id': 'a', 'kind': 'slot', 'start': [10, 5], 'end': [10, 11], 'width_mm': 1.5}
    b = {'id': 'b', 'kind': 'slot', 'start': [13, 12.5], 'end': [18, 12.5], 'width_mm': 1.5}
    pa, pb = (g.cutout_parts(i, r, None, 'corner_fillet') for i in (a, b))
    ra = box(9.75, 5.5, 10.25, 10.5).buffer(r, quad_segs=256)
    rb = box(13.5, 12.25, 17.5, 12.75).buffer(r, quad_segs=256)
    expect(abs(g.cutout_distance(pa, pb) - ra.distance(rb)) < 1e-4, f'slot-to-slot web {g.cutout_distance(pa, pb):.5f} = shapely {ra.distance(rb):.5f}')
    out = [(0, 0), (50, 0), (50, 50), (0, 50)]
    nt = {'id': 'n', 'kind': 'notch', 'start': [1.13, 10], 'end': [1.13, 20], 'width_mm': 1.5, 'open_side': '-x'}
    segs = g.edge_segments(out, 0, [nt], r, 'corner_fillet')
    poly = loop_polygon(segs)
    cut = 1.88 * 10 - 2 * (1 - math.pi / 4) * r * r
    expect(closed(segs) and abs(poly.area - (2500 - cut)) < 1e-4, f'notch splice closed, board area {poly.area:.5f} = {2500 - cut:.5f}')
    s2 = json.loads(Path(s2_p).read_text())
    args = ([tuple(p) for p in s2['outline']], s2['mounting_holes'], s2['keepouts'])
    validate_slots(s2['slots'])
    f0 = slot_findings(s2['slots'], *args)
    expect(f0 == [], f'S2 scratch definition: {len(f0)} findings')
    expect(s2['slots']['cable_thickness_tolerance_mm'] == 0.05 and s2['slots']['end_flat_over_thickness_mm'] == 0.1, 'S2 terms: tolerance 0.05, margin 0.1')
    thick = copy.deepcopy(s2['slots']); thick['cable_thickness_mm'] = 0.36
    f1 = slot_findings(thick, *args)
    expect(len(f1) == len(thick['items']) and all('end flat 0.5000 mm under' in f for f in f1), f'cable thickness 0.36 mm: {len(f1)} end-flat findings')
    thick['cable_thickness_mm'] = 0.35
    expect(slot_findings(thick, *args) == [], 'cable thickness 0.35 mm (need 0.50 mm): 0 findings')
    short = copy.deepcopy(s2['slots']); it = short['items'][0]
    k = 0 if it['start'][0] != it['end'][0] else 1
    it['end'][k] = round(it['end'][k] - 0.1, 4)
    f2 = slot_findings(short, *args)
    expect(any(f.startswith(it['id'] + ': length') for f in f2), 'shortened slot: length finding')
    for name, mutate in (('full_round with fillet keys', lambda s: s.pop('form')),
                         ('corner_fillet without a tolerance', lambda s: s.pop('cable_thickness_tolerance_mm')),
                         ('unknown form', lambda s: s.update(form='square')),
                         ('filleted width under 2 r', lambda s: s['items'][0].update(width_mm=0.9))):
        bad = copy.deepcopy(s2['slots']); mutate(bad)
        try:
            validate_slots(bad)
            expect(False, f'{name}: refused')
        except ValueError:
            expect(True, f'{name}: refused')
    b5 = json.loads(Path(b5_p).read_text())
    f3 = slot_findings(b5['slots'], [tuple(p) for p in b5['outline']], b5['mounting_holes'], b5['keepouts'])
    expect(f3 == ['P-K-P-L01.01.01: web 1.6667 mm to the outline', 'P-K-P-L10.01.01.01: web 1.6667 mm to the outline'],
           'B5 full-round definition: the same two edge-web findings')
    print('FAILED' if FAIL else 'PASS', len(FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
