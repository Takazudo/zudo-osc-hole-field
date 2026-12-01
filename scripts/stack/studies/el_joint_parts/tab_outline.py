"""EL joint parts task, stage 4 (brief C Revision 4, DS-297): the tabbed P outline. Python with shapely.

The P copy's outline becomes the union of its present Edge.Cuts outline and the five rectangles of stack-candidate.json
candidate.tabs (TAB-EL, TAB-CONTROL-O2, TAB-CONTROL-O4, TAB-POWER, TAB-POWER-AGND), converted to the board frame
(panel + (100, 50)). The result must be one closed loop with no hole.

Usage: tab_outline.py EDGES.json OUT.json   (EDGES.json: a place_joint.py --read output, or a stage 0 parts file)
       tab_outline.py --check BEFORE.json AFTER.json   (outline equality: AFTER == BEFORE + the five tabs, one loop)"""
import json
import sys
from pathlib import Path

from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[4]
OFF = (100.0, 50.0)
TABS = ('TAB-EL', 'TAB-CONTROL-O2', 'TAB-CONTROL-O4', 'TAB-POWER', 'TAB-POWER-AGND')


def segments(path):
    d = json.loads(Path(path).read_text())
    raw = d['edge_cuts']
    out = []
    for e in raw:
        if isinstance(e, dict):
            if e['shape'] != 'Line':
                raise SystemExit(f'non-line Edge.Cuts item: {e}')
            out.append((tuple(e['start']), tuple(e['end'])))
        else:
            if e[2] != 'Line':
                raise SystemExit(f'non-line Edge.Cuts item: {e}')
            out.append((tuple(e[0]), tuple(e[1])))
    return out


def outline(segs):
    polys = list(polygonize(unary_union([LineString(s) for s in segs])))
    if len(polys) != 1:
        raise SystemExit(f'the Edge.Cuts segments form {len(polys)} regions, one expected')
    return polys[0]


def tabs():
    rec = {t['id']: t for t in json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']['tabs']}
    if set(rec) != set(TABS):
        raise SystemExit(f'candidate.tabs differs from the five ruled tabs: {sorted(rec)}')
    return {k: box(rec[k]['rect'][0] + OFF[0], rec[k]['rect'][1] + OFF[1], rec[k]['rect'][2] + OFF[0], rec[k]['rect'][3] + OFF[1]) for k in TABS}


def union(old):
    u = unary_union([old, *tabs().values()])
    if not isinstance(u, Polygon) or u.interiors:
        raise SystemExit('the tabbed outline is not one closed loop without holes')
    return u.simplify(0)


def main(edges, out):
    old = outline(segments(edges))
    new = union(old)
    loop = [[round(x, 6), round(y, 6)] for x, y in list(new.exterior.coords)[:-1]]
    added = {k: round(t.difference(old).area, 6) for k, t in tabs().items()}
    Path(out).write_text(json.dumps({'loop': loop, 'old_area': round(old.area, 6), 'new_area': round(new.area, 6),
                                     'tab_area_outside_old': added, 'vertices': len(loop)}, indent=1) + '\n')
    print(f'tabbed outline: {len(loop)} vertices, area {old.area:.3f} -> {new.area:.3f} mm2')


def check(before, after):
    old, new = outline(segments(before)), outline(segments(after))
    want = union(old)
    diff = new.symmetric_difference(want).area
    res = {'loops_after': 1, 'symmetric_difference_mm2': round(diff, 9), 'equal': diff < 1e-6,
           'segments_after': len(segments(after))}
    print(json.dumps(res))
    return 0 if res['equal'] else 1


if __name__ == '__main__':
    if sys.argv[1] == '--check':
        sys.exit(check(sys.argv[2], sys.argv[3]))
    main(sys.argv[1], sys.argv[2])
