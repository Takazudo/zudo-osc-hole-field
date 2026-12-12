"""MC04-S17: front-face K connectors for the six links that stand on the five open ICs.

Study only. Rows-level evidence on unvalidated drafts; nothing is adopted. Brief:
circuit/orchestration/campaigns/osc-stack-20261114/mc04-s17-front-face-links-brief-20261129.md (Revision 3, DS-230).

The study builds the record of a front-face link itself (Ruling F7): the base record with `geometry` holding only the
F3 or F3b rectangles, `displaced` holding 'front B', 'K F (field)', 'K F (run)' and 'K F (latch)', and a
`front_face` key. Such a record is never passed to links_gate.displaced, World.scene_links, slot_moves.link_rects,
links.add_placed, Arm1.figures, s12.link_figures or s12.judge. The only run-time replacement is the class
links_gate_part2.Field, by the subclass FrontFaceField below, installed at import (before any fork pool starts).
Every path written is under this study directory, .circuit-cache/mc04-s17/, the durable copy
/mnt/project-files/osc-s17-cache/ or the system temporary directory.
"""
from __future__ import annotations

import copy
import decimal
import hashlib
import heapq
import itertools
import json
import math
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
S12DIR = HERE.parent / 'mc04_s12_five_ic_joint'
if str(S12DIR) not in sys.path:
    sys.path.insert(0, str(S12DIR))
import s12  # noqa: E402
from s12 import lg, p2, sg, sm  # noqa: E402

ROOT = s12.ROOT
STATUS = 'ROWS-LEVEL EVIDENCE ONLY, STUDY, NOT ADOPTED, UNVALIDATED DRAFT'
FIVE = s12.FIVE
SIX = ('P-K-P-L07', 'P-K-P-L08', 'P-K-P-L12.02.01.02', 'P-K-P-L03.01', 'P-K-P-L13.01.01.02', 'P-K-P-L13.01.01.01')
IC_LINKS = {'U1415': ('P-K-P-L07', 'P-K-P-L08'), 'U5110': ('P-K-P-L12.02.01.02',), 'U8409': ('P-K-P-L03.01',),
            'U5209': ('P-K-P-L13.01.01.02',), 'U5210': ('P-K-P-L13.01.01.01',)}
LINK_IC = {lid: ic for ic, ls in IC_LINKS.items() for lid in ls}
C8_SIZES = {'P-K-P-L07': 40, 'P-K-P-L08': 40, 'P-K-P-L12.02.01.02': 8, 'P-K-P-L03.01': 26,
            'P-K-P-L13.01.01.02': 8, 'P-K-P-L13.01.01.01': 8}
# Control C5: the values the brief states; each is re-read from the snapshot through the World's context
BRIEF_PARAMS = {'gap': 17.0, 'insertion': 4.0, 'stiffened': 4.0, 'cables': {'40': 50.0, '26': 60.0, '14': 50.0, '8': 50.0},
                'depth': 6.1, 'growth': 0.25, 'latch': 1.0, 'compliance': 1.0, 'tail': 4.0,
                'class': {'PRECISION': 40.0, 'ANALOGUE': 45.0, 'WIPER': 55.0, 'LOGIC': 55.0}, 'way2': 36.0, 'bend': 2.4,
                'opposite': {'40': ['C31030', 50.0], '26': ['C63129', 60.0], '8': ['C51068', 50.0]}}
V13 = 13.0  # Ruling F3: the gap less two 2.0 mm bodies; reported, no verdict uses it
TESTS_G = ('G1', 'G2', 'G3', 'G4', 'G5', 'G6', 'G7', 'G8')
TESTS_ROWS = ('A1', 'A2', 'A3', 'A4', 'A6')
TESTS_FULL = ('A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10', 'A11')
RECT_KEYS = ('front_connector', 'front_run', 'KF_connector', 'KF_run', 'loop')
DIRV = {name: d for d, name in lg.DIR_NAMES.items()}
r4 = lg.r4

# ---------------------------------------------------------------- paths
DEV = bool(os.environ.get('S17_DEV_OUT'))  # development dry runs write only to the scratchpad (before pins)
OUTDIR = Path(os.environ['S17_DEV_OUT']) if DEV else HERE
CK = OUTDIR / 'checkpoints'
CAND = OUTDIR / 'candidates'
RESULT = OUTDIR / 'result.json'
PINS = OUTDIR / 'pins.json'
BULK = OUTDIR / 'cache' if DEV else ROOT / '.circuit-cache' / 'mc04-s17'
BULK_MANIFEST = OUTDIR / 'bulk-manifest.json'
SCRATCH = '_scratch'
DURABLE = str(OUTDIR / 'durable') + '/' if DEV else '/mnt/project-files/osc-s17-cache/'
STOPS = DURABLE + 'stops/'
CAMPAIGN = 'circuit/orchestration/campaigns/osc-stack-20261114/'
DECISIONS = ROOT / CAMPAIGN / 'decisions.md'
BRIEF = CAMPAIGN + 'mc04-s17-front-face-links-brief-20261129.md'
STUDY = 'scripts/stack/studies/mc04_s17_front_face_links/'
S16DIR = HERE.parent / 'mc04_s16_l0301_replan'
S16_BULK = ROOT / '.circuit-cache' / 'mc04-s16'
S16_MANIFEST = S16DIR / 'bulk-manifest.json'
FLEX = 'design/stack/connectors/flex-links.json'
PIN_FILES = tuple([STUDY + 's17.py', STUDY + 'test_s17.py', STUDY + 'c3_heartbeat.py',
                   'scripts/stack/studies/mc04_s12_five_ic_joint/s12.py',
                   'scripts/stack/studies/mc04_s12_five_ic_joint/joint_search.py',
                   'scripts/stack/studies/mc04_s15_no_growth_moves/guard15.py',
                   'scripts/stack/geometry/kicad_extract.py',
                   'scripts/stack/studies/mc04_s8_replacement/replacement_a2.py',
                   'scripts/stack/studies/mc04_s8_replacement/replacement_a3.py',
                   'scripts/stack/studies/mc04_s8_replacement/replacement_a4.py',
                   'scripts/stack/studies/mc04_s8_replacement/replacement_a5.py']
                  + sorted(s12.PINNED_CODE) + [FLEX, BRIEF])
PY = '/home/user/venv312/bin/python'
GUARD = ROOT / 'scripts/stack/studies/mc04_s15_no_growth_moves/guard15.py'

# ---------------------------------------------------------------- caps and ceilings (brief: Caps and run bounds)
CLOCK_S = 3.5 * 3600
STEP_CEIL = {'start': 15 * 60, 'arm0': 30 * 60, 'stage1': 15 * 60, 'stage23': 45 * 60, 'stage4': 60 * 60,
             'stage5': 30 * 60, 'end': 15 * 60}
POOL_A = 8
POOL_A_PATH = 4
STAGE2_CAP = 96
STAGE3_CAP = 200
POOL_B = 20
B_PER_IC = 20
B_PER_IC_U1415 = 100
B_JOINT = 200
B_CAP = 400
CENSUS_S = 8 * 60
MEMO_EVERY = 4000
OVERLAY_CAP = 10
WORKERS = 3
RESUME_CAP = 3
SLICE_S = int(os.environ['S17_DEV_SLICE_S']) if DEV and os.environ.get('S17_DEV_SLICE_S') else 30 * 60  # dry runs only
SLICE_MARGIN = 60
CHUNK = 12
C10_N = 12


class Stop(Exception):
    pass


class SliceEnd(Exception):
    pass


class OverlayCap(Exception):
    """The overlay cap refused a search. Never a TypeError: judge17 turns a TypeError into an A8 failure."""


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, file=sys.stderr, flush=True)


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


now = time.time


def _jdefault(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o))


def write_json(path, obj, indent=1):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=indent, ensure_ascii=False, default=_jdefault) + '\n')
    os.replace(tmp, path)


def read_json(path):
    return json.loads(Path(path).read_text())


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jclean(o):
    return json.loads(json.dumps(o, default=_jdefault))


def ck(name):
    return CK / name


def bk(rel):
    return BULK / rel


def env_nobytecode():
    e = {k: v for k, v in os.environ.items() if not k.startswith('S17_')}
    e['PYTHONDONTWRITEBYTECODE'] = '1'
    return e


# ================================================================ the Field replacement (Ruling F7)

HOOK = None  # a list while a test collects the Field instances that replace_all and build_field build


def is_ff(r):
    return bool(r.get('front_face'))


def ff_keepouts(r, latch):
    """(board, face, rect, what) of a front-face record, the five keep-outs Ruling F7 names."""
    g, f = r['geometry'], r['front_board']
    return [(f, 'B', g['front_connector'], 'front field'), (f, 'B', g['front_run'], 'front run'),
            ('K', 'F', g['KF_connector'], 'KF field'), ('K', 'F', g['KF_run'], 'KF run'),
            ('K', 'F', sg.grow(g['KF_connector'], latch), 'KF latch margin')]


_BASE_FIELD = getattr(p2.Field, 's17_base', p2.Field)


class FrontFaceField(_BASE_FIELD):
    """links_gate_part2.Field with front-face records: the base class gets the scene without them, then each adds
    front_connector and front_run on (front, B) and KF_connector, KF_run and KF_connector grown by the latch margin on
    (K, F)."""
    s17 = True
    s17_base = _BASE_FIELD

    def __init__(self, ctx, inp, out, moving):
        ff = [r for r in out if is_ff(r) and not r.get('gone')]
        super().__init__(ctx, inp, [r for r in out if not is_ff(r)], moving)
        for r in ff:
            if not r['placed']:
                continue
            for key, face, rect, what in ff_keepouts(r, self.latch):
                self.links.setdefault((key, face), sg.RectIndex()).add(rect, '%s of %s' % (what, r['id']))
        if HOOK is not None:
            HOOK.append(self)


if not getattr(p2.Field, 's17', False):
    p2.Field = FrontFaceField


# ================================================================ parameters (C5, C6)

def opposite_cables(root):
    """{circuits: [code, length]} of the stock 0.5 mm opposite-side cables at each size of the six links whose length
    equals the record's same-side cable, from flex-links.json st01e matching_set (snapshot)."""
    d = json.loads((Path(root) / FLEX).read_text())
    out = {}
    for row in d['st01e']['matching_set']['rows']:
        if row.get('pitch_mm') != 0.5:
            continue
        same = {c['length_mm'] for c in row.get('cables_30_80mm', []) if c['contacts'] == 'same'}
        opp = [c for c in row.get('cables_30_80mm', []) if c['contacts'] == 'opposite' and c['length_mm'] in same]
        if row['circuits'] in (40, 26, 8) and opp:
            out[str(row['circuits'])] = [[c['code'], c['length_mm']] for c in opp]
    return {k: v[0] if len(v) == 1 else v for k, v in sorted(out.items())}


def read_params(w):
    ctx = w.ctx
    o, g = ctx.opts, ctx.gopts
    return {'gap': ctx.gaps['P/K'], 'insertion': lg.val(o['cable']['insertion_depth_mm']),
            'stiffened': lg.val(o['cable']['straight_stiffened_outside_mm']),
            'cables': {str(z['circuits']): z['cable_length_mm'] for z in g['sizes']},
            'depth': lg.val(g['field']['depth']), 'growth': lg.val(g['field']['growth_mm']),
            'latch': lg.val(o['latch_access_margin_mm']), 'compliance': ctx.cmap.limit,
            'tail': lg.val(g['tail_rule']['hard_mm']), 'class': dict(p2.limits_of(g)),
            'way2': lg.val(g['ways_out']['way_2_radius_mm']), 'bend': lg.val(o['cable']['bend_radius_mm']),
            'opposite': opposite_cables(w.s.root), 'web': ctx.web}


def param_differences(got, want=BRIEF_PARAMS):
    bad = []
    for k, v in want.items():
        if k not in got or jclean(got[k]) != jclean(v):
            bad.append('%s: read %s, brief %s' % (k, got.get(k), v))
    return bad


def windows(L, prm, V=None):
    """Ruling F3 (U-fold) and F3b (S path) windows for a cable of length L, rounded with the gate's r4."""
    V = prm['gap'] if V is None else V
    ins, st, R = prm['insertion'], prm['stiffened'], prm['bend']
    S = r4(L - 2 * ins - math.pi * V / 2)
    return {'V': V, 'S': S, 'T': r4(S - 2 * st), 'fold': r4(V / 2), 'xmin': r4(2 * (st + R)),
            'X': r4(L - 2 * ins - V - (math.pi - 4) * R)}


def g1(path, off, win):
    if path == 'U':
        return None if abs(off) <= win['T'] + 1e-9 else '|t| = %.4f mm beyond T = %.4f mm' % (abs(off), win['T'])
    if off < win['xmin'] - 1e-9:
        return 'x = %.4f mm below %.4f mm' % (off, win['xmin'])
    if off > win['X'] + 1e-9:
        return 'x = %.4f mm beyond X = %.4f mm' % (off, win['X'])
    return None


def offsets(path, win, step):
    """The offset grid of a path: t = step k with |t| <= T, or x = step k with xmin <= x <= X."""
    if path == 'U':
        k = int(math.floor(win['T'] / step + 1e-9))
        return [r4(step * i) for i in range(-k, k + 1)]
    lo, hi = int(math.ceil(win['xmin'] / step - 1e-9)), int(math.floor(win['X'] / step + 1e-9))
    return [r4(step * i) for i in range(lo, hi + 1)]


# ================================================================ geometry (Rulings F3, F3b)

def opening_of(fc, d):
    """The front opening of a front connector field facing direction d (the edge toward d, at its centre across)."""
    cx, cy = (fc[0] + fc[2]) / 2, (fc[1] + fc[3]) / 2
    return {(1, 0): (fc[2], cy), (-1, 0): (fc[0], cy), (0, 1): (cx, fc[3]), (0, -1): (cx, fc[1])}[tuple(d)]


def dims(n, prm):
    return prm['depth'], r4(0.5 * n + 5.6), r4(0.5 * (n + 1))


def dec4(v):
    """A reported run length at four decimals, half-even on its decimal value (the brief's M1, M2 and M5 figures); the
    rectangles themselves use the gate's r4."""
    return float(decimal.Decimal(repr(v)).quantize(decimal.Decimal('0.0001'), rounding=decimal.ROUND_HALF_EVEN))


def ff_geometry(o, d, n, path, off, win, prm):
    """The rectangles of a front-face link with its front opening at o facing d. U: t = off; S: x = off."""
    D, FL, W = dims(n, prm)
    ox, oy = o
    g = {'front_connector': lg.orect(ox, oy, d, -D, 0.0, FL / 2)}
    if path == 'U':
        S = win['S']
        r1, r2 = (S + off) / 2, (S - off) / 2
        g.update({'front_run': lg.orect(ox, oy, d, 0.0, r1, W / 2),
                  'KF_connector': lg.orect(ox, oy, d, off - D, off, FL / 2),
                  'KF_run': lg.orect(ox, oy, d, off, off + r2, W / 2),
                  'loop': lg.orect(ox, oy, d, r1, r1 + win['fold'], W / 2), 'r1_mm': dec4(r1), 'r2_mm': dec4(r2)})
    else:
        g.update({'front_run': lg.orect(ox, oy, d, 0.0, off / 2, W / 2),
                  'KF_run': lg.orect(ox, oy, d, off / 2, off, W / 2),
                  'KF_connector': lg.orect(ox, oy, d, off, off + D, FL / 2)})
    g['front_run_first'] = lg.orect(ox, oy, d, 0.0, prm['tail'], W / 2)
    g.update({'path': path, 'offset': off, 'opening': [r4(ox), r4(oy)], 'direction': lg.DIR_NAMES[tuple(d)], 'V_mm': win['V']})
    return g


def ff_displaced(model, front, g, latch):
    """Footprints a front-face link displaces (Ruling F4): under front_connector on the front board's rear face, and
    under KF_connector, under KF_run and within the latch margin of KF_connector (DS-88 exemptions) on K's front face."""
    kc = g['KF_connector']
    field = model.displaced('K', 'F', kc)
    near = model.displaced('K', 'F', sg.grow(kc, latch)) - field
    return {'front B': sorted(model.displaced(front, 'B', g['front_connector'])), 'K F (field)': sorted(field),
            'K F (run)': sorted(model.displaced('K', 'F', g['KF_run'])),
            'K F (latch)': sorted(r for r in near if not lg.latch_exempt(model.lib.get(r, '')))}


def k_union(disp):
    return set(disp['K F (field)']) | set(disp['K F (run)']) | set(disp['K F (latch)'])


def disp_count(disp):
    return len(disp['front B']) + len(k_union(disp))


def cost_of(disp, path, off, win):
    return r4(disp_count(disp) + 0.25 * (abs(off) if path == 'U' else off - win['xmin']))


def front_lists(model, front, g):
    """Listed, not failed: panel-hardware pads under front_run (leads to trim) and footprints under front_run."""
    fr = g['front_run']
    pads = sorted({lab.split(' ')[-1] for _, (kind, rr, lab) in model.forb[(front, 'B')].near(fr)
                   if kind == 'rect' and lab.startswith('panel hardware') and sg.inter(fr, rr)})
    return {'trim_leads': pads, 'footprints_under_front_run': sorted(model.displaced(front, 'B', fr))}


def loop_list(model, front, g):
    if 'loop' not in g:
        return None
    lp = g['loop']
    return {'front B': sorted(model.displaced(front, 'B', lp)), 'K F': sorted(model.displaced('K', 'F', lp))}


# ================================================================ tests G1 to G8 (Ruling F4)

class Env:
    """What the tests read: the model and its compliance map, the protected set and S12's anchors, the base rows,
    sites and class limits. `of_world` builds it from the S12 World; the mutation tests build stubs."""

    def __init__(self, model, cmap, protected, anchor, searched_disp, base_rows, gap, latch, limits, site_by, prm):
        self.model, self.cmap, self.protected, self.anchor = model, cmap, protected, anchor
        self.searched_disp, self.base_rows, self.gap, self.latch = searched_disp, base_rows, gap, latch
        self.limits, self.site_by, self.prm = limits, site_by, prm

    @classmethod
    def of_world(cls, w, prm):
        return cls(w.model, w.ctx.cmap, w.protected, w.anchor, w.searched_disp, w.base_rows, w.gap, w.ctx.latch,
                   w.s.limits, w.site_by, prm)


def hit_name(h):
    return '%s (%s mm)' % (h[0], h[1]) if h[1] is not None else h[0]


def g2_test(env, front, g, arm, placed, own):
    m = env.model
    fr = g['front_run']
    if arm == 'B':
        h = lg.check_front(m, placed, front, {'front_connector': g['front_connector'], 'front_tail': fr,
                                               'front_tail_first': g['front_run_first'],
                                               'tail_rule_hard_mm': env.prm['tail']}, own)
        return None if not h else 'G2: %s' % hit_name(h)
    if not m.inside(front, fr, 0.0):
        return 'G2: front run not under its own front board %s' % front
    h = m.forbidden(front, 'B', g['front_run_first'])
    if h:
        return 'G2: first %.1f mm of the front run on %s' % (env.prm['tail'], hit_name(h))
    h = m.forbidden(front, 'B', fr, tail=True)
    if h:
        return 'G2: front run on %s' % hit_name(h)
    h = placed.hit(front, 'B', fr) or placed.hit(front, 'S', fr)
    if h:
        return 'G2: front run on %s' % hit_name(h)
    return None


def g3_test(env, front, g, placed, own):
    m = env.model
    for k in ('front_run', 'KF_run', 'KF_connector', 'loop'):
        if k in g:
            h = m.between_hit_for(g[k], own)
            if h:
                return 'G3: %s under %s' % (k, hit_name(h))
    for k in ('loop', 'front_run', 'KF_run'):
        if k not in g:
            continue
        r = g[k]
        if not m.inside('K', r, 0.0):
            return 'G3: %s not inside K' % k
        if not m.inside(front, r, 0.0):
            return 'G3: %s not inside %s' % (k, front)
        h = m.forbidden(front, 'B', r, tail=True)
        if h:
            return 'G3: %s on %s (%s rear face)' % (k, hit_name(h), front)
        h = m.forbidden('K', 'F', r, tail=True)
        if h:
            return 'G3: %s on %s (K front face)' % (k, hit_name(h))
        h = placed.hit(front, 'B', r) or placed.hit(front, 'S', r)
        if h:
            return 'G3: %s on %s' % (k, hit_name(h))
    return None


def g4_test(env, g):
    m = env.model
    if not m.inside('K', g['KF_connector'], m.margin):
        return 'G4: KF_connector outside the K outline less %.2f mm' % m.margin
    if not m.inside('K', g['KF_run'], 0.0):
        return 'G4: KF_run outside K'
    v = lg.cvalue(env.cmap, g['KF_connector'])
    if v is None:
        return 'G4: KF_connector has no node of the compliance map (DS-87 not shown)'
    if v > env.cmap.limit + 1e-12:
        return 'G4: KF_connector compliance %s above %g mm/N (DS-87)' % (v, env.cmap.limit)
    return None


def g5_test(env, g):
    h = env.model.forbidden('K', 'F', g['KF_connector'])
    if h:
        return 'G5: KF_connector on %s' % hit_name(h)
    h = env.model.forbidden('K', 'F', g['KF_run'], tail=True)
    if h:
        return 'G5: KF_run on %s' % hit_name(h)
    return None


def ff_rects(front, g):
    return [((front, 'B'), g['front_connector'], 'front_connector'), ((front, 'B'), g['front_run'], 'front_run'),
            (('K', 'F'), g['KF_connector'], 'KF_connector'), (('K', 'F'), g['KF_run'], 'KF_run')] + \
        ([(('between',), g['loop'], 'loop')] if 'loop' in g else [])


def g6_test(env, front, g, placed, others):
    """`others`: [(link id, front board, geometry)] of the other front-face links of the scene."""
    web = env.prm['web']
    for k in ('KF_connector', 'KF_run'):
        h = placed.hit('K', 'S', g[k], web)
        if h:
            return 'G6: %s within the %.1f mm web of %s' % (k, web, h[0])
    if 'loop' in g:
        h = placed.hit('K', 'S', g['loop'])
        if h:
            return 'G6: loop on %s' % h[0]
    mine = ff_rects(front, g)
    for olid, ofront, og in others:
        for bf, rect, what in mine:
            for bf2, rect2, what2 in ff_rects(ofront, og):
                if bf == bf2 and sg.inter(rect, rect2):
                    return 'G6: %s meets %s of front-face link %s' % (what, what2, olid)
    return None


def g7_test(env, front, g, disp, arm):
    """S12's strict T1 (class N and class S) on the front-face displacement, extended to KF_run (arm B also on P
    under the new front_connector); S12's T2 against anchored protected base rows grown 0.35 mm on their face."""
    keys = ['K F (field)', 'K F (run)', 'K F (latch)'] + (['front B'] if arm == 'B' else [])
    bad = set()
    anch = set()
    for k in keys:
        b = front if k == 'front B' else 'K'
        for ref in disp[k]:
            key = (b, ref)
            if key not in env.protected:
                continue
            if env.anchor.get(key):
                anch.add((b, ref))
            else:
                bad.add((ref, 'S' if env.searched_disp.get(key) else 'N'))
    if bad:
        return 'G7: T1: ' + ', '.join('%s (%s)' % x for x in sorted(bad)), sorted(bad), sorted(anch)
    rects = [(g['KF_connector'], 'KF_connector'), (g['KF_run'], 'KF_run'),
             (sg.grow(g['KF_connector'], env.latch), 'latch margin')]
    hits = []
    for key in sorted(env.anchor):
        if key not in env.protected or key[0] != 'K':
            continue
        row = env.base_rows.get(key)
        if not row or row['new'] is None or row['new_face'] != 'F':
            continue
        gr = sg.grow(row['new_courtyard'], env.gap)
        for rect, what in rects:
            if sg.inter(gr, rect):
                hits.append('%s %s under %s' % (key[0], key[1], what))
                break
    if hits:
        return 'G7: T2: ' + ', '.join(hits), hits, sorted(anch)
    return None, [], sorted(anch)


def _c(rect):
    return ((rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0)


def g8_figures(env, rec, g, arm):
    """Member and rider sites of the link: the K term from K_xy (xy when absent) to the centre of KF_connector; arm B
    also the front term from xy to the centre of the new front_connector."""
    k = _c(g['KF_connector'])
    f = _c(g['front_connector'])
    out = []
    for m in rec['members']:
        s = env.site_by[m]
        out.append(('member', m, None, min(env.limits[c] for c in s['classes']), s))
    for y in rec.get('riders_in', []):
        out.append(('rider', y['site'], y['net'], env.limits[y['class']], env.site_by[y['site']]))
    figs = []
    for kind, site, net, lim, s in out:
        kx = s.get('K_xy') or s['xy']
        d = math.hypot(kx[0] - k[0], kx[1] - k[1])
        if arm == 'B':
            d = max(d, math.hypot(s['xy'][0] - f[0], s['xy'][1] - f[1]))
        figs.append({'kind': kind, 'site': site, 'net': net, 'distance_mm': r4(d), 'limit_mm': lim,
                     'ok': d <= lim + 1e-9})
    return figs


def g8_test(env, rec, g, arm):
    figs = g8_figures(env, rec, g, arm)
    bad = [x for x in figs if not x['ok']]
    if bad:
        return 'G8: ' + ', '.join('%s %s at %.4f mm beyond %g mm' % (x['kind'], x['net'] or x['site'], x['distance_mm'],
                                                                    x['limit_mm']) for x in bad)
    return None


def gtests(env, rec, g, arm, placed, others, win, disp=None):
    """G1 to G8 in order, stopping at the first failure. Returns (first failing test or None, reason, detail)."""
    front, own = rec['front_board'], lg.rec_own(rec)
    why = g1(g['path'], g['offset'], win)
    if why:
        return 'G1', 'G1: ' + why, None
    for name, fn in (('G2', lambda: g2_test(env, front, g, arm, placed, own)),
                     ('G3', lambda: g3_test(env, front, g, placed, own)),
                     ('G4', lambda: g4_test(env, g)), ('G5', lambda: g5_test(env, g)),
                     ('G6', lambda: g6_test(env, front, g, placed, others))):
        why = fn()
        if why:
            return name, why, None
    if disp is None:
        disp = ff_displaced(env.model, front, g, env.latch)
    why, bad, anch = g7_test(env, front, g, disp, arm)
    if why:
        return 'G7', why, {'t1_or_t2': bad, 'anchored_covered': anch}
    why = g8_test(env, rec, g, arm)
    if why:
        return 'G8', why, None
    return None, None, {'anchored_covered': anch}


# ================================================================ records, scenes and the placed index

def ff_record(w, lid, cand):
    """The study-built record of a front-face link (Ruling F7). Keys that only mean something on the Z path are
    removed so that a reader of them fails visibly."""
    r = dict(w.byid[lid])
    for k in ('slot_centre', 'under_tails', 'trim_leads', 'loop_mm', 'compliance_mm_per_N', 'latch_reach',
              'slot_distance_from_centre_mm', 'cable_needed_mm', 'cost', 'grid_mm', 'refinement', 'lengthened_tail',
              'placed_only_with_lengthened_tail'):
        r.pop(k, None)
    g = cand['geometry']
    r['geometry'] = {k: g[k] for k in RECT_KEYS if k in g}
    r['displaced'] = copy.deepcopy(cand['displaced'])
    r['front_face'] = {'arm': cand['arm'], 'path': cand['path'], 'offset': cand['offset'], 'cable': cand['cable'],
                       'opening': g['opening'], 'direction': g['direction']}
    return r


def scene_out(w, scene):
    """The link list of a scene: `scene` maps a moved link to its candidate; every other link keeps its base record."""
    return [ff_record(w, r['id'], scene[r['id']]) if r['id'] in scene else r for r in w.base_out]


def scene_placed(w, scene, lid):
    """links.Placed of every live link of the scene except `lid`: non-front-face links through the gate's
    placed_index, and the front_connector and front_run of each other front-face link on (front, B)."""
    rest = [r for r in p2.live(w.base_out) if r['id'] not in scene]
    placed = lg.placed_index(rest, skip=(lid,))
    for other, c in sorted(scene.items()):
        if other == lid:
            continue
        f = w.byid[other]['front_board']
        placed.add(f, 'B', c['geometry']['front_connector'], 'front field of ' + other)
        placed.add(f, 'B', c['geometry']['front_run'], 'front run of ' + other)
    return placed


def scene_retest(w, env, scene):
    """G1 to G8 again for each moved link in the scene (G6 against the other front-face links). None or the first
    failure as 'link: reason'."""
    for lid in sorted(scene):
        c = scene[lid]
        rec = w.byid[lid]
        placed = scene_placed(w, scene, lid)
        others = [(o, w.byid[o]['front_board'], scene[o]['geometry']) for o in sorted(scene) if o != lid]
        t, why, _ = gtests(env, rec, c['geometry'], c['arm'], placed, others, c['window'], c['displaced'])
        if t:
            return '%s: %s' % (lid, why)
    return None


def cover_of(w, out):
    """Per IC the rectangles of non-front-face links on its recorded courtyard (grown 0.35 mm, as S12's base table);
    front-face rectangles lie on K's front face and are tested too."""
    res = {}
    live = p2.live(out)
    for ic in FIVE:
        fp = w.s.fps[('K', ic)]
        cy = sg.grow(fp['courtyard'], w.gap)
        got = defaultdict(set)
        for r in live:
            if not r['placed']:
                continue
            rects = [(b, f, rect, what) for b, f, rect, what in ff_keepouts(r, w.latch_field)] if is_ff(r) else \
                sm.link_rects(r['geometry'], r['front_board'], w.latch_field)
            for b, f, rect, what in rects:
                if b == 'K' and f == fp['side'] and sg.inter(cy, rect):
                    got[r['id']].add(what)
        res[ic] = {k: sorted(v) for k, v in sorted(got.items())}
    return res


# ================================================================ candidates (stage 1, arm A; stage 4, arm B)

def cand_key(arm, lid, path, off, o=None, dname=None):
    if arm == 'A':
        return 'A|%s|%s|%s' % (lid, path, off)
    return 'B|%s|%s|%s|%s|%s|%s' % (lid, path, off, o[0], o[1], dname)


def sort_key(c):
    return (c['cost'], 0 if c['path'] == 'U' else 1, abs(c['offset']), c['offset'], c['key'])


def cable_of(rec, path, prm):
    if path == 'U':
        return rec['cable'], rec['cable_length_mm']
    code, L = prm['opposite'][str(rec['circuits'])]
    return code, L


def candidate(env, w, lid, arm, path, off, o, d, win, placed, others, fc=None, full=True):
    """One candidate: geometry, displacement, cost and the first failing test (None when it passes G1 to G8)."""
    rec = w.byid[lid]
    g = ff_geometry(o, d, rec['circuits'], path, off, win, env.prm)
    if fc is not None:
        g['front_connector'] = list(fc)
    disp = ff_displaced(env.model, rec['front_board'], g, env.latch)
    t, why, det = gtests(env, rec, g, arm, placed, others, win, disp)
    code, L = cable_of(rec, path, env.prm)
    c = {'key': cand_key(arm, lid, path, off, g['opening'], g['direction']), 'lid': lid, 'arm': arm, 'path': path,
         'offset': off, 'cable': code, 'cable_length_mm': L, 'window': win, 'geometry': g, 'displaced': disp,
         'cost': cost_of(disp, path, off, win), 'first_fail': t, 'reason': why}
    if t is None and full:
        c['anchored_covered'] = det['anchored_covered']
        c['compliance_mm_per_N'] = lg.cvalue(env.cmap, g['KF_connector'])
        c['hold_K_by_hand'] = c['compliance_mm_per_N'] > env.cmap.list_above
        c['g8'] = g8_figures(env, rec, g, arm)
        c['lists'] = front_lists(env.model, rec['front_board'], g)
        c['under_loop'] = loop_list(env.model, rec['front_board'], g)
    return c


def v13_check(env, w, c, placed, others):
    """Ruling F3: G2 to G7 again with the runs and the loop of V = 13.0 mm (U-fold pool candidates only)."""
    if c['path'] != 'U':
        return None
    rec = w.byid[c['lid']]
    win13 = windows(c['cable_length_mm'], env.prm, V13)
    g = ff_geometry(c['geometry']['opening'], DIRV[c['geometry']['direction']], rec['circuits'], 'U', c['offset'], win13,
                    env.prm)
    g['front_connector'] = list(c['geometry']['front_connector'])
    front, own = rec['front_board'], lg.rec_own(rec)
    for name, fn in (('G2', lambda: g2_test(env, front, g, c['arm'], placed, own)),
                     ('G3', lambda: g3_test(env, front, g, placed, own)), ('G4', lambda: g4_test(env, g)),
                     ('G5', lambda: g5_test(env, g)), ('G6', lambda: g6_test(env, front, g, placed, others))):
        why = fn()
        if why:
            return {'T_V13': win13['T'], 'pass': False, 'first_fail': name, 'reason': why}
    disp = ff_displaced(env.model, front, g, env.latch)
    why = g7_test(env, front, g, disp, c['arm'])[0]
    if why:
        return {'T_V13': win13['T'], 'pass': False, 'first_fail': 'G7', 'reason': why}
    return {'T_V13': win13['T'], 'pass': True, 'first_fail': None, 'reason': None,
            'rects': {k: g[k] for k in ('front_run', 'KF_run', 'loop')}}


def pool_select(u_pass, s_pass, cap=POOL_A, per=POOL_A_PATH):
    """Stage 1 pool: the `per` lowest-cost candidates of each path, filled from the other path when one has fewer."""
    nu, ns = min(len(u_pass), per), min(len(s_pass), per)
    if nu < per:
        ns = min(len(s_pass), cap - nu)
    if ns < per:
        nu = min(len(u_pass), cap - ns)
    return list(u_pass[:nu]), list(s_pass[:ns])


def census_a(env, w, lid):
    """Stage 1 for one link: every U-fold t and S-path x of Ruling F3/F3b on the 0.25 mm grid, tests G1 to G8."""
    rec = w.byid[lid]
    d = DIRV[rec['direction']]
    fc = rec['geometry']['front_connector']
    o = opening_of(fc, d)
    placed = scene_placed(w, {}, lid)
    env.model.memo_for(None)
    res = {'lid': lid, 'size': rec['circuits'], 'direction': rec['direction'], 'front_connector': fc,
           'opening': [r4(o[0]), r4(o[1])], 'paths': {}}
    cands = []
    for path in ('U', 'S'):
        L = cable_of(rec, path, env.prm)[1]
        win = windows(L, env.prm)
        offs = offsets(path, win, 0.25)
        tally = {t: 0 for t in TESTS_G}
        tally['pass'] = 0
        reasons = defaultdict(int)
        passing = []
        for off in offs:
            c = candidate(env, w, lid, 'A', path, off, o, d, win, placed, [], fc)
            tally[c['first_fail'] or 'pass'] += 1
            if c['first_fail']:
                reasons[c['reason']] += 1
            else:
                passing.append(c)
            cands.append(c)
        passing.sort(key=sort_key)
        res['paths'][path] = {'cable': cable_of(rec, path, env.prm)[0], 'cable_length_mm': L, 'window': win,
                              'candidates': len(offs), 'offset_range': [offs[0], offs[-1]] if offs else None,
                              'tally': tally, 'reasons': dict(sorted(reasons.items(), key=lambda kv: -kv[1])[:40]),
                              'passing': [c['key'] for c in passing]}
    by = {c['key']: c for c in cands}
    u = [by[k] for k in res['paths']['U']['passing']]
    s = [by[k] for k in res['paths']['S']['passing']]
    pu, ps = pool_select(u, s)
    pool = sorted(pu + ps, key=sort_key)
    for c in pool:
        c['v13'] = v13_check(env, w, c, placed, [])
    res['pool'] = [c['key'] for c in pool]
    res['pool_cut'] = len(u) + len(s) > len(pool)
    env.model.memo_for(None)
    return res, cands


def census_b(env, w, lid, deadline, grid=0.25, step=1.0):
    """Stage 4, arm B, for one link: front openings on the grid within the way-2 radius of the record centre, nearest
    first, four directions; the front screens once per (opening, direction), the offsets inside. Stops at `deadline`
    (wall time) as s12.census does; the model memo is dropped every 4000 openings."""
    rec = w.byid[lid]
    n = rec['circuits']
    centre = rec['centre']
    front, own = rec['front_board'], lg.rec_own(rec)
    placed = scene_placed(w, {}, lid)
    D, FL, W = dims(n, env.prm)
    wins = {p: windows(cable_of(rec, p, env.prm)[1], env.prm) for p in ('U', 'S')}
    offs = {p: offsets(p, wins[p], step) for p in ('U', 'S')}
    grid_pts = w.ctx.grid(grid, radius=env.prm['way2'])
    tally = {'openings': len(grid_pts), 'openings_done': 0, 'spots_screened': 0, 'front_screen_fail': 0,
             'candidates': 0, 'by_test': {p: {t: 0 for t in TESTS_G} for p in ('U', 'S')}, 'passing_candidates': 0,
             'passing_spots': 0, 'complete': True}
    heap = []
    env.model.memo_for(None)
    for i, off in enumerate(grid_pts):
        if time.time() > deadline:
            tally['complete'] = False
            break
        if i % MEMO_EVERY == 0:
            env.model.memo_for(None)
        dist = math.hypot(*off)
        o = (r4(centre[0] + off[0]), r4(centre[1] + off[1]))
        for d in lg.DIRS:
            tally['spots_screened'] += 1
            fc = lg.orect(o[0], o[1], d, -D, 0.0, FL / 2)
            first = lg.orect(o[0], o[1], d, 0.0, env.prm['tail'], W / 2)
            h = lg.check_front(env.model, placed, front, {'front_connector': fc, 'front_tail': first,
                                                          'front_tail_first': first, 'tail_rule_hard_mm': env.prm['tail']},
                               own)
            if h:
                tally['front_screen_fail'] += 1
                continue
            best = None
            for p in ('U', 'S'):
                for x in offs[p]:
                    tally['candidates'] += 1
                    c = candidate(env, w, lid, 'B', p, x, o, d, wins[p], placed, [], None, full=False)
                    if c['first_fail']:
                        tally['by_test'][p][c['first_fail']] += 1
                        continue
                    tally['passing_candidates'] += 1
                    k = sort_key(c)
                    if best is None or k < best[0]:
                        best = (k, c)
            if best:
                tally['passing_spots'] += 1
                c = best[1]
                c['dist_from_centre_mm'] = r4(dist)
                key = (c['cost'], r4(dist), 0 if c['path'] == 'U' else 1, abs(c['offset']), c['offset'], c['key'])
                if len(heap) < POOL_B:
                    heapq.heappush(heap, (_Neg(key), c['key'], c))
                elif key < heap[0][0].k:
                    heapq.heapreplace(heap, (_Neg(key), c['key'], c))
        tally['openings_done'] = i + 1
    env.model.memo_for(None)
    pool = [c for _, _, c in sorted(heap, key=lambda e: e[0].k)]
    full = []
    for c in pool:
        g = c['geometry']
        full.append(candidate(env, w, lid, 'B', c['path'], c['offset'], tuple(g['opening']), DIRV[g['direction']],
                              c['window'], placed, [], None, full=True) | {'dist_from_centre_mm': c['dist_from_centre_mm']})
    for c in full:
        c['v13'] = v13_check(env, w, c, placed, [])
    tally['pool_cut'] = tally['passing_spots'] > len(full)
    return {'lid': lid, 'tally': tally, 'pool': [c['key'] for c in full], 'windows': wins}, full


class _Neg:
    """Max-heap entry on a sort key (the heap root is the worst kept spot)."""

    def __init__(self, k):
        self.k = k

    def __lt__(self, other):
        return self.k > other.k


# ================================================================ replay and judge (workers fork from the parent)

W = None
ENV = None
CANDS = {}


def scene_of(moves):
    return {lid: CANDS[k] for lid, k in moves.items()}


def replay_one(task):
    sid, moves = task
    w = W
    t = now()
    out = scene_out(w, scene_of(moves))
    rows = w.rows_only(out)
    fails, info = s12.check_rows(w, rows)
    rb = s12.rowmap(rows)
    return {'scene': sid, 'moves': moves, 'digest': s12.digest(rows),
            'a0': {ic: ('K', ic) not in rb for ic in FIVE},
            'rows_fails': {k: v for k, v in sorted(fails.items()) if v},
            'rows_pass': not any(fails.get(a) for a in TESTS_ROWS), 'counts': info['counts'],
            'protected': info['protected'], 'cover': cover_of(w, out), 'wall_s': round(now() - t, 2), 'pid': os.getpid()}


def a5_ff(env, w, lid, c):
    """A5 restated for a front-face link (Ruling F5)."""
    rec = w.byid[lid]
    g = c['geometry']
    fails = []
    why = g1(c['path'], c['offset'], c['window'])
    if why:
        fails.append('%s G1: %s' % (lid, why))
    comp = lg.cvalue(env.cmap, g['KF_connector'])
    if comp is None or comp > env.cmap.limit + 1e-12:
        fails.append('%s KF_connector compliance above the limit (%s)' % (lid, comp))
    figs = g8_figures(env, rec, g, c['arm'])
    for x in figs:
        if not x['ok']:
            fails.append('%s %s beyond its class distance' % (lid, x['net'] or x['site']))
    dist = None
    if c['arm'] == 'B':
        dist = r4(math.dist(g['opening'], rec['centre']))
        if dist > env.prm['way2'] + 1e-9:
            fails.append('%s front opening %.4f mm from the record centre, beyond %.1f mm' % (lid, dist, env.prm['way2']))
    return {'arm': c['arm'], 'path': c['path'], 'offset': c['offset'], 'cable': c['cable'],
            'compliance_mm_per_N': comp, 'hold_K_by_hand': comp is None or comp > env.cmap.list_above,
            'class_distances': figs, 'leads_to_trim_under_front_run': front_lists(env.model, rec['front_board'], g),
            'front_opening_from_centre_mm': dist}, fails


def judge17(w, env, scene, rows, run_overlay_search=True):
    """S12's acceptance on a scene with front-face links: A1 to A4 and A6 by s12.check_rows, A5 restated, A7 to A11 by
    s12.overlay_part with s.rows and s.out set to the scene, on the pattern of S16's judge_replan (TypeError kept)."""
    s = w.s
    fails, info = s12.check_rows(w, rows)
    fails = defaultdict(list, fails)
    figs = {}
    for lid, c in sorted(scene.items()):
        f, bad = a5_ff(env, w, lid, c)
        figs[lid] = f
        fails['A5'] += bad
    ra, rb = w.base_rows, s12.rowmap(rows)
    out = scene_out(w, scene)
    old_rows, old_out = s.rows, s.out
    s.rows, s.out = rb, out
    crashed = None
    try:
        try:
            res = s12.overlay_part(w, ra, rb, info, fails, None, run_overlay_search)
        except TypeError as e:
            crashed = 'S8 block search stopped: an earlier overlay block has no pose (%s)' % e
            fails = defaultdict(list, {k: v for k, v in fails.items() if k not in ('A7', 'A8', 'A9', 'A10', 'A11')})
            res = s12.overlay_part(w, ra, rb, info, fails, None, False)
            fails['A8'].append(crashed)
    finally:
        s.rows, s.out = old_rows, old_out
    if crashed:
        res['overlay_search_stopped'] = crashed
    res.update({'fails': {k: v for k, v in sorted(fails.items()) if v}, 'rows': info, 'link_figures': figs})
    res['passes'] = {a: not fails.get(a) for a in TESTS_FULL}
    return res


def classify_lite(fails):
    """Ruling Q4 of the S16b brief on a judge failure dict: 'pass', 'final' or 'undecided' (LITE UNDECIDED)."""
    flat = [(a, x) for a, v in fails.items() for x in v]
    notrun = [x for a, x in flat if a == 'A8' and x.startswith('overlay search not run')]
    other = [(a, x) for a, x in flat if not (a == 'A8' and x.startswith('overlay search not run'))]
    if not other:
        return 'pass'
    if not notrun:
        return 'final'
    if any(a == 'A8' and 'a decoupler row breaks the block rule while the IC row is unchanged' in x for a, x in other):
        return 'final'
    if any(a == 'A5' for a, _ in other):
        return 'final'
    return 'undecided'


def lite_one(task):
    sid, moves, digest = task
    w = W
    t = now()
    scene = scene_of(moves)
    rows = w.rows_only(scene_out(w, scene))
    d = s12.digest(rows)
    j = judge17(w, ENV, scene, rows, False)
    return {'scene': sid, 'digest_equal': d == digest, 'status': classify_lite(j['fails']), 'fails': j['fails'],
            'link_figures': j['link_figures'], 'wall_s': round(now() - t, 2)}


class OverlayCounter:
    """Counts S8 block searches on disk; checked and written before each search; refuses the 11th."""

    def __init__(self, path, cap=OVERLAY_CAP):
        self.path = Path(path)
        self.cap = cap
        self.scene = None

    def read(self):
        return read_json(self.path) if self.path.exists() else {'cap': self.cap, 'count': 0, 'before_each': []}

    def wrap(self, fn):
        def counted(*a, **k):
            st = self.read()
            if st['count'] >= self.cap:
                raise OverlayCap('overlay cap of %d block searches reached (count %d)' % (self.cap, st['count']))
            st['before_each'].append({'count_before': st['count'], 'at': utc(), 'scene': self.scene,
                                      'ic': '%s %s' % (a[1], a[2]) if len(a) >= 3 else None})
            st['count'] += 1
            write_json(self.path, st)
            return fn(*a, **k)
        counted.wrapped = fn
        return counted


def judge_full_guarded(fn):
    try:
        return {'status': 'judged', 'judge': fn()}
    except OverlayCap as e:
        return {'status': 'STAGE 3 INCOMPLETE (CAP)', 'reason': str(e)}


# ================================================================ scenes: per IC, joint, arm B

def ic_order():
    return [ic for ic in IC_LINKS]


def pair_choices(w, env, pools, ic):
    """Choices of one IC: [(moves, cost, idx)] in order (summed cost, pool indices); U1415 pairs that fail the scene
    retest (G6 together) are returned apart."""
    links = IC_LINKS[ic]
    lists = [[(i, k) for i, k in enumerate(pools.get(l, []))] for l in links]
    out, bad = [], []
    for combo in itertools.product(*lists):
        moves = {l: k for l, (i, k) in zip(links, combo)}
        cost = r4(sum(CANDS[k]['cost'] for _, k in combo))
        idx = tuple(i for i, _ in combo)
        out.append((moves, cost, idx))
    out.sort(key=lambda x: (x[1], x[2]))
    if len(links) == 1:
        return out, bad
    good = []
    for moves, cost, idx in out:
        why = scene_retest(w, env, scene_of(moves))
        if why:
            bad.append((moves, cost, idx, why))
        else:
            good.append((moves, cost, idx))
    return good, bad


def joint_scenes(w, env, choices, passed, cap):
    """Joint scenes over the ICs of `choices` ({ic: [(moves, cost, idx)]}), ordered by the number of ICs whose choice
    did not pass in stage 2, summed cost, then pool indices in link order; scene retest before each; up to `cap`
    scenes that pass the retest. Returns (scenes, retest failures, eligible count seen)."""
    ics = [ic for ic in ic_order() if ic in choices]
    allc = []
    for combo in itertools.product(*[choices[ic] for ic in ics]):
        moves = {}
        for ch in combo:
            moves.update(ch[0])
        nonpass = sum(1 for ic, ch in zip(ics, combo) if canon_moves(ch[0]) not in passed.get(ic, set()))
        cost = r4(sum(ch[1] for ch in combo))
        idx = tuple(i for ch in combo for i in ch[2])
        allc.append((nonpass, cost, idx, moves))
    allc.sort(key=lambda x: (x[0], x[1], x[2]))
    scenes, fails = [], []
    for nonpass, cost, idx, moves in allc:
        if len(scenes) >= cap:
            break
        why = scene_retest(w, env, scene_of(moves))
        if why:
            fails.append({'moves': moves, 'cost': cost, 'why': why})
            continue
        scenes.append({'moves': moves, 'cost': cost, 'idx': list(idx), 'ics': ics, 'nonpass': nonpass})
    return scenes, fails, len(allc)


def canon_moves(moves):
    return tuple(sorted(moves.items()))


# ================================================================ verdicts (Ruling F5)

def stage4_trigger(scenes):
    """ICs with no scene of stages 2 and 3 that passes A0 for it and A1 to A4 and A6."""
    ok = {ic for s in scenes if s.get('replayed') and s['stage'] in (2, 3) and s['rows_pass'] for ic in FIVE
          if s['a0'][ic]}
    return [ic for ic in FIVE if ic not in ok]


def verdicts(scenes, judged, legal, bounds):
    """Per-IC verdicts and the run verdict from scene records.

    scenes: [{'id', 'stage', 'kind' ('per-IC'|'joint'), 'arm', 'replayed', 'rows_pass', 'a0', 'moves'}];
    judged: {scene id: 'pass' | 'fail' | 'cap' | 'undecided'} (stage 3 full, or the lite status when not judged full);
    legal: {ic: bool} (every link of the IC has a candidate passing G1 to G8, and for U1415 a pair passes G6 together);
    bounds: {ic: [reasons]} of pool, replay and census bounds."""
    per, freed_in = {}, {}
    for ic in FIVE:
        rows_sc = [s for s in scenes if s.get('replayed') and s['rows_pass'] and s['a0'][ic]]
        full = [s for s in rows_sc if judged.get(s['id']) == 'pass']
        if full:
            best = sorted(full, key=lambda s: (s['kind'] != 'joint', s['id']))
            per[ic] = {'verdict': 'FREED AT ROWS LEVEL', 'scenes': [s['id'] for s in best],
                       'kinds': sorted({s['kind'] for s in full})}
            freed_in[ic] = full
            continue
        if rows_sc:
            inc = any(judged.get(s['id']) in ('cap', 'undecided', None) for s in rows_sc)
            v = 'ROWS PASS, STAGE 3 INCOMPLETE (CAP)' if inc else 'ROWS PASS, STAGE 3 FAILS'
        elif legal.get(ic):
            v = 'COVER CLEARED, STILL BLOCKED'
        else:
            v = 'NO FRONT-FACE PLACE'
        if bounds.get(ic):
            v += ' (BOUNDED)'
        per[ic] = {'verdict': v, 'scenes': [s['id'] for s in rows_sc]}
    joint_ok = [s for s in scenes if s['kind'] == 'joint' and s.get('replayed') and s['rows_pass']
                and judged.get(s['id']) == 'pass']
    best, n = None, 0
    for s in sorted(joint_ok, key=lambda s: s['id']):
        k = sum(1 for ic in FIVE if s['a0'][ic])
        if k > n:
            best, n = s, k
    together = sorted(ic for ic in FIVE if best and best['a0'][ic])
    more = sorted(ic for ic in FIVE if per[ic]['verdict'] == 'FREED AT ROWS LEVEL' and ic not in together)
    capped = any(bounds.get(ic) or per[ic]['verdict'].startswith('ROWS PASS, STAGE 3 INCOMPLETE')
                 for ic in FIVE if per[ic]['verdict'] != 'FREED AT ROWS LEVEL')
    if n == 5:
        run = 'ALL FIVE FREED AT ROWS LEVEL (JOINT)'
    else:
        run = '%d OF FIVE FREED TOGETHER (JOINT), %d MORE FREED ONLY IN PER-IC SCENES' % (n, len(more))
        if capped:
            run += ' (BOUNDED)'
    return per, {'verdict': run, 'together': together, 'joint_scene': best['id'] if best else None,
                 'more_per_ic': more, 'bounded': capped and n < 5}


# ================================================================ pins (Ruling F7: the brief by its file hash)

def compute_pins(root=ROOT):
    return {p: sha_file(Path(root) / p) for p in PIN_FILES}


def write_pins():
    inp, bad = s12.input_pins()
    if bad:
        raise SystemExit('s12.input_pins() differs at the snapshot: %s' % bad)
    pins = compute_pins()
    write_json(PINS, {'written': utc(), 'files': pins, 'brief': BRIEF, 'brief_sha256_read_from_file': pins[BRIEF],
                      's12_input_pins': inp, 'commit': s12.git('rev-parse', 'HEAD', text=True).strip()})
    return pins


def verify_pins(root=ROOT, pins_path=None):
    """Problems of the sources at `root` against pins.json (empty when every hash matches)."""
    pins_path = pins_path or PINS
    if not Path(pins_path).exists():
        return ['pins.json missing']
    want = read_json(pins_path)['files']
    bad = []
    for p, h in want.items():
        f = Path(root) / p
        if not f.exists():
            bad.append('%s missing' % p)
        elif sha_file(f) != h:
            bad.append('%s changed' % p)
    return bad


def loaded_repo_modules():
    r = str(ROOT) + os.sep
    return sorted(os.path.relpath(m.__file__, ROOT) for m in list(sys.modules.values())
                  if getattr(m, '__file__', None) and str(m.__file__).startswith(r))


# ================================================================ the STOP tripwire (S16b Ruling Q5, S17 paths)

class StopPaths:
    def __init__(self, ck_dir=None, stops=None, decisions=None):
        self.ck = Path(ck_dir or CK)
        self.stops = str(stops or STOPS)
        self.decisions = Path(decisions or DECISIONS)

    @property
    def stop_json(self):
        return self.ck / 'stop.json'

    @property
    def run_json(self):
        return self.ck / 'run.json'

    @property
    def ruling(self):
        return self.ck / 'ruling.json'


def durable_stops(paths):
    d = Path(paths.stops)
    if not d.is_dir():
        return []
    return sorted(f.name for f in d.iterdir() if f.is_file())


def start_gate(paths=None):
    """Problems that keep the driver from starting. The records are checkpoints/stop.json, a `stop` in run.json and
    any file in the durable stops/ folder; a record is cleared only by checkpoints/ruling.json naming a decision row
    and the SHA-256 of the stop record, with a row of that ID in decisions.md whose text holds that hash. A tripwire
    and a record, not a lock."""
    p = paths or StopPaths()
    hashes, found = set(), []
    if p.stop_json.exists():
        hashes.add(sha_file(p.stop_json))
        found.append('checkpoints/stop.json')
    if p.run_json.exists():
        r = read_json(p.run_json)
        if r.get('stop'):
            found.append('run.json stop: %s' % r['stop'])
            if r.get('stop_sha256'):
                hashes.add(r['stop_sha256'])
    for name in durable_stops(p):
        found.append('durable %s' % name)
        m = re.search(r'([0-9a-f]{64})', name)
        if m:
            hashes.add(m.group(1))
    if not found:
        return []
    if not p.ruling.exists():
        return ['a STOP record exists and no ruling.json clears it: %s' % '; '.join(found)]
    try:
        rl = read_json(p.ruling)
        row, h = rl['decision_row'], rl['stop_sha256']
    except Exception as e:  # noqa: BLE001
        return ['ruling.json is unreadable or incomplete (%s); records: %s' % (e, '; '.join(found))]
    if not hashes or hashes != {h}:
        return ['ruling.json hash %s does not match the stop records %s' % (h, sorted(hashes))]
    text = p.decisions.read_text() if p.decisions.exists() else ''
    rows = [ln for ln in text.splitlines() if re.match(r'^\|\s*%s\s*\|' % re.escape(row), ln)]
    if not rows:
        return ['decisions.md has no row %s' % row]
    if not any(h in ln for ln in rows):
        return ['decisions.md row %s does not hold the hash %s' % (row, h)]
    return []


def record_stop(reason, detail=None, paths=None, run_rec=None):
    p = paths or StopPaths()
    doc = {'stop': reason, 'at': utc(), 'detail': detail, 'status': STATUS,
           'note': 'A STOP is final for the run (STOP 9). Only a decision row reopens it.'}
    write_json(p.stop_json, doc)
    h = sha_file(p.stop_json)
    rec = run_rec if run_rec is not None else (read_json(p.run_json) if p.run_json.exists() else {})
    rec['stop'] = reason
    rec['stop_sha256'] = h
    write_json(p.run_json, rec)
    d = Path(p.stops)
    d.mkdir(parents=True, exist_ok=True)
    dst = d / ('stop-%s.json' % h)
    shutil.copyfile(p.stop_json, dst)
    time.sleep(10)
    ok = sha_file(dst) == h
    rec['stop_durable'] = {'path': str(dst), 'reread_equal': ok, 'reread_at': utc()}
    write_json(p.run_json, rec)
    return h, ok


# ================================================================ the clock and the slices

class Clock:
    def __init__(self, path):
        self.path = path
        self.rec = read_json(path) if path.exists() else {'clock_s': 0.0, 'steps': {}, 'segments': [], 'resumes': [],
                                                          'slices': [], 'executor_timed': {}}
        self.mark = now()
        self.step = None
        self.rec['segments'].append({'start': self.mark, 'pid': os.getpid()})

    def total(self):
        return self.rec['clock_s'] + sum(self.rec['executor_timed'].values())

    def tick(self, step=None, save=True):
        t = now()
        dt = t - self.mark
        self.mark = t
        self.rec['clock_s'] += dt
        st = step or self.step
        if st:
            self.rec['steps'][st] = self.rec['steps'].get(st, 0.0) + dt
        self.rec['segments'][-1]['end'] = t
        if save:
            write_json(self.path, self.rec)
        if self.total() > CLOCK_S:
            raise Stop('STOP 6: the cumulative 3.5-hour ceiling is spent (%.0f s)' % self.total())
        if st in STEP_CEIL and self.rec['steps'][st] > STEP_CEIL[st]:
            raise Stop('STOP 5: the %s ceiling (%d min) is passed (%.0f s)' % (st, STEP_CEIL[st] // 60,
                                                                             self.rec['steps'][st]))

    def begin(self, step):
        self.tick(self.step)
        self.step = step

    def used(self, step):
        return self.rec['steps'].get(step, 0.0)


class Slice:
    """A slice of at most 30 minutes: before each unit of work the driver checks that the unit fits; when it does not,
    it ends the slice at the checkpoint it stands on (SliceEnd), and the executor starts the next."""

    def __init__(self, length=SLICE_S):
        self.t0 = now()
        self.length = length

    def left(self):
        return self.length - (now() - self.t0)

    def need(self, est, where):
        # a unit longer than a whole slice still runs at the start of a fresh slice (no endless empty slices)
        if self.left() < est + SLICE_MARGIN and now() - self.t0 > 30:
            raise SliceEnd('%s (%.0f s left in the slice, unit estimate %.0f s)' % (where, self.left(), est))


# ================================================================ the bulk cache, its index and manifest

def bulk_files(bulk=None):
    bulk = Path(bulk or BULK)
    if not bulk.exists():
        return []
    return sorted(str(f.relative_to(bulk)) for f in bulk.rglob('*.json') if SCRATCH not in f.relative_to(bulk).parts)


def write_bulk(rel, obj):
    write_json(bk(rel), obj)
    idx = read_json(ck('bulk-index.json')) if ck('bulk-index.json').exists() else {}
    idx[rel] = sha_file(bk(rel))
    write_json(ck('bulk-index.json'), idx)


def bulk_index_problems():
    """STOP 7 at a slice start: every cached file written so far is present and unchanged."""
    if not ck('bulk-index.json').exists():
        return []
    idx = read_json(ck('bulk-index.json'))
    return ['%s %s' % (r, 'absent' if not bk(r).exists() else 'differs') for r, h in sorted(idx.items())
            if not bk(r).exists() or sha_file(bk(r)) != h]


def write_manifest():
    files = {r: {'sha256': sha_file(BULK / r), 'bytes': (BULK / r).stat().st_size} for r in bulk_files()}
    write_json(BULK_MANIFEST, {
        'why': 'The owner rule forbids Git LFS and committed large intermediate dumps (circuit/ORCHESTRATION.md '
               'section 6: large intermediates as budgeted artifacts, recovery-critical bytes outside the VM).',
        'cache': str(BULK.relative_to(ROOT)) if BULK.is_relative_to(ROOT) else str(BULK),
        'durable_copy': {'location': DURABLE, 'layout': 'same relative paths, with a copy of this manifest'},
        'reproducibility': 'a re-run does not reproduce these hashes: records carry wall times; an arm B census that '
                           'reached its deadline is not reproducible',
        'files': files, 'total_bytes': sum(v['bytes'] for v in files.values())})


def bulk_state(bulk=None, manifest=None):
    """(present, problems): the cache against the manifest. Absent: (False, []). Partly present or altered: problems."""
    bulk, manifest = Path(bulk or BULK), Path(manifest or BULK_MANIFEST)
    if not manifest.exists():
        return False, ['bulk-manifest.json missing']
    man = read_json(manifest)['files']
    missing = [r for r in man if not (bulk / r).exists()]
    if man and len(missing) == len(man):
        return False, []
    bad = ['%s absent from the cache' % r for r in missing]
    for r, v in man.items():
        f = bulk / r
        if f.exists() and (f.stat().st_size != v['bytes'] or sha_file(f) != v['sha256']):
            bad.append('%s differs from the manifest' % r)
    bad += ['%s in the cache but not in the manifest' % r for r in sorted(set(bulk_files(bulk)) - set(man))]
    return True, bad


def durable_copy():
    man = read_json(BULK_MANIFEST)['files']
    for r in man:
        dst = Path(DURABLE + r)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BULK / r, dst)
    shutil.copyfile(BULK_MANIFEST, DURABLE + 'bulk-manifest.json')
    copied = utc()
    time.sleep(10)
    bad = [r for r, v in man.items() if not Path(DURABLE + r).exists() or sha_file(DURABLE + r) != v['sha256']]
    rec = {'location': DURABLE, 'copied_utc': copied, 'reread_utc': utc(), 'files_verified': len(man) - len(bad),
           'problems': bad, 'manifest_copy_identical': sha_file(DURABLE + 'bulk-manifest.json') == sha_file(BULK_MANIFEST)}
    write_json(ck('durable-copy.json'), rec)
    return rec


def digest_excluded(rel):
    """DS-220: no file under checkpoints/guard/, no run.json, and nothing a running process may still write (the C3
    folder, where the detached heartbeat's guard writes, and the bulk index the driver rewrites)."""
    return rel.startswith('checkpoints/guard/') or rel == 'checkpoints/run.json' or rel.startswith('checkpoints/c3/') \
        or rel == 'checkpoints/bulk-index.json' or not rel.endswith('.json')


def checkpoint_digests(outdir=None):
    outdir = Path(outdir or OUTDIR)
    out = {}
    for f in sorted((outdir / 'checkpoints').rglob('*.json')):
        rel = str(f.relative_to(outdir))
        if not digest_excluded(rel):
            out[rel] = sha_file(f)
    return out


def digest_problems(outdir, digests):
    outdir = Path(outdir)
    return ['digest of %s differs' % p for p, h in digests.items()
            if not (outdir / p).exists() or sha_file(outdir / p) != h]


def cache_verdict(bulk, manifest):
    """('OK' | 'PARTIAL' | 'FAILED', problems) of the cache against its manifest."""
    present, bad = bulk_state(bulk, manifest)
    if bad:
        return 'FAILED', bad
    return ('OK' if present else 'PARTIAL'), []


# ================================================================ controls

def pool_ctx():
    return multiprocessing.get_context('fork')


def control_record(name, ok, detail, t0):
    rec = {'control': name, 'pass': bool(ok), 'detail': jclean(detail), 'wall_s': round(now() - t0, 1), 'at': utc()}
    write_json(ck('arm0/%s.json' % name), rec)
    log(name, 'PASS' if ok else 'FAIL', rec['wall_s'])
    return rec


def run_guarded(name, cmd, timeout=2400, cwd=None):
    gj = ck('guard/%s.json' % name)
    gj.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([PY, str(GUARD), str(gj), '--'] + cmd, capture_output=True, text=True, timeout=timeout,
                       cwd=str(cwd or ROOT), env=env_nobytecode())
    ck('logs').mkdir(parents=True, exist_ok=True)
    ck('logs/%s.log' % name).write_text(p.stdout + '\n--- stderr ---\n' + p.stderr)
    return p


def s16_cache_state():
    present, bad = bulk_state(S16_BULK, S16_MANIFEST)
    return {'present': present, 'problems': bad}


def c1_control(tag):
    """C1: S12's joint_search.py --check passes; S16's replan.py --check gives rc 0 and test_s16 passes (34 tests),
    with S16's cache equal to S16's bulk-manifest.json (an absent or different cache fails; no substitute)."""
    st = s16_cache_state()
    if not st['present'] or st['problems']:
        return False, {'s16_cache': st}
    a = run_guarded('c1-%s-s12-check' % tag, [PY, 'scripts/stack/studies/mc04_s12_five_ic_joint/joint_search.py',
                                              '--check'])
    a_ok = a.returncode == 0 and 'input pins, P3, P4, P11, 0 scenes and 6 checkpoint digests verified' in a.stdout
    b = run_guarded('c1-%s-s16-check' % tag, [PY, 'replan.py', '--check'], cwd=S16DIR)
    want = 'result.json current: pins verified, offline controls and the mutations re-run equal, 219 digests, ' \
           '3 stage 2b replays and 0 scenes re-run (189 cached files verified against the manifest)'
    b_ok = b.returncode == 0 and 'SOURCE CHANGED' not in b.stdout and want in b.stdout
    c = run_guarded('c1-%s-s16-unittest' % tag, [PY, '-m', 'unittest', 'test_s16'], cwd=S16DIR)
    c_ok = c.returncode == 0 and re.search(r'Ran 34 tests', c.stderr) is not None and '\nOK' in c.stderr
    st2 = s16_cache_state()
    ok = a_ok and b_ok and c_ok and st2['present'] and not st2['problems']
    return ok, {'s12_check': {'rc': a.returncode, 'tail': a.stdout.strip()[-300:]},
                's16_check': {'rc': b.returncode, 'tail': b.stdout.strip()[-400:]},
                'test_s16': {'rc': c.returncode, 'tail': c.stderr.strip()[-200:]}, 's16_cache': st2}


def full_replay_child(out_json):
    t = now()
    doc, reads = s12.full_replay(None)
    write_json(out_json, {'doc': doc, 'working_tree_reads': reads, 'wall_s': round(now() - t, 1),
                          'field_class': '%s.%s' % (p2.Field.__module__, p2.Field.__name__),
                          'field_is_s17': bool(getattr(p2.Field, 's17', False))})


def c2_control():
    """C2: the full base replay (links_gate.gate_run, then links_gate_part2.run) with the Field subclass installed, in a
    child process, equal to the base (S12 P8)."""
    base_doc = s12.gjson(s12.BASE, s12.GATE)
    op = bk(SCRATCH + '/c2-full.json')
    op.parent.mkdir(parents=True, exist_ok=True)
    p = run_guarded('c2-full-replay', [PY, str(HERE / 's17.py'), '--full-replay', str(op)])
    if p.returncode:
        return False, {'returncode': p.returncode, 'stderr_tail': p.stderr[-1500:]}
    d = read_json(op)
    shutil.rmtree(bk(SCRATCH), ignore_errors=True)
    doc = d['doc']
    diffs = s12.compare_links(doc['links'], base_doc['links'])
    rows_eq = json.dumps(doc['replacement']) == json.dumps(base_doc['replacement']['footprints'])
    ways = doc['ways_out'] == base_doc['ways_out']
    cons = doc['consolidation'] == base_doc['consolidation']
    ok = d['field_is_s17'] and not diffs and rows_eq and ways and cons and not doc['hold_errors']
    return ok, {'field_class_in_child': d['field_class'], 'field_is_s17': d['field_is_s17'], 'link_differences': diffs,
                'rows_equal': rows_eq, 'ways_out_equal': ways, 'consolidation_equal': cons,
                'hold_errors': doc['hold_errors'], 'working_tree_reads': len(d['working_tree_reads']),
                'child_wall_s': d['wall_s']}


def c3_control():
    """C3: the six clauses of S16b erratum 1, E1: a detached 5-minute heartbeat under the guard outlives its wrapper,
    killed at 120 s; the guard finishes with child rc 0 and keeps sampling after the wrapper's end."""
    d = ck('c3')
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    wrapper = d / 'c3_wrapper.sh'
    wrapper.write_text(
        '#!/bin/bash\n'
        '# C3 wrapper: starts the guarded heartbeat detached, then reports itself alive every 10 s until killed.\n'
        'D=%s\n' % d +
        'echo "wrapper_start $(date +%%s.%%N) pid $$" > $D/wrapper.txt\n'
        'setsid nohup %s %s $D/guard.json -- %s %s $D/heartbeat.txt > /dev/null 2>&1 < /dev/null &\n'
        % (PY, GUARD, PY, HERE / 'c3_heartbeat.py') +
        'echo "child_started $(date +%s.%N)" >> $D/wrapper.txt\n'
        'while true; do echo "wrapper_alive $(date +%s.%N)" >> $D/wrapper.txt; sleep 10; done\n')
    t0 = now()
    p = subprocess.run(['timeout', '-s', 'KILL', '120', 'bash', str(wrapper)], capture_output=True, text=True)
    t1 = now()
    deadline = t0 + 300 + 60
    while now() < deadline:
        g = d / 'guard.json'
        if g.exists() and read_json(g).get('finished'):
            break
        time.sleep(5)
    hb = [float(x) for x in (d / 'heartbeat.txt').read_text().split()] if (d / 'heartbeat.txt').exists() else []
    sp = d / 'guard.json.samples.jsonl'
    samples = sp.read_text().splitlines() if sp.exists() else []
    after = [x for x in samples if json.loads(x)['t'] > t1]
    g = read_json(d / 'guard.json') if (d / 'guard.json').exists() else {}
    detail = {'tool_limit_s': 120, 'wrapper_rc': p.returncode, 'wrapper_s': round(t1 - t0, 1),
              'heartbeat_lines': len(hb), 'heartbeat_lines_after_wrapper_end': sum(1 for x in hb if x > t1),
              'guard_samples': len(samples), 'guard_samples_after_wrapper_end': len(after),
              'guard_finished': g.get('finished'), 'child_returncode': g.get('returncode')}
    return c3_accept(detail), detail


def c3_accept(d):
    """S16b erratum 1, E1: a SIGKILL from `timeout -s KILL` reads 137 through a shell and -9 through subprocess.run."""
    return d['wrapper_rc'] in (137, -9) and d['wrapper_s'] >= 119 and d['heartbeat_lines_after_wrapper_end'] >= 150 \
        and bool(d['guard_finished']) and d['child_returncode'] == 0 and d['guard_samples_after_wrapper_end'] > 0


def c4_control():
    """C4: pins verified (the brief by its file hash), s12.input_pins() at the snapshot, every repository module this
    process loaded is pinned; a scratch copy with one byte changed is refused."""
    bad = verify_pins()
    inp, inbad = s12.input_pins()
    mods = [m for m in loaded_repo_modules() if m not in PIN_FILES]
    scratch = bk(SCRATCH + '/c4')
    shutil.rmtree(scratch, ignore_errors=True)
    try:
        for p_ in PIN_FILES:
            t = scratch / p_
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / p_, t)
        f = scratch / PIN_FILES[0]
        b = bytearray(f.read_bytes())
        b[0] ^= 1
        f.write_bytes(bytes(b))
        bad2 = verify_pins(scratch)
    finally:
        shutil.rmtree(bk(SCRATCH), ignore_errors=True)
    pins = read_json(PINS) if PINS.exists() else {}
    brief_ok = pins.get('files', {}).get(BRIEF) == sha_file(ROOT / BRIEF)
    ok = not bad and not inbad and not mods and brief_ok and bad2 == ['%s changed' % PIN_FILES[0]]
    return ok, {'problems': bad, 'input_pin_problems': inbad, 'unpinned_loaded_modules': mods,
                'brief_sha256': sha_file(ROOT / BRIEF), 'brief_pinned': brief_ok, 'scratch_copy_problems': bad2}


def c5_control(w):
    got = read_params(w)
    bad = param_differences(got)
    return not bad, {'read': got, 'differences': bad}


def c6_control(prm):
    want = {'50': {'S': 15.2965, 'T': 7.2965, 'T_V13': 13.5796, 'xmin': 12.8, 'X': 27.0602},
            '60': {'S': 25.2965, 'T': 17.2965, 'T_V13': 23.5796, 'xmin': 12.8, 'X': 37.0602}}
    got = {}
    for L in (50.0, 60.0):
        a, b = windows(L, prm), windows(L, prm, V13)
        got[str(int(L))] = {'S': a['S'], 'T': a['T'], 'T_V13': b['T'], 'xmin': a['xmin'], 'X': a['X'], 'fold': a['fold']}
    ok = all(got[k][x] == v for k, d in want.items() for x, v in d.items()) and got['50']['fold'] == 8.5
    counts = {'U': sum(len(offsets('U', windows(L, prm), 0.25)) for L in (50, 50, 50, 50, 50, 60)),
              'S': sum(len(offsets('S', windows(L, prm), 0.25)) for L in (50, 50, 50, 50, 50, 60))}
    ok = ok and counts == {'U': 434, 'S': 382}
    return ok, {'windows': got, 'expected': want, 'stage1_candidates': counts}


def c7_control(w):
    got = cover_of(w, w.base_out)
    want = {ic: {k: sorted(v) for k, v in s12.BASE_ICS[ic][3].items()} for ic in FIVE}
    ok = got == want
    return ok, {'cover': got, 'expected': want}


def c8_control(w, prm):
    got, bad = {}, []
    for lid in SIX:
        r = w.byid[lid]
        d = DIRV[r['direction']]
        fc = r['geometry']['front_connector']
        rebuilt = ff_geometry(opening_of(fc, d), d, r['circuits'], 'U', 0.0, windows(r['cable_length_mm'], prm),
                              prm)['front_connector']
        got[lid] = {'circuits': r['circuits'], 'placed': r['placed'], 'front_board': r['front_board'],
                    'gone': bool(r.get('gone')), 'front_connector_rebuilt': rebuilt == fc,
                    'base_links_size': s12.BASE_LINKS[lid][7]}
        if r['circuits'] != C8_SIZES[lid] or s12.BASE_LINKS[lid][7] != C8_SIZES[lid] or not r['placed'] or \
                r['front_board'] != 'P' or r.get('gone') or rebuilt != fc:
            bad.append(lid)
    snap = s12.gjson(s12.BASE, s12.GATE)
    sizes = {x['id']: x['circuits'] for x in snap['links'] if x['id'] in SIX}
    if sizes != C8_SIZES:
        bad.append('link-gate.json at the snapshot: %s' % sizes)
    return not bad, {'links': got, 'link_gate_json_sizes': sizes, 'differences': bad}


def c9_control(w, env):
    """C9: the all-stay scene passes A1 to A11, fails A0 for all five, places no IC and clears no cover."""
    rows = w.rows_only(w.base_out)
    j = judge17(w, env, {}, rows, True)
    rb = s12.rowmap(rows)
    a0 = {ic: ('K', ic) not in rb for ic in FIVE}
    cover = cover_of(w, w.base_out)
    ok = all(j['passes'].values()) and not any(a0.values()) and all(cover[ic] for ic in FIVE) and \
        s12.digest(rows) == s12.digest(w.base_rows_list)
    return ok, {'passes': j['passes'], 'fails': j['fails'], 'a0': a0, 'rows_equal_base': s12.digest(rows) ==
                s12.digest(w.base_rows_list), 'cover_cleared': {ic: not cover[ic] for ic in FIVE}}


def m_control(tag):
    p = run_guarded('m-%s-test-s17' % tag, [PY, '-m', 'unittest', '-v', 'test_s17'], cwd=HERE, timeout=2400)
    tail = p.stderr.split('Ran ')[-1]
    ok = p.returncode == 0 and '\nOK' in p.stderr and 'skipped' not in tail
    return ok, {'rc': p.returncode, 'tail': p.stderr.strip()[-3000:]}


# ================================================================ stages

def load_cands(stage):
    files = sorted(bk('stage1').glob('*.json')) if stage == 1 else sorted(bk('stage4').glob('census-*.json'))
    for f in files:
        for c in read_json(f)['candidates']:
            CANDS[c['key']] = c


def pools_a():
    return {lid: read_json(ck('stage1/%s.json' % lid))['pool'] for lid in SIX}


def pools_b():
    out = {}
    for f in sorted(ck('stage4').glob('census-*.json')):
        d = read_json(f)
        out[d['lid']] = d['pool']
    return out


def stage1(w, env, clock, sl):
    for lid in SIX:
        f = ck('stage1/%s.json' % lid)
        if f.exists():
            continue
        sl.need(120, 'stage 1 %s' % lid)
        t = now()
        res, cands = census_a(env, w, lid)
        res['wall_s'] = round(now() - t, 1)
        write_bulk('stage1/%s.json' % lid, {'census': res, 'candidates': cands})
        write_json(f, res)
        clock.tick()
    load_cands(1)


def compact(r):
    return {'digest': r['digest'], 'rows_pass': r['rows_pass'], 'a0': r['a0'], 'wall_s': r['wall_s'], 'pid': r['pid'],
            'fail_items': sorted(r['rows_fails'])}


def run_replays(stage, scenes, clock, sl, per_scene_s=7.0):
    sp = ck('%s/state.json' % stage)
    state = read_json(sp) if sp.exists() else {'done': {}, 'pools': []}
    todo = [s for s in scenes if s['id'] not in state['done']]
    if not todo:
        return state
    pids = set()
    with pool_ctx().Pool(WORKERS) as pool:
        for i in range(0, len(todo), CHUNK):
            chunk = todo[i:i + CHUNK]
            sl.need(per_scene_s * math.ceil(len(chunk) / WORKERS) + 20, '%s replays' % stage)
            res = pool.map(replay_one, [(s['id'], s['moves']) for s in chunk])
            for r in res:
                write_bulk('%s/%s.json' % (stage, r['scene']), r)
                state['done'][r['scene']] = compact(r)
                pids.add(r['pid'])
            if len(pids) > WORKERS:
                raise Stop('STOP 8: %d worker processes in one pool' % len(pids))
            write_json(sp, state)
            clock.tick()
    state['pools'].append({'pids': sorted(pids), 'at': utc()})
    write_json(sp, state)
    return state


def pair_compat(w, env, memo, k1, k2):
    key = tuple(sorted((k1, k2)))
    if key not in memo:
        memo[key] = scene_retest(w, env, {CANDS[k1]['lid']: CANDS[k1], CANDS[k2]['lid']: CANDS[k2]})
    return memo[key]


def joint_plan(w, env, choices, passed, cap):
    """joint_scenes with a pairwise screen first: a scene retest fails only on a pair of moved links (G2, G3 and G6
    against another front-face link), so each pair is retested once; the scenes kept are retested whole."""
    ics = [ic for ic in ic_order() if ic in choices]
    allc = []
    for combo in itertools.product(*[choices[ic] for ic in ics]):
        moves = {}
        for ch in combo:
            moves.update(ch[0])
        nonpass = sum(1 for ic, ch in zip(ics, combo) if canon_moves(ch[0]) not in passed.get(ic, set()))
        allc.append((nonpass, r4(sum(ch[1] for ch in combo)), tuple(i for ch in combo for i in ch[2]), moves))
    allc.sort(key=lambda x: (x[0], x[1], x[2]))
    memo, scenes, fails = {}, [], 0
    first_fails = []
    for nonpass, cost, idx, moves in allc:
        if len(scenes) >= cap:
            break
        ks = sorted(moves.values())
        why = None
        for a, b in itertools.combinations(ks, 2):
            if CANDS[a]['lid'] != CANDS[b]['lid']:
                why = pair_compat(w, env, memo, a, b)
                if why:
                    break
        if not why:
            why = scene_retest(w, env, scene_of(moves))
        if why:
            fails += 1
            if len(first_fails) < 50:
                first_fails.append({'moves': moves, 'cost': cost, 'why': why})
            continue
        scenes.append({'moves': moves, 'cost': cost, 'idx': list(idx), 'ics': ics, 'nonpass': nonpass})
    return scenes, {'combinations': len(allc), 'retest_failures_seen': fails, 'first_retest_failures': first_fails,
                    'kept': len(scenes), 'cap': cap, 'cap_reached': len(scenes) >= cap and len(allc) > len(scenes) + fails}


def stage2(w, env, clock, sl):
    pp = ck('stage2/plan.json')
    if not pp.exists():
        pools = pools_a()
        scenes, bad, n = [], [], 0
        for ic in ic_order():
            if not all(pools.get(lid) for lid in IC_LINKS[ic]):
                continue
            good, badp = pair_choices(w, env, pools, ic)
            for moves, cost, idx in good:
                n += 1
                scenes.append({'id': 'S2-%03d' % n, 'stage': 2, 'kind': 'per-IC', 'arm': 'A', 'ics': [ic],
                               'moves': moves, 'cost': cost, 'idx': list(idx)})
            bad += [{'ic': ic, 'moves': m, 'cost': c, 'idx': list(i), 'why': y} for m, c, i, y in badp]
        write_json(pp, {'scenes': scenes[:STAGE2_CAP], 'eligible': len(scenes), 'cap': STAGE2_CAP,
                        'cap_reached': len(scenes) > STAGE2_CAP, 'retest_failures': bad})
    plan = read_json(pp)
    scenes = plan['scenes']
    first = scenes[:C10_N]
    cp, seqp = ck('arm0/C10.json'), ck('stage2/c10-sequence.json')
    if not cp.exists():
        if not first:
            control_record('C10', True, {'applicable': False, 'reason': 'stage 2 has no scene: no link of any IC has a '
                                                                          'pool, or no U1415 pair passes G6 together'}, now())
        elif not seqp.exists():
            sl.need(8 * len(first) + 30, 'C10 sequence')
            t = now()
            seq = {s['id']: replay_one((s['id'], s['moves']))['digest'] for s in first}
            write_json(seqp, {'digests': seq, 'wall_s': round(now() - t, 1)})
            clock.tick()
    state = run_replays('stage2', scenes, clock, sl)
    if not cp.exists() and first:
        seq = read_json(seqp)['digests']
        pooled = {s['id']: state['done'][s['id']]['digest'] for s in first}
        ok = seq == pooled
        control_record('C10', ok, {'scenes': len(first), 'sequence': seq, 'pool': pooled,
                                   'sequence_wall_s': read_json(seqp)['wall_s']}, now())
        if not ok:
            raise Stop('STOP 1: control C10 fails (worker determinism)')
    return plan, state


def rows_passed_by_ic(plan, state):
    passed = defaultdict(set)
    for s in plan['scenes']:
        d = state['done'].get(s['id'])
        if d and d['rows_pass']:
            for ic in s['ics']:
                if d['a0'][ic]:
                    passed[ic].add(canon_moves({lid: k for lid, k in s['moves'].items() if LINK_IC[lid] == ic}))
    return passed


def stage3(w, env, clock, sl, plan2, state2):
    pp = ck('stage3/plan.json')
    if not pp.exists():
        pools = pools_a()
        choices = {}
        for ic in ic_order():
            if all(pools.get(lid) for lid in IC_LINKS[ic]):
                good, _ = pair_choices(w, env, pools, ic)
                if good:
                    choices[ic] = good
        passed = rows_passed_by_ic(plan2, state2)
        haspool = [ic for ic in ic_order() if ic in choices]
        rows_ics = [ic for ic in ic_order() if passed.get(ic)]
        sets = []
        if len(haspool) >= 2:
            sets.append(haspool)
        if len(rows_ics) >= 2 and rows_ics not in sets:
            sets.append(rows_ics)
        cap_each = STAGE3_CAP // len(sets) if sets else 0
        scenes, info = [], []
        for si, st in enumerate(sets):
            sc, inf = joint_plan(w, env, {ic: choices[ic] for ic in st}, passed, cap_each)
            for k, x in enumerate(sc):
                scenes.append({'id': 'S3-%d-%03d' % (si + 1, k + 1), 'stage': 3, 'kind': 'joint', 'arm': 'A',
                               'ics': x['ics'], 'moves': x['moves'], 'cost': x['cost'], 'idx': x['idx'], 'set': si + 1,
                               'nonpass': x['nonpass']})
            info.append(dict(inf, set=si + 1, ics=st))
        write_json(pp, {'sets': info, 'scenes': scenes, 'note': 'a set needs two or more ICs; the second set is '
                                                                 'left out when it equals the first'})
    plan = read_json(pp)
    state = run_replays('stage3', plan['scenes'], clock, sl)
    return plan, state


def census_b_task(lid):
    t = now()
    res, full = census_b(ENV, W, lid, time.time() + CENSUS_S)
    res['wall_s'] = round(now() - t, 1)
    res['pid'] = os.getpid()
    return res, full


def fixed_choice(ic, plans_states):
    """The arm A choice of an IC freed at rows level in stages 2 or 3: its moves in the first rows-passing per-IC scene
    of stage 2, else in the first rows-passing joint scene of stage 3."""
    for plan, state in plans_states:
        for s in plan['scenes']:
            d = state['done'].get(s['id'])
            if d and d['rows_pass'] and d['a0'][ic] and ic in s['ics']:
                mv = {lid: k for lid, k in s['moves'].items() if LINK_IC[lid] == ic}
                return (mv, r4(sum(CANDS[k]['cost'] for k in mv.values())), (0,) * len(mv)), s['id']
    return None, None


def stage4(w, env, clock, sl, all_scenes, plans_states):
    tp = ck('stage4/trigger.json')
    if not tp.exists():
        trig = stage4_trigger(all_scenes)
        write_json(tp, {'triggered_ics': trig, 'links': [lid for ic in trig for lid in IC_LINKS[ic]]})
    trig = read_json(tp)
    if not trig['triggered_ics']:
        return None, None, trig
    links = trig['links']
    todo = [lid for lid in links if not ck('stage4/census-%s.json' % lid).exists()]
    for i in range(0, len(todo), WORKERS):
        rnd = todo[i:i + WORKERS]
        sl.need(CENSUS_S + 240, 'stage 4 census round %s' % rnd)
        with pool_ctx().Pool(min(WORKERS, len(rnd))) as pool:
            res = pool.map(census_b_task, rnd)
        for r, full in res:
            write_bulk('stage4/census-%s.json' % r['lid'], {'census': r, 'candidates': full})
            write_json(ck('stage4/census-%s.json' % r['lid']), r)
        clock.tick()
    load_cands(4)
    pp = ck('stage4/plan.json')
    if not pp.exists():
        pb = pools_b()
        scenes, info, n = [], {'per_ic': {}, 'joint': None}, 0
        bchoices = {}
        for ic in trig['triggered_ics']:
            if not all(pb.get(lid) for lid in IC_LINKS[ic]):
                info['per_ic'][ic] = {'eligible': 0, 'kept': 0, 'cap': 0}
                continue
            good, bad = pair_choices(w, env, pb, ic)
            cap = B_PER_IC_U1415 if ic == 'U1415' else B_PER_IC
            bchoices[ic] = good
            for moves, cost, idx in good[:cap]:
                n += 1
                scenes.append({'id': 'S4-%03d' % n, 'stage': 4, 'kind': 'per-IC', 'arm': 'B', 'ics': [ic],
                               'moves': moves, 'cost': cost, 'idx': list(idx)})
            info['per_ic'][ic] = {'eligible': len(good), 'kept': min(cap, len(good)), 'cap': cap,
                                  'cap_reached': len(good) > cap, 'retest_failures': len(bad)}
        fixed, fixed_from = {}, {}
        for ic in ic_order():
            if ic in trig['triggered_ics']:
                continue
            ch, sid = fixed_choice(ic, plans_states)
            if ch:
                fixed[ic], fixed_from[ic] = [ch], sid
        jc = dict(bchoices)
        jc.update(fixed)
        if bchoices and len(jc) >= 2:
            sc, inf = joint_plan(w, env, jc, {}, min(B_JOINT, B_CAP - n))
            for k, x in enumerate(sc):
                scenes.append({'id': 'S4-J%03d' % (k + 1), 'stage': 4, 'kind': 'joint', 'arm': 'B', 'ics': x['ics'],
                               'moves': x['moves'], 'cost': x['cost'], 'idx': x['idx']})
            info['joint'] = dict(inf, ics=sorted(jc), arm_a_choice_from=fixed_from)
        write_json(pp, {'scenes': scenes, 'info': info, 'cap': B_CAP})
    plan = read_json(pp)
    state = run_replays('stage4', plan['scenes'], clock, sl)
    return plan, state, trig


def scene_records(plans_states):
    out = []
    for plan, state in plans_states:
        if not plan:
            continue
        for s in plan['scenes']:
            d = state['done'].get(s['id'])
            out.append(dict(s, replayed=d is not None, rows_pass=bool(d and d['rows_pass']),
                            a0=d['a0'] if d else {ic: False for ic in FIVE}, digest=d and d['digest']))
    return out


def rows_passers(scenes):
    ps = [s for s in scenes if s['replayed'] and s['rows_pass'] and any(s['a0'][ic] for ic in s['ics'])]
    return sorted(ps, key=lambda s: (s['kind'] != 'joint', s['stage'] if s['kind'] == 'joint' else (0 if s['stage'] == 2 else 1),
                                     s['id']))


def stage5(w, env, clock, sl, scenes):
    ps = rows_passers(scenes)
    lp = ck('stage5/lite.json')
    lite = read_json(lp) if lp.exists() else {}
    todo = [s for s in ps if s['id'] not in lite]
    if todo:
        with pool_ctx().Pool(WORKERS) as pool:
            for i in range(0, len(todo), CHUNK):
                chunk = todo[i:i + CHUNK]
                sl.need(15.0 * math.ceil(len(chunk) / WORKERS) + 20, 'stage 5 lite')
                res = pool.map(lite_one, [(s['id'], s['moves'], s['digest']) for s in chunk])
                for r in res:
                    write_bulk('stage5/lite-%s.json' % r['scene'], r)
                    lite[r['scene']] = {'status': r['status'], 'digest_equal': r['digest_equal'], 'wall_s': r['wall_s'],
                                        'fail_items': sorted(r['fails'])}
                    if not r['digest_equal']:
                        raise Stop('STOP 10: scene %s replays to a different digest in stage 5' % r['scene'])
                write_json(lp, lite)
                clock.tick()
    fp = ck('stage5/full.json')
    full = read_json(fp) if fp.exists() else {}
    order = [s for s in ps if lite[s['id']]['status'] == 'pass'] + \
        [s for s in ps if lite[s['id']]['status'] == 'undecided']
    counter = OverlayCounter(ck('stage5/overlay-count.json'))
    orig = w.s.search
    w.s.search = counter.wrap(orig)
    try:
        for s in order:
            if s['id'] in full:
                continue
            sl.need(300, 'stage 5 full %s' % s['id'])
            counter.scene = s['id']
            t = now()
            scene = scene_of(s['moves'])
            rows = w.rows_only(scene_out(w, scene))
            if s12.digest(rows) != s['digest']:
                raise Stop('STOP 10: scene %s replays to a different digest in stage 5' % s['id'])
            g = judge_full_guarded(lambda: judge17(w, env, scene, rows, True))
            rec = {'scene': s['id'], 'status': g['status'], 'wall_s': round(now() - t, 1)}
            if g['status'] == 'judged':
                j = g['judge']
                rec.update({'passes': j['passes'], 'fails': j['fails'], 'link_figures': j['link_figures'],
                            'overlay_blocks': j.get('overlay_blocks'), 'block_rule': j.get('block_rule')})
                rec['pass'] = all(j['passes'].values())
            else:
                rec['reason'] = g['reason']
            write_bulk('stage5/full-%s.json' % s['id'], rec)
            full[s['id']] = {k: rec.get(k) for k in ('status', 'pass', 'wall_s')} | \
                {'fail_items': sorted(rec.get('fails') or {})}
            if rec.get('pass'):
                write_json(CAND / ('scene-%s.json' % s['id']), {'status': STATUS, 'scene': s, 'judge': rec,
                                                                'records': [ff_record(w, lid, c) for lid, c in
                                                                            sorted(scene.items())]})
            write_json(fp, full)
            clock.tick()
    finally:
        w.s.search = orig
    return lite, full


def judged_map(lite, full):
    out = {}
    for sid, x in lite.items():
        out[sid] = 'fail' if x['status'] == 'final' else 'undecided'
    for sid, x in full.items():
        if x['status'] != 'judged':
            out[sid] = 'cap'
        else:
            out[sid] = 'pass' if x['pass'] else 'fail'
    return out


def census_bound(lid, tally):
    """An arm B census that reached its deadline: a bound, not a STOP (and not reproducible)."""
    if tally['complete']:
        return None
    return '%s ARM B CENSUS INCOMPLETE (TIME): %d of %d openings' % (lid, tally['openings_done'], tally['openings'])


def verdict_inputs(st2, st3, st4):
    """legal places and bounds per IC from the stage records."""
    legal, bounds = {}, defaultdict(list)
    plan2 = st2[0]
    good_pairs_a = any(s['ics'] == ['U1415'] for s in plan2['scenes'])
    cen_b = {}
    for f in sorted(ck('stage4').glob('census-*.json')):
        d = read_json(f)
        cen_b[d['lid']] = d
    plan4 = st4[0] if st4 and st4[0] else None
    for ic in FIVE:
        ok = True
        for lid in IC_LINKS[ic]:
            s1 = read_json(ck('stage1/%s.json' % lid))
            npass = len(s1['paths']['U']['passing']) + len(s1['paths']['S']['passing'])
            nb = cen_b[lid]['tally']['passing_spots'] if lid in cen_b else 0
            if npass + nb == 0:
                ok = False
            if s1['pool_cut']:
                bounds[ic].append('%s arm A pool of %d cut %d passing candidates' % (lid, POOL_A, npass))
            if lid in cen_b:
                cb = census_bound(lid, cen_b[lid]['tally'])
                if cb:
                    bounds[ic].append(cb)
                if cen_b[lid]['tally']['pool_cut']:
                    bounds[ic].append('%s arm B pool of %d cut %d passing spots' % (lid, POOL_B,
                                                                                 cen_b[lid]['tally']['passing_spots']))
        if ic == 'U1415' and ok:
            ok = good_pairs_a or bool(plan4 and any(s['ics'] == ['U1415'] for s in plan4['scenes']))
        legal[ic] = ok
        for st in st3[0]['sets']:
            if ic in st['ics'] and st['cap_reached']:
                bounds[ic].append('stage 3 set %d reached its cap of %d replays' % (st['set'], st['cap']))
        if plan4:
            pi = plan4['info']['per_ic'].get(ic)
            if pi and pi.get('cap_reached'):
                bounds[ic].append('stage 4 per-IC cap of %d reached' % pi['cap'])
            j = plan4['info'].get('joint')
            if j and ic in j['ics'] and j['cap_reached']:
                bounds[ic].append('stage 4 joint cap reached')
    return legal, dict(bounds)


# ================================================================ the driver

def guard_env():
    bad = [k for k in os.environ if k.startswith('S17_') and k != 'S17_RESUME_REASON']
    if bad and not DEV:
        raise SystemExit('S17_* variables are for tests and dry runs only: %s' % bad)


def drive(mode):
    global W, ENV
    guard_env()
    CK.mkdir(parents=True, exist_ok=True)
    gate = start_gate()
    if gate:
        raise SystemExit('the driver refuses to start (STOP tripwire): %s' % '; '.join(gate))
    run_path = ck('run.json')
    if mode == 'run' and run_path.exists():
        raise SystemExit('run.json exists: use --continue or --resume')
    if mode != 'run' and not run_path.exists():
        raise SystemExit('nothing to continue or resume')
    rec0 = read_json(run_path) if run_path.exists() else {}
    if mode == 'continue' and not rec0.get('slice_end'):
        raise SystemExit('the last slice did not end at a checkpoint by itself: use --resume')
    if mode == 'resume' and rec0.get('slice_end'):
        raise SystemExit('the last slice ended at a checkpoint: use --continue (a planned continuation)')
    bad = verify_pins()
    if bad and mode == 'run':
        raise SystemExit('STOP 1: the sources differ from pins.json, the driver does not start: %s' % bad)
    clock = Clock(run_path)
    rec = clock.rec
    if mode == 'resume':
        rec['resumes'].append({'at': utc(), 'reason': os.environ.get('S17_RESUME_REASON', 'interrupted')})
        if len(rec['resumes']) > RESUME_CAP:
            write_json(run_path, rec)
            record_stop('STOP 6: a fourth resume', run_rec=rec)
            sys.exit(3)
    if mode == 'run':
        rec['started'] = utc()
        rec['commit'] = s12.git('rev-parse', 'HEAD', text=True).strip()
        gd = CK / 'guard'
        for f in sorted(gd.glob('start-*.json')) if gd.exists() else ():
            rec['executor_timed'][f.stem] = read_json(f)['wall_s']
        rec['steps']['start'] = sum(rec['executor_timed'].values())
    rec['slice_end'] = None
    rec['slices'].append({'start': utc(), 'mode': mode, 'pid': os.getpid()})
    rec['stop'] = None
    write_json(run_path, rec)
    sl = Slice()

    def control(name, fn, *a, stop_n=1, est=60):
        f = ck('arm0/%s.json' % name)
        if f.exists() and read_json(f)['pass']:
            return read_json(f)['detail']
        sl.need(est, 'control %s' % name)
        t0 = now()
        ok, detail = fn(*a)
        control_record(name, ok, detail, t0)
        clock.tick()
        if not ok:
            raise Stop('STOP %d: control %s fails' % (stop_n, name))
        return detail

    def sources():
        b = verify_pins()
        if b:
            raise Stop('STOP 4: pinned files changed during the run: %s' % b)

    try:
        if bad:
            raise Stop('STOP 4: pinned files changed during the run: %s' % bad)
        probs = bulk_index_problems()
        if probs:
            raise Stop('STOP 7: the cache differs from what the run wrote: %s' % probs[:5])
        if rec['steps'].get('start', 0) > STEP_CEIL['start']:
            raise Stop('STOP 5: the start ceiling (15 min) is passed (%.0f s)' % rec['steps']['start'])
        clock.begin('arm0')
        control('C4', c4_control, est=30)
        W = s12.World()
        clock.tick()
        control('C5', c5_control, W, stop_n=2, est=10)
        prm = read_params(W)
        ENV = Env.of_world(W, prm)
        control('C6', c6_control, prm, est=5)
        control('C8', c8_control, W, prm, stop_n=2, est=10)
        control('C7', c7_control, W, est=10)
        control('M', m_control, 'start', stop_n=3, est=400)
        control('C1', c1_control, 'start', est=300)
        control('C3', c3_control, est=480)
        control('C2', c2_control, est=400)
        control('C9', c9_control, W, ENV, est=90)
        sources()
        clock.begin('stage1')
        stage1(W, ENV, clock, sl)
        sources()
        clock.begin('stage23')
        st2 = stage2(W, ENV, clock, sl)
        st3 = stage3(W, ENV, clock, sl, *st2)
        sources()
        clock.begin('stage4')
        sc23 = scene_records([st2, st3])
        st4 = stage4(W, ENV, clock, sl, sc23, [st2, st3])
        sources()
        clock.begin('stage5')
        scenes = scene_records([st2, st3, (st4[0], st4[1]) if st4[0] else (None, None)])
        lite, full = stage5(W, ENV, clock, sl, scenes)
        sources()
        clock.begin('end')
        if not ck('durable-copy.json').exists() or not ck('arm0/C1-end.json').exists():
            sl.need(120, 'end: manifest and durable copy')
            write_manifest()
            dc = durable_copy()
            if dc['problems'] or not dc['manifest_copy_identical']:
                raise Stop('STOP 7: the durable copy differs after re-reading: %s' % dc['problems'][:5])
            clock.tick()
        control('C1-end', c1_control, 'end', est=300)
        control('M-end', m_control, 'end', stop_n=3, est=400)
        clock.begin(None)
        legal, bounds = verdict_inputs(st2, st3, st4)
        per, run = verdicts(scenes, judged_map(lite, full), legal, bounds)
        rec.update({'verdict': run['verdict'], 'per_ic': {ic: per[ic]['verdict'] for ic in FIVE}, 'finished': utc()})
        write_json(run_path, rec)
        finish(per, run, legal, bounds, st2, st3, st4, scenes, lite, full)
    except SliceEnd as e:
        try:
            clock.tick(save=False)
        except Stop:
            pass
        rec['slice_end'] = {'at': utc(), 'where': str(e)}
        rec['slices'][-1]['end'] = utc()
        write_json(run_path, rec)
        log('SLICE END at a checkpoint:', str(e))
        sys.exit(4)
    except Stop as e:
        log(str(e))
        try:
            clock.tick(save=False)
        except Stop:
            pass
        rec['ended'] = utc()
        write_json(run_path, rec)
        h, ok = record_stop(str(e), run_rec=rec)
        log('stop recorded', h, 'durable re-read', ok)
        sys.exit(3)
    try:
        clock.tick(save=False)
    except Stop:
        pass
    rec['ended'] = utc()
    rec['slices'][-1]['end'] = utc()
    write_json(run_path, rec)
    log('driver end', rec.get('verdict'))


PART_RE = re.compile(r'^(K|P|JL|JR|EL|O\d) (\S+?):')


def failing_parts(w, rows_fails):
    """Each failing row of A1 to A4 and A6 with its part, and whether the part is protected (DS-150) and on K's front
    face."""
    out = []
    for item, msgs in sorted(rows_fails.items()):
        for msg in msgs:
            m = PART_RE.match(msg)
            if item == 'A1':
                key = ('K', msg.split(' ')[0])
            elif m:
                key = (m.group(1), m.group(2))
            else:
                out.append({'item': item, 'message': msg})
                continue
            fp = w.s.fps.get(key)
            out.append({'item': item, 'board': key[0], 'ref': key[1], 'protected_DS150': key in w.protected,
                        'k_front_face_part': key[0] == 'K' and bool(fp) and fp['side'] == 'F', 'message': msg})
    return out


def per_ic_detail(w, scenes):
    """Per IC: the failing parts over its replayed scenes, and the members of its own block on K's front face that a
    KF_ rectangle of a pool candidate of its links displaces (the S9 reading)."""
    out = {}
    for ic in FIVE:
        parts = defaultdict(lambda: {'scenes': 0})
        for s in scenes:
            if ic not in s['ics'] or not s['replayed'] or (s['rows_pass'] and s['a0'][ic]):
                continue
            r = read_json(bk('stage%d/%s.json' % (s['stage'], s['id'])))
            for x in failing_parts(w, r['rows_fails']):
                k = '%s %s %s' % (x['item'], x.get('board', ''), x.get('ref', x.get('message')))
                parts[k].update({k2: v for k2, v in x.items() if k2 != 'message'})
                parts[k]['scenes'] += 1
        dec, local, _ = w.s.block('K', ic)
        members = [m for m in dec + local if w.s.fps.get(('K', m), {}).get('side') == 'F']
        hit = {}
        for lid in IC_LINKS[ic]:
            keys = list(read_json(ck('stage1/%s.json' % lid))['pool'])
            if ck('stage4/census-%s.json' % lid).exists():
                keys += read_json(ck('stage4/census-%s.json' % lid))['pool']
            for k in keys:
                c = CANDS[k]
                got = sorted(set(members) & k_union(c['displaced']))
                if got:
                    hit[k] = got
        out[ic] = {'failing_parts': dict(sorted(parts.items(), key=lambda kv: -kv[1]['scenes'])),
                   'own_block_members_on_K_front_face': members, 'displaced_by_pool_candidates': hit}
    return out


def finish(per, run, legal, bounds, st2, st3, st4, scenes, lite, full):
    links = {lid: read_json(ck('stage1/%s.json' % lid)) for lid in SIX}
    cen_b = {d['lid']: d for d in (read_json(f) for f in sorted(ck('stage4').glob('census-*.json')))}
    res = {'status': STATUS, 'brief': BRIEF, 'brief_sha256': read_json(PINS)['files'][BRIEF], 'pins': read_json(PINS),
           'run': read_json(ck('run.json')), 'verdict': run, 'per_ic': per, 'legal_places': legal, 'bounds': bounds,
           'controls': {f.stem: read_json(f)['pass'] for f in sorted((CK / 'arm0').glob('*.json'))},
           'stage1': {lid: {'paths': {p: {k: v[k] for k in ('cable', 'cable_length_mm', 'window', 'candidates',
                                                            'offset_range', 'tally')} for p, v in d['paths'].items()},
                            'pool': d['pool'], 'pool_cut': d['pool_cut']} for lid, d in links.items()},
           'stage2': {'scenes': len(st2[0]['scenes']), 'replayed': len(st2[1]['done']),
                      'rows_pass': sum(1 for x in st2[1]['done'].values() if x['rows_pass']),
                      'retest_failures': len(st2[0]['retest_failures'])},
           'stage3': {'sets': [{k: v for k, v in s.items() if k != 'first_retest_failures'} for s in st3[0]['sets']],
                      'replayed': len(st3[1]['done']), 'rows_pass': sum(1 for x in st3[1]['done'].values() if x['rows_pass'])},
           'stage4': {'trigger': st4[2], 'census': {lid: d['tally'] for lid, d in cen_b.items()},
                      'replayed': len(st4[1]['done']) if st4[1] else 0,
                      'info': st4[0]['info'] if st4[0] else None},
           'stage5': {'rows_passers': len(rows_passers(scenes)),
                      'lite': {k: sum(1 for x in lite.values() if x['status'] == k) for k in ('pass', 'final', 'undecided')},
                      'full': {'judged': sum(1 for x in full.values() if x['status'] == 'judged'),
                               'passed': sum(1 for x in full.values() if x.get('pass')),
                               'incomplete_cap': sum(1 for x in full.values() if x['status'] != 'judged')},
                      'overlay_count': read_json(ck('stage5/overlay-count.json'))['count']
                      if ck('stage5/overlay-count.json').exists() else 0},
           'replays': {'stage2': len(st2[1]['done']), 'stage3': len(st3[1]['done']),
                       'stage4': len(st4[1]['done']) if st4[1] else 0, 'cap': STAGE2_CAP + STAGE3_CAP + B_CAP},
           'candidates': sorted(p.name for p in CAND.glob('scene-*.json')) if CAND.exists() else [],
           'per_ic_detail': per_ic_detail(W, scenes)}
    dig = checkpoint_digests()
    man = read_json(BULK_MANIFEST)['files']
    for r, x in man.items():
        dig[r] = x['sha256']
    res['digests'] = dig
    res['bulk'] = {'manifest': 'bulk-manifest.json', 'files': len(man), 'durable_copy': DURABLE}
    write_json(RESULT, res)


def check():
    """Pins (SOURCE CHANGED AFTER RUN), every checkpoint digest, the cache against its manifest (PARTIAL CHECK when
    absent, CHECK FAILED when partly present or altered), and the first three stage 2 scenes replayed again when the
    cache is here."""
    global W
    errs, changed = [], verify_pins()
    if changed:
        print('SOURCE CHANGED AFTER RUN: %s' % changed)
    v, bad = cache_verdict(BULK, BULK_MANIFEST)
    if v == 'FAILED':
        raise SystemExit('CHECK FAILED: the bulky intermediates in %s are partly present or differ from the manifest: %s'
                         % (BULK, bad[:10]))
    res = read_json(RESULT)
    man = read_json(BULK_MANIFEST)['files']
    ckd = {p: h for p, h in res['digests'].items() if p not in man}
    errs += ['manifest and result.json disagree on %s' % p for p, h in res['digests'].items() if p in man and man[p]['sha256'] != h]
    errs += digest_problems(OUTDIR, ckd)
    reran = 0
    if v == 'OK' and ck('stage2/plan.json').exists():
        W = s12.World()
        load_cands(1)
        load_cands(4)
        st = read_json(ck('stage2/state.json'))
        for s in read_json(ck('stage2/plan.json'))['scenes'][:3]:
            if replay_one((s['id'], s['moves']))['digest'] != st['done'][s['id']]['digest']:
                errs.append('scene %s replays differently' % s['id'])
            reran += 1
    if errs or changed:
        raise SystemExit('CHECK FAILED: %s' % '; '.join(errs + (['source changed: %s' % changed] if changed else [])))
    if v == 'PARTIAL':
        print('PARTIAL CHECK (bulky intermediates absent from %s; the copy is at %s): %d checkpoint digests; the %d '
              'cached digests were compared with the manifest only, and the stage 2 replays were NOT RUN'
              % (BULK, DURABLE, len(ckd), len(man)))
        return
    print('result.json current: pins verified, %d checkpoint digests, %d stage 2 scenes re-run (%d cached files verified '
          'against the manifest)' % (len(ckd), reran, len(man)))


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit('usage: s17.py --write-pins | --run | --continue | --resume | --check | --gate | '
                         '--full-replay OUT | --time-census LINK')
    if a[0] == '--full-replay':
        full_replay_child(a[1])
    elif a[0] == '--write-pins':
        guard_env()
        if PINS.exists():
            raise SystemExit('pins.json exists; pins are written once, before the recorded run')
        print(json.dumps(write_pins(), indent=1))
    elif a[0] == '--run':
        drive('run')
    elif a[0] == '--continue':
        drive('continue')
    elif a[0] == '--resume':
        drive('resume')
    elif a[0] == '--check':
        check()
    elif a[0] == '--gate':
        p = StopPaths(os.environ.get('S17_GATE_CK'), os.environ.get('S17_GATE_STOPS'),
                      os.environ.get('S17_GATE_DECISIONS'))
        g = start_gate(p)
        print('REFUSE: ' + '; '.join(g) if g else 'START')
        sys.exit(2 if g else 0)
    elif a[0] == '--time-census':
        if not DEV:
            raise SystemExit('--time-census is a development timing (before pins) and runs only with S17_DEV_OUT')
        global W, ENV
        W = s12.World()
        ENV = Env.of_world(W, read_params(W))
        res, full = census_b_task(a[1])
        write_json(OUTDIR / ('time-census-%s.json' % a[1].replace('/', '_')), {'census': res, 'pool': [c['key'] for c in full]})
        print(json.dumps(res['tally'], indent=1), res['wall_s'])
    else:
        raise SystemExit('unknown option %s' % a[0])


if __name__ == '__main__':
    main()
