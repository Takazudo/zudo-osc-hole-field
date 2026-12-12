"""JR pilot 4 (brief Revision 1, DS-313): the via-in-pad count after class 6. Host python with shapely. Places nothing.

Usage: s2_vip.py DUMP_AFTER_6.json STAGE0.json REC_6_FANOUT.json OUT.json
For each pin that class 6 left with no site, a class via (stage 0 item 3: Default 0.6/0.3 mm, Rails and Ground
0.7/0.3 mm) centred on the pad is tested on the board after class 6 under the clearances of class 6 (s2_exact.Exact,
margin 0.01 mm, every copper layer of the branch): other pads, tracks and vias by net-class clearance, holes 0.25 mm,
via keep-outs and the board edge. The pin's own pad is exempt, even where the via disk reaches past the pad edge
("legal"); the record also says whether the disk lies wholly inside the pad. On branch 6L a -12V via is not checked
against the In3.Cu fill (nothing depends on it from class 7). The three terminals TP990013, TP990015 and TP990017 keep
their placed vias. Geometry only: no via-in-pad qualification. Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s2_exact as X  # noqa: E402
import stack as S  # noqa: E402

MARGIN = 0.01
RAIL = {'+12V': 'Rails', '-12V': 'Rails', 'AGND': 'Ground'}


def legal(ex, c, net, d, own):
    g = Point(c).buffer(d / 2)
    drill = Point(c).buffer(X.VIA_DRILL / 2)
    for i in ex.pad_tree.query(g.buffer(0.3)):
        p = ex.cu_pads[i]
        if p is own:
            continue
        if not p['d'] and g.intersects(p['g']):
            return False, 'touches another SMD pad'
        if p['net'] != net and g.distance(p['g']) < X.cl(net, p['net']) + ex.margin:
            return False, 'pad clearance'
    for q, qnet, ql, qd in ex.near(g):
        if qnet != net and g.distance(q) < X.cl(net, qnet) + ex.margin:
            return False, 'track or via clearance'
        if qd is not None and drill.distance(qd) < X.HOLE_CL + ex.margin:
            return False, 'hole clearance'
    if ex.hole_tree is not None:
        for i in ex.hole_tree.query(drill.buffer(X.HOLE_CL + 0.01)):
            if drill.distance(ex.holes[i][0]) < X.HOLE_CL + ex.margin:
                return False, 'hole clearance'
        for i in ex.hole_tree.query(g.buffer(X.HOLE_CL + 0.01)):
            h, hnet, npth = ex.holes[i]
            if (npth or hnet != net) and g.distance(h) < X.HOLE_CL + ex.margin:
                return False, 'hole clearance'
    if any(k.intersects(g) for k in ex.keep_via):
        return False, 'via keep-out'
    if not ex.edge_ok(g):
        return False, 'board edge'
    return True, None


def main(dump_p, st0_p, fan_p, out_p):
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(st0_p).read_text())
    fan = json.loads(Path(fan_p).read_text())
    cls = st0['item3_class_vias']['classes']
    ex = X.Exact(dump, margin=MARGIN)
    rows = []
    for x in fan['pins']:
        if x.get('sited') is not False:
            continue
        ref, pad = x['pin'].rsplit('.', 1)
        p = ex.pad_by[(ref, pad)]
        k = x.get('class') or RAIL.get(x['net'], 'Default')
        d = cls[k]['via_diameter_mm']
        ok, why = legal(ex, p['c'], x['net'], d, p)
        rows.append({'pin': x['pin'], 'net': x['net'], 'class': k, 'via_mm': [d, cls[k]['via_drill_mm']], 'region': x.get('region'),
                     'pad_centred_via_legal': ok, 'blocked_by': why,
                     'disk_wholly_inside_pad': bool(p['g'].contains(Point(p['c']).buffer(d / 2)))})
    served = [r for r in rows if r['pad_centred_via_legal']]
    res = {'stack': S.STACK, 'status': 'UNVALIDATED DRAFT; geometry only, nothing placed', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(),
           'pins_without_site': len(rows), 'pad_centred_via_legal': len(served),
           'legal_and_disk_wholly_inside_pad': sum(r['disk_wholly_inside_pad'] for r in served),
           'blocked_by': {w: sum(r['blocked_by'] == w for r in rows) for w in sorted({r['blocked_by'] for r in rows if r['blocked_by']})},
           'pins': rows}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: res[k] for k in ('stack', 'pins_without_site', 'pad_centred_via_legal', 'legal_and_disk_wholly_inside_pad', 'blocked_by')}))


if __name__ == '__main__':
    main(*sys.argv[1:5])
