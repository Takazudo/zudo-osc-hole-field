"""Addendum 11 T5 (step 5d, DS-381, DS-397): plan the K re-seat on the host model (model.py, fast.py).

Order:
1. The two FH12 K ends whose poses differ from their link records take the record pose (origin 0.3 mm from the
   K field centre away from the tail; angle +x -90, -x 90, -y 0, +y 180).
1a. DS-401 (2) compromise stage for the nine named parts (COMP), those without a staged S3 partner first: the part
   takes the legal site with the smallest worst C2 overage, searched within 30 mm of its base pose and within 10 mm
   of each C2 partner pad, on either face (its bypass capacitors move with it to the same face, C1 3.0 mm hard);
   movable C2 partners return to their pose or follow; every C2 row of the part is at most 10.0 mm (C2_BOUND) and on
   the same face where the base is (RV5105 waived, rear face). D5222 and D5227 (partner U5213, S3) run after step 3.
   A part with no such site goes to step 4 and is returned alone when it stays unseated.
2. Violators: every non-S3 part that meets a static obstacle (edge, G3 slot keep-out, rule area, hole, K field,
   actuator strip, latch band, the link gate's own slot/field/latch test), a connector, or a pre-existing courtyard
   overlap re-seats: alone (own face, other face, either face; instance region, unassigned area, anywhere), then as
   a leader with its broken DS-339 row partners following to their anchor pads, then as a rigid row group.
3. S3 blocks (k-block-relocation.json panel-tie blocks), largest first: IC sites nearest the staged position with
   backtracking; seated row partners of the IC follow; C1 3.0 mm and C2 5.0 mm members on the IC face at their
   anchor pads; other members near their row anchors or the IC. Then the staged members of the other blocks.
4. Second pass and local repair (evicting at most two movable blockers) over the unseated; an unseated part then
   takes a legal site with its rows not met and is listed (gate K1: target 0, at most 3).
A re-seated K trimmer stays on the rear face (calibration access, DS-380); the O2 and O4 SUB pair sites on K F are
kept free (moved parts only, DS-401 (3)). PLAN_K_LIST (a list_split.py output) adds the parts it names as physical
cases on K. Writes WORK/moves.json (oracle move list for a11_t4_feasibility/apply.py) and WORK/plan.json, whose
`compromise` holds, per seated named part, its group, followers, worst overage and every C2 row over 5.0 mm.
Env: PLAN_K_DEBUG (refs), PLAN_K_RESUME (repair | final: resume from WORK/moves.json), PLAN_K_LIST.
Scratch study; unvalidated draft; nothing adopted."""
import json
import math
import sys
import os
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402
import fast as F  # noqa: E402
from shapely import affinity  # noqa: E402

T0 = time.time()
ANGLE = {'+x': -90.0, '-x': 90.0, '-y': 0.0, '+y': 180.0}


def tail_dir(c, t):
    cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
    tx, ty = (t[0] + t[2]) / 2, (t[1] + t[3]) / 2
    if abs(tx - cx) * (c[3] - c[1] + 1e-9) >= abs(ty - cy) * (c[2] - c[0] + 1e-9):
        return '+x' if tx > cx else '-x'
    return '+y' if ty > cy else '-y'


def fh12_targets(poses):
    """{ref: (x, y, kicad angle)} for every K FH12 end, from the link-gate record."""
    k_ends = {r: p for r, p in poses.items() if r.startswith('J70') and r.endswith('02')}
    out = {}
    for link in M.GATE['links']:
        if not link.get('placed') or link.get('gone'):
            continue
        c, t = link['geometry']['K_connector'], link['geometry']['K_tail']
        cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        d = tail_dir(c, t)
        ox, oy = {'+x': (-.3, 0), '-x': (.3, 0), '+y': (0, -.3), '-y': (0, .3)}[d]
        ref = min(k_ends, key=lambda r: (k_ends[r]['x_mm'] - cx) ** 2 + (k_ends[r]['y_mm'] - cy) ** 2)
        out[ref] = (round(cx + ox, 4), round(cy + oy, 4), ANGLE[d], link['id'])
    return out


RETAINED = json.loads((M.ROOT / 'design/partition/retained-placement/osc-core.json').read_text())['poses']
TARGETS = fh12_targets(RETAINED)
S3 = set(M.staged())
BLOCKS = [b for b in M.RELOC['blocks'] if b.get('panel_tie')]

st = dict(M.parts)
B = M.Board(st)
moves, absolute, report, unseated = {}, {}, {}, []

# ---------------------------------------------------------------- FH12 K ends to their record poses
for ref, (x, y, ang, lid) in sorted(TARGETS.items()):
    cur = RETAINED[ref]
    if abs(cur['x_mm'] - x) < 1e-3 and abs(cur['y_mm'] - y) < 1e-3 and (cur['kicad_orientation_deg'] - ang) % 360 == 0:
        continue
    p = st[ref]
    rot = (ang - cur['kicad_orientation_deg'] + 180) % 360 - 180
    q = M.pose(p, round(x + 100 - (p['xy'][0] + 100), 6), round(y - p['xy'][1], 6), False, rot)
    absolute[ref] = {'x': x + 100, 'y': y + 50, 'rot': ang, 'side': 'B.Cu'}
    q['pose'] = {'absolute': [x, y, ang]}
    st[ref] = q
    report[ref] = {'kind': 'FH12 record pose', 'link': lid, 'from': [cur['x_mm'], cur['y_mm'], cur['kicad_orientation_deg']],
                   'to': [x, y, ang]}
B = M.Board(st)


# ---------------------------------------------------------------- helpers
_GEO = {}


def geo(ref, flip, rot):
    """Courtyards of ref posed with flip/rot at its own position (cached), before translation."""
    k = (ref, flip, rot)
    if k not in _GEO:
        _GEO[k] = M.pose(M.parts[ref], 0, 0, flip, rot)
    return _GEO[k]


def at(ref, dx, dy, flip, rot):
    g = geo(ref, flip, rot)
    q = dict(g)
    q['cy'] = {s: (affinity.translate(c, dx, dy) if c is not None else None) for s, c in g['cy'].items()}
    q['ref'] = ref
    return q


def full(ref, dx, dy, flip, rot):
    q = M.pose(M.parts[ref], dx, dy, flip, rot)
    return q


ROWS = {}


def rows_of(ref):
    if ref not in ROWS:
        ROWS[ref] = {r for r in M.group_rows([ref]) if r[1] in st and r[3] in st}
        for c, o in M.IO.items():
            if o.get('decouples_ref') and c == ref and o['decouples_ref'] in st:
                ROWS[ref].add(('C1', o['decouples_ref'], None, c, 3.0))
    return ROWS[ref]


ALL_ROWS = M.group_rows(list(st))
ROWS_BY = {}
for row in ALL_ROWS:
    ROWS_BY.setdefault(row[1], set()).add(row)
    ROWS_BY.setdefault(row[3], set()).add(row)


# DS-401 (2): C2 rows of these nine parts are measured compromises up to C2_BOUND; RV5105 keeps the rear face
COMP = ('U2115', 'U8110', 'U2209', 'U2216', 'U2316', 'D8414', 'RV5105', 'D5222', 'D5227')
# DS-403 (1): the SLV-R1 keep-out ICs re-seat in their own instance region in the same compromise mode (their bypass
# capacitors C128 and C220 travel with them; C205 re-seats as a violator)
DS403 = ('U116', 'U213', 'U215')
COMP = COMP + DS403
C2_BOUND = 10.0
FACE_WAIVED = ('RV5105',)
DS340_C2_GROWTH = 1.0


def comp_row(row):
    return row[0] == 'C2' and (row[1] in COMP or row[3] in COMP)


def row_cap(row, b, bsame, strict_cap):
    """DS-339 cap of a row: S3 rows and strict calls at the cap; C1 may not grow past its base (DS-340); a C2 row over
    its cap on the base may reach base + 1.0 mm (DS-340); a compromise row (DS-401) up to C2_BOUND."""
    if comp_row(row):
        return C2_BOUND
    if strict_cap or row[1] in S3 or row[3] in S3:
        return row[4]
    if row[0] == 'C1':
        return max(row[4], b)
    return row[4] if (b <= row[4] + 1e-9 and bsame) else max(row[4], b + DS340_C2_GROWTH)


def rows_ok(state, refs, base, strict_cap=False):
    for row in {r for x in refs for r in ROWS_BY.get(x, ())}:
        if row[1] not in state or row[3] not in state:
            continue
        if any(e in SKIP and e not in refs for e in (row[1], row[3])):
            continue  # the other end is not seated yet; the row is checked when it is
        d, same = M.row_dist(state, row)
        b, bsame = M.row_dist(base, row)
        cap = row_cap(row, b, bsame, strict_cap)
        waived = row[0] == 'C2' and (row[1] in FACE_WAIVED or row[3] in FACE_WAIVED)
        if (not same and not waived and (bsame or strict_cap or row[1] in S3 or row[3] in S3)) or d > cap + 1e-9:
            return False
    return True


def search(ref, R, faces, strict, rots=(0,), target=None, step=0.25, extra_ok=None):
    """Nearest legal pose of ref (to target, default its position); vectorized screen (fast.py)."""
    x0, y0 = M.parts[ref]['xy']
    return F.search(B, geo, full, ref, x0, y0, R, faces, strict, rots, target or st[ref]['xy'], step, extra_ok)


def search_slow(ref, R, faces, strict, rots=(0,), target=None, step=0.25, extra_ok=None):
    """Reference implementation of search (model.Board.why_not per offset)."""
    p = st[ref]
    x0, y0 = p['xy']
    tx, ty = target or (x0, y0)
    for dx0, dy0 in M.offsets(R, step):
        dx, dy = round(tx - x0 + dx0, 4), round(ty - y0 + dy0, 4)
        for flip in faces:
            for rot in rots:
                q = at(ref, dx, dy, flip, rot)
                if B.why_not(q, strict) is None:
                    f = full(ref, dx, dy, flip, rot)
                    if extra_ok is None or extra_ok(f):
                        return f, (dx, dy, flip, rot)
    return None, None


TX = {}


def tx_save(r):
    TX.setdefault(r, (st[r], moves.get(r), report.get(r), r in SKIP, B.st.get(r)))


def tx_rollback():
    for r, (s_, mv, rep, sk, bs) in TX.items():
        st[r] = s_
        moves.pop(r, None)
        report.pop(r, None)
        if mv is not None:
            moves[r] = mv
            report[r] = rep
        if sk:
            SKIP.add(r)
        else:
            SKIP.discard(r)
        if bs is None:
            B.st.pop(r, None)
        else:
            B.st[r] = bs
    TX.clear()
    B.rebuild(SKIP)


def lift(r):
    """Take a seated part off the board so it can be re-seated (inside a transaction)."""
    tx_save(r)
    SKIP.add(r)
    B.st.pop(r, None)
    B.rebuild(SKIP)


def commit(ref, f, mv, kind):
    tx_save(ref)
    SKIP.discard(ref)
    base_xy = M.parts[ref]['xy']
    st[ref] = f
    B.st[ref] = f
    B.add(f)
    moves[ref] = {'dx': mv[0], 'dy': mv[1], 'flip': mv[2], 'rot': mv[3]}
    report[ref] = {'kind': kind, 'move_mm': round(math.hypot(mv[0], mv[1]), 3), 'flip': mv[2], 'rot': mv[3],
                   'side': f['side'], 'from': list(base_xy), 'to': list(f['xy'])}


BASE = dict(M.parts)
SKIP = set()


# ---------------------------------------------------------------- violators (non-S3)
def violation(ref, state, board):
    p = state[ref]
    if ref.startswith('MH_') or ref in M.CONNECTORS:
        return None
    w = M.gate_why(ref, p, sub=ref in report)
    if w:
        return w
    for s, g in p['cy'].items():
        if g is None:
            continue
        w = M.static_why(ref, s, g)
        if w:
            return w
        gg = g.buffer(-0.01)
        for i in board.tree[s].query(gg):
            o, og = board.cys[s][i]
            if o != ref and og.intersects(gg) and (o in M.CONNECTORS or o in report):
                return 'courtyard ' + o
    return None


def movable_pre(o):
    return not (o in M.LOCKED or o in M.CONNECTORS or o.startswith('MH_'))


B.rebuild(S3)
viol = sorted(r for r in st if r not in S3 and violation(r, st, B))
# seated pairs whose courtyards already overlap (pre-existing on K): the smaller movable part of each pair re-seats
OVERLAP = []
for s_ in 'FB':
    for r, g in B.cys[s_]:
        if r in S3 or r in viol:
            continue
        for i in B.tree[s_].query(g.buffer(-0.01)):
            o, og = B.cys[s_][i]
            if o <= r or o in S3 or o in viol or not og.intersects(g.buffer(-0.01)):
                continue
            pair = sorted((r, o), key=lambda x: (not movable_pre(x), sum(gg.area for gg in M.parts[x]['cy'].values() if gg is not None), x))
            OVERLAP.append(pair)
viol = sorted(set(viol) | {p_[0] for p_ in OVERLAP if movable_pre(p_[0])})
# the physical cases of fa_stage1c/list_split.py on the base boards (K rows): each named K part re-seats
LIST_PATH = os.environ.get('PLAN_K_LIST')
LISTED = set()
if LIST_PATH:
    for _row in json.loads(Path(LIST_PATH).read_text())['physical']['rows']:
        LISTED |= {h['part'] for h in _row['cases'] if h['board'] == 'K' and h['part'] in st and movable_pre(h['part'])}
viol = sorted(set(viol) | (LISTED - S3))
print('listed physical K parts', len(LISTED), 'not yet violators', len(LISTED - S3), flush=True)
print('pre-existing overlaps', OVERLAP, flush=True)
locked = [r for r in viol if r in M.LOCKED]
if locked:
    raise SystemExit('STOP: lock rows meet an obstacle: ' + ' '.join(locked))
print('violators', len(viol), round(time.time() - T0, 1), flush=True)
SKIP.clear()
SKIP.update(S3 | set(viol))
B.rebuild(SKIP)
ADJ = {}
for row in ALL_ROWS:
    if row[1] in S3 or row[3] in S3:
        continue
    ADJ.setdefault(row[1], set()).add(row[3])
    ADJ.setdefault(row[3], set()).add(row[1])


def group_pose(refs, flip, rot):
    """Rigid group transform about the group centroid: {ref: (ddx, ddy)} at zero translation."""
    xs = [st[r]['xy'] for r in refs]
    cx, cy = sum(x for x, _ in xs) / len(xs), sum(y for _, y in xs) / len(xs)
    a = math.radians(-rot)
    out = {}
    for r in refs:
        x, y = st[r]['xy']
        u, v = x - cx, y - cy
        if flip:
            u = -u
        u, v = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
        out[r] = (cx + u - x, cy + v - y)
    return out


def group_search(refs, R, faces, strict, step):
    import numpy as np
    B.rebuild(SKIP | set(refs))
    D = np.round(F.offsets(R, step), 4)
    cands = []
    k = 0
    for flip in faces:
        for rot in (0, 90, 180, 270):
            gp = group_pose(refs, flip, rot)
            m = np.ones(len(D), bool)
            for r in refs:
                q = geo_at(r, gp[r], flip, rot)
                m &= F.legal_mask(B, r, q, D, strict)
                if not m.any():
                    break
            for i in np.nonzero(m)[0]:
                cands.append((int(i), k, flip, rot, gp))
            k += 1
    cands.sort(key=lambda t: t[:2])
    for i, _, flip, rot, gp in cands:
        fs = {r: full(r, round(gp[r][0] + float(D[i][0]), 4), round(gp[r][1] + float(D[i][1]), 4), flip, rot) for r in refs}
        for r in refs:
            fs[r]['ref'] = r
        if rows_ok({**st, **fs}, refs, BASE):
            return fs, (flip, rot)
    return None, None


def geo_at(ref, dd, flip, rot):
    """Part posed with flip/rot at its base position plus the group offset dd (no candidate translation)."""
    return M.pose(M.parts[ref], round(dd[0], 6), round(dd[1], 6), flip, rot)


def pin_xy(m, a):
    """The pad of anchor a (as posed now) that member m's row to a is measured to; a's origin when none."""
    pads = st[a]['pads']
    for row in sorted(ROWS_BY.get(m, ()), key=str):
        if a not in (row[1], row[3]):
            continue
        if row[0] == 'C2' and row[2]:
            p = next((q for q in pads if q['pad'] == row[2]), None)
            if p:
                return p['xy']
        if row[0] == 'C1':
            cap = row[3]
            nets = {q['net'] for q in st[cap]['pads']} - set(M.GROUND) - {None, ''}
            p = next((q for q in pads if q['net'] in nets), None)
            if p:
                return p['xy']
    return st[a]['xy']


def place_member(m, cx, cy, faces, radii, strict_cap=True):
    for R, strict in radii:
        g, mv2 = search(m, R, faces, strict, rots=(0, 90, 180, 270), target=(cx, cy), step=0.25 if R <= 8 else 0.5,
                        extra_ok=lambda q: rows_ok({**st, q['ref']: q}, [q['ref']], BASE, strict_cap=strict_cap))
        if g is not None:
            return g, mv2
    return None, None


FAILWHY = []


def leaders_of(ref):
    us = sorted({row[1] for row in ROWS_BY.get(ref, ()) if row[3] == ref and row[1] != ref and row[1] not in S3})
    return [ref] + [u for u in us if u not in M.LOCKED and u not in M.CONNECTORS and u not in moves and u not in COMP]


def follow(L, ref, cx, cy, side):
    """Re-seat each partner of leader L whose row is broken (and ref) near L; False when one fails."""
    def tight(o):
        caps = [r[4] for r in ROWS_BY.get(o, ()) if L in (r[1], r[3])]
        return (min(caps) if caps else 99.0, -sum(g.area for g in M.parts[o]['cy'].values() if g is not None), o)
    todo = sorted({o for o in ADJ.get(L, ()) | {ref} if o != L and o not in S3}, key=tight)
    for o in todo:
        if o in COMP and o != ref:
            continue  # seated in the DS-401 compromise stage
        if o in moves and o != ref and rows_ok(st, [L, o], BASE):
            continue
        if o not in SKIP and o != ref and rows_ok(st, [L, o], BASE) and not violation(o, st, B):
            continue
        if o in M.LOCKED or o in M.CONNECTORS or o.startswith('MH_'):
            FAILWHY.append((o, 'fixed'))
            return False
        if o not in SKIP:
            lift(o)
        want_flip = side != M.parts[o]['side']
        faces = (want_flip,) if len(M.parts[o]['cy']) > 1 or ADJ.get(o, set()) & {L} else (want_flip, not want_flip)
        g, mv2 = place_member(o, *pin_xy(o, L), faces, ((6.0, None), (14.0, None)), strict_cap=False)
        if g is None:
            FAILWHY.append((o, 'no site'))
            return False
        commit(o, g, mv2, 'follows ' + L)
    return ref in moves


def lead(ref, R=25.0, trials=12):
    for L in leaders_of(ref):
        if DBG:
            print('  leader', ref, L, flush=True)
        TX.clear()
        lift(L)
        single = len(M.parts[L]['cy']) == 1
        cl = F.candidates(B, geo, L, *M.parts[L]['xy'], R, (False, True) if single else (False,), None,
                          (0, 90, 180, 270), target=st[L]['xy'], step=0.5)
        tried = []
        for site in cl:
            if len(tried) >= trials:
                break
            dx, dy, flip, rot = site
            if any(abs(dx - a) < 2.0 and abs(dy - b) < 2.0 for a, b, _, _ in tried):
                continue
            tried.append(site)
            f = full(L, dx, dy, flip, rot)
            f['ref'] = L
            commit(L, f, site, 'leads ' + ref)
            okf = follow(L, ref, *f['xy'], f['side'])
            if DBG:
                print('  lead', ref, 'L', L, 'site', site, 'ok', okf, 'fail', FAILWHY, flush=True)
            FAILWHY.clear()
            if okf:
                return True
            keep = TX.pop(L)
            tx_rollback()
            lift(L)
            TX[L] = keep
        tx_rollback()
    return False


DBG = os.environ.get('PLAN_K_DEBUG', '').split()
RESUME = os.environ.get('PLAN_K_RESUME')


def movable(o):
    return o not in COMP and not (o in M.LOCKED or o in M.CONNECTORS or o.startswith('MH_') or o in M.parts and o in TARGETS)


# ---------------------------------------------------------------- DS-401 (2) compromise stage
COMPROMISE = {}


CWHY = __import__('collections').Counter()


def comp_eval(state, refs):
    """(worst overage, rows over the cap) of the C2 rows of refs to seated parts, or None when a row breaks its bound,
    its face rule, or any other row of refs breaks its own cap."""
    over, worst = [], 0.0
    for row in sorted({r for x in refs for r in ROWS_BY.get(x, ())}, key=str):
        a, b_ = row[1], row[3]
        if a not in state or b_ not in state or any(e in SKIP and e not in refs for e in (a, b_)):
            continue
        if not comp_row(row):
            continue
        d, same = M.row_dist(state, row)
        bsame = M.row_dist(BASE, row)[1]
        waived = a in FACE_WAIVED or b_ in FACE_WAIVED
        face_bad = bsame and not same and not waived
        if face_bad or d > C2_BOUND + 1e-9:
            CWHY[('face' if face_bad else 'bound', a, row[2], b_)] += 1
            return None
        if d > row[4] + 1e-9:
            worst = max(worst, d - row[4])
            over.append({'part': b_, 'partner': a, 'pin': row[2], 'distance_mm': round(d, 3), 'cap_mm': row[4],
                         'bound_mm': C2_BOUND, 'same_face': same, 'same_face_on_base': bsame, 'face_rule_waived': waived})
    if not rows_ok(state, refs, BASE):
        CWHY[('rows',)] += 1
        return None
    return worst, over


def comp_seat(ref, n_try=40):
    """DS-401 (2): the IC (or part) takes the legal site with the smallest worst C2 overage; its bypass capacitors
    then each take the nearest legal site within their 3.0 mm C1 cap on the IC's face (C1 stays hard). Candidate
    sites lie within 30 mm of the base pose and within 10 mm of each C2 partner pad."""
    import numpy as np
    caps = sorted(r[3] for r in ROWS_BY.get(ref, ()) if r[0] == 'C1' and r[1] == ref and r[3] in st
                  and r[3] not in S3 and movable(r[3]))
    grp = [ref] + caps
    # C2 partners that may follow the part (planner moves, not connectors, ICs or other compromise parts)
    fol = sorted({(r[3] if r[1] == ref else r[1]) for r in ROWS_BY.get(ref, ()) if comp_row(r)} - set(grp))
    fol = [o for o in fol if o in st and o not in SKIP and o not in S3 and movable(o) and o[0] not in 'UJ'
           and not o.startswith('TP')]
    prior = {o: (st[o]['xy'], moves.get(o)) for o in fol}
    prior_kind = {o: report.get(o, {}).get('kind', 'resumed') for o in fol}
    TX.clear()

    def lift_all():
        for r in grp + fol:
            lift(r)
    lift_all()
    x0, y0 = M.parts[ref]['xy']
    centres = [(0.0, 0.0, 30.0, 0.5), (0.0, 0.0, 15.0, 0.25)]
    for row in ROWS_BY.get(ref, ()):
        if comp_row(row):
            o = row[3] if row[1] == ref else row[1]
            if o in SKIP or o not in st:
                continue
            for pd in st[o]['pads']:
                centres.append((pd['xy'][0] - x0, pd['xy'][1] - y0, 10.0, 0.5))
    faces = (False, True) if len(M.parts[ref]['cy']) == 1 else (False,)  # the group may change face together (C1 same face)
    cands = {}
    for cx, cy, R, step in centres:
        D = np.round(F.offsets(R, step) + [cx, cy], 4)
        for flip in faces:
            for rot in (0, 90, 180, 270):
                q = geo_at(ref, (0.0, 0.0), flip, rot)
                m = F.legal_mask(B, ref, q, D, True if ref in DS403 else None)
                CWHY[('legal', R, flip, rot)] += int(m.sum())
                for i in np.nonzero(m)[0][:3000]:
                    key = (round(float(D[i][0]), 4), round(float(D[i][1]), 4), flip, rot)
                    if key in cands:
                        continue
                    f = full(ref, *key)
                    f['ref'] = ref
                    e = comp_eval({**st, ref: f}, [ref])
                    cands[key] = None if e is None else (round(e[0], 3), float(np.hypot(key[0], key[1])))
    order = sorted((v, k) for k, v in cands.items() if v is not None)

    def build(key):
        f = full(ref, *key)
        f['ref'] = ref
        commit(ref, f, key, 'DS-401 compromise')
        for c in caps:
            g, mv2 = place_member(c, *pin_xy(c, ref), (st[ref]['side'] != M.parts[c]['side'],), ((4.0, None), (8.0, None)))
            if g is None:
                CWHY[('cap', c)] += 1
                return None
            commit(c, g, mv2, 'DS-401 compromise (bypass of %s)' % ref)
        for o in fol:
            xy, mv0 = prior[o]
            # back exactly where it was, when that pose is still legal and its rows hold
            k0 = (mv0['dx'], mv0['dy'], mv0['flip'], mv0['rot']) if mv0 else (0.0, 0.0, False, 0)
            g = full(o, *k0)
            g['ref'] = o
            if (F.legal_mask(B, o, geo_at(o, (0.0, 0.0), k0[2], k0[3]), np.array([[k0[0], k0[1]]]), None)[0]
                    and rows_ok({**st, o: g}, [o], BASE) and comp_eval({**st, o: g}, [ref]) is not None):
                if mv0:
                    commit(o, g, k0, prior_kind[o])
                else:
                    tx_save(o)
                    SKIP.discard(o)
                    st[o] = g
                    B.st[o] = g
                    B.add(g)
                continue
            want = (st[ref]['side'] != M.parts[o]['side'])
            g, mv2 = place_member(o, *pin_xy(o, ref), (want,) if M.row_dist(BASE, next(r for r in ROWS_BY[o] if ref in (r[1], r[3])))[1]
                                  else (want, not want), ((6.0, None), (14.0, None)), strict_cap=False)
            if g is None:
                CWHY[('follower', o)] += 1
                return None
            commit(o, g, mv2, 'follows %s (DS-401 compromise)' % ref)
        return comp_eval(st, [ref] + caps + fol)

    best = None
    for (worst, dist_), key in order[:n_try]:
        e = build(key)
        if e is not None and (best is None or (round(e[0], 3), dist_) < best[0]):
            best = ((round(e[0], 3), dist_), key)
        tx_rollback()
        lift_all()
    if best is not None:
        e = build(best[1])
        if e is not None:
            TX.clear()
            followed = sorted(o for o in fol if report.get(o, {}).get('kind', '').startswith('follows'))
            COMPROMISE[ref] = {'group': grp, 'followers': followed, 'worst_overage_mm': round(e[0], 3), 'rows_over_cap': e[1]}
            return True
    tx_rollback()
    return False


# a compromise part with a staged S3 partner (D5222, D5227 and U5213) is seated after the S3 blocks, the others first
AFTER_S3 = {ref for ref in COMP for r in ROWS_BY.get(ref, ()) if comp_row(r) and (r[1] in S3 or r[3] in S3)}
print('compromise after the S3 blocks', sorted(AFTER_S3), flush=True)
if not RESUME:
    for ref in COMP:
        if ref not in M.parts or ref in moves or ref in AFTER_S3:
            continue
        if ref not in SKIP and not violation(ref, st, B) and rows_ok(st, [ref], BASE):
            continue
        CWHY.clear()
        ok = comp_seat(ref)
        if not ok:
            print('  why', ref, CWHY.most_common(8), flush=True)
        if not ok and ref not in unseated:
            unseated.append(ref)
        print('compromise', ref, ok, COMPROMISE.get(ref, {}).get('worst_overage_mm'), round(time.time() - T0, 1), flush=True)


for n_v, ref in enumerate([] if RESUME else [v for v in viol if not DBG or v in DBG]):
    if n_v % 10 == 0:
        print(' violator', n_v, ref, round(time.time() - T0, 1), flush=True)
    if ref in moves or ref in COMP:
        continue
    single = len(M.parts[ref]['cy']) == 1
    done = None
    stages = [('own face 12 mm', 12.0, (False,), True), ('own face 12 mm unassigned', 12.0, (False,), False)]
    if single:
        stages += [('K other face 12 mm', 12.0, (True,), True), ('either face 25 mm', 25.0, (False, True), True),
                   ('either face 25 mm unassigned', 25.0, (False, True), False)]
    stages += [('anywhere 25 mm', 25.0, (False, True) if single else (False,), None),
               ('anywhere 40 mm', 40.0, (False, True) if single else (False,), None)]
    B.rebuild(SKIP)
    for name, R, faces, strict in stages:
        f, mv = search(ref, R, faces, strict, rots=(0, 90, 180, 270), step=0.25 if R <= 12 else 0.5,
                       extra_ok=lambda f: rows_ok({**st, f['ref']: f}, [f['ref']], BASE))
        if f is not None:
            done = (f, mv, name)
            break
    if done:
        commit(ref, done[0], done[1], 'violator: ' + done[2])
        SKIP.discard(ref)
        continue
    if lead(ref):
        TX.clear()
        continue
    TX.clear()
    grp = sorted({ref} | {w for w in ADJ.get(ref, ()) if w not in M.LOCKED and w not in M.CONNECTORS
                          and not w.startswith('MH_') and w not in moves and w not in S3 and w not in COMP})
    allsmd = all(len(M.parts[r]['cy']) == 1 for r in grp)
    for name, R, faces, strict, step in (('group own face 12 mm', 12.0, (False,), True, 0.25),
                                          ('group own face 25 mm unassigned', 25.0, (False,), False, 0.5),
                                          ('group either face 25 mm unassigned', 25.0, (False, True) if allsmd else (False,), False, 0.5),
                                          ('group anywhere 30 mm', 30.0, (False, True) if allsmd else (False,), None, 0.5)):
        fs, fr = group_search(grp, R, faces, strict, step)
        if fs:
            for r in grp:
                f = fs[r]
                commit(r, f, (f['pose']['dx'], f['pose']['dy'], fr[0], fr[1]), name + ' with ' + ref)
                SKIP.discard(r)
            done = True
            break
    B.rebuild(SKIP)
    if not done:
        unseated.append(ref)
if DBG and not RESUME:
    print('DBG moves', {r: report[r]['kind'] for r in report}, 'unseated', unseated)
    raise SystemExit(0)
print('violators placed', sum(1 for r in viol if r in moves), 'unseated', len(unseated), round(time.time() - T0, 1), flush=True)

# ---------------------------------------------------------------- S3 blocks
SKIP.clear()
SKIP.update(set(S3) | {r for r in viol if r not in moves})
for r in S3:
    B.st.pop(r, None)
B.rebuild(SKIP)


def seat(blk, ic, tight, site):
    """Seat the IC at site, pull its broken seated row partners after it, then its tight members."""
    dx, dy, flip, rot = site
    f = full(ic, dx, dy, flip, rot)
    f['ref'] = ic
    commit(ic, f, site, 'S3 IC ' + blk['instance'])
    SKIP.discard(ic)
    placed, miss = [ic], []
    cx, cy = f['xy']
    for row in sorted(ROWS_BY.get(ic, ()), key=str):
        o = row[3] if row[1] == ic else row[1]
        if o in S3 or o in SKIP or o not in st or o in placed or o in COMP:
            continue
        if rows_ok(st, [ic, o], BASE):
            continue
        if o in M.LOCKED or o in M.CONNECTORS or o.startswith('MH_'):
            miss.append(o)
            continue
        lift(o)
        want_flip = f['side'] != M.parts[o]['side']
        g, mv2 = place_member(o, *pin_xy(o, ic), (want_flip,), ((6.0, None), (10.0, None)), strict_cap=False)
        if g is None:
            SKIP.discard(o)
            B.st[o] = st[o]
            B.rebuild(SKIP)
            miss.append(o)
            continue
        commit(o, g, mv2, 'follows S3 IC ' + ic)
        placed.append(o)
    for m in tight:
        want_flip = f['side'] != M.parts[m]['side']
        g, mv2 = place_member(m, *pin_xy(m, ic), (want_flip,), ((6.0, True), (6.0, None)))
        if g is None:
            miss.append(m)
            continue
        commit(m, g, mv2, 'S3 member of ' + ic)
        SKIP.discard(m)
        placed.append(m)
    return placed, miss


BROKEN = []
order = [] if RESUME else sorted(BLOCKS, key=lambda b: (-len(b['members']), b['ic']))
for blk in order:
    ic = blk['ic']
    members = [m for m in blk['members'] if m != ic and m not in COMP]
    caps = sorted(m for m in members if (M.IO.get(m) or {}).get('decouples_ref') == ic)
    c2 = sorted({row[3] for row in ROWS_BY.get(ic, ()) if row[0] == 'C2' and row[3] in members} - set(caps))
    tight = caps + c2
    rest = sorted((m for m in members if m not in tight),
                  key=lambda r: (-sum(g.area for g in M.parts[r]['cy'].values() if g is not None), r))
    x0, y0 = M.parts[ic]['xy']
    cl = []
    for strict in (True, None):
        cl += F.candidates(B, geo, ic, x0, y0, 60.0, (False, True), strict, (0, 90, 180, 270), step=0.5)
    tried, best, ok = [], None, False
    TX.clear()
    for site in cl:
        if len(tried) >= 80:
            break
        dx, dy, flip, rot = site
        if any(abs(dx - a) < 2.0 and abs(dy - b) < 2.0 and fl == flip and ro == rot for a, b, fl, ro in tried):
            continue
        tried.append(site)
        placed, miss = seat(blk, ic, tight, site)
        if not miss:
            ok = True
            TX.clear()
            break
        if best is None or len(miss) < best[0]:
            best = (len(miss), site)
        tx_rollback()
    if not ok:
        if best is None:
            unseated.append(ic)
            unseated.extend(members)
            print('block', ic, 'no IC site', flush=True)
            continue
        placed, miss = seat(blk, ic, tight, best[1])
        TX.clear()
        for m in miss:
            (unseated if m in S3 else BROKEN).append(m)
    cx, cy = st[ic]['xy']
    for m in rest:
        want_flip = st[ic]['side'] != M.parts[m]['side']
        anchors = sorted({r[1] if r[3] == m else r[3] for r in ROWS_BY.get(m, ())} - {m} - SKIP)
        if anchors:
            a = anchors[0]
            g, mv2 = place_member(m, *pin_xy(m, a), (st[a]['side'] != M.parts[m]['side'],), ((6.0, None), (14.0, None)))
        else:
            g, mv2 = place_member(m, cx, cy, (want_flip, not want_flip), ((15.0, True), (25.0, None), (40.0, None)))
        if g is None:
            unseated.append(m)
            continue
        commit(m, g, mv2, 'S3 member of ' + ic)
        SKIP.discard(m)
    print('block', ic, blk['instance'], 'trials', len(tried), 'ok', ok, 'unseated so far', len(unseated),
          'broken rows', len(BROKEN), round(time.time() - T0, 1), flush=True)

# ---------------------------------------------------------------- staged members of the non-panel-tie blocks
for blk in ([] if RESUME else [b for b in M.RELOC['blocks'] if b.get('staged_members') and not b.get('panel_tie')]):
    for m in sorted(blk['staged_members']):
        if m not in M.parts or m in moves:
            continue
        anchors = sorted({r[1] if r[3] == m else r[3] for r in ROWS_BY.get(m, ())} - {m} - SKIP)
        a = anchors[0] if anchors else (blk.get('ic') if blk.get('ic') in st and blk.get('ic') not in SKIP else None)
        if a is not None:
            g, mv2 = place_member(m, *pin_xy(m, a), (st[a]['side'] != M.parts[m]['side'],) if anchors else (False, True),
                                  ((8.0, True), (14.0, None), (40.0, None)))
        else:
            g, mv2 = place_member(m, *M.parts[m]['xy'], (False, True), ((15.0, True), (40.0, None)))
        if g is None:
            unseated.append(m)
            continue
        commit(m, g, mv2, 'staged member of ' + str(blk.get('ic')))
    TX.clear()
print('staged members placed', flush=True)


# ---------------------------------------------------------------- local repair: evict up to two movable blockers
def repair(ref, anchor, R=6.0, max_block=2, tries=40):
    import numpy as np
    tx, ty = pin_xy(ref, anchor)
    x0, y0 = M.parts[ref]['xy']
    D = np.round(F.offsets(R, 0.25) + [tx - x0, ty - y0], 4)
    want = st[anchor]['side'] != M.parts[ref]['side']
    if M.is_trimmer(ref):
        want = M.parts[ref]['side'] != 'B'  # calibration access: the rear face
    cands = []
    for k, rot in enumerate((0, 90, 180, 270)):
        q = geo(ref, want, rot)
        for i, h in enumerate(F.blockers(B, ref, q, D, None)):
            if h is None or len(h) > max_block or anchor in h or not all(movable(o) for o in h):
                continue
            cands.append((len(h), i, k, rot, frozenset(h)))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    n = 0
    if DBG:
        print('  repair', ref, anchor, R, max_block, 'cands', len(cands), flush=True)
    for nb, i, _, rot, h in cands:
        dx, dy = float(D[i][0]), float(D[i][1])
        f = full(ref, dx, dy, want, rot)
        f['ref'] = ref
        if not rows_ok({**st, ref: f}, [ref], BASE, strict_cap=ref in S3):
            continue
        n += 1
        if DBG and n <= 3:
            print('   try', ref, (dx, dy, rot), sorted(h), flush=True)
        if n > tries:
            break
        TX.clear()
        for o in h:
            lift(o)
        commit(ref, f, (dx, dy, want, rot), 'repair near ' + anchor)
        good = True
        for o in sorted(h):
            g, mv2 = place_member(o, *st[o]['xy'], (False, True) if len(M.parts[o]['cy']) == 1 else
                                  (st[o]['side'] != M.parts[o]['side'],), ((8.0, None), (14.0, None), (25.0, None)),
                                  strict_cap=o in S3)
            if g is None:
                good = False
                if DBG:
                    print('   evict fail', ref, sorted(h), o, flush=True)
                break
            commit(o, g, mv2, 'evicted by ' + ref)
        if good:
            TX.clear()
            return True
        tx_rollback()
    return False


# ---------------------------------------------------------------- second pass over the unseated
if RESUME:
    _mv = json.loads((M.WORK / 'moves.json').read_text())['moves']
    _pl = json.loads((M.WORK / 'plan.json').read_text())
    unseated[:] = _pl['unseated']
    for _r, _m in sorted(_mv.items()):
        _f = full(_r, _m['dx'], _m['dy'], _m['flip'], _m['rot'])
        _f['ref'] = _r
        st[_r] = _f
        B.st[_r] = _f
        moves[_r] = _m
        report[_r] = _pl['report'].get(_r, {'kind': 'resumed'})
        SKIP.discard(_r)
    B.rebuild(SKIP)
    if RESUME == 'repair':
        unseated_keep = list(unseated)
if True:
    for ref in COMP:
        if ref not in M.parts or ref in moves or (not RESUME and ref not in AFTER_S3):
            continue
        if ref not in SKIP and not violation(ref, st, B) and rows_ok(st, [ref], BASE):
            continue
        CWHY.clear()
        ok = comp_seat(ref)
        if not ok:
            print('  why', ref, CWHY.most_common(8), flush=True)
        if not ok and ref not in unseated:
            unseated.append(ref)
        print('compromise', ref, ok, COMPROMISE.get(ref, {}).get('worst_overage_mm'), round(time.time() - T0, 1), flush=True)
print('second pass', len(unseated), unseated, flush=True)
for ref in ([] if RESUME in ('repair', 'final') else list(unseated)):
    TX.clear()
    if ref in S3:
        anchors = sorted({r[1] if r[3] == ref else r[3] for r in ROWS_BY.get(ref, ())} - {ref} - SKIP)
        a = anchors[0] if anchors else next((b['ic'] for b in BLOCKS if ref in b['members']), None)
        if a is None or a in SKIP:
            continue
        for faces in ((st[a]['side'] != M.parts[ref]['side'],), (False, True)):
            g, mv2 = place_member(ref, *pin_xy(ref, a), faces, ((8.0, None), (40.0, None)))
            if g is not None:
                break
        if g is not None:
            commit(ref, g, mv2, 'S3 second pass near ' + a)
            unseated.remove(ref)
        TX.clear()
        continue
    if lead(ref, 40.0, 40):
        unseated.remove(ref)
    TX.clear()
print('after second pass', len(unseated), unseated, flush=True)
for ref in [u for u in unseated if (not DBG or u in DBG) and RESUME != 'final']:
    anchors = sorted({r[1] if r[3] == ref else r[3] for r in ROWS_BY.get(ref, ())} - {ref} - SKIP)
    if not anchors:
        anchors = [b['ic'] for b in BLOCKS if ref in b['members'] and b['ic'] not in SKIP] or [ref]
    for R, mb in ((6.0, 1), (6.0, 2), (10.0, 2)):
        if repair(ref, anchors[0], R, mb):
            unseated.remove(ref)
            break
    TX.clear()
print('after repair', len(unseated), unseated, flush=True)
# an unseated part still takes a legal site (static tests and courtyards) with its rows not met; listed as unseated
FALLBACK = {}
for ref in list(unseated):
    TX.clear()
    if ref not in SKIP and not violation(ref, st, B):
        continue
    if ref not in SKIP:
        lift(ref)
    single = len(M.parts[ref]['cy']) == 1
    g, mv2 = None, None
    for R in (12.0, 25.0, 40.0):
        g, mv2 = search(ref, R, (False, True) if single else (False,), None, rots=(0, 90, 180, 270), step=0.25 if R <= 12 else 0.5)
        if g is not None:
            break
    if g is None:
        tx_rollback()
        continue
    commit(ref, g, mv2, 'unseated: legal site, rows not met')
    TX.clear()
    FALLBACK[ref] = sorted({str(r) for r in ROWS_BY.get(ref, ()) if not rows_ok(st, [r[1], r[3]], BASE, strict_cap=ref in S3)})
print('fallback sites', FALLBACK, flush=True)
if DBG:
    raise SystemExit(0)

# ---------------------------------------------------------------- compromise record from the final state
for ref in COMP:
    if ref in unseated or ref not in moves:
        COMPROMISE.pop(ref, None)
        continue
    grp = COMPROMISE.get(ref, {}).get('group', [ref])
    e = comp_eval(st, [ref])
    COMPROMISE[ref] = {'group': grp, 'seated_by': report[ref]['kind'], 'worst_overage_mm': None if e is None else round(e[0], 3),
                       'rows_over_cap': None if e is None else e[1], 'within_bound': e is not None}

# ---------------------------------------------------------------- record
out = {'moves': moves, 'absolute': absolute}
plan = {'unseated': unseated, 'compromise': COMPROMISE, 'unseated_fallback': FALLBACK, 'broken_row_partners': BROKEN, 'report': report, 'violators': viol, 'fh12_targets': {k: list(v) for k, v in TARGETS.items()},
        'counts': {'moves': len(moves), 'absolute': len(absolute), 'unseated': len(unseated)}}
(M.WORK / 'moves.json').write_text(json.dumps(out, indent=1, sort_keys=True))
(M.WORK / 'plan.json').write_text(json.dumps(plan, indent=1, sort_keys=True))
print('done', plan['counts'], 'unseated', unseated[:20], round(time.time() - T0, 1))
