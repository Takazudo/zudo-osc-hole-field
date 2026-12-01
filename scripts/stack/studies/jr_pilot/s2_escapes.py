"""JR pilot stage 2 order 1: FH12 escapes (brief Revision 3, DS-299). Host python with shapely.

Usage: s2_escapes.py DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json
DUMP is grid_dump.py of the stage 1 board (nanometres). Writes a grid_apply.py proposal and a record.

Rule, per land of the seven FH12-40S on B.Cu (row of 0.3 x 1.3 mm lands at 0.5 mm pitch):
- a signal land gets a straight B.Cu track of 0.25 mm from the land centre outward, away from the connector body,
  ending 0.5 mm beyond the land end: clear of the land row, ready for the router;
- an AGND land (ground or unused position) gets a straight 0.25 mm B.Cu track from the land centre inward, under the
  body, to the nearest legal Ground-class via (0.7/0.3 mm) on that line: the shortest via to the In1 plane. When the
  preceding land in the row is AGND with its via at the first site, this one starts the search 1.1 mm further in, so
  neighbouring vias do not collide.
Clearances are checked exactly with shapely at the net-class clearance (Default 0.20 mm; Rails and Ground 0.25 mm; the
larger of the two nets), 0.20 mm from a track to an FH12 land (rule 2), holes 0.25 mm, outline 0.5 mm, and every rule area that forbids tracks (B.Cu) or vias.
No via sits in a land. Unvalidated draft tooling.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402

BOARD_ID = 'osc-jack-right'
TAG = 'jr-pilot-s2-escape'
W = 0.25
VIA_D, VIA_DRILL = 0.7, 0.3
CL, CL_FH12_TRACK, CL_HOLE, CL_EDGE = 0.25, 0.20, 0.25, 0.5
OUT_BEYOND = 0.5
EPS = 0.005
CLASS_CL = {'+12V': 0.25, '-12V': 0.25, '+5V': 0.25, 'AGND': 0.25}   # Rails and Ground; Default 0.20 (.kicad_pro)


def cl(a, b):
    return max(CLASS_CL.get(a, 0.20), CLASS_CL.get(b, 0.20))


def mm(v):
    return v / 1e6


def nm(v):
    return int(round(v * 1e6))


def main(dump_p, stage0_p, prop_p, rec_p):
    dump = json.loads(Path(dump_p).read_text())
    st0 = json.loads(Path(stage0_p).read_text())
    kinds = {c['ref']: {str(l['land']): l['kind'] for l in c['land_nets']} for c in st0['item6_fh12']['connectors']}
    pads = []
    for p in dump['pads']:
        if not p['poly']:
            continue
        poly = Polygon([(mm(x), mm(y)) for x, y in p['poly']]).buffer(0)
        pads.append({'ref': p['ref'], 'pad': p['pad'], 'net': p['net'], 'layers': p['layers'], 'poly': poly,
                     'xy': (mm(p['xy'][0]), mm(p['xy'][1])), 'drill': mm(p['drill']), 'uuid': p['uuid']})
    holes = [Point(p['xy']).buffer(p['drill'] / 2) for p in pads if p['drill']]
    keep_track_b = [Polygon([(mm(x), mm(y)) for x, y in k['poly']]) for k in dump['keepouts'] if k['tracks'] and 'B.Cu' in k['layers'] and len(k['poly']) >= 3]
    keep_via = [Polygon([(mm(x), mm(y)) for x, y in k['poly']]) for k in dump['keepouts'] if k['vias'] and len(k['poly']) >= 3]
    edges = [LineString([(mm(e[0]), mm(e[1])), (mm(e[2]), mm(e[3]))]) for e in dump['edges']]
    edge = unary_union(edges)
    pad_tree = STRtree([p['poly'] for p in pads])
    new = []   # (geometry, net, layers) of copper placed so far

    def foreign_pads(geom, net, layers):
        for i in pad_tree.query(geom.buffer(CL + 0.01)):
            p = pads[i]
            if p['net'] == net or not (set(p['layers']) & set(layers)):
                continue
            yield p

    def track_ok(line, net, w):
        g = line.buffer(w / 2, cap_style=1)
        for p in foreign_pads(g, net, ['B.Cu']):
            need = CL_FH12_TRACK if p['ref'].startswith('J7') and len(p['ref']) == 7 else cl(net, p['net'])
            if g.distance(p['poly']) < need - 1e-9:
                return False, f"pad {p['ref']}.{p['pad']}"
        for q, qnet, ql in new:
            if qnet != net and 'B.Cu' in ql and g.distance(q) < cl(net, qnet) - 1e-9:
                return False, 'new copper'
        if any(g.intersects(k) for k in keep_track_b):
            return False, 'keep-out'
        if g.distance(edge) < CL_EDGE:
            return False, 'edge'
        return True, None

    def via_ok(c, net, d):
        g = Point(c).buffer(d / 2)
        allc = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']
        for p in foreign_pads(g, net, allc):
            if g.distance(p['poly']) < cl(net, p['net']) - 1e-9:
                return False, f"pad {p['ref']}.{p['pad']}"
        drill = Point(c).buffer(VIA_DRILL / 2)
        for p in pads:
            if p['drill'] and Point(p['xy']).distance(Point(c)) < 3 and drill.distance(Point(p['xy']).buffer(p['drill'] / 2)) < CL_HOLE - 1e-9:
                return False, f"hole {p['ref']}.{p['pad']}"
        for q, qnet, ql in new:
            if qnet != net and g.distance(q) < cl(net, qnet) - 1e-9:
                return False, 'new copper'
        for q in new_drills:
            if drill.distance(q) < CL_HOLE - 1e-9:
                return False, 'new via hole'
        if any(g.intersects(k) for k in keep_via):
            return False, 'via keep-out'
        if g.distance(edge) < CL_EDGE:
            return False, 'edge'
        return True, None

    new_drills = []
    rows, rec = [], []
    last_blocks = []

    def place_track(c, end, net, w):
        new.append((LineString([c, end]).buffer(w / 2), net, ['B.Cu']))
        rows.append({'kind': 'segment', 'net': net, 'start_nm': [nm(c[0]), nm(c[1])], 'end_nm': [nm(end[0]), nm(end[1])],
                     'width_nm': nm(w), 'layer': 'B.Cu'})

    def place_via(vc, net, d):
        new.append((Point(vc).buffer(d / 2), net, ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']))
        new_drills.append(Point(vc).buffer(VIA_DRILL / 2))
        rows.append({'kind': 'via', 'net': net, 'at_nm': [nm(vc[0]), nm(vc[1])], 'diameter_nm': nm(d),
                     'drill_nm': nm(VIA_DRILL), 'layers': ['F.Cu', 'B.Cu'], 'locked': False})

    def bent(c, net, inward, half, sgn, w, via_d, row=None, away=0):
        """Straight 0.5 mm beyond the land end, then one bend to the nearest legal via site (0.1 mm grid, within
        2.5 mm), never back over the land row; with `away`, only sites displaced along the row in that direction."""
        d = half + OUT_BEYOND
        sp = (c[0] + sgn * inward[0] * d, c[1] + sgn * inward[1] * d)
        ok0, why0 = track_ok(LineString([c, sp]), net, w)
        if not ok0:
            last_blocks.append({'escape': 'bent', 'side': 'inward' if sgn > 0 else 'outward', 'width_mm': w, 'straight': why0})
            return None
        sites = sorted(((i * 0.1, j * 0.1) for i in range(-25, 26) for j in range(-25, 26) if 0 < (i * i + j * j) <= 625),
                       key=lambda t: (t[0] ** 2 + t[1] ** 2, t))
        for dx, dy in sites:
            vc = (sp[0] + dx, sp[1] + dy)
            if ((vc[0] - c[0]) * inward[0] + (vc[1] - c[1]) * inward[1]) * sgn < d - 1e-9:
                continue
            if away and (dx * row[0] + dy * row[1]) * away < 0.3 - 1e-9:
                continue
            if not track_ok(LineString([sp, vc]), net, w)[0] or not via_ok(vc, net, via_d)[0]:
                continue
            place_track(c, sp, net, w)
            place_track(sp, vc, net, w)
            place_via(vc, net, via_d)
            return {'escape': ('inward' if sgn > 0 else 'outward') + ' track, bend' + (' away from an AGND neighbour' if away else '') + ', via',
                    'width_mm': w, 'via_diameter_mm': via_d, 'straight_beyond_land_mm': OUT_BEYOND,
                    'bend_to_via_mm': round((dx * dx + dy * dy) ** 0.5, 4), 'via': [round(vc[0], 4), round(vc[1], 4)]}
        last_blocks.append({'escape': 'bent', 'side': 'inward' if sgn > 0 else 'outward', 'width_mm': w, 'away': away,
                            'via': 'no legal site within 2.5 mm'})
        return None

    def escape(p, kind, inward, half, row=None, away=0):
        """First legal escape in a fixed order; returns its record or None."""
        last_blocks.clear()
        c, net = p['xy'], p['net']
        agnd = kind != 'signal'
        via_d = VIA_D if agnd else 0.6
        if away:
            # An inward signal next to an AGND land that has no other way out bends away from it first.
            for w in (0.25, 0.2):
                got = bent(c, net, inward, half, 1, w, via_d, row, away)
                if got:
                    return got
        cands = []
        if not agnd:
            for w in (0.25, 0.2):
                cands.append(('outward track', -1, w, None))
            for w in (0.25, 0.2):
                cands.append(('inward track to via', 1, w, via_d))
            for w in (0.25, 0.2):
                cands.append(('outward track to via', -1, w, via_d))
        else:
            for w in (0.25, 0.2):
                cands.append(('inward track to via', 1, w, via_d))
            for w in (0.25, 0.2):
                cands.append(('outward track to via', -1, w, via_d))
        for label, sgn, w, vd in cands:
            if vd is None:
                d = half + OUT_BEYOND
                end = (c[0] + sgn * inward[0] * d, c[1] + sgn * inward[1] * d)
                ok, why = track_ok(LineString([c, end]), net, w)
                if ok:
                    place_track(c, end, net, w)
                    return {'escape': label, 'width_mm': w, 'straight_beyond_land_mm': OUT_BEYOND, 'end': [round(end[0], 4), round(end[1], 4)]}
                last_blocks.append({'escape': label, 'width_mm': w, 'blocked_by': why})
                continue
            off = half + 0.5 if sgn < 0 else (half + 0.6 if agnd else half + 1.0)
            while off <= half + 4.5 + 1e-9:
                vc = (c[0] + sgn * inward[0] * off, c[1] + sgn * inward[1] * off)
                ok1, w1 = track_ok(LineString([c, vc]), net, w)
                ok2, w2 = via_ok(vc, net, vd) if ok1 else (False, None)
                if ok1 and ok2:
                    place_track(c, vc, net, w)
                    place_via(vc, net, vd)
                    return {'escape': label, 'width_mm': w, 'via_diameter_mm': vd, 'via_offset_from_land_centre_mm': round(off, 4),
                            'straight_beyond_land_mm': round(off - half, 4), 'via': [round(vc[0], 4), round(vc[1], 4)]}
                if len(last_blocks) < 12 and len([b for b in last_blocks if b.get('escape') == label and b.get('width_mm') == w]) == 0:
                    last_blocks.append({'escape': label, 'width_mm': w, 'offset_mm': round(off, 4), 'track': w1, 'via': w2})
                off = round(off + 0.05, 4)
        # Fallback: the bent escape, inward first.
        for sgn in (1, -1):
            for w in (0.25, 0.2):
                got = bent(c, net, inward, half, sgn, w, via_d)
                if got:
                    return got
        return None

    for ref in sorted(kinds):
        lands = sorted([p for p in pads if p['ref'] == ref and not p['pad'].startswith('MP')], key=lambda p: int(p['pad']))
        p1, p40 = lands[0]['xy'], lands[-1]['xy']
        row = ((p40[0] - p1[0]) / math.dist(p1, p40), (p40[1] - p1[1]) / math.dist(p1, p40))
        mps = [p['xy'] for p in pads if p['ref'] == ref and p['pad'].startswith('MP')]
        body = ((mps[0][0] + mps[1][0]) / 2, (mps[0][1] + mps[1][1]) / 2)
        v = (body[0] - p1[0], body[1] - p1[1])
        along = v[0] * row[0] + v[1] * row[1]
        inward = (v[0] - along * row[0], v[1] - along * row[1])
        n = math.hypot(*inward)
        inward = (inward[0] / n, inward[1] / n)
        half = 0.65
        # Signal lands first: an AGND via must not take the only inward site of a blocked signal land.
        # Signals that escape outward go first, then any signal that must go inward (its via at least 1.0 mm beyond the
        # land end, so both AGND neighbours keep a straight 0.5 mm and a bend), then the AGND lands.
        def out_free(q):
            if kinds[ref][q['pad']] != 'signal':
                return False
            d = half + OUT_BEYOND
            end = (q['xy'][0] - inward[0] * d, q['xy'][1] - inward[1] * d)
            return any(track_ok(LineString([q['xy'], end]), q['net'], w)[0] for w in (0.25, 0.2))
        rank = {q['pad']: (0 if out_free(q) else (2 if kinds[ref][q['pad']] != 'signal' else 1)) for q in lands}
        by_n = {int(q['pad']): q for q in lands}

        def away_of(q):
            # Direction along the row (+1 towards higher land numbers) that a rank-1 signal bends to, or 0.
            n = int(q['pad'])
            if rank[q['pad']] != 1:
                return 0
            ag = [m for m in (n - 1, n + 1) if m in by_n and rank[by_n[m]['pad']] == 2]
            if not ag:
                return 0
            if len(ag) == 1:
                return 1 if ag[0] < n else -1
            # two AGND neighbours: bend away from the one boxed in by another inward signal
            boxed = [m for m in ag if (2 * m - n) in by_n and rank[by_n[2 * m - n]['pad']] == 1]
            return (1 if boxed[0] < n else -1) if len(boxed) == 1 else 0
        for p in sorted(lands, key=lambda q: (rank[q['pad']], int(q['pad']))):
            kind = kinds[ref][p['pad']]
            r = {'ref': ref, 'land': int(p['pad']), 'net': p['net'], 'kind': kind}
            got = escape(p, kind, inward, half, row, away_of(p))
            if got is None:
                r.update({'ok': False, 'first_blocks': last_blocks[:6]})
            else:
                r.update({'ok': True, **got})
            rec.append(r)
    for i, row in enumerate(rows):
        row['uuid'] = stable_uuid(BOARD_ID, TAG, f'{i}:' + json.dumps(row, sort_keys=True, separators=(',', ':')))
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    fails = [r for r in rec if not r['ok']]
    Path(rec_p).write_text(json.dumps({'rule': __doc__.split('Usage')[1].split('\n', 2)[2].strip(), 'lands': rec, 'failed': fails,
                                       'segments': sum(r['kind'] == 'segment' for r in rows), 'vias': sum(r['kind'] == 'via' for r in rows)},
                                      indent=1) + '\n')
    print('lands', len(rec), 'signal ok', sum(r['ok'] for r in rec if r['kind'] == 'signal'), 'agnd ok', sum(r['ok'] for r in rec if r['kind'] != 'signal'),
          'failed', len(fails), 'rows', len(rows))
    for f in fails[:20]:
        print('FAIL', f)


if __name__ == '__main__':
    main(*sys.argv[1:5])
