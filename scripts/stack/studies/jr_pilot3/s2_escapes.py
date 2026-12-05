"""JR pilot 2 stage 2 order 1: FH12 escapes (brief Revision 2, DS-307; pilot 1 rule with the changed term). Host python
with shapely.

Usage: s2_escapes.py DUMP.json STAGE0.json OUT_PROPOSAL.json OUT_RECORD.json
DUMP is grid_dump.py of the stage 1 board (nanometres). Writes a grid_apply.py proposal and a record.

Rule, per land of the seven FH12-40S on B.Cu (row of 0.3 x 1.3 mm lands at 0.5 mm pitch):
- a signal land (it carries a link net) escapes as in pilot 1: a straight B.Cu track of 0.25 mm outward, away from
  the connector body, ending 0.5 mm beyond the land end; inward to a via, or one bend away from an AGND neighbour, when
  outward is blocked. Changed term: after every land of every connector has escaped, each signal stub without a via
  gets its own Default-class via (0.6/0.3 mm) beyond its free end in its own lane (see the stub-end pass below), so
  vias of adjacent lanes stagger along the escape axis;
- an AGND land (ground or unused position) gets a straight 0.25 mm B.Cu track from the land centre inward, under the
  body, to the nearest legal Ground-class via (0.7/0.3 mm) on that line: the shortest via to the In1 plane. When the
  preceding land in the row is AGND with its via at the first site, this one starts the search 1.1 mm further in, so
  neighbouring vias do not collide. An AGND land with no escape of its own is joined by track to the nearest AGND escape
  via (within 3.0 mm) or to an adjacent escaped AGND land (see the AGND join below);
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from s2_exact import mids  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.uuid_tools import stable_uuid  # noqa: E402

BOARD_ID = 'osc-jack-right'
TAG = 'jr-pilot-s2-escape'
W = 0.25
VIA_D, VIA_DRILL = 0.7, 0.3
CL, CL_FH12_TRACK, CL_HOLE, CL_EDGE = 0.25, 0.20, 0.25, 0.5
OUT_BEYOND = 0.5
FAR = Point(-1e6, -1e6)
EPS = 0.005
CLASS_CL = {'+12V': 0.25, '-12V': 0.25, '+5V': 0.25, 'AGND': 0.25}   # Rails and Ground; Default 0.20 (.kicad_pro)


def cl(a, b):
    return max(CLASS_CL.get(a, 0.20), CLASS_CL.get(b, 0.20))


def mm(v):
    return v / 1e6


def nm(v):
    return int(round(v * 1e6))


def main(dump_p, stage0_p, prop_p, rec_p, force_inward=frozenset()):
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

    def escape(p, kind, inward, half, row=None, away=0, forced=False):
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
            if not forced:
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

    axes = {}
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
        axes[ref] = (inward, row)
        # Signal lands first: an AGND via must not take the only inward site of a blocked signal land.
        # Signals that escape outward go first, then any signal that must go inward (its via at least 1.0 mm beyond the
        # land end, so both AGND neighbours keep a straight 0.5 mm and a bend), then the AGND lands.
        def out_free(q):
            if kinds[ref][q['pad']] != 'signal':
                return False
            d = half + OUT_BEYOND
            end = (q['xy'][0] - inward[0] * d, q['xy'][1] - inward[1] * d)
            return any(track_ok(LineString([q['xy'], end]), q['net'], w)[0] for w in (0.25, 0.2))
        rank = {q['pad']: (0 if out_free(q) and (ref, int(q['pad'])) not in force_inward else (2 if kinds[ref][q['pad']] != 'signal' else 1)) for q in lands}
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
            # two AGND neighbours: an AGND neighbour with no straight outward escape (0.5 mm beyond its land end at 0.25 mm)
            # needs this lane's inward side, so bend away from it when only one of the two is so blocked, and do not bend
            # at all when both are; otherwise bend away from the one boxed in by another inward signal
            blocked = [m for m in ag if not track_ok(LineString([by_n[m]['xy'], (by_n[m]['xy'][0] - inward[0] * (half + OUT_BEYOND),
                                                                                by_n[m]['xy'][1] - inward[1] * (half + OUT_BEYOND))]),
                                                         by_n[m]['net'], 0.25)[0]]
            if len(blocked) == 2:
                return 0
            if len(blocked) == 1:
                return 1 if blocked[0] < n else -1
            boxed = [m for m in ag if (2 * m - n) in by_n and rank[by_n[2 * m - n]['pad']] == 1]
            return (1 if boxed[0] < n else -1) if len(boxed) == 1 else 0
        for p in sorted(lands, key=lambda q: (rank[q['pad']], int(q['pad']))):
            kind = kinds[ref][p['pad']]
            r = {'ref': ref, 'land': int(p['pad']), 'net': p['net'], 'kind': kind}
            i0, n0 = len(rows), len(new)
            got = escape(p, kind, inward, half, row, away_of(p), (ref, int(p['pad'])) in force_inward)
            r['_span'] = (i0, len(rows), n0, len(new))
            r['_pad'], r['_geom'] = p, (inward, half, row)
            if got is None:
                r.update({'ok': False, 'first_blocks': last_blocks[:6]})
            else:
                r.update({'ok': True, **got})
            rec.append(r)
    # Pilot 2 changed term: every link-net stub without a via gets its own Default-class via (0.6/0.3 mm) beyond its
    # free end, in its own lane: sites 0 to 4.0 mm further out (0.05 mm steps), lateral offset up to 0.25 mm (0.05 mm
    # steps, nearer first), reached straight or by a 45 degree jog first; vias of adjacent lanes so stagger along the
    # escape axis. Lands in order of reference, then land number.
    # M1 corridors: a bypass capacitor's supply pad (stage 0 item 7 M1 pairs) that sits over an FH12 land row on the
    # other face can reach its plane via only across the row of stub-end vias. Each such pad keeps a corridor clear of
    # stub-end vias: a 0.4 mm Rails track (clearance 0.25 mm) from the pad centre straight out along the escape axis to a
    # 0.7 mm via site 0.8 mm beyond the stub ends.
    corridors = []
    for bp in st0['item7_critical_nets']['bypass_pairs_M1']['pairs']:
        cp = next((p for p in pads if p['ref'] == bp['cap'] and p['pad'] == bp['cap_pad']), None)
        if cp is None:
            continue
        for ref, (inw_, row_) in axes.items():
            lands_ = [p for p in pads if p['ref'] == ref and not p['pad'].startswith('MP')]
            if set(cp['layers']) & {'B.Cu'} or not unary_union([p['poly'] for p in lands_]).convex_hull.buffer(0.5).contains(Point(cp['xy'])):
                continue
            lc = lands_[0]['xy']
            depth = (cp['xy'][0] - lc[0]) * inw_[0] + (cp['xy'][1] - lc[1]) * inw_[1]
            s = depth + 0.65 + OUT_BEYOND + 0.8
            site = (cp['xy'][0] - inw_[0] * s, cp['xy'][1] - inw_[1] * s)
            corridors.append({'pad': f"{bp['cap']}.{bp['cap_pad']}", 'net': bp['net'], 'fh12': ref,
                              'site': [round(site[0], 4), round(site[1], 4)],
                              '_g': LineString([cp['xy'], site]).buffer(0.2 + 0.25 + 0.3).union(Point(site).buffer(0.35 + 0.25 + 0.3))})

    def stub_via_ok(vc, net):
        return via_ok(vc, net, 0.6)[0] and not any(c['_g'].contains(Point(vc)) for c in corridors)
    snap = (list(rows), list(new), list(new_drills), [dict(x) for x in rec])
    first = []
    for attempt in range(1):
        if attempt:
            rows[:], new[:], new_drills[:] = list(snap[0]), list(snap[1]), list(snap[2])
            rec[:] = [dict(x) for x in snap[3]]
        todo = sorted([r for r in rec if r['ok'] and r['kind'] == 'signal' and not r.get('via')],
                      key=lambda r: ((r['ref'], r['land']) not in first, r['ref'], r['land']))
        for r in todo:
            end, w, net = tuple(r['end']), r['width_mm'], r['net']
            ax = axes[r['ref']]
            out_u, lat_u = (-ax[0][0], -ax[0][1]), ax[1]
            got = None
            lats = sorted({round(k * 0.05, 2) for k in range(-5, 6)}, key=lambda x: (abs(x), x))
            for k in range(0, 81):
                a = round(k * 0.05, 2)
                for L in lats:
                    vc = (end[0] + out_u[0] * a + lat_u[0] * L, end[1] + out_u[1] * a + lat_u[1] * L)
                    if not stub_via_ok(vc, net):
                        continue
                    jog = (end[0] + out_u[0] * abs(L) + lat_u[0] * L, end[1] + out_u[1] * abs(L) + lat_u[1] * L)
                    for path in ([end, vc], [end, jog, vc]) if abs(L) <= a else ([end, vc],):
                        path = [q for i, q in enumerate(path) if i == 0 or math.dist(q, path[i - 1]) > 1e-6]
                        if all(track_ok(LineString([p0, p1]), net, w)[0] for p0, p1 in zip(path, path[1:])):
                            got = (path, vc, a, L)
                            break
                    if got:
                        break
                if got:
                    break
            if got is None:
                # Fallback: the nearest legal site within 2.5 mm of the stub end (0.1 mm grid), never back towards the land
                # row, reached by one straight track from the stub end.
                sites = sorted(((i * 0.1, j * 0.1) for i in range(-25, 26) for j in range(-25, 26) if 0 < (i * i + j * j) <= 625),
                               key=lambda q: (q[0] ** 2 + q[1] ** 2, q))
                for dx, dy in sites:
                    vc = (end[0] + dx, end[1] + dy)
                    if dx * out_u[0] + dy * out_u[1] < -1e-9:
                        continue
                    if stub_via_ok(vc, net) and track_ok(LineString([end, vc]), net, w)[0]:
                        got = ([end, vc], vc, round(dx * out_u[0] + dy * out_u[1], 4), round(dx * lat_u[0] + dy * lat_u[1], 4))
                        break
            if got is None:
                # Last: a site within 4.0 mm (0.1 mm grid), reached from the stub end straight, by one orthogonal bend or by
                # one 45 degree bend (s2_exact.mids), never back towards the land row.
                sites = sorted(((i * 0.1, j * 0.1) for i in range(-40, 41) for j in range(-40, 41) if 0 < (i * i + j * j) <= 1600),
                               key=lambda q: (q[0] ** 2 + q[1] ** 2, q))
                for dx, dy in sites:
                    vc = (round(end[0] + dx, 4), round(end[1] + dy, 4))
                    if dx * out_u[0] + dy * out_u[1] < -1e-9 or not stub_via_ok(vc, net):
                        continue
                    for path in mids(end, vc)[1:]:
                        path = [q for i, q in enumerate(path) if i == 0 or math.dist(q, path[i - 1]) > 1e-6]
                        if all(((b_[0] - end[0]) * out_u[0] + (b_[1] - end[1]) * out_u[1]) >= -1e-9 for b_ in path) and \
                                all(track_ok(LineString([p0, p1]), net, w)[0] for p0, p1 in zip(path, path[1:])):
                            got = (path, vc, round(dx * out_u[0] + dy * out_u[1], 4), round(dx * lat_u[0] + dy * lat_u[1], 4))
                            break
                    if got:
                        break
            if got is None:
                # Grid fallback: scripts/pcbgen/grid_router.route, unchanged, in its plane-fanout mode on B.Cu only, from the
                # land and its stub to the nearest legal via cell within 4.0 mm (a through via; no plane is meant).
                gr = grid_fanout(dump, rows, r, net, w)
                if gr is not None and all(stub_via_ok((c['at_nm'][0] / 1e6, c['at_nm'][1] / 1e6), net) for c in gr if c['kind'] == 'via'):
                    for c in gr:
                        if c['kind'] == 'segment':
                            place_track((c['start_nm'][0] / 1e6, c['start_nm'][1] / 1e6), (c['end_nm'][0] / 1e6, c['end_nm'][1] / 1e6), net, c['width_nm'] / 1e6)
                        else:
                            place_via((c['at_nm'][0] / 1e6, c['at_nm'][1] / 1e6), net, c['diameter_nm'] / 1e6)
                    vc = next((c['at_nm'][0] / 1e6, c['at_nm'][1] / 1e6) for c in gr if c['kind'] == 'via')
                    r.update({'escape': r['escape'] + ', stub-end via by the grid router', 'via': [round(vc[0], 4), round(vc[1], 4)], 'via_diameter_mm': 0.6,
                              'stub_end_via_grid_segments': sum(c['kind'] == 'segment' for c in gr)})
                    continue
            if got is None:
                # The outward stub has no via site: drop it and escape inward to a via instead (straight, then one bend),
                # as pilot 1 does for a signal whose outward side is blocked. The stub is restored if that fails too.
                i0, i1, n0, n1 = r['_span']
                saved_rows, saved_new = rows[i0:i1], new[n0:n1]
                for i in range(i0, i1):
                    rows[i] = None
                for j in range(n0, n1):
                    new[j] = (FAR, None, [])
                inw, hf, rw = r['_geom']
                pad = r['_pad']
                alt = None
                for w2 in (0.25, 0.2):
                    off = hf + 1.0
                    while off <= hf + 4.5 + 1e-9 and alt is None:
                        vc = (pad['xy'][0] + inw[0] * off, pad['xy'][1] + inw[1] * off)
                        if track_ok(LineString([pad['xy'], vc]), net, w2)[0] and stub_via_ok(vc, net):
                            place_track(pad['xy'], vc, net, w2)
                            place_via(vc, net, 0.6)
                            alt = {'escape': 'inward track to via (outward stub had no via site)', 'width_mm': w2, 'via_diameter_mm': 0.6,
                                   'via_offset_from_land_centre_mm': round(off, 4), 'straight_beyond_land_mm': round(off - hf, 4),
                                   'via': [round(vc[0], 4), round(vc[1], 4)]}
                        off = round(off + 0.05, 4)
                    if alt:
                        break
                if alt is None:
                    for aw in (0, 1, -1):
                        for w2 in (0.25, 0.2):
                            alt = bent(pad['xy'], net, inw, hf, 1, w2, 0.6, rw, aw)
                            if alt:
                                alt['escape'] += ' (outward stub had no via site)'
                                break
                        if alt:
                            break
                if alt is None:
                    rows[i0:i1], new[n0:n1] = saved_rows, saved_new
                    r.update({'ok': False, 'stub_end_via': 'no legal via site: in its lane within 4.0 mm, within 4.0 mm of the stub end by one bend, '
                                                           'or inward from the land'})
                    continue
                for k_ in ('end', 'straight_beyond_land_mm'):
                    r.pop(k_, None)
                r.update(alt)
                continue
            path, vc, a, L = got
            for p0, p1 in zip(path, path[1:]):
                place_track(p0, p1, net, w)
            place_via(vc, net, 0.6)
            r.update({'escape': r['escape'] + (', stub-end via' if abs(L) <= 0.25 + 1e-9 else ', stub-end via outside its lane'), 'via': [round(vc[0], 4), round(vc[1], 4)], 'via_diameter_mm': 0.6,
                      'stub_end_via_beyond_end_mm': a, 'stub_end_via_lateral_mm': L, 'stub_end_via_jog': len(path) == 3})
        failed_now = [(r['ref'], r['land']) for r in rec if r['kind'] == 'signal' and not r['ok'] and r.get('stub_end_via')]
        stub_pass = {'passes': attempt + 1, 'priority_lands': [list(x) for x in first]}
        if not failed_now or set(failed_now) <= set(first):
            break
        first = first + [x for x in failed_now if x not in first]
    # AGND join: an AGND land that found no escape of its own is joined by B.Cu track to the nearest AGND escape via
    # placed in this class (within 3.0 mm), else to the nearest point of an AGND escape track (within 2.0 mm, off the
    # lands), else to an adjacent AGND land of its row that escaped; the path is the
    # land centre, 0.5, 0.75 or 1.0 mm straight beyond the land end (either side), then straight or one bend
    # (s2_exact.mids). Same exact clearance checks as every other escape track.
    for r in rec:
        if r['ok'] or r['kind'] == 'signal':
            continue
        pad = r['_pad']
        inw, hf, rw = r['_geom']
        c, net = pad['xy'], pad['net']
        vias_ = sorted(((x['at_nm'][0] / 1e6, x['at_nm'][1] / 1e6) for x in rows if x and x['kind'] == 'via' and x['net'] == net),
                       key=lambda v: math.dist(v, c))
        targets = [('via', v) for v in vias_ if math.dist(v, c) <= 3.0 + 1e-9]
        segs_ = [x for x in rows if x and x['kind'] == 'segment' and x['net'] == net]
        pts_ = set()
        for x in segs_:
            a_, b_ = (x['start_nm'][0] / 1e6, x['start_nm'][1] / 1e6), (x['end_nm'][0] / 1e6, x['end_nm'][1] / 1e6)
            k_ = max(1, int(math.dist(a_, b_) / 0.05))
            pts_ |= {(round(a_[0] + (b_[0] - a_[0]) * t / k_, 4), round(a_[1] + (b_[1] - a_[1]) * t / k_, 4)) for t in range(k_ + 1)}
        targets += [('track', q) for q in sorted(pts_, key=lambda q: (math.dist(q, c), q)) if math.dist(q, c) <= 2.0 + 1e-9
                    and not any(pp['poly'].buffer(0.2).contains(Point(q)) for pp in pads if pp['ref'] == r['ref'])]
        targets += [('land', q['_pad']['xy'], q['land']) for q in rec if q['ref'] == r['ref'] and q['ok'] and q['net'] == net
                    and abs(q['land'] - r['land']) == 1]
        heads = [[c, (c[0] + s * inw[0] * (hf + k), c[1] + s * inw[1] * (hf + k))] for k in (0.5, 0.75, 1.0) for s in (-1, 1)]
        got = None
        for t in targets:
            for w in (0.25, 0.2):
                for h in heads:
                    for tail in mids(h[-1], t[1]):
                        path = [q for i, q in enumerate(h[:-1] + tail) if i == 0 or math.dist(q, (h[:-1] + tail)[i - 1]) > 1e-6]
                        if len(path) > 1 and all(track_ok(LineString([p0, p1]), net, w)[0] for p0, p1 in zip(path, path[1:])):
                            got = (t, w, path)
                            break
                    if got:
                        break
                if got:
                    break
            if got:
                break
        if got is None:
            continue
        t, w, path = got
        for p0, p1 in zip(path, path[1:]):
            place_track(p0, p1, net, w)
        r.pop('first_blocks', None)
        r.update({'ok': True, 'escape': 'joined by track to ' + {'via': 'an AGND escape via', 'track': 'an AGND escape track'}.get(t[0]) or f"adjacent AGND land {t[2]}",
                  'width_mm': w, 'straight_beyond_land_mm': round(math.dist(path[0], path[1]) - hf, 4), 'join_target': [round(t[1][0], 4), round(t[1][1], 4)], 'join_path': [[round(a, 4), round(b, 4)] for a, b in path]})
    rows = [x for x in rows if x is not None]
    for r in rec:
        for k_ in ('_span', '_pad', '_geom'):
            r.pop(k_, None)
    for i, row in enumerate(rows):
        row['uuid'] = stable_uuid(BOARD_ID, TAG, f'{i}:' + json.dumps(row, sort_keys=True, separators=(',', ':')))
    Path(prop_p).write_text(json.dumps({'status': 'UNCHECKED PROPOSAL; native DRC required', 'board_sha256': dump['board_sha256'],
                                        'removed_uuids': [], 'copper': rows}, indent=1) + '\n')
    fails = [r for r in rec if not r['ok']]
    stagger = []
    by = {(r['ref'], r['land']): r for r in rec}
    for (ref, land), r in sorted(by.items()):
        q = by.get((ref, land + 1))
        side = lambda x: 'out' if 'outward' in x.get('escape', '') else 'in'
        if q and r.get('via') and q.get('via') and side(r) == side(q):
            stagger.append({'ref': ref, 'lands': [land, land + 1], 'kinds': [r['kind'], q['kind']],
                            'centre_distance_mm': round(math.dist(r['via'], q['via']), 4),
                            'axial_step_mm': round(abs(math.dist(r['via'], q['via']) ** 2 - 0.25) ** 0.5, 4)})
    link_vias = sum(1 for r in rec if r['kind'] == 'signal' and r.get('via'))
    Path(rec_p).write_text(json.dumps({'rule': __doc__.split('Usage')[1].split('\n', 2)[2].strip(), 'lands': rec, 'failed': fails,
                                       'segments': sum(r['kind'] == 'segment' for r in rows), 'vias': sum(r['kind'] == 'via' for r in rows),
                                       'link_stub_end_vias': link_vias, 'stub_end_pass': stub_pass,
                                       'm1_corridors': [{k: v for k, v in c.items() if k != '_g'} for c in corridors],
                                       'forced_inward': sorted([list(x) for x in force_inward]),
                                       'forced_inward_rule': 'a signal land whose outward stub found no via site on an earlier run of this '
                                                             'script escapes inward first (before the AGND lands); at most three runs',
                                       'stagger': {'rule': 'vias of adjacent lanes (0.5 mm apart) on the same side of the row; axial step = '
                                                           'sqrt(centre distance^2 - 0.5^2)', 'pairs': stagger,
                                                   'min_axial_step_mm': min((s['axial_step_mm'] for s in stagger), default=None)}},
                                      indent=1) + '\n')
    print('link stub-end vias', link_vias, 'adjacent via pairs', len(stagger))
    print('lands', len(rec), 'signal ok', sum(r['ok'] for r in rec if r['kind'] == 'signal'), 'agnd ok', sum(r['ok'] for r in rec if r['kind'] != 'signal'),
          'failed', len(fails), 'rows', len(rows))
    for f in fails[:20]:
        print('FAIL', f)
    return {(f['ref'], f['land']) for f in fails if f['kind'] == 'signal'}


def grid_fanout(dump, rows, r, net, w):
    """Stub-end via by grid_router.route (plane-fanout mode, B.Cu only, 0.1 mm raster) on the dump plus the rows so far."""
    import copy
    from scripts.pcbgen import grid_router as GR
    d = copy.deepcopy(dump)
    own = []
    for k, x in enumerate(rows):
        if x is None:
            continue
        u = f'tmp-{k}'
        if x['kind'] == 'segment':
            d['tracks'].append({'uuid': u, 'net': x['net'], 'a': x['start_nm'], 'b': x['end_nm'], 'width': x['width_nm'], 'layer': x['layer']})
        else:
            d['vias'].append({'uuid': u, 'net': x['net'], 'xy': x['at_nm'], 'diameter': x['diameter_nm'], 'drill': x['drill_nm']})
        if x['net'] == net:
            own.append(u)
    land = next(p for p in d['pads'] if p['ref'] == r['ref'] and p['pad'] == str(r['land']))
    d['islands'] = {net: [[land['uuid']] + own]}
    e = r['end']
    res, _ = GR.route(d, nets=[net], clearance=0.2, signal_width=w, rail_width=w, via_diameter=0.6, signal_via_diameter=0.6, via_drill=0.3,
                      hole_clearance=0.25, edge_clearance=0.5, allowed_layers=['B.Cu'], planes={net: 'In2.Cu'}, plane_window_mm=4.0,
                      plane_max_expansions=300_000, max_expansions=300_000, grow={'+12V': 0.05, '-12V': 0.05, '+5V': 0.05, 'AGND': 0.05},
                      log=lambda m: None, bounds_mm=(e[0] - 8, e[1] - 8, e[0] + 8, e[1] + 8))
    good = [x for x in res if x['path']]
    if not good:
        return None
    cr, _ = GR.copper_rows(good, BOARD_ID, 'tmp', via_diameter=0.6, via_drill=0.3)
    for c in cr:
        c.pop('uuid', None)
    return cr if any(c['kind'] == 'via' for c in cr) else None


if __name__ == '__main__':
    force = frozenset()
    for run in range(3):
        failed = main(*sys.argv[1:5], force_inward=force)
        if not failed or failed <= force:
            break
        force = frozenset(force | failed)
