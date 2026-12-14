"""Addendum 11 T5 (DS-381, DS-401): re-seat the front-board parts that fa_stage1c/list_split.py names as physical cases
(front connector field or the first 4.0 mm of the front tail) on JL, JR or P.

Usage: front_reseat.py KEY EXTRACT.json ZONES.json LIST.json OUT_MOVES.json
Host model (shapely), panel frame (KiCad - (100, 50)). A named part takes the nearest pose (own face first, then the
other face for a single-courtyard part; 0, 90, 180, 270 degrees) that keeps: the board outline less 0.25 mm; the rule
areas forbidding footprints or pads on its face; mounting holes (drill radius + 0.25 mm); every other courtyard on its
face and each through-hole pad grown 0.2 mm; the link gate's own test (courtyard box + 0.35 mm on its face,
through-hole pad box + 0.3 mm on the other face) clear of every front connector field and front tail first 4.0 mm on
the board; its DS-339 rows (front_evict/metrics_front.py M1/M2) at the cap, or for a row over its cap on the base,
C1 not growing and C2 within base + 1.0 mm (DS-340); and (DS-403) clear of every active sleeve keep-out on the board:
courtyard box distance not under the front radius, or not at or under 5.0 mm for a ceramic of 0805 or larger
(fixings.py keepout_hits). FRONT_EXTRA (comma-separated) names parts to re-seat besides the list_split cases, such
as the DS-403 sleeve keep-out parts. Lock rows never move. FRONT_SKIP skips poses a scratch DRC rejected. Writes the oracle move list
(a11_t4_feasibility/apply.py). Scratch study; unvalidated draft."""
import json
import math
import os
import re
import sys
from pathlib import Path

from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
import shapely.prepared

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import metrics_front as MF  # noqa: E402

KEY, EXP, ZP, LP, OUT = sys.argv[1:6]
EX = json.loads(Path(EXP).read_text())
ZONES = json.loads(Path(ZP).read_text())
GATE = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
IO = {p['ref']: p for p in json.loads((ROOT / 'design/reports/io-partition.json').read_text())['physical_packages']}
LOCK = {r['ref'] for r in json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']}
OM = json.loads((ROOT / 'design/stack/geometry/parameters.json').read_text())['obstacle_model']
G_CY, G_PAD = OM['own_face_courtyard_growth_mm'], OM['opposite_face_through_hole_pad_growth_mm']
GROUND = ('AGND', 'GND', 'DGND')
RAILS = ('+12V', '-12V', '+5V', '+3V3', '+3.3V', '+5VA', '+10V')


def poly(rings):
    return unary_union([Polygon(r['outer'], r.get('holes') or []).buffer(0) for r in rings])


parts = {}
for f in EX['footprints']:
    pads = [{'pad': p['pad'], 'net': p['net'], 'xy': tuple(p['xy']), 'tht': p['drill_mm'] is not None,
             'g': unary_union([Polygon(r['outer']) for r in p['poly']]) if p['poly'] else None} for p in f['pads']]
    parts[f['ref']] = {'ref': f['ref'], 'side': f['side'], 'xy': tuple(f['xy']),
                       'cy': {s: poly(r) for s, r in f['courtyard'].items() if r}, 'pads': pads}
outer = unary_union([Polygon(o['outer']) for o in EX['outline']])
inner = unary_union([Polygon(h) for o in EX['outline'] for h in o['holes']])
AREA = shapely.prepared.prep(outer.buffer(-0.25).difference(inner.buffer(0.5)).buffer(1e-6))
KEEP = {s: unary_union([Polygon(z['pts']).buffer(0) for z in ZONES if z['rule'] and (z['no_fp'] or z['no_pads'])
                        and s + '.Cu' in z['layers']]) for s in 'FB'}
HOLES = unary_union([Point(h['center']).buffer(h['diameter_mm'] / 2 + 0.25) for h in EX['mounting_holes']])


def tail_first(tail, c, hard=4.0):
    x0, y0, x1, y1 = tail
    if abs(y1 - c[1]) < 1e-6:
        return [x0, max(y0, y1 - hard), x1, y1]
    if abs(y0 - c[3]) < 1e-6:
        return [x0, y0, x1, min(y1, y0 + hard)]
    if abs(x1 - c[0]) < 1e-6:
        return [max(x0, x1 - hard), y0, x1, y1]
    return [x0, y0, min(x1, x0 + hard), y1]


FIELDS = []
for l in GATE['links']:
    if l.get('placed') and not l.get('gone') and l['front_board'] == KEY:
        g = l['geometry']
        FIELDS += [tuple(g['front_connector']), tuple(tail_first(g['front_tail'], g['front_connector']))]
LINK_PARTS = {r for r in parts if r.startswith('J70')}
_FIX = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
SLEEVES = [(f['id'], f['front_xy'][0], f['front_xy'][1], f['keepout_radius_mm'][KEY]) for f in _FIX['fixings']
           if f.get('active') and f['id'].startswith('SLV') and KEY in f['boards']]
CERAMIC_MM = 5.0
_CER = re.compile(r'^C(0805|1206|1210|1812|2220)\b|(2012|3216|3225|4532|5750)Metric')


def ceramic_0805(ref):
    lb = (IO.get(ref) or {}).get('footprint', '').split(':')[-1]
    return ref.startswith('C') and not ref.startswith('CN') and bool(_CER.search(lb))


def sleeve_ok(q):
    bs = [g.bounds for g in q['cy'].values() if g is not None]
    if not bs:
        return True
    b = (min(x[0] for x in bs), min(x[1] for x in bs), max(x[2] for x in bs), max(x[3] for x in bs))
    cer = ceramic_0805(q['ref'])
    for _, x, y, r in SLEEVES:
        d = math.hypot(max(b[0] - x, 0.0, x - b[2]), max(b[1] - y, 0.0, y - b[3]))
        # 0.02 mm margin: fixings.py reads courtyard boxes rounded to 0.01 mm
        if d < r + 0.02 or (cer and d <= CERAMIC_MM + 0.02):
            return False
    return True


def gate_ok(p):
    other = {'F': 'B', 'B': 'F'}[p['side']]
    boxes = [(s, g.bounds, G_CY) for s, g in p['cy'].items() if g is not None]
    boxes += [(other, pd['g'].bounds, G_PAD) for pd in p['pads'] if pd['tht'] and pd['g'] is not None]
    for s, b, m in boxes:
        if s != 'B':
            continue
        b = (b[0] - m, b[1] - m, b[2] + m, b[3] + m)
        for r in FIELDS:
            if b[0] < r[2] and r[0] < b[2] and b[1] < r[3] and r[1] < b[3]:
                return False
    return True


def pose(p, dx, dy, flip, rot, origin=None):
    x0, y0 = origin or p['xy']
    sw = {'F': 'B', 'B': 'F'}

    def tf(g):
        if g is None:
            return None
        if flip:
            g = affinity.scale(g, xfact=-1, yfact=1, origin=(x0, y0))
        if rot:
            g = affinity.rotate(g, -rot, origin=(x0, y0))
        return affinity.translate(g, dx, dy)

    def tp(c):
        x, y = c
        if flip:
            x = 2 * x0 - x
        a = math.radians(-rot)
        xx, yy = x - x0, y - y0
        return (x0 + xx * math.cos(a) - yy * math.sin(a) + dx, y0 + xx * math.sin(a) + yy * math.cos(a) + dy)
    q = dict(p)
    q['cy'] = {(sw[s] if flip else s): tf(g) for s, g in p['cy'].items()}
    q['pads'] = [dict(pd, g=tf(pd['g']), xy=tp(pd['xy'])) for pd in p['pads']]
    q['side'] = sw[p['side']] if flip else p['side']
    q['xy'] = tp(p['xy'])
    return q


# DS-339 rows on this board (the canonical measure's rules)
NET = {}
for r, p in parts.items():
    for pd in p['pads']:
        if pd['net']:
            NET.setdefault(pd['net'], set()).add(r)


def sig(net):
    return bool(net) and net not in RAILS and net not in GROUND and not net.startswith('unconnected')


ROWS = []
for c, o in IO.items():
    u = o.get('decouples_ref')
    if c in parts and u in parts:
        ROWS.append(('C1', u, None, c, 3.0))
for u in parts:
    k = MF.amp_key((IO.get(u) or {}).get('mpn'))
    if not k:
        continue
    pn = {pd['pad']: pd for pd in parts[u]['pads']}
    for ip, op in MF.AMP_PINS[k]['pairs'].items():
        if ip in pn and sig(pn[ip]['net']) and not (op in pn and pn[op]['net'] == pn[ip]['net']):
            ROWS += [('C2', u, ip, r, 5.0) for r in sorted(NET[pn[ip]['net']]) if r != u]


def dist(st, row):
    cls, u, ip, r, cap = row
    U, R = st[u], st[r]
    if cls == 'C1':
        ds = [math.dist(a['xy'], b['xy']) for a in R['pads'] for b in U['pads'] if a['net'] == b['net'] and a['net'] and a['net'] not in GROUND]
        d = min(ds) if ds else float('inf')
    else:
        ipad = next(p for p in U['pads'] if p['pad'] == ip)
        d = max(math.dist(p['xy'], ipad['xy']) for p in R['pads'] if p['net'] == ipad['net'])
    return d, U['side'] == R['side']


def rows_ok(st, ref):
    for row in ROWS:
        if ref not in (row[1], row[3]):
            continue
        d, same = dist(st, row)
        b, bsame = dist(parts, row)
        if row[0] == 'C1':
            cap = max(3.0, b)
        else:
            cap = 5.0 if (b <= 5.0 + 1e-9 and bsame) else max(5.0, b + 1.0)
        if (bsame and not same) or d > cap + 1e-9:
            return False
    return True


def legal(st, q):
    if not gate_ok(q) or not sleeve_ok(q):
        return False
    for s, g in q['cy'].items():
        if g is None:
            continue
        if not AREA.contains(g) or KEEP[s].intersects(g) or HOLES.intersects(g):
            return False
        gg = g.buffer(1e-4)
        for o, p in st.items():
            if o == q['ref']:
                continue
            og = p['cy'].get(s)
            if og is not None and og.intersects(gg):
                return False
            for pd in p['pads']:
                if pd['tht'] and pd['g'] is not None and pd['g'].buffer(0.2).intersects(g):
                    return False
    return True


def offsets(R, step):
    n = int(R / step)
    o = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if (i * i + j * j) * step * step <= R * R]
    return sorted(o, key=lambda t: (t[0] ** 2 + t[1] ** 2, t))


def movable(r):
    return r in parts and r not in LOCK and r not in LINK_PARTS


def c1_group(ref):
    """The named part with its C1 partners: an IC with its bypass caps, or a cap with its IC and the IC's other caps."""
    ics = {r[1] for r in ROWS if r[0] == 'C1' and r[3] == ref} | ({ref} if any(r[0] == 'C1' and r[1] == ref for r in ROWS) else set())
    g = {ref} | ics | {r[3] for r in ROWS if r[0] == 'C1' and r[1] in ics}
    return sorted(m for m in g if movable(m)) if all(movable(m) for m in g) else None


def try_group(st, members, dx, dy, rot, origin):
    qs = {}
    for m in members:
        q = pose(st[m], dx, dy, False, rot, origin)
        q['ref'] = m
        qs[m] = q
    rest = {o: v for o, v in st.items() if o not in qs}
    for m, q in qs.items():
        near = {o: v for o, v in rest.items() if math.dist(v['xy'], q['xy']) < 25}
        near.update({o: v for o, v in qs.items() if o != m})
        if not legal(near, q):
            return None
    nst = {**st, **qs}
    return qs if all(rows_ok(nst, m) for m in members) else None


def blockers(st, q):
    """Movable parts whose courtyard or through-hole pad meets q, or None when q fails on anything else."""
    if not gate_ok(q) or not sleeve_ok(q):
        return None
    out = set()
    for s, g in q['cy'].items():
        if g is None:
            continue
        if not AREA.contains(g) or KEEP[s].intersects(g) or HOLES.intersects(g):
            return None
        gg = g.buffer(1e-4)
        for o, p in st.items():
            if o == q['ref']:
                continue
            og = p['cy'].get(s)
            hit = (og is not None and og.intersects(gg)) or any(
                pd['tht'] and pd['g'] is not None and pd['g'].buffer(0.2).intersects(g) for pd in p['pads'])
            if hit:
                if not movable(o):
                    return None
                out.add(o)
    return out


# FRONT_SKIP: {ref: [[dx, dy, flip, rot], ...]} poses of a named part (or of the part that leads its group) that a
# scratch DRC showed adding a silkscreen row; the next pose is taken instead (DS-403 (2): 0 new copper-independent rows)
SKIP = json.loads(Path(os.environ['FRONT_SKIP']).read_text()) if os.environ.get('FRONT_SKIP') else {}


# FRONT_ONLY: {ref: [[dx, dy, flip, rot], ...]} restricts a named part (or group lead) to poses that the KiCad silkscreen
# screen (silk_eval.py) accepted; FRONT_DUMP=OUT:REF:N writes up to N group poses of REF that pass every other test,
# for that evaluation, and stops.
ONLY = json.loads(Path(os.environ['FRONT_ONLY']).read_text()) if os.environ.get('FRONT_ONLY') else {}
DUMP = os.environ.get('FRONT_DUMP', '').split(':') if os.environ.get('FRONT_DUMP') else None


def skip(ref, dx, dy, flip, rot):
    if ref in ONLY and not any(abs(a - dx) < 1e-6 and abs(b - dy) < 1e-6 and bool(f) == bool(flip) and r == rot
                               for a, b, f, r in ONLY[ref]):
        return True
    return any(abs(a - dx) < 1e-6 and abs(b - dy) < 1e-6 and bool(f) == bool(flip) and r == rot
               for a, b, f, r in SKIP.get(ref, []))


def single_site(st, ref, R=15.0, step=0.25, exclude=()):
    p = st[ref]
    single = len(p['cy']) == 1 and not any(pd['tht'] for pd in p['pads'])
    for flip in ((False, True) if single else (False,)):
        for dx, dy in offsets(R, step):
            for rot in (0, 90, 180, 270):
                if skip(ref, dx, dy, flip, rot):
                    continue
                q = pose(p, dx, dy, flip, rot)
                q['ref'] = ref
                near = {o: v for o, v in st.items() if math.dist(v['xy'], q['xy']) < 25 and o not in exclude}
                if legal(near, q) and rows_ok({**st, ref: q}, ref):
                    return q, {'dx': round(dx, 4), 'dy': round(dy, 4), 'flip': flip, 'rot': rot}
    return None


lst = json.loads(Path(LP).read_text())['physical']['rows']
EXTRA = {r for r in os.environ.get('FRONT_EXTRA', '').split(',') if r}
assert not (EXTRA & LOCK), ('lock rows named', EXTRA & LOCK)
# a named IC goes before the named capacitors, so that its C1 group can still move as one
todo = sorted(({h['part'] for r in lst for h in r['cases'] if h['board'] == KEY} | (EXTRA & set(parts))) - LOCK - LINK_PARTS,
              key=lambda r: (not r.startswith('U'), r))
st = dict(parts)
moves, unseated, how = {}, [], {}


def delta(m, q):
    """The oracle move of a member whose new pose q came from a rigid transform: own-origin rotation plus translation."""
    rot = q.get('_rot', 0)
    return {'dx': round(q['xy'][0] - parts[m]['xy'][0], 4), 'dy': round(q['xy'][1] - parts[m]['xy'][1], 4), 'flip': False, 'rot': rot}


for ref in todo:
    if ref in moves:
        continue
    got = single_site(st, ref)
    if got:
        st[ref] = got[0]
        moves[ref] = got[1]
        how[ref] = 'single'
        print(ref, 'single', got[1], flush=True)
        continue
    grp = c1_group(ref)
    done = False
    if DUMP and ref == DUMP[1] and grp:
        cands = []
        for dx, dy in offsets(15.0, 0.25):
            for rot in (0, 90, 180, 270):
                qs = try_group(st, grp, dx, dy, rot, parts[ref]['xy'])
                if qs:
                    for q in qs.values():
                        q['_rot'] = rot
                    cands.append({'pose': [dx, dy, False, rot], 'moves': {m: delta(m, q) for m, q in qs.items()}})
            if len(cands) >= int(DUMP[2]):
                break
        Path(DUMP[0]).write_text(json.dumps(cands, indent=1) + '\n')
        raise SystemExit('dumped %d group poses of %s' % (len(cands), ref))
    if grp and len(grp) > 1 and not (set(grp) & set(moves)):
        for dx, dy in offsets(15.0, 0.25):
            for rot in (0, 90, 180, 270):
                if skip(ref, dx, dy, False, rot):
                    continue
                qs = try_group(st, grp, dx, dy, rot, parts[ref]['xy'])
                if qs:
                    for m, q in qs.items():
                        q['_rot'] = rot
                        st[m] = q
                        moves[m] = delta(m, q)
                        how[m] = 'group with ' + ref
                    done = True
                    break
            if done:
                break
    if done:
        print(ref, 'group', grp, flush=True)
        continue
    # one displacement: a pose that meets only movable, un-named parts, each of which re-seats nearby
    p = st[ref]
    tries = 0
    for dx, dy in offsets(10.0, 0.25):
        for rot in (0, 90, 180, 270):
            if skip(ref, dx, dy, False, rot):
                continue
            q = pose(p, dx, dy, False, rot)
            q['ref'] = ref
            if tries >= 150 or not rows_ok({**st, ref: q}, ref):
                continue
            near = {o: v for o, v in st.items() if math.dist(v['xy'], q['xy']) < 25}
            b = blockers(near, q)
            if b is None or not b or len(b) > 2 or (b & set(todo)) or (b & set(moves)):
                continue
            tries += 1
            trial = {**st, ref: q}
            sub = {}
            for o in sorted(b):
                got = single_site(trial, o, R=4.0)
                if got:
                    trial[o] = got[0]
                    sub[o] = got[1]
                    continue
                # a blocker with C1 partners moves with them as one rigid group
                og = c1_group(o)
                if og and len(og) > 1 and not (set(og) & (set(todo) | set(moves) | {ref})):
                    for gdx, gdy in offsets(4.0, 0.25):
                        for grot in (0, 90, 180, 270):
                            qs = try_group(trial, og, gdx, gdy, grot, parts[o]['xy'])
                            if qs:
                                break
                        if qs:
                            break
                    if qs:
                        for m, qq in qs.items():
                            qq['_rot'] = grot
                            trial[m] = qq
                            sub[m] = delta(m, qq)
                        continue
                break
            else:
                if all(rows_ok(trial, m) for m in [ref, *sub]):
                    st = trial
                    moves[ref] = {'dx': round(dx, 4), 'dy': round(dy, 4), 'flip': False, 'rot': rot}
                    how[ref] = 'single after displacing ' + ','.join(sorted(sub))
                    for o, mv in sub.items():
                        moves[o] = mv
                        how[o] = 'displaced by ' + ref
                    done = True
            if done:
                break
        if done:
            break
    if done:
        print(ref, how[ref], flush=True)
        continue
    if not done:
        # the part with the amplifier of its C2 rows and that amplifier's bypass capacitors, as one rigid group
        amps = sorted({r[1] for r in ROWS if r[0] == 'C2' and r[3] == ref})
        rg = {ref} | set(amps) | {r[3] for r in ROWS if r[0] == 'C1' and r[1] in amps}
        if amps and all(movable(m) for m in rg) and not (rg & set(moves)):
            grp = sorted(rg)
            for dx, dy in offsets(15.0, 0.25):
                for rot in (0, 90, 180, 270):
                    if skip(ref, dx, dy, False, rot):
                        continue
                    qs = try_group(st, grp, dx, dy, rot, parts[ref]['xy'])
                    if qs:
                        for m, q in qs.items():
                            q['_rot'] = rot
                            st[m] = q
                            moves[m] = delta(m, q)
                            how[m] = 'row group with ' + ref
                        done = True
                        break
                if done:
                    break
    if done:
        print(ref, 'row group', grp, flush=True)
        continue
    unseated.append(ref)
    print(ref, 'UNSEATED', flush=True)
Path(OUT).write_text(json.dumps({'board': KEY, 'moves': moves, 'how': how, 'absolute': {}, 'unseated': unseated,
                                 'named': todo}, indent=1) + '\n')
print(KEY, 'named', len(todo), 'moved', len(moves), 'unseated', unseated)
