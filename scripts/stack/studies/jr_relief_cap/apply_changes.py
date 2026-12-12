"""JR fixed-cap relief trial (DS-339): rebuild the copied scripts from scripts/stack/studies/jr_relief_guard/ at SOURCE and
apply the edit table, then write scripts-diff.json. Host python; writes only into this folder.

Copy rule: 'jr-relief-guard' -> 'jr-relief-cap' (scratch under .circuit-cache/jr-relief-cap/) and 'jr_relief_guard' ->
'jr_relief_cap' (script folder). Nothing else is substituted. Each edit has file, source line, old and new text, reason and
class, and must apply exactly once. Classes: 'board data', 'correctness', 'defect fix (DS-339)', 'ruled method change
(DS-339)'. Exit 1 when an edit does not apply exactly once or a change has another class ('other').
Usage: apply_changes.py   (any directory). Unvalidated draft tooling.
"""
import difflib
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = '739e6255'
SRC = 'scripts/stack/studies/jr_relief_guard'
CLASSES = {'board data': 'a value from the board data', 'correctness': 'output byte-identical with the edit alone',
           'defect fix (DS-339)': 'DS-339: the seat-search touch-tolerance defect is fixed first',
           'ruled method change (DS-339)': 'DS-339 (brief mc04-jr-fixed-cap-relief-and-k-slots-brief-20261206.md Revision 1)',
           'ruled method change (DS-341)': 'DS-341 (brief Addendum 2: seat window removed; in-pad rung)',
           'adaptation (C6)': 'a folder name or start-board path of an imported script; no routing or check decision changes',
           'ruled method change (C6)': 'manager decision 2026-12-06: step C6 on the C4 board within a 6 h budget'}
COPY_RULE = [('jr-relief-guard', 'jr-relief-cap'), ('jr_relief_guard', 'jr_relief_cap')]
# C6 (classes 7 to 9 and the swap pass): scripts absent from jr_relief_guard, imported unchanged from the pilots that
# ran them, under their own copy rule; (commit, folder, files, copy rule)
IMPORTS = [
    ('3d613e7a', 'scripts/stack/studies/jr_pilot6', ['s2_padshapes.py'], []),
    ('d23e1bc1', 'scripts/stack/studies/jr_pilot6b',
     ['s2b_run.sh', 's2b_swap.py', 's6b_clusters.py', 's0_edges.py', 's3_run.sh', 's3_sort.py', 's3_ends.py', 's3_figures.py',
      's3_dangling.py', 's3_pictures.sh'],
     [('jr-pilot6b', 'jr-relief-cap'), ('jr_pilot6b', 'jr_relief_cap')]),
]
ADAPT = 'adaptation (C6)'
RULEC6 = 'ruled method change (C6)'
R_C6 = ('manager decision 2026-12-06 (step C6 on the C4 board, 6 h budget, standard vias): the swap safety stop is '
        'set by the C6 runner from the time left in the budget')
# study records and study-specific runners of the source folder are not copied
SKIP = {'apply_changes.py', 'result.py', 'durable.sh', 'resume_ds338.sh', 'README.md'}
FIX = 'defect fix (DS-339)'
RULE = 'ruled method change (DS-339)'
RULE341 = 'ruled method change (DS-341)'
R_VEC = 'seat search vectorised (numpy) for the windowless search; run C replays byte-equal (levels and moves)'
R_WIN = 'DS-341: the seat window (region box + 5.0 mm) is removed; seats anywhere in the own regions, shared area and unassigned area'
R_PAD = 'DS-341: in-pad rung, last in class 6 for a Default signal pin with no other site: one 0.6/0.3 mm via, hole wholly inside the own pad, every clearance test'
R_RULE = ('DS-339 with DS-340 (brief Addendum 1): the capped rows of placement-distance-rule.json replace the relief guard '
          '(C1/C2 limits and face terms per row group, C3 none, M3 reported); other parts may lie in their own regions or in '
          'unassigned board area; the seat window reaches UNASSIGNED_REACH_MM beyond the region box')
R_FIX = ('DS-339 defect fix: touch() counts a courtyard gap up to 1e-4 mm as an overlap, but the STRtree query that selects '
         'the parts to test used the bare envelope, so envelopes 2e-14 mm apart were never tested (R8405/U8402 in R1 and R3 '
         'of jr_relief_guard). The query envelope is widened by TOUCH_MM')

EDITS = [
    ('rb_lib.py', "EPS = 1e-6\n", "EPS = 1e-6\nTOUCH_MM = 1e-4  # touch() tolerance; courtyard STRtree queries are widened by it (DS-339 defect fix)\n", R_FIX, FIX),
    ('rb_lib.py', "    return a.distance(b) <= 1e-4\n", "    return a.distance(b) <= TOUCH_MM\n", 'one constant for the tolerance', 'correctness'),
    ('rb_lib.py', "                for o in self.cy_tree[side].query(g):\n", "                for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('rb_lib.py', "            for o in self.cy_tree[side].query(g):\n", "            for o in self.cy_tree[side].query(g.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('rb_lib.py', "                for o in self.cy_tree[side].query(hg):\n", "                for o in self.cy_tree[side].query(hg.buffer(TOUCH_MM)):\n", R_FIX, FIX),
    ('levels.py', "            for o in S.cy_tree[side].query(h):\n", "            for o in S.cy_tree[side].query(h.buffer(L.TOUCH_MM)):\n", R_FIX, FIX),
    # DS-339 / DS-340 run C: the rule file replaces the relief guard; active only with JRC_RULE set (R0 keeps the old guard)
    ('rb_lib.py', "GUARD_SLACK_MM = float(os.environ.get('JRG_GUARD_SLACK_MM', '0'))  # DS-337 guard_slack_mm\n",
     "GUARD_SLACK_MM = float(os.environ.get('JRG_GUARD_SLACK_MM', '0'))  # DS-337 guard_slack_mm\n"
     "RULE_P = os.environ.get('JRC_RULE')  # DS-339/DS-340 run C: placement-distance-rule.json; unset keeps the relief guard\n"
     "UNASSIGNED_REACH_MM = float(os.environ.get('JRC_UNASSIGNED_REACH_MM', '5.0'))  # run C seat window beyond the region box\n",
     R_RULE, RULE),
    ('rb_lib.py', "        self.pad_keepouts = defaultdict(list)\n",
     "        # DS-339: unassigned board area per face (outline less every instance region of that face)\n"
     "        self.unassigned = {s: self.outline.difference(unary_union([rg[s] for rg in self.regions.values() if rg.get(s) is not None]))\n"
     "                           for s in ('F.Cu', 'B.Cu')}\n"
     "        self.pad_keepouts = defaultdict(list)\n",
     R_RULE, RULE),
    ('rb_lib.py', "        self.base_outside = {}\n", "        self.base_outside = {}\n        self._allowed = {}\n", R_RULE, RULE),
    ('rb_lib.py', "            tot += g.area if r is None else g.difference(r).area\n        return tot\n",
     "            if RULE_P:\n"
     "                r = self.allowed(inst, side)\n"
     "            tot += g.area if r is None else g.difference(r).area\n"
     "        return tot\n\n"
     "    def allowed(self, inst, side):\n"
     "        \"\"\"DS-339 run C: where a part of instance inst may lie on a face: its own regions and the unassigned area.\"\"\"\n"
     "        k = (inst, side)\n"
     "        if k not in self._allowed:\n"
     "            r = self.B.regions.get(inst, {}).get(side)\n"
     "            u = self.B.unassigned[side]\n"
     "            self._allowed[k] = u if r is None else r.union(u)\n"
     "        return self._allowed[k]\n",
     R_RULE, RULE),
    ('rb_lib.py', "def guards(base_ex, view_ex, io, measure, m3fn):\n",
     "def load_rule():\n"
     "    \"\"\"DS-340 rows of the rule file: C1 by capacitor, C2 by (amplifier, pin, part, pad); C3 carries no limit.\"\"\"\n"
     "    rows = jload(Path(RULE_P))['rows']\n"
     "    r1 = {r['part']: r for r in rows if r['class'] == 'C1'}\n"
     "    r2 = {(*r['anchor'].split('.', 1), r['part'], r['pad']): r for r in rows if r['class'] == 'C2'}\n"
     "    return r1, r2\n\n\n"
     "def rule_row_ok(row, dist, same):\n"
     "    if row is None or row['limit_mm'] is None or dist is None:\n"
     "        return True\n"
     "    if dist > row['limit_mm'] + 1e-9:\n"
     "        return False\n"
     "    return row['face'] == 'either' or (same if row['face'] == 'same face' else same == row['base_same_face'])\n\n\n"
     "def rule_fails(m1, m2, back, rule):\n"
     "    \"\"\"Rows of measure() output outside their DS-340 limit; back: ref -> on the back face.\"\"\"\n"
     "    r1, r2 = rule\n"
     "    out = []\n"
     "    for x in m1:\n"
     "        row = r1.get(x['cap'])\n"
     "        if not rule_row_ok(row, x['distance_mm'], back.get(x['cap']) == back.get(x['ic'])):\n"
     "            out.append({'guard': row['group'], 'cap': x['cap'], 'ic': x['ic'], 'limit_mm': row['limit_mm'], 'now_mm': x['distance_mm']})\n"
     "    for x in m2:\n"
     "        row = r2.get((x['amp'], x['pin'], x['part'], x['pad']))\n"
     "        if not rule_row_ok(row, x['distance_mm'], back.get(x['part']) == back.get(x['amp'])):\n"
     "            out.append({'guard': row['group'], 'amp': x['amp'], 'pin': x['pin'], 'pad': f\"{x['part']}.{x['pad']}\",\n"
     "                        'limit_mm': row['limit_mm'], 'now_mm': x['distance_mm']})\n"
     "    return out\n\n\n"
     "def guards(base_ex, view_ex, io, measure, m3fn):\n",
     R_RULE, RULE),
    ('rb_lib.py', "    return not fails, fails, fig\n",
     "    if RULE_P:\n"
     "        # DS-339/DS-340: the rule rows replace the M1/M2 not-farther, over-10 mm and M3 guards (M3 is reported only)\n"
     "        fails = rule_fails(m1b, m2b, {f['ref']: f['back'] for f in fv}, load_rule())\n"
     "    return not fails, fails, fig\n",
     R_RULE, RULE),
    ('levels.py', "        self.views = {}\n",
     "        self.views = {}\n"
     "        self.rule = L.load_rule() if L.RULE_P else None\n"
     "        self.last_fast = None\n"
     "        if L.RULE_P:\n"
     "            self.m3 = {}   # DS-339: M3 reported, not guarded\n",
     R_RULE, RULE),
    ('levels.py', "                cons.append(('any', pairs, row['distance_mm']))\n",
     "                cons.append(self.con(self.rule[0].get(cap) if self.rule else None, pairs, row))\n", R_RULE, RULE),
    ('levels.py', "                    cons.append(('any', [(a, b) for a in src for b in tgt], row['distance_mm']))\n",
     "                    cons.append(self.con(self.rule[1].get((amp, pin, part, pad)) if self.rule else None, [(a, b) for a in src for b in tgt], row))\n",
     R_RULE, RULE),
    ('levels.py', "                    cons.append(('any', [(a, b) for a in tgt for b in src], row['distance_mm']))\n",
     "                    cons.append(self.con(self.rule[1].get((amp, pin, part, pad)) if self.rule else None, [(a, b) for a in tgt for b in src], row))\n",
     R_RULE, RULE),
    ('levels.py', "                if not any(math.hypot(a[0] + dx - b[0], a[1] + dy - b[1]) <= dmax + L.GUARD_SLACK_MM + 0.0015 for a, b in pairs):\n                    return False\n",
     "                if not any(math.hypot(a[0] + dx - b[0], a[1] + dy - b[1]) <= dmax + L.GUARD_SLACK_MM + 0.0015 for a, b in pairs):\n"
     "                    self.last_fast = _\n"
     "                    return False\n",
     R_RULE, RULE),
    ('levels.py', "    def ok(self, ref, q):\n",
     "    def con(self, rr, pairs, row):\n"
     "        \"\"\"A pad-centre constraint: the base distance (relief guard), or the DS-340 row limit (run C; none for no limit).\"\"\"\n"
     "        if self.rule is None:\n"
     "            return ('any', pairs, row['distance_mm'])\n"
     "        if rr is None or rr['limit_mm'] is None:\n"
     "            return (None, [((0.0, 0.0), (0.0, 0.0))], math.inf)\n"
     "        return (rr['group'], pairs, rr['limit_mm'])\n\n"
     "    def ok(self, ref, q):\n",
     R_RULE, RULE),
    ('levels.py', "        m1, m2, _, _ = MF.measure(fps, self.io)\n",
     "        m1, m2, _, _ = MF.measure(fps, self.io)\n"
     "        if self.rule is not None:\n"
     "            fails = L.rule_fails(m1, m2, {f['ref']: f['back'] for f in fps}, self.rule)\n"
     "            return (False, fails[0]['guard']) if fails else (True, None)\n",
     R_RULE, RULE),
    ('levels.py', "            tried['guard (pad centres)'] += 1\n",
     "            tried['guard (pad centres)' if G.rule is None else f'rule (pad centres): {G.last_fast}'] += 1\n", R_RULE, RULE),
    ('levels.py', "            tried['guard'] += 1\n",
     "            tried['guard' if G.rule is None else f'rule: {why}'] += 1\n", R_RULE, RULE),
    ('levels.py', "    prep_reg = {s: prep(g) for s, g in reg.items() if g is not None}\n",
     "    prep_reg = {s: prep(S.allowed(base['instance'], s)) for s in ('F.Cu', 'B.Cu')} if L.RULE_P else \\\n"
     "        {s: prep(g) for s, g in reg.items() if g is not None}\n",
     R_RULE, RULE),
    ('levels.py', "    x0, y0, x1, y1 = unary_union(gs).bounds\n",
     "    x0, y0, x1, y1 = unary_union(gs).buffer(L.UNASSIGNED_REACH_MM, join_style=2).bounds if L.RULE_P else unary_union(gs).bounds\n",
     R_RULE, RULE),
    ('named_pins.py', "RUNS = {'base': G / 'base/trial', 'R0': G / 'trial/R0/jr-L2', 'R1': G / 'trial/R1/jr-L2', 'R3': G / 'trial/R3/jr-L2'}\n",
     "RUNS = {'base': G / 'base/trial', 'R0': G / 'trial/R0/jr-L2', 'C': G / 'trial/C/jr-L2'}  # DS-339 A4: run C beside the base and R0\n",
     'DS-339 A4 names the hand trial QFN pad 15/16 and SOIC pins for run C; R1 and R3 are not runs of this study', RULE),
    # DS-341: the seat search vectorised (correctness: run C replays byte-equal), the seat window removed (JRD_NO_WINDOW),
    # and the in-pad rung last in class 6 for a Default signal pin (JRD_INPAD)
    ('levels.py', "import itertools\n", "import itertools\n\nimport numpy as np\n", R_VEC, 'correctness'),
    ('levels.py', "SKIP_LEVEL1 = os.environ.get('JRG_SKIP_LEVEL1') == '1'  # DS-337: level 1 not run\n",
     "SKIP_LEVEL1 = os.environ.get('JRG_SKIP_LEVEL1') == '1'  # DS-337: level 1 not run\n"
     "NO_WINDOW = os.environ.get('JRD_NO_WINDOW') == '1'  # DS-341: seats anywhere in the allowed area (no region box + reach)\n",
     R_WIN, RULE341),
    ('levels.py',
     "    x0, y0, x1, y1 = unary_union(gs).buffer(L.UNASSIGNED_REACH_MM, join_style=2).bounds if L.RULE_P else unary_union(gs).bounds\n"
     "    px, py = p['xy']\n"
     "    i0, i1 = int(math.floor((x0 - px) / GRID)), int(math.ceil((x1 - px) / GRID))\n"
     "    j0, j1 = int(math.floor((y0 - py) / GRID)), int(math.ceil((y1 - py) / GRID))\n"
     "    offs = [(i * GRID, j * GRID) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if (i, j) != (0, 0)]\n"
     "    offs.sort(key=lambda d: (round(math.hypot(*d), 6), d[1], d[0]))\n"
     "    return offs\n",
     "    if L.RULE_P and NO_WINDOW:\n"
     "        # DS-341: every grid seat whose box meets the allowed area (own regions, shared area and unassigned area, both faces)\n"
     "        x0, y0, x1, y1 = unary_union(gs + [B.unassigned[s] for s in ('F.Cu', 'B.Cu')]).bounds\n"
     "    else:\n"
     "        x0, y0, x1, y1 = unary_union(gs).buffer(L.UNASSIGNED_REACH_MM, join_style=2).bounds if L.RULE_P else unary_union(gs).bounds\n"
     "    px, py = p['xy']\n"
     "    i0, i1 = int(math.floor((x0 - px) / GRID)), int(math.ceil((x1 - px) / GRID))\n"
     "    j0, j1 = int(math.floor((y0 - py) / GRID)), int(math.ceil((y1 - py) / GRID))\n"
     "    ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing='ij')\n"
     "    ii, jj = ii.ravel(), jj.ravel()\n"
     "    keep = (ii != 0) | (jj != 0)\n"
     "    ii, jj = ii[keep], jj[keep]\n"
     "    # order (distance, dy, dx): on the 0.125 mm grid equal rounded distances are equal i*i + j*j, so the integer key is exact\n"
     "    o = np.lexsort((ii, jj, ii * ii + jj * jj))\n"
     "    return ii[o] * GRID, jj[o] * GRID\n",
     R_VEC, 'correctness'),
    ('levels.py', "    def con(self, rr, pairs, row):\n",
     "    def fast_labels(self, ref, q0, DX, DY):\n"
     "        \"\"\"fast() for arrays of offsets: per offset the index in names of the first constraint it fails, or -1.\"\"\"\n"
     "        cons = self.fast(ref, q0).cons\n"
     "        lab = np.full(len(DX), -1, dtype=np.int32)\n"
     "        alive = np.ones(len(DX), dtype=bool)\n"
     "        names = []\n"
     "        for gname, pairs, dmax in cons:\n"
     "            ok = np.zeros(len(DX), dtype=bool)\n"
     "            for a, b in pairs:\n"
     "                ok |= np.hypot(a[0] + DX - b[0], a[1] + DY - b[1]) <= dmax + L.GUARD_SLACK_MM + 0.0015\n"
     "            fail = alive & ~ok\n"
     "            if fail.any():\n"
     "                if gname not in names:\n"
     "                    names.append(gname)\n"
     "                lab[fail] = names.index(gname)\n"
     "            alive &= ok\n"
     "        return lab, names\n\n"
     "    def con(self, rr, pairs, row):\n",
     R_VEC, 'correctness'),
    ('levels.py', "            return True\n        return f\n",
     "            return True\n        f.cons = cons\n        return f\n", R_VEC, 'correctness'),
    ('levels.py',
     "    gfast = G.fast(ref, base)\n"
     "    tried = Counter()\n"
     "    for dx, dy in ([(0.0, 0.0)] if flip else []) + seat_offsets(S.B, ref, p):\n"
     "        tried['seats'] += 1\n"
     "        if not gfast(dx, dy):\n"
     "            tried['guard (pad centres)' if G.rule is None else f'rule (pad centres): {G.last_fast}'] += 1\n"
     "            continue\n",
     "    so = seat_offsets(S.B, ref, p)\n"
     "    DX, DY = (np.asarray(so[0], dtype=float), np.asarray(so[1], dtype=float)) if len(so) else (np.zeros(0), np.zeros(0))\n"
     "    if flip:\n"
     "        DX, DY = np.concatenate(([0.0], DX)), np.concatenate(([0.0], DY))\n"
     "    lab, names = G.fast_labels(ref, base, DX, DY)\n"
     "    keys = ['guard (pad centres)' if G.rule is None else f'rule (pad centres): {n}' for n in names]\n"
     "    events = []   # (offset index, key) of the per-seat tests, to rebuild the counter in first-seen order\n\n"
     "    def counts(end):\n"
     "        \"\"\"The Counter of the sequential search over offsets 0 .. end - 1, keys in first-seen order.\"\"\"\n"
     "        first = {}\n"
     "        n = Counter()\n"
     "        if end:\n"
     "            first['seats'] = 0\n"
     "            n['seats'] = end\n"
     "            part = lab[:end]\n"
     "            for k, key in enumerate(keys):\n"
     "                w = np.flatnonzero(part == k)\n"
     "                if len(w):\n"
     "                    first.setdefault(key, int(w[0]))\n"
     "                    n[key] += len(w)\n"
     "        for i, key in events:\n"
     "            first.setdefault(key, i)\n"
     "            n[key] += 1\n"
     "        tried = Counter()\n"
     "        for key in sorted(first, key=lambda k: (first[k], k != 'seats')):\n"
     "            tried[key] = n[key]\n"
     "        return tried\n"
     "    for idx in np.flatnonzero(lab < 0).tolist():\n"
     "        dx, dy = float(DX[idx]), float(DY[idx])\n"
     "        tried = None\n",
     R_VEC, 'correctness'),
    ('levels.py',
     "        if not fast(dx, dy):\n"
     "            tried['courtyard, region or reserve'] += 1\n"
     "            continue\n"
     "        q = L.moved_part(base, dx, dy) if (dx or dy) else base\n"
     "        ok, why = S.legal(ref, q, zones=zones)\n"
     "        if not ok:\n"
     "            tried['legality: ' + ' '.join(why.split(' ')[:2])] += 1\n"
     "            continue\n"
     "        ok, why = G.ok(ref, q)\n"
     "        if not ok:\n"
     "            tried['guard' if G.rule is None else f'rule: {why}'] += 1\n"
     "            continue\n"
     "        return q, dx, dy, dict(tried)\n"
     "    return None, None, None, dict(tried)\n",
     "        if not fast(dx, dy):\n"
     "            events.append((idx, 'courtyard, region or reserve'))\n"
     "            continue\n"
     "        q = L.moved_part(base, dx, dy) if (dx or dy) else base\n"
     "        ok, why = S.legal(ref, q, zones=zones)\n"
     "        if not ok:\n"
     "            events.append((idx, 'legality: ' + ' '.join(why.split(' ')[:2])))\n"
     "            continue\n"
     "        ok, why = G.ok(ref, q)\n"
     "        if not ok:\n"
     "            events.append((idx, 'guard' if G.rule is None else f'rule: {why}'))\n"
     "            continue\n"
     "        return q, dx, dy, dict(counts(idx + 1))\n"
     "    return None, None, None, dict(counts(len(DX)))\n",
     R_VEC, 'correctness'),
    # DS-341 in-pad rung
    ('s2_exact.py', "def via_sites(c, r_max, step=0.1):\n",
     "def inpad_via_ok(ex, c, net, d, dr, pad):\n"
     "    \"\"\"DS-341 in-pad rung: a via (diameter d, drill dr) whose hole lies wholly inside pad, the pin's own SMD pad (not an\n"
     "    FH12 land, not a through-hole pad, not a locked footprint), with every via_ok test against all other copper, holes,\n"
     "    rule areas and the outline (own pad excepted; the drill dr in place of VIA_DRILL).\"\"\"\n"
     "    g = Point(c).buffer(d / 2)\n"
     "    drill = Point(c).buffer(dr / 2)\n"
     "    if is_fh12(pad['ref']) or pad['d'] or pad.get('locked') or not pad['g'].contains(drill):\n"
     "        return False\n"
     "    for i in ex.pad_tree.query(g.buffer(0.3)):\n"
     "        p = ex.cu_pads[i]\n"
     "        if p is pad:\n"
     "            continue\n"
     "        if not p['d'] and g.intersects(p['g']):\n"
     "            return False\n"
     "        if p['net'] != net and g.distance(p['g']) < cl(net, p['net']) + ex.margin:\n"
     "            return False\n"
     "    for q, qnet, ql, qd in ex.near(g):\n"
     "        if qnet != net and g.distance(q) < cl(net, qnet) + ex.margin:\n"
     "            return False\n"
     "        if qd is not None and drill.distance(qd) < HOLE_CL + ex.margin:\n"
     "            return False\n"
     "    if ex.hole_tree is not None:\n"
     "        for i in ex.hole_tree.query(drill.buffer(HOLE_CL + 0.01)):\n"
     "            if drill.distance(ex.holes[i][0]) < HOLE_CL + ex.margin:\n"
     "                return False\n"
     "        for i in ex.hole_tree.query(g.buffer(HOLE_CL + 0.01)):\n"
     "            h, hnet, npth = ex.holes[i]\n"
     "            if (npth or hnet != net) and g.distance(h) < HOLE_CL + ex.margin:\n"
     "                return False\n"
     "    if any(k.intersects(g) for k in ex.keep_via):\n"
     "        return False\n"
     "    return ex.edge_ok(g)\n\n\n"
     "def via_sites(c, r_max, step=0.1):\n",
     R_PAD, RULE341),
    ('s2_fanout.py', "TP_VIA_IN_PAD = ('TP990013', 'TP990015', 'TP990017')\n",
     "TP_VIA_IN_PAD = ('TP990013', 'TP990015', 'TP990017')\n"
     "INPAD = __import__('os').environ.get('JRD_INPAD') == '1'  # DS-341: in-pad rung last for a Default signal pin\n"
     "INPAD_VIA = (0.6, 0.3)   # DS-341: one standard via, hole wholly inside the pin's own pad (ASSUMED term)\n",
     R_PAD, RULE341),
    ('s2_fanout.py', "            row['rung_a_rejections'] = why\n            if rail:\n",
     "            if INPAD and not rail and k == 'Default' and ref not in LOCK_REFS:\n"
     "                assert (vd, dr) == INPAD_VIA, (vd, dr)\n"
     "                ip = None\n"
     "                for vc in [p['c']] + X.via_sites(p['c'], 1.0, step=0.05):\n"
     "                    if not p['g'].contains(Point(vc).buffer(dr / 2)):\n"
     "                        continue\n"
     "                    if not Point(vc).buffer(vd / 2).intersects(fh12_rows) and X.inpad_via_ok(ex, vc, net, vd, dr, p):\n"
     "                        ip = vc\n"
     "                        break\n"
     "                if ip is not None:\n"
     "                    place(name, net, layer, [], ip, vd, dr, own)\n"
     "                    row.update({'sited': True, 'rung': 'in-pad', 'how': 'via in the own pad (DS-341)', 'reach_mm': None, 'turn_deg': None,\n"
     "                                'via': list(ip), 'width_mm': None, 'length_mm': 0.0, 'via_mm': [vd, dr],\n"
     "                                'via_offset_from_pad_centre_mm': round(math.dist(ip, p['c']), 4),\n"
     "                                'pad_size_mm': [round(p['g'].bounds[2] - p['g'].bounds[0], 4), round(p['g'].bounds[3] - p['g'].bounds[1], 4)],\n"
     "                                'target': 'via in pad', 'rung_a_rejections': why})\n"
     "                    recs.append(row)\n"
     "                    continue\n"
     "                row['in_pad'] = 'no legal site'\n"
     "            row['rung_a_rejections'] = why\n"
     "            if rail:\n",
     R_PAD, RULE341),
    ('s2_fanout.py', "           'via_in_pad': [x['pin'] for x in sited if x.get('how') == 'via in the pad'],\n",
     "           'via_in_pad': [x['pin'] for x in sited if x.get('how') == 'via in the pad'],\n"
     "           'in_pad_rung': {'on': INPAD, 'via_mm': list(INPAD_VIA), 'pins': [x['pin'] for x in sited if x.get('rung') == 'in-pad']},\n",
     R_PAD, RULE341),
    ('s2_fanout.py', "def natural(s):\n",
     "def _lock_refs():\n"
     "    out = set()\n\n"
     "    def walk(o):\n"
     "        if isinstance(o, dict):\n"
     "            for k, v in o.items():\n"
     "                if k in ('ref', 'reference', 'refdes') and isinstance(v, str):\n"
     "                    out.add(v)\n"
     "                walk(v)\n"
     "        elif isinstance(o, list):\n"
     "            for v in o:\n"
     "                walk(v)\n"
     "    walk(json.loads((Path(__file__).resolve().parents[4] / 'design/grid/placements.lock.json').read_text()))\n"
     "    return out\n\n\n"
     "LOCK_REFS = _lock_refs()   # DS-341: no in-pad via on locked hardware\n\n\n"
     "def natural(s):\n",
     R_PAD, RULE341),
    # C6 imports
    ('s2b_run.sh', '.circuit-cache/jr-relief-cap-* ]]', '.circuit-cache/jr-relief-cap/* ]]', 'the study scratch folder', ADAPT),
    ('s3_run.sh', '.circuit-cache/jr-relief-cap-* ]]', '.circuit-cache/jr-relief-cap/* ]]', 'the study scratch folder', ADAPT),
    ('s3_run.sh', 'k $D/s0_edges.py "$PREP/stage1/board-stage1.kicad_pcb"',
     'k $D/s0_edges.py "${S3_START_BOARD:-$PREP/stage1/board-stage1.kicad_pcb}"',
     'the trial start board stands for the stage 1 board (trial.sh has no stage 1 folder)', ADAPT),
    ('s2b_swap.py', 'SAFETY_SEC = 14_400\n',
     "SAFETY_SEC = int(os.environ.get('JRC_SWAP_SAFETY_SEC', '14400'))  # C6: set from the 6 h budget by the runner\n",
     R_C6, RULEC6),
    ('s2b_swap.py', 'import math\n', 'import math\nimport os\n', R_C6, RULEC6),
]


def git_show(p):
    return subprocess.run(['git', 'show', f'{SOURCE}:{p}'], cwd=ROOT, capture_output=True, check=True).stdout.decode()


def main():
    names = subprocess.run(['git', 'ls-tree', '--name-only', SOURCE, SRC + '/'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    files = {}
    for n in names:
        b = Path(n).name
        if b in SKIP or not b.endswith(('.py', '.sh', '.mjs')):
            continue
        t = git_show(n)
        for a, z in COPY_RULE:
            t = t.replace(a, z)
        files[b] = t
    for commit, folder, names_, rule in IMPORTS:
        for b in names_:
            t = subprocess.run(['git', 'show', f'{commit}:{folder}/{b}'], cwd=ROOT, capture_output=True, check=True).stdout.decode()
            for a, z in rule:
                t = t.replace(a, z)
            assert b not in files, b
            files[b] = t
    orig = dict(files)
    rows, bad = [], []
    for f, old, new, why, cls in EDITS:
        t = files[f]
        n = t.count(old)
        if n < 1:
            bad.append((f, old[:60], n))
            continue
        line = t[:t.index(old)].count('\n') + 1
        files[f] = t.replace(old, new)
        rows.append({'file': f, 'line': line, 'occurrences': n, 'old': old, 'new': new, 'reason': why, 'class': cls})
    if bad:
        print('STOP: edits that do not apply', bad)
        sys.exit(1)
    other = [r for r in rows if r['class'] not in CLASSES]
    for b, t in files.items():
        (HERE / b).write_text(t)
        if b.endswith('.sh'):
            (HERE / b).chmod(0o755)
    diff = {b: ''.join(difflib.unified_diff(orig[b].splitlines(True), files[b].splitlines(True), b, b)) for b in files if orig[b] != files[b]}
    out = {'status': 'UNVALIDATED DRAFT', 'source_commit': SOURCE, 'source_folder': SRC, 'copy_rule': COPY_RULE, 'imports': IMPORTS, 'skipped_files': sorted(SKIP),
           'classes': CLASSES, 'class_counts': {c: sum(1 for r in rows if r['class'] == c) for c in CLASSES}, 'other': other,
           'files': {b: {'sha256': hashlib.sha256(files[b].encode()).hexdigest(), 'edited': b in diff} for b in sorted(files)},
           'edits': rows, 'diff': diff}
    (HERE / 'scripts-diff.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps({'files': len(files), 'edits': len(rows), 'class_counts': out['class_counts'], 'other': len(other)}))
    sys.exit(1 if other else 0)


if __name__ == '__main__':
    main()
