"""JR block relief study (DS-327) stage 2: relief levels 1 to 3 per block family, applied to every instance. Host python.

Usage: levels.py jr WORK_BASE_DIR - DEMAND.json OUT_LEVELS.json MOVES_DIR
       levels.py k  WORK_BASE_DIR - -           OUT_KCARRY_LEVELS.json MOVES_DIR
Reads the oracle records of the unchanged base (rb_lib.Board), stage 1's demand and the relief
analysis shifts.json at c01732d1 (git show). Writes the level record and, per level, the move list a scratch board is
written from (apply_moves.py). Writes no board.

Moves. Only parts that rb_lib.Board.movable admits (generator-owned free footprints of the five families, not in the lock,
not FH12, joint parts, holes or terminals) move, translated on the placer grid (0.125 mm, front_replace place_277.GRID;
level 1 in 0.25 mm steps), inside their own region instance. A seat is legal (rb_lib.State.legal) when no courtyard
overlaps another beyond the base overlap, the part's courtyard area outside its region instance is not larger than on
the base, no pad enters a pad keep-out of its layer and no pad enters a reserve; and (guard filter) when, for the part and
the parts it is measured against, no M1 bypass distance and no M2 node-pad distance grows, no M1 or M2 same-face "met"
is lost and no M3 met flag changes (front_evict/metrics_front.py measure and front_replace/metrics.py m3 on those parts).
Level 1 (shifts). The 8L rows of shifts.json (brief and extension scopes) whose unsited pin's role is unsited after
pilot 6's class 6 in some instance. Per instance, the rows of that instance that are legal alone are combined into the
largest mutually compatible set (exact maximum independent set over the pairwise conflicts: two rows moving one part, or
two moved courtyards or pads that conflict). Generalised: a row is kept for the family only when the same move of the
same role (the blocking part's role; the board-frame vector, since no family is congruent, stage 0 item 2) is legal in
every instance where the pin role is unsited; the kept rows are applied to each such instance.
Level 2 (fan-out reserve). For each fine-pitch part (pitch 0.65 mm or less, 6 or more SMD pads) of the family, in
reference order: the ring is the smallest reach r from 1.0 to 3.0 mm in 0.25 mm steps for which the census greedy search
(via_legality.Site.greedy at reach r, the fan-out legality of the pilot) places a via for every pin of the part in the
census set when the pads of the instance's other free parts within the reserve (the part's pads grown by r plus 0.56 mm:
the largest class via radius 0.35 mm, the 0.20 mm class clearance and the 0.01 mm margin) are removed. Pins that get no
site even at 3.0 mm with the reserve cleared are blocked by the part itself or by fixed parts; they are excluded from
the ring requirement and counted apart. Every free part with a pad in a reserve of its instance is then re-seated,
nearest to its reserve owner first (ties by reference), at the nearest legal seat (displacement, then dy, then dx) inside
its region. A part with no seat on its face is tried on the other face (left-right flip at its position, counted apart).
Level 3 (measurement). For a family whose level 2 leaves parts without a seat, the courtyard area of those parts, per
instance and summed: the extra region area level 2 would need. No placement is written for level 3.
Family verdict. After a level, the full guards of stage 3 item 2 (rb_lib.guards) are evaluated per instance; a breach on
one instance rejects the level for the family, whose moves are then left out of the scratch board. Level 2 starts from
the base, not from level 1. Unvalidated draft tooling.
"""
import itertools

import numpy as np
import json
import math
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from shapely import affinity
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rb_lib as L  # noqa: E402
import via_legality as V  # noqa: E402

ROOT = L.ROOT
C = ROOT / '.circuit-cache'
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_replace'))
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/front_evict'))
import metrics as FRM  # noqa: E402
import metrics_front as MF  # noqa: E402
import fe_common as FE  # noqa: E402

GRID = 0.125
L1_STEP = 0.25
L1_MAX = 2.0
RINGS = [round(1.0 + 0.25 * i, 2) for i in range(9)]
RESERVE_EXTRA = 0.56
SEARCH_OTHER = os.environ.get('JRG_SEARCH_OTHER_INSTANCES') == '1'  # DS-337 search_other_instances
SKIP_LEVEL1 = os.environ.get('JRG_SKIP_LEVEL1') == '1'  # DS-337: level 1 not run
NO_WINDOW = os.environ.get('JRD_NO_WINDOW') == '1'  # DS-341: seats anywhere in the allowed area (no region box + reach)
NAMES = {'jr': ('osc-jack-right', 'jr-relief-cap/jr'), 'k': ('osc-core', 'jr-relief-cap/k')}


def r6(x):
    return round(x + 0.0, 6)


class Guard:
    """The local guard filter: rows of M1, M2 and M3 that involve a part, against the base."""

    def __init__(self, S):
        self.S = S
        self.io = FE.load_io()
        self.base = {f['ref']: f for f in S.B.extract['footprints'] if f['ref']}
        fb = list(self.base.values())
        m1, m2, _, _ = MF.measure(fb, self.io)
        self.m1 = {x['cap']: x for x in m1}
        self.m2 = {(x['amp'], x['pin'], x['part'], x['pad']): x for x in m2}
        self.partners = defaultdict(set)
        for x in m1:
            self.partners[x['cap']].add(x['ic'])
            self.partners[x['ic']].add(x['cap'])
        for x in m2:
            self.partners[x['amp']].add(x['part'])
            self.partners[x['part']].add(x['amp'])
        self.jacks = [f for f in fb if FRM.C.pkg(f).startswith('Jack_')]
        self.m3 = {x['ref']: x['met'] for x in FRM.m3(fb)['parts']}
        self.views = {}
        self.rule = L.load_rule() if L.RULE_P else None
        self.last_fast = None
        if L.RULE_P:
            self.m3 = {}   # DS-339: M3 reported, not guarded

    def view(self, ref, q=None):
        q = q if q is not None else self.S.cur[ref]
        f = self.base[ref]
        if ref not in self.S.moves and q is self.S.B.parts[ref]:
            return f
        byp = defaultdict(list)
        for pd in q['pads']:
            byp[pd['pad']].append(pd['c'])
        seen = defaultdict(int)
        pads = []
        for p in f['pads']:
            k = seen[p['num']]
            seen[p['num']] += 1
            c = byp[p['num']][min(k, len(byp[p['num']]) - 1)] if byp.get(p['num']) else p['wxy']
            pads.append({**p, 'wxy': [round(c[0], 4), round(c[1], 4)]})
        return {**f, 'pads': pads, 'back': q['side'] == 'B.Cu'}

    def fast(self, ref, q0):
        """A necessary condition of ok() for translations of q0, from pad centres only: every M1 distance of a pair that
        includes ref and every M2 distance of a row that includes ref not larger than on the base. (dx, dy) -> bool."""
        cons = []
        mine = [(pd['net'], pd['pad'], pd['c']) for pd in q0['pads']]

        def pads_of(r):
            return [(pd['net'], pd['pad'], pd['c']) for pd in self.S.cur[r]['pads']]
        for cap, row in self.m1.items():
            if row['distance_mm'] is None or ref not in (cap, row['ic']):
                continue
            other = row['ic'] if ref == cap else cap
            pairs = [(c, oc) for n, _, c in mine if n and n not in FE.GROUND for on, _, oc in pads_of(other) if on == n] if ref == cap else \
                [(c, oc) for n, _, c in mine for on, _, oc in pads_of(other) if on == n and on and on not in FE.GROUND]
            if pairs:
                cons.append(self.con(self.rule[0].get(cap) if self.rule else None, pairs, row))
        for (amp, pin, part, pad), row in self.m2.items():
            if ref == part and part != amp:
                tgt = [oc for _, n, oc in pads_of(amp) if n == pin]
                src = [c for _, n, c in mine if n == pad]
            elif ref == amp:
                tgt = [c for _, n, c in mine if n == pin]
                src = [oc for _, n, oc in pads_of(part) if n == pad]
            else:
                continue
            if tgt and src:
                if ref == part:
                    cons.append(self.con(self.rule[1].get((amp, pin, part, pad)) if self.rule else None, [(a, b) for a in src for b in tgt], row))
                else:
                    cons.append(self.con(self.rule[1].get((amp, pin, part, pad)) if self.rule else None, [(a, b) for a in tgt for b in src], row))

        def f(dx, dy):
            for _, pairs, dmax in cons:
                if not any(math.hypot(a[0] + dx - b[0], a[1] + dy - b[1]) <= dmax + L.GUARD_SLACK_MM + 0.0015 for a, b in pairs):
                    self.last_fast = _
                    return False
            return True
        f.cons = cons
        return f

    def fast_labels(self, ref, q0, DX, DY):
        """fast() for arrays of offsets: per offset the index in names of the first constraint it fails, or -1."""
        cons = self.fast(ref, q0).cons
        lab = np.full(len(DX), -1, dtype=np.int32)
        alive = np.ones(len(DX), dtype=bool)
        names = []
        for gname, pairs, dmax in cons:
            ok = np.zeros(len(DX), dtype=bool)
            for a, b in pairs:
                ok |= np.hypot(a[0] + DX - b[0], a[1] + DY - b[1]) <= dmax + L.GUARD_SLACK_MM + 0.0015
            fail = alive & ~ok
            if fail.any():
                if gname not in names:
                    names.append(gname)
                lab[fail] = names.index(gname)
            alive &= ok
        return lab, names

    def con(self, rr, pairs, row):
        """A pad-centre constraint: the base distance (relief guard), or the DS-340 row limit (run C; none for no limit)."""
        if self.rule is None:
            return ('any', pairs, row['distance_mm'])
        if rr is None or rr['limit_mm'] is None:
            return (None, [((0.0, 0.0), (0.0, 0.0))], math.inf)
        return (rr['group'], pairs, rr['limit_mm'])

    def ok(self, ref, q):
        if ref not in self.base:
            return True, None
        refs = sorted({ref} | self.partners.get(ref, set()))
        fps = [self.view(r, q if r == ref else None) for r in refs if r in self.base]
        m1, m2, _, _ = MF.measure(fps, self.io)
        if self.rule is not None:
            fails = L.rule_fails(m1, m2, {f['ref']: f['back'] for f in fps}, self.rule)
            return (False, fails[0]['guard']) if fails else (True, None)
        for x in m1:
            y = self.m1.get(x['cap'])
            if y is None:
                continue
            if x['distance_mm'] is not None and y['distance_mm'] is not None and x['distance_mm'] > y['distance_mm'] + L.GUARD_SLACK_MM + 1e-9:
                return False, f"M1 {x['cap']}-{x['ic']} {y['distance_mm']} to {x['distance_mm']} mm"
            if y['met'] and not x['met']:
                return False, f"M1 met lost {x['cap']}-{x['ic']}"
        for x in m2:
            y = self.m2.get((x['amp'], x['pin'], x['part'], x['pad']))
            if y is None:
                continue
            if x['distance_mm'] > y['distance_mm'] + L.GUARD_SLACK_MM + 1e-9:
                return False, f"M2 {x['amp']}.{x['pin']} {x['part']}.{x['pad']} {y['distance_mm']} to {x['distance_mm']} mm"
            if y['met'] and not x['met']:
                return False, f"M2 met lost {x['amp']}.{x['pin']} {x['part']}.{x['pad']}"
        if ref in self.m3:
            m = FRM.m3([self.view(ref, q)] + self.jacks)
            now = {x['ref']: x['met'] for x in m['parts']}
            if now.get(ref) != self.m3[ref]:
                return False, f'M3 met flag of {ref} changes'
        return True, None


def guards_by_instance(B, S, base_ex, view_ex, io):
    ok, fails, fig = L.guards(base_ex, view_ex, io, MF.measure, FRM.m3)
    per = defaultdict(list)
    for f in fails:
        refs = [f.get(k) for k in ('cap', 'ic', 'amp', 'part') if f.get(k)]
        if 'pad' in f:
            refs.append(f['pad'].split('.')[0])
        insts = sorted({B.parts[r]['instance'] for r in refs if r in B.parts and B.parts[r]['instance']} or {'board'})
        for i in insts:
            per[i].append(f)
    return ok, fails, fig, per


def seat_offsets(B, ref, p):
    """Grid offsets inside the bounding box of the part's region instance, nearest first (distance, dy, dx)."""
    reg = B.regions.get(p['instance'], {})
    gs = [g for g in reg.values() if g is not None and not g.is_empty]
    if not gs:
        return []
    if L.RULE_P and NO_WINDOW:
        # DS-341: every grid seat whose box meets the allowed area (own regions, shared area and unassigned area, both faces)
        x0, y0, x1, y1 = unary_union(gs + [B.unassigned[s] for s in ('F.Cu', 'B.Cu')]).bounds
    else:
        x0, y0, x1, y1 = unary_union(gs).buffer(L.UNASSIGNED_REACH_MM, join_style=2).bounds if L.RULE_P else unary_union(gs).bounds
    px, py = p['xy']
    i0, i1 = int(math.floor((x0 - px) / GRID)), int(math.ceil((x1 - px) / GRID))
    j0, j1 = int(math.floor((y0 - py) / GRID)), int(math.ceil((y1 - py) / GRID))
    ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing='ij')
    ii, jj = ii.ravel(), jj.ravel()
    keep = (ii != 0) | (jj != 0)
    ii, jj = ii[keep], jj[keep]
    # order (distance, dy, dx): on the 0.125 mm grid equal rounded distances are equal i*i + j*j, so the integer key is exact
    o = np.lexsort((ii, jj, ii * ii + jj * jj))
    return ii[o] * GRID, jj[o] * GRID


def prefilter(S, ref, base, zones):
    """Cheap necessary conditions of State.legal for a translation of base: courtyards against the other courtyards
    (beyond the base overlap), the region term for a part wholly inside its region on the base, the pads' union against
    the reserves. Returns a function (dx, dy) -> bool."""
    reg = S.B.regions.get(base['instance'], {})
    inside = S.base_outside[ref] <= L.EPS
    prep_reg = {s: prep(S.allowed(base['instance'], s)) for s in ('F.Cu', 'B.Cu')} if L.RULE_P else \
        {s: prep(g) for s, g in reg.items() if g is not None}
    cys = sorted(base['cy'].items())
    pu = unary_union([q['g'] for q in base['pads'] if q['g'] is not None])
    zs = [(o, z) for o, z in zones if o != ref]
    zt = STRtree([z for _, z in zs]) if zs else None

    def ok(dx, dy):
        for side, g in cys:
            h = affinity.translate(g, dx, dy)
            if inside:
                pr = prep_reg.get(side)
                if pr is None or not pr.contains(h):
                    return False
            for o in S.cy_tree[side].query(h.buffer(L.TOUCH_MM)):
                rr = S.cy_refs[side][o]
                if rr == ref:
                    continue
                o2 = S.cur[rr]['cy'][side]
                if L.touch(h, o2) and ((side, ref, rr) not in S.base_overlap or h.intersection(o2).area > S.base_overlap[(side, ref, rr)] + L.EPS):
                    return False
        if zt is not None:
            h = affinity.translate(pu, dx, dy)
            if any(zs[i][1].intersects(h) for i in zt.query(h)):
                return False
        return True
    return ok


def find_seat(S, G, ref, zones, flip=False):
    p = S.cur[ref]
    base = L.moved_part(p, 0.0, 0.0, flip=True) if flip else p
    fast = prefilter(S, ref, base, zones)
    so = seat_offsets(S.B, ref, p)
    DX, DY = (np.asarray(so[0], dtype=float), np.asarray(so[1], dtype=float)) if len(so) else (np.zeros(0), np.zeros(0))
    if flip:
        DX, DY = np.concatenate(([0.0], DX)), np.concatenate(([0.0], DY))
    lab, names = G.fast_labels(ref, base, DX, DY)
    keys = ['guard (pad centres)' if G.rule is None else f'rule (pad centres): {n}' for n in names]
    events = []   # (offset index, key) of the per-seat tests, to rebuild the counter in first-seen order

    def counts(end):
        """The Counter of the sequential search over offsets 0 .. end - 1, keys in first-seen order."""
        first = {}
        n = Counter()
        if end:
            first['seats'] = 0
            n['seats'] = end
            part = lab[:end]
            for k, key in enumerate(keys):
                w = np.flatnonzero(part == k)
                if len(w):
                    first.setdefault(key, int(w[0]))
                    n[key] += len(w)
        for i, key in events:
            first.setdefault(key, i)
            n[key] += 1
        tried = Counter()
        for key in sorted(first, key=lambda k: (first[k], k != 'seats')):
            tried[key] = n[key]
        return tried
    for idx in np.flatnonzero(lab < 0).tolist():
        dx, dy = float(DX[idx]), float(DY[idx])
        tried = None
        if not fast(dx, dy):
            events.append((idx, 'courtyard, region or reserve'))
            continue
        q = L.moved_part(base, dx, dy) if (dx or dy) else base
        ok, why = S.legal(ref, q, zones=zones)
        if not ok:
            events.append((idx, 'legality: ' + ' '.join(why.split(' ')[:2])))
            continue
        ok, why = G.ok(ref, q)
        if not ok:
            events.append((idx, 'guard' if G.rule is None else f'rule: {why}'))
            continue
        return q, dx, dy, dict(counts(idx + 1))
    return None, None, None, dict(counts(len(DX)))


# ------------------------------------------------------------------------------------------------- level 1
def level1(B, S, G, demand):
    sh = json.loads(subprocess.run(['git', 'show', 'c01732d1:scripts/stack/studies/jr_relief_analysis/shifts.json'], cwd=ROOT,
                                   capture_output=True, check=True).stdout)['branches']['8l']
    rows = [dict(r, scope_set=s) for s in ('brief', 'extension') for r in sh[s]]
    unsited = defaultdict(set)   # (family, pin role) -> instances
    for r in demand['pin_rows']:
        if r['family'] in L.FAMILIES:
            unsited[(r['family'], r['role'])].add(r['instance'])
    cand, skipped = [], Counter()
    for r in rows:
        s = r.get('shift')
        if not s:
            skipped['no shift found'] += 1
            continue
        pin_ref, pad = r['pin'].rsplit('.', 1)
        mv = s['part']
        if pin_ref not in B.parts or mv not in B.parts:
            skipped['part not on the board'] += 1
            continue
        fam = B.parts[pin_ref]['block_type']
        if fam not in L.FAMILIES:
            skipped['pin outside the families'] += 1
            continue
        prole = B.parts[pin_ref]['role'] + f' pad {pad}'
        if (fam, prole) not in unsited:
            skipped['pin role not unsited after pilot 6 class 6'] += 1
            continue
        ok, why = B.movable(mv)
        if not ok:
            skipped[f'moved part fixed: {why}'] += 1
            continue
        if B.parts[mv]['block_type'] != fam or B.parts[mv]['instance'] != B.parts[pin_ref]['instance']:
            skipped['moved part in another instance or family'] += 1
            continue
        d = s['distance_mm']
        if d > L1_MAX + 1e-9 or abs(d / L1_STEP - round(d / L1_STEP)) > 1e-9:
            skipped['not a 0.25 mm step up to 2.0 mm'] += 1
            continue
        a = math.radians(s['direction_deg'])
        # shifts.json: dx = d cos(a), dy = d sin(a) in the board frame (fanout_trace.py); diagonals rounded to the placer grid
        dx, dy = r6(round(d * math.cos(a) / GRID) * GRID), r6(round(d * math.sin(a) / GRID) * GRID)
        cand.append({'pin': r['pin'], 'pin_role': prole, 'family': fam, 'instance': B.parts[pin_ref]['instance'], 'part': mv,
                     'part_role': B.parts[mv]['role'], 'dx': dx, 'dy': dy, 'distance_mm': d, 'direction_deg': s['direction_deg'],
                     'scope': r['scope_set'], 'blocking_kind': r.get('blocking_kind')})
    # generalise: one rule per (family, moved role, vector, pin role); instances where the pin role is unsited
    rules = {}
    for c in cand:
        k = (c['family'], c['part_role'], c['dx'], c['dy'])
        rules.setdefault(k, {'family': c['family'], 'part_role': c['part_role'], 'dx': c['dx'], 'dy': c['dy'], 'pin_roles': set(),
                             'rows': []})
        rules[k]['pin_roles'].add(c['pin_role'])
        rules[k]['rows'].append(c['pin'])
    role_part = defaultdict(dict)   # (family, role) -> instance -> ref
    for ref, p in B.parts.items():
        if p['block_type'] in L.FAMILIES:
            role_part[(p['block_type'], p['role'])][p['instance']] = ref
    out_rules = []
    for k in sorted(rules, key=lambda k: (k[0], k[1], k[2], k[3])):
        u = rules[k]
        insts = sorted(set().union(*[unsited[(u['family'], pr)] for pr in u['pin_roles']]), key=L.natural)
        per = {}
        for i in insts:
            ref = role_part[(u['family'], u['part_role'])].get(i)
            if ref is None:
                per[i] = {'ref': None, 'legal': False, 'reason': 'role absent in this instance'}
                continue
            if not B.movable(ref)[0]:
                per[i] = {'ref': ref, 'legal': False, 'reason': B.movable(ref)[1]}
                continue
            q = L.moved_part(B.parts[ref], u['dx'], u['dy'])
            ok, why = S.legal(ref, q)
            if ok:
                ok, why = G.ok(ref, q)
            per[i] = {'ref': ref, 'legal': ok, 'reason': why}
        out_rules.append({**u, 'pin_roles': sorted(u['pin_roles']), 'instances': per, 'legal_everywhere': bool(per) and all(v['legal'] for v in per.values())})
    # per instance: largest mutually compatible set of the generalised rules (exact over pairwise conflicts)
    kept = [r for r in out_rules if r['legal_everywhere']]
    by_inst = defaultdict(list)
    for ri, r in enumerate(kept):
        for i, v in r['instances'].items():
            by_inst[(r['family'], i)].append((ri, v['ref']))
    chosen_rules = set(range(len(kept)))
    conflicts = []
    for (fam, inst), items in sorted(by_inst.items()):
        geo = {}
        for ri, ref in items:
            geo[ri] = (ref, L.moved_part(B.parts[ref], kept[ri]['dx'], kept[ri]['dy']))
        bad = set()
        for (a, (ra, qa)), (b, (rb, qb)) in itertools.combinations(sorted(geo.items()), 2):
            clash = ra == rb
            if not clash:
                for side in ('F.Cu', 'B.Cu'):
                    ga, gb = qa['cy'].get(side), qb['cy'].get(side)
                    if ga is not None and gb is not None and L.touch(ga, gb):
                        if (side, ra, rb) not in S.base_overlap or ga.intersection(gb).area > S.base_overlap[(side, ra, rb)] + L.EPS:
                            clash = True
            if clash:
                bad.add((a, b))
        if bad:
            conflicts.append({'family': fam, 'instance': inst, 'pairs': sorted([kept[a]['part_role'], kept[b]['part_role']] for a, b in bad)})
            ids = sorted(geo)
            best = None
            for n in range(len(ids), 0, -1):
                for comb in itertools.combinations(ids, n):
                    cs = set(comb)
                    if not any(a in cs and b in cs for a, b in bad):
                        best = cs
                        break
                if best:
                    break
            chosen_rules &= (set(range(len(kept))) - (set(ids) - best)) if best else set()
    final = [kept[i] for i in sorted(chosen_rules)]
    moves = {}
    for r in final:
        for i, v in sorted(r['instances'].items()):
            moves[v['ref']] = {'dx': r['dx'], 'dy': r['dy'], 'flip': False, 'family': r['family'], 'instance': i, 'rule': r['part_role']}
    # apply in reference order, re-checking legality with the earlier moves in place
    applied, refused = {}, {}
    for ref in sorted(moves, key=L.natural):
        m = moves[ref]
        q = L.moved_part(S.cur[ref], m['dx'], m['dy'])
        ok, why = S.legal(ref, q)
        if ok:
            ok, why = G.ok(ref, q)
        if ok:
            S.apply(ref, q, m['dx'], m['dy'])
            applied[ref] = m
        else:
            refused[ref] = why
    return {'candidates': len(cand), 'skipped': dict(skipped), 'rules': [dict(r, rows=sorted(r['rows'], key=L.natural)) for r in out_rules],
            'rules_legal_everywhere': len(kept), 'conflicts': conflicts, 'rules_kept': len(final), 'applied': applied, 'refused_at_apply': refused}


# ------------------------------------------------------------------------------------------------- level 2
def local_dump(dump, refs_keep_all, window):
    x0, y0, x1, y1 = window
    pads = []
    hit = set()
    for p in dump['pads']:
        x, y = p['xy'][0] / 1e6, p['xy'][1] / 1e6
        if x0 <= x <= x1 and y0 <= y <= y1:
            hit.add(p['ref'])
    for p in dump['pads']:
        if p['ref'] in hit or p['ref'] in refs_keep_all:
            pads.append(p)
    return {**dump, 'pads': pads, 'tracks': [], 'vias': [], 'ratsnest': {'edges': []}}


def ring_search(B, dump, rules, ref, set_pins, removable, owners):
    p = B.parts[ref]
    pg = unary_union([q['g'] for q in p['pads'] if q['g'] is not None])
    x0, y0, x1, y1 = pg.bounds
    win = (x0 - 6, y0 - 6, x1 + 6, y1 + 6)
    base_local = local_dump(dump, {ref}, win)

    def run(r, excl=()):
        zone = pg.buffer(r + RESERVE_EXTRA)
        gone = set()
        for q in base_local['pads']:
            if q['ref'] == ref or q['ref'] in owners or q['ref'] not in removable:
                continue
            if L.poly_nm(q['poly']).intersects(zone) if q['poly'] else False:
                gone.add(q['ref'])
        d = {**base_local, 'pads': [q for q in base_local['pads'] if q['ref'] not in gone]}
        site = V.Site(d, rules)
        pins = [q for q in site.ex.pads if f"{q['ref']}.{q['pad']}" in set_pins and f"{q['ref']}.{q['pad']}" not in excl]
        pins.sort(key=lambda q: (V.natural(q['ref']), V.natural(q['pad'])))
        g = site.greedy(pins, r)
        return zone, sorted(gone, key=L.natural), {f"{q['ref']}.{q['pad']}": x['placed'] for q, x in zip(pins, g)}
    zone3, gone3, placed3 = run(3.0)
    excluded = sorted((k for k, v in placed3.items() if not v), key=L.natural)
    for r in RINGS:
        zone, gone, placed = run(r, excluded)
        if all(placed.values()):
            return {'ring_mm': r, 'zone': zone, 'evict': gone, 'excluded_pins': excluded, 'pins': len(set_pins)}
    return {'ring_mm': None, 'zone': None, 'evict': [], 'excluded_pins': excluded, 'pins': len(set_pins),
            'reason': 'no ring up to 3.0 mm gives every remaining pin a site'}


_ZCACHE = {}


def other_zones(B, dump, rules, set_by, removable, owners_by_inst, fam, inst):
    """DS-337: the reserves of another instance (the same ring search as its own pass; cached)."""
    k = (fam, inst)
    if k not in _ZCACHE:
        owners = owners_by_inst.get(k, [])
        zs = []
        for o in owners:
            rs = ring_search(B, dump, rules, o, set_by.get(o, set()), removable, set(owners))
            if rs['zone'] is not None:
                zs.append((o, rs['zone']))
        _ZCACHE[k] = zs
    return _ZCACHE[k]


def level2(B, S, G, dump, rules, census, families):
    # the census set (via_legality.Site.set_pins): SMD pads on one face at an end of a native ratsnest edge
    ends = {e[k]['item'] for e in dump['ratsnest']['edges'] for k in ('a', 'b') if '.' in e[k]['item'] and e[k]['kind'] in ('F', 'B')}
    set_by = defaultdict(set)
    for q in dump['pads']:
        n = f"{q['ref']}.{q['pad']}"
        if n in ends and q['poly'] and not q['drill'] and len([l for l in q['layers'] if l in ('F.Cu', 'B.Cu')]) == 1:
            set_by[q['ref']].add(n)
    removable = {r for r in B.parts if B.movable(r)[0]}
    owners_by_inst = defaultdict(list)
    for ref in sorted(B.parts, key=L.natural):
        p = B.parts[ref]
        if p['block_type'] in families and B.is_fine_pitch(ref):
            owners_by_inst[(p['block_type'], p['instance'])].append(ref)
    out = {}
    for fam in families:
        insts = sorted({p['instance'] for p in B.parts.values() if p['block_type'] == fam and p['instance'] in B.regions}, key=L.natural)
        frow = {'instances': {}}
        for inst in insts:
            owners = owners_by_inst.get((fam, inst), [])
            rings, zones, evict = [], [], {}
            print(f'L2 {fam} {inst}: {len(owners)} fine-pitch parts', file=sys.stderr, flush=True)
            for o in owners:
                rs = ring_search(B, dump, rules, o, set_by.get(o, set()), removable, set(owners))
                rings.append({'owner': o, 'pitch_mm': B.pitch(o), 'face': B.parts[o]['side'], **{k: v for k, v in rs.items() if k != 'zone'}})
                if rs['zone'] is not None:
                    zones.append((o, rs['zone']))
                    oc = B.parts[o]['xy']
                    for e in rs['evict']:
                        if e in owners:
                            continue
                        d = math.dist(oc, B.parts[e]['xy'])
                        if e not in evict or d < evict[e][0]:
                            evict[e] = (round(d, 6), o)
            order = sorted(evict, key=lambda e: (evict[e][0], L.natural(e)))
            print(f'L2 {fam} {inst}: rings {[r["ring_mm"] for r in rings]}, {len(order)} parts to re-seat', file=sys.stderr, flush=True)
            seated, unseated, flips = {}, {}, {}
            for e in order:
                other = B.parts[e]['instance'] != inst
                if other and not SEARCH_OTHER:
                    unseated[e] = {'reason': 'pad in the reserve but the part belongs to another instance', 'owner': evict[e][1]}
                    continue
                ez = zones
                if SEARCH_OTHER:
                    # DS-337: a part is moved at most once per run; a part of another instance is searched in its own
                    # region instance against the reserves of both instances
                    if e in S.moves:
                        cur = unary_union([pd['g'] for pd in S.cur[e]['pads'] if pd['g'] is not None])
                        if any(z.intersects(cur) for o, z in zones if o != e):
                            unseated[e] = {'reason': 'pad in the reserve; part already moved once in this run (not moved again)',
                                           'owner': evict[e][1], 'other_instance': other}
                        continue
                    if other:
                        pe = B.parts[e]
                        ez = zones + other_zones(B, dump, rules, set_by, removable, owners_by_inst, pe['block_type'], pe['instance'])
                q, dx, dy, tried = find_seat(S, G, e, ez)
                if q is not None:
                    S.apply(e, q, dx, dy)
                    seated[e] = {'dx': dx, 'dy': dy, 'flip': False, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'seats_tried': tried['seats']}
                    if other:
                        seated[e]['other_instance'] = True
                    continue
                q, dx, dy, tried2 = find_seat(S, G, e, ez, flip=True)
                if q is not None:
                    S.apply(e, q, dx, dy, flip=True)
                    flips[e] = {'dx': dx, 'dy': dy, 'flip': True, 'move_mm': round(math.hypot(dx, dy), 4), 'owner': evict[e][1], 'rejections_on_own_face': tried}
                    if other:
                        flips[e]['other_instance'] = True
                    continue
                cy = sum(g.area for g in B.parts[e]['cy'].values())
                unseated[e] = {'reason': 'no legal seat on either face', 'owner': evict[e][1], 'courtyard_mm2': round(cy, 4),
                               'rejections_own_face': tried, 'rejections_other_face': tried2,
                               'guard_bound': bool(G.partners.get(e)) or e in G.m3}
                if other:
                    unseated[e]['other_instance'] = True
            frow['instances'][inst] = {'owners': rings, 'evicted': len(order), 'seated': seated, 'face_changes': flips, 'unseated': unseated,
                                       'level3_area_mm2': round(sum(v.get('courtyard_mm2', 0.0) for v in unseated.values()), 4)}
        out[fam] = frow
    return out


# ------------------------------------------------------------------------------------------------- driver
def family_summary(B, moves_fam, per_fail, fam, level):
    mv = {r: m for r, m in moves_fam.items()}
    largest = max((math.hypot(m['dx'], m['dy']) for m in mv.values()), default=0.0)
    insts = sorted({B.parts[r]['instance'] for r in mv}, key=L.natural)
    breaches = {i: per_fail[i] for i in sorted(per_fail, key=L.natural) if i in insts or i == 'board'}
    return {'parts_moved': len(mv), 'largest_move_mm': round(largest, 4), 'face_changes': sum(1 for m in mv.values() if m.get('flip')),
            'instances_with_moves': insts, 'guard_breaches': breaches}


def evaluate(B, base_ex, Sx, io):
    view = Sx.extract_view()
    return guards_by_instance(B, Sx, base_ex, view, io)


def run_board(key, work, census_p, demand_p, out_p, moves_dir):
    name, copy = NAMES[key]
    work = Path(work)
    B = L.Board(name, C / copy, work / f'fp-{key}.json', work / f'oracle-{key}.json', work / f'extract-{key}.json',
                ROOT / 'design/grid/placements.lock.json')
    dump = json.loads((work / f'oracle-{key}.json').read_text())
    rules = V.Rules.load(C / copy / f'{name}.kicad_pro', C / copy / f'{name}.kicad_dru')
    census = None
    io = FE.load_io()
    base_ex = B.extract
    moves_dir = Path(moves_dir)
    moves_dir.mkdir(parents=True, exist_ok=True)
    res = {'schema_version': 1, 'brief': 'DS-327 Revision 1, JR block relief study, stage 2' + (' (stage 4 carry-over to K)' if key == 'k' else ''),
           'status': 'UNVALIDATED DRAFT; scratch placements only, not candidates', 'board': name, 'board_sha256': dump['board_sha256'],
           'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'grid_mm': GRID, 'levels': {}}
    fams = [f for f in L.FAMILIES if any(p['block_type'] == f for p in B.parts.values())]
    # level 1
    if key == 'jr' and not SKIP_LEVEL1:
        demand = json.loads(Path(demand_p).read_text())
        S1 = L.State(B, rules)
        G1 = Guard(S1)
        l1 = level1(B, S1, G1, demand)
        ok, fails, fig, per = evaluate(B, base_ex, S1, io)
        fam_rows = {}
        rejected = set()
        for fam in fams:
            mv = {r: m for r, m in S1.moves.items() if B.parts[r]['block_type'] == fam}
            s = family_summary(B, mv, per, fam, 1)
            if not mv:
                s['verdict'] = 'no relief: no shift is legal in every instance where its pin role is unsited'
            elif s['guard_breaches']:
                s['verdict'] = 'rejected: a guard breaks on ' + ', '.join(s['guard_breaches'])
                rejected.add(fam)
            else:
                s['verdict'] = 'accepted'
            fam_rows[fam] = s
        moves = {r: {**{k: v for k, v in S1.moves[r].items()}, 'family': B.parts[r]['block_type'], 'instance': B.parts[r]['instance']}
                 for r in sorted(S1.moves, key=L.natural) if B.parts[r]['block_type'] not in rejected}
        S1b = L.State(B, rules)
        for r, m in moves.items():
            S1b.apply(r, L.moved_part(B.parts[r], m['dx'], m['dy']), m['dx'], m['dy'])
        ok2, fails2, fig2, per2 = evaluate(B, base_ex, S1b, io)
        res['levels']['1'] = {'detail': l1, 'families': fam_rows, 'guards_before_rejection': {'ok': ok, 'figures': fig, 'failures': fails},
                              'guards_written': {'ok': ok2, 'figures': fig2, 'failures': fails2}, 'moves_written': len(moves)}
        write_moves(moves_dir / 'moves-L1.json', name, 1, moves, S1b)
    elif key == 'jr':
        res['levels']['1'] = {'status': 'NOT RUN', 'reason': 'DS-337: level 1 is not run in this study'}
    else:
        res['levels']['1'] = {'status': 'NOT APPLICABLE', 'reason': "level 1's rules are keyed by JR roles (relief analysis shifts of JR "
                              "pins); stage 0 item 3 shows JR and K hold different parts of the shared instances, so no JR role exists on K"}
    # level 2 from the base
    S2 = L.State(B, rules)
    G2 = Guard(S2)
    l2 = level2(B, S2, G2, dump, rules, census, fams)
    ok, fails, fig, per = evaluate(B, base_ex, S2, io)
    fam_rows = {}
    rejected = set()
    for fam in fams:
        mv = {r: m for r, m in S2.moves.items() if B.parts[r]['block_type'] == fam}
        s = family_summary(B, mv, per, fam, 2)
        ins = l2[fam]['instances']
        uns = {i: v['unseated'] for i, v in ins.items() if v['unseated']}
        no_ring = {i: [o['owner'] for o in v['owners'] if o['ring_mm'] is None] for i, v in ins.items()}
        no_ring = {i: v for i, v in no_ring.items() if v}
        s['fine_pitch_parts'] = sum(len(v['owners']) for v in ins.values())
        s['owners_without_ring'] = no_ring
        s['parts_without_seat'] = sum(len(v) for v in uns.values())
        s['fits'] = not uns and not no_ring and s['fine_pitch_parts'] > 0
        s['level3_area_mm2'] = {i: v['level3_area_mm2'] for i, v in ins.items() if v['level3_area_mm2']}
        s['level3_area_sum_mm2'] = round(sum(s['level3_area_mm2'].values()), 4)
        if s['fine_pitch_parts'] == 0:
            s['verdict'] = 'no fine-pitch part in the family: level 2 does not apply'
        elif s['guard_breaches']:
            s['verdict'] = 'rejected: a guard breaks on ' + ', '.join(s['guard_breaches'])
            rejected.add(fam)
        elif s['fits']:
            s['verdict'] = 'accepted: every reserve cleared'
        else:
            s['verdict'] = (f"accepted as partial: {s['parts_without_seat']} parts found no seat"
                            + (f", {sum(len(v) for v in no_ring.values())} fine-pitch parts without a ring" if no_ring else '')
                            + '; level 3 area measured')
        fam_rows[fam] = s
    moves = {r: {**S2.moves[r], 'family': B.parts[r]['block_type'], 'instance': B.parts[r]['instance']}
             for r in sorted(S2.moves, key=L.natural) if B.parts[r]['block_type'] not in rejected}
    S2b = L.State(B, rules)
    for r, m in moves.items():
        S2b.apply(r, L.moved_part(B.parts[r], m['dx'], m['dy'], flip=m['flip']), m['dx'], m['dy'], flip=m['flip'])
    ok2, fails2, fig2, per2 = evaluate(B, base_ex, S2b, io)
    res['levels']['2'] = {'detail': l2, 'families': fam_rows, 'guards_before_rejection': {'ok': ok, 'figures': fig, 'failures': fails},
                          'guards_written': {'ok': ok2, 'figures': fig2, 'failures': fails2}, 'moves_written': len(moves)}
    write_moves(moves_dir / 'moves-L2.json', name, 2, moves, S2b)
    # level 3
    res['levels']['3'] = {'rule': 'measurement only: courtyard area of the parts level 2 found no seat for, per instance and summed',
                          'families': {f: {'needed': not fam_rows[f].get('fits') and fam_rows[f]['fine_pitch_parts'] > 0,
                                           'per_instance_mm2': fam_rows[f]['level3_area_mm2'], 'sum_mm2': fam_rows[f]['level3_area_sum_mm2']}
                                       for f in fams},
                          'board_sum_mm2': round(sum(fam_rows[f]['level3_area_sum_mm2'] for f in fams), 4)}
    Path(out_p).write_text(json.dumps(res, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)) + '\n')
    print(name, {lv: {f: v.get('verdict') for f, v in res['levels'][lv].get('families', {}).items()} for lv in ('1', '2') if 'families' in res['levels'][lv]},
          'L3 sum', res['levels']['3']['board_sum_mm2'])


def write_moves(p, name, level, moves, S):
    pred = {}
    for r in sorted(moves, key=L.natural):
        q = S.cur[r]
        pred[r] = {'side': q['side'], 'xy': [round(q['xy'][0], 4), round(q['xy'][1], 4)],
                   'pads': sorted([[pd['pad'], round(pd['c'][0], 4), round(pd['c'][1], 4), pd['layers']] for pd in q['pads']], key=lambda x: (L.natural(x[0]), x[1], x[2]))}
    Path(p).write_text(json.dumps({'board': name, 'level': level, 'status': 'scratch, not a candidate', 'grid_mm': GRID,
                                   'moves': moves, 'predicted': pred}, indent=1) + '\n')


if __name__ == '__main__':
    run_board(*sys.argv[1:7])
