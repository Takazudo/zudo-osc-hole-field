"""JR pilot 2: join each -12V In3.Cu fill island that holds -12V copper to the main fill (brief Revision 3, DS-309).
Host python with shapely.

Usage: s2_join12.py DUMP.json ISLANDS.json TAG OUT_PROPOSAL.json OUT_RECORD.json
ISLANDS is s2_islands.py of the same board after a refill. For every island marked needs_join, from each -12V via or
plated hole inside it (in order), a Rails-class track (0.4, then 0.3 mm) on In3.Cu to a point 0.5 mm inside the main
island's fill (points on that inset outline within 8 mm, nearest first; straight or one bend, s2_exact.mids), checked
exactly against every other copper with the M2 margin (+0.01 mm). The first legal path joins the island. Failing that, a
via pair: from the same item, a Rails-class track (0.4, then 0.3 mm) on In2.Cu, B.Cu or F.Cu to a new 0.7 mm -12V via
at a point 0.8 mm inside the main fill (within 10 mm, nearest first), track and via checked the same way. An island
with no legal path is listed open. Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exact as X  # noqa: E402
from s2_route import with_uuids  # noqa: E402

VIA_D = 0.7


def ring_points(fill, inset_mm, c, reach, step=0.2):
    inset = fill.buffer(-inset_mm)
    polys = [inset] if inset.geom_type == 'Polygon' else list(inset.geoms)
    rings = [g.exterior for g in polys] + [r for g in polys for r in g.interiors]
    pts = []
    for r in rings:
        if r.distance(Point(c)) > reach:
            continue
        n = max(1, int(r.length / step))
        pts += [r.interpolate(t * r.length / n) for t in range(n)]
    return sorted({(round(q.x, 4), round(q.y, 4)) for q in pts if q.distance(Point(c)) <= reach}, key=lambda q: (math.dist(q, c), q))


def via_pair(ex, fill, c):
    pts = ring_points(fill, 0.8, c, 10.0)
    for w in (0.4, 0.3):
        for t in pts[:400]:
            if not ex.via_ok(t, '-12V', VIA_D):
                continue
            for layer in ('In2.Cu', 'B.Cu', 'F.Cu'):
                for path in X.mids(c, t):
                    path = X.clean(path)
                    if len(path) > 1 and ex.track_ok(path, layer, '-12V', w):
                        return layer, w, path
    return None


def main(dump_p, isl_p, tag, prop_p, rec_p):
    dump = json.loads(Path(dump_p).read_text())
    isl = json.loads(Path(isl_p).read_text())['islands']
    ex = X.Exact(dump, margin=0.01)
    main_i = next(i for i in isl if i['main'])
    fill = Polygon(main_i['rings']['outline'], main_i['rings']['holes']).buffer(0)
    where = {v['uuid']: (v['xy'][0] / 1e6, v['xy'][1] / 1e6) for v in dump['vias']}
    where.update({p['uuid']: (p['xy'][0] / 1e6, p['xy'][1] / 1e6) for p in dump['pads'] if p['drill']})
    rows, recs = [], []
    for k, i in enumerate(x for x in isl if x['needs_join']):
        got = None
        for it in i['minus12v_items']:
            c = where.get(it['uuid'])
            if c is None:
                continue
            pts = ring_points(fill, 0.5, c, 8.0)
            for w in (0.4, 0.3):
                for t in pts[:400]:
                    for path in X.mids(c, t):
                        path = X.clean(path)
                        if len(path) > 1 and ex.track_ok(path, 'In3.Cu', '-12V', w):
                            got = (it, 'In3.Cu', w, path, None)
                            break
                    if got:
                        break
                if got:
                    break
            if got:
                break
        if not got:
            for it in i['minus12v_items']:
                c = where.get(it['uuid'])
                vp = via_pair(ex, fill, c) if c is not None else None
                if vp:
                    got = (it, vp[0], vp[1], vp[2], vp[2][-1])
                    break
        r = {'island_bbox_mm': i['bbox_mm'], 'area_mm2': i['area_mm2'], 'items': len(i['minus12v_items'])}
        if got:
            it, layer, w, path, via = got
            rr = []
            ex.place_track(path, layer, '-12V', w, rr)
            if via is not None:
                ex.place_via(via, '-12V', VIA_D, rr)
            with_uuids(rr, f'{tag}:{k}')
            rows += rr
            r.update({'joined': True, 'how': 'via pair' if via is not None else 'In3.Cu track', 'layer': layer,
                      'new_via_mm': list(via) if via is not None else None, 'from_item': it, 'width_mm': w, 'path': [list(q) for q in path],
                      'length_mm': round(sum(math.dist(a, b) for a, b in zip(path, path[1:])), 3)})
        else:
            r.update({'joined': False, 'cause': 'no legal In3.Cu path within 8 mm and no via pair within 10 mm'})
        recs.append(r)
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    Path(rec_p).write_text(json.dumps({'class': 'join12', 'term': __doc__.split('\n\n')[1].replace('\n', ' '), 'islands': recs,
                                       'segments': sum(x['kind'] == 'segment' for x in rows), 'vias': sum(x['kind'] == 'via' for x in rows), 'failed': [r['island_bbox_mm'] for r in recs if not r['joined']]},
                                      indent=1) + '\n')
    print('join12 islands', len(recs), 'joined', sum(r['joined'] for r in recs))


if __name__ == '__main__':
    main(*sys.argv[1:6])
