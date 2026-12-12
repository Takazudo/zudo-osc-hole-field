"""MC04-S17 mutations M1 to M31 (brief Revision 3, section "Mutations").

The expected rectangles, windows and verdict words are copied from the brief, not taken from s17.py. M1 to M5, M13 and
M26 to M28 are arithmetic on the brief's formulas. Synthetic cases use a stub model whose forbidden() is the gate's
links.Model.forbidden on stub items; M6, M8, M10, M11, M23, M24 and M31 use the real S12 World. Scratch files go to the
system temporary directory and are removed; nothing is written under /mnt/project-files/osc-s17-cache/ (M14 uses a
scratch durable folder).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s17 as S  # noqa: E402

lg, sg, p2, s12 = S.lg, S.sg, S.p2, S.s12
import links  # noqa: E402

PRM = dict(S.BRIEF_PARAMS, web=2.0)
UP, DOWN = (0, 1), (0, -1)
SYN_FC = [154.2, 214.5, 163.8, 220.6]          # the brief's synthetic 8-way link, +y, m = 220.6
SYN_FC_DOWN = [171.2, 204.65, 180.8, 210.75]   # turned to -y, m = 204.65
# M6, M8, M23: real footprints picked at development and pinned here (the report names them)
M6_REF, M6_RECT = 'C101', [132.09, 63.41, 141.69, 69.51]
M8_REF, M8_RECT = 'C1104', [7.16, 167.34, 16.76, 173.44]
M23_REF, M23_RECT, M23_RUN = 'C4612', [252.4793, 142.5012, 262.0793, 148.6012], [255.0293, 148.6012, 259.5293, 152.6012]


class StubCmap:
    limit, list_above = 1.0, 0.25

    def __init__(self, v=0.5):
        self.v = v

    def value(self, rect):
        return self.v


class StubModel:
    """inside() always true, nothing between the boards; forbidden() is links.Model.forbidden on the stub items."""
    margin = 0.3

    def __init__(self):
        self.forb = defaultdict(sg.RectIndex)
        self.disp = defaultdict(list)
        self.lib = {}

    def inside(self, key, rect, margin=0.0):
        return True

    def forbidden(self, key, face, rect, tail=False):
        return links.Model.forbidden(self, key, face, rect, tail)

    def between_hit_for(self, rect, own):
        return None

    def displaced(self, key, face, rect):
        return {ref for r, ref in self.disp[(key, face)] if sg.inter(rect, r)}

    def circle(self, key, face, x, y, r, label):
        self.forb[(key, face)].add(sg.circle_rect(x, y, 2 * r), ('circle', (x, y, r), label))

    def pad(self, key, face, rect, label):
        self.forb[(key, face)].add(rect, ('rect', rect, label))


def stub_env(model=None, cmap=None, site_by=None):
    return S.Env(model or StubModel(), cmap or StubCmap(), set(), {}, {}, {}, 0.35, 1.0, dict(PRM['class']),
                 site_by or {}, PRM)


SYN_REC = {'id': 'SYN', 'front_board': 'P', 'joint': 'P-K', 'members': [], 'riders_in': [], 'circuits': 8,
           'cable': 'C29534', 'cable_length_mm': 50.0}


def syn(path, off, L=50.0, fc=SYN_FC, d=UP):
    win = S.windows(L, PRM)
    return S.ff_geometry(S.opening_of(fc, d), d, 8, path, off, win, PRM), win


def run_g(env, g, win, placed=None, others=()):
    return S.gtests(env, SYN_REC, g, 'A', placed or links.Placed(), list(others), win)


class Arithmetic(unittest.TestCase):
    def test_m1_ufold_t0(self):
        g, win = syn('U', 0.0)
        self.assertEqual((win['S'], win['T']), (15.2965, 7.2965))
        self.assertEqual((g['r1_mm'], g['r2_mm']), (7.6482, 7.6482))
        self.assertEqual(g['front_run'], [156.75, 220.6, 161.25, 228.2482])
        self.assertEqual(g['KF_connector'], [154.2, 214.5, 163.8, 220.6])
        self.assertEqual(g['KF_run'], g['front_run'])
        self.assertEqual(g['loop'], [156.75, 228.2482, 161.25, 236.7482])
        self.assertIsNone(S.g1('U', 0.0, win))

    def test_m2_ufold_t_at_T(self):
        g, win = syn('U', 7.2965)
        self.assertEqual((g['r1_mm'], g['r2_mm']), (11.2965, 4.0))
        self.assertEqual(g['front_run'], [156.75, 220.6, 161.25, 231.8965])
        self.assertEqual(g['KF_connector'], [154.2, 221.7965, 163.8, 227.8965])
        self.assertEqual(g['KF_run'], [156.75, 227.8965, 161.25, 231.8965])
        self.assertIsNone(S.g1('U', 7.2965, win))
        self.assertIsNotNone(S.g1('U', 7.2966, win))

    def test_m3_ufold_beyond(self):
        win = S.windows(50.0, PRM)
        self.assertIsNotNone(S.g1('U', 7.5, win))
        self.assertIsNotNone(S.g1('U', -7.5, win))

    def test_m4_sixty(self):
        win = S.windows(60.0, PRM)
        self.assertIsNone(S.g1('U', 17.25, win))
        self.assertIsNotNone(S.g1('U', 17.5, win))

    def test_m5_minus_y(self):
        g, _ = syn('U', 2.0, fc=SYN_FC_DOWN, d=DOWN)
        self.assertEqual(g['front_connector'], SYN_FC_DOWN)
        self.assertEqual((g['r1_mm'], g['r2_mm']), (8.6482, 6.6482))
        self.assertEqual(g['KF_connector'], [171.2, 202.65, 180.8, 208.75])
        self.assertEqual(g['front_run'], [173.75, 196.0018, 178.25, 204.65])

    def test_m26_s_path(self):
        g, win = syn('S', 13.0)
        self.assertEqual(g['front_run'], [156.75, 220.6, 161.25, 227.1])
        self.assertEqual(g['KF_run'], [156.75, 227.1, 161.25, 233.6])
        self.assertEqual(g['KF_connector'], [154.2, 233.6, 163.8, 239.7])
        self.assertNotIn('loop', g)
        self.assertIsNone(S.g1('S', 13.0, win))

    def test_m27_s_window(self):
        w50, w60 = S.windows(50.0, PRM), S.windows(60.0, PRM)
        self.assertEqual((w50['xmin'], w50['X'], w60['X']), (12.8, 27.0602, 37.0602))
        self.assertIsNotNone(S.g1('S', 12.75, w50))
        self.assertIsNone(S.g1('S', 27.0, w50))
        self.assertIsNotNone(S.g1('S', 27.25, w50))
        self.assertIsNone(S.g1('S', 37.0, w60))
        self.assertIsNotNone(S.g1('S', 37.25, w60))

    def test_m28_s_minus_y(self):
        g, _ = syn('S', 14.0, fc=SYN_FC_DOWN, d=DOWN)
        self.assertEqual(g['front_run'], [173.75, 197.65, 178.25, 204.65])
        self.assertEqual(g['KF_run'], [173.75, 190.65, 178.25, 197.65])
        self.assertEqual(g['KF_connector'], [171.2, 184.55, 180.8, 190.65])

    def test_window_counts(self):
        self.assertEqual(len(S.offsets('U', S.windows(50.0, PRM), 0.25)), 59)
        self.assertEqual(len(S.offsets('U', S.windows(60.0, PRM), 0.25)), 139)
        self.assertEqual(len(S.offsets('S', S.windows(50.0, PRM), 0.25)), 57)
        self.assertEqual(len(S.offsets('S', S.windows(60.0, PRM), 0.25)), 97)
        self.assertEqual(S.windows(50.0, PRM, S.V13)['T'], 13.5796)
        self.assertEqual(S.windows(60.0, PRM, S.V13)['T'], 23.5796)

    def test_m29_pool_shared(self):
        u, s = list(range(6)), list(range(100, 106))
        self.assertEqual(tuple(map(len, S.pool_select(u, s))), (4, 4))
        self.assertEqual(tuple(map(len, S.pool_select(u[:2], list(range(100, 109))))), (2, 6))
        self.assertEqual(tuple(map(len, S.pool_select([], s[:3]))), (0, 3))


class Synthetic(unittest.TestCase):
    def test_m7_latch_margin(self):
        m = StubModel()
        g, _ = syn('U', 0.0)
        m.disp[('K', 'F')] += [([164.3, 216.0, 165.0, 217.0], 'R1'), ([164.3, 218.0, 165.0, 219.0], 'C2')]
        m.lib.update({'R1': 'R0805', 'C2': 'C0603'})
        d = S.ff_displaced(m, 'P', g, 1.0)
        self.assertEqual(d['K F (latch)'], ['R1'])
        self.assertEqual(d['K F (field)'], [])

    def test_m9_compliance(self):
        g, _ = syn('U', 0.0)
        self.assertIn('above', S.g4_test(stub_env(cmap=StubCmap(1.01)), g))
        self.assertIn('no node', S.g4_test(stub_env(cmap=StubCmap(None)), g))
        self.assertIsNone(S.g4_test(stub_env(cmap=StubCmap(1.0)), g))

    def test_m12_kf_overlap(self):
        env = stub_env()
        g, _ = syn('U', 0.0)
        g2 = {'front_connector': [0.0, 0.0, 9.6, 6.1], 'front_run': [2.55, 6.1, 7.05, 10.1],
              'KF_connector': [160.0, 214.5, 169.6, 220.6], 'KF_run': [300.0, 300.0, 304.5, 304.0]}
        why = S.g6_test(env, 'P', g, links.Placed(), [('OTHER', 'P', g2)])
        self.assertTrue(why and 'KF_connector' in why and 'OTHER' in why, why)

    def test_m13_class_distance(self):
        g, _ = syn('U', 0.0)
        kc = S._c(g['KF_connector'])
        for dist, ok in ((45.01, False), (44.99, True)):
            site = {'xy': [0.0, 0.0], 'K_xy': [kc[0] + dist, kc[1]], 'classes': ['ANALOGUE']}
            rec = dict(SYN_REC, members=['S1'])
            why = S.g8_test(stub_env(site_by={'S1': site}), rec, g, 'A')
            self.assertEqual(why is None, ok, why)

    def test_m19_g6_slot(self):
        env = stub_env()
        g, win = syn('U', 0.0)
        for slot, fails in (([158.0, 216.0, 163.5, 217.5], True), ([165.0, 216.0, 170.5, 217.5], True),
                            ([170.0, 216.0, 175.5, 217.5], False)):
            pl = links.Placed()
            pl.add('K', 'S', slot, 'slot of OTHER')
            t, why, _ = run_g(env, g, win, pl)
            self.assertEqual(t == 'G6', fails, (slot, why))
            if not fails:
                self.assertIsNone(t, why)

    def test_m20_g2(self):
        g, win = syn('U', 0.0)
        pl = links.Placed()
        pl.add('P', 'B', [156.0, 226.0, 162.0, 227.0], 'front tail of OTHER')
        t, why, _ = run_g(stub_env(), g, win, pl)
        self.assertEqual(t, 'G2')
        self.assertIn('front tail of OTHER', why)
        m = StubModel()
        m.pad('P', 'B', [158.0, 222.0, 159.0, 223.0], 'panel hardware J1')
        t, why, _ = run_g(stub_env(m), g, win)
        self.assertEqual(t, 'G2', why)
        m = StubModel()
        m.pad('P', 'B', [158.0, 226.0, 159.0, 227.0], 'panel hardware J1')
        t, why, _ = run_g(stub_env(m), g, win)
        self.assertIsNone(t, why)
        self.assertEqual(S.front_lists(m, 'P', g)['trim_leads'], ['J1'])

    def test_m21_g3_loop(self):
        g, win = syn('U', 0.0)
        m = StubModel()
        m.circle('K', 'F', 159.0, 232.5, 2.0, 'fixing keep-out X')
        t, why, _ = run_g(stub_env(m), g, win)
        self.assertEqual(t, 'G3')
        self.assertIn('loop', why)
        m = StubModel()
        m.circle('K', 'F', 159.0, 242.0, 2.0, 'fixing keep-out X')
        t, why, _ = run_g(stub_env(m), g, win)
        self.assertIsNone(t, why)

    def test_m22_g5(self):
        g, win = syn('U', 0.0)
        m = StubModel()
        m.circle('K', 'F', 159.0, 217.5, 2.0, 'fixing keep-out X')
        t, why, _ = run_g(stub_env(m), g, win)
        self.assertEqual(t, 'G5')
        self.assertIn('KF_connector', why)

    def test_m30_g3_s_path(self):
        g, win = syn('S', 13.0)
        m = StubModel()
        m.circle('K', 'F', 159.0, 223.0, 2.0, 'fixing keep-out X')
        env = stub_env(m)
        self.assertIsNone(S.g2_test(env, 'P', g, 'A', links.Placed(), None))
        t, why, _ = run_g(env, g, win)
        self.assertEqual(t, 'G3')
        self.assertIn('front_run', why)
        m = StubModel()
        m.circle('K', 'F', 159.0, 250.0, 2.0, 'fixing keep-out X')
        self.assertIsNone(S.g3_test(stub_env(m), 'P', g, links.Placed(), None))


class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = s12.World()
        cls.prm = S.read_params(cls.w)
        cls.env = S.Env.of_world(cls.w, cls.prm)
        S.W, S.ENV = cls.w, cls.env

    def kf(self, rect):
        g, _ = syn('U', 0.0)
        g = dict(g, KF_connector=rect, KF_run=[rect[0] + 2.55, rect[3], rect[2] - 2.55, rect[3] + 4.0])
        return g

    def test_m6_kf_on_front_face_part(self):
        g = self.kf(M6_RECT)
        self.assertTrue(self.w.model.displaced('K', 'B', M6_RECT), 'the pinned place has footprints on the rear face')
        d = S.ff_displaced(self.w.model, 'P', g, 1.0)
        self.assertIn(M6_REF, d['K F (field)'])
        rear = set(self.w.model.displaced('K', 'B', M6_RECT))
        listed = set(d['K F (field)']) | set(d['K F (run)']) | set(d['K F (latch)'])
        self.assertFalse(rear & listed, 'a footprint of K\'s rear face is listed')
        self.assertEqual(sorted(d), ['K F (field)', 'K F (latch)', 'K F (run)', 'front B'])

    def test_m8_protected_not_anchored(self):
        g = self.kf(M8_RECT)
        d = S.ff_displaced(self.w.model, 'P', g, 1.0)
        why = S.g7_test(self.env, 'P', g, d, 'A')[0]
        self.assertTrue(why and why.startswith('G7: T1') and M8_REF in why, why)

    def test_m23_t2_anchored_base_row(self):
        key = ('K', M23_REF)
        self.assertTrue(self.w.anchor.get(key) and key in self.w.protected)
        self.assertEqual(self.w.base_rows[key]['new_face'], 'F')
        g = self.kf(M23_RECT)
        g['KF_run'] = M23_RUN
        d = S.ff_displaced(self.w.model, 'P', g, 1.0)
        why = S.g7_test(self.env, 'P', g, d, 'A')[0]
        self.assertTrue(why and why.startswith('G7: T2') and M23_REF in why, why)

    def test_m24_a0(self):
        rows = [r for r in self.w.base_rows_list if (r['board'], r['ref']) != ('K', 'U5110')]
        fails, info = s12.check_rows(self.w, rows)
        rb = s12.rowmap(rows)
        self.assertEqual({ic: ('K', ic) not in rb for ic in S.FIVE},
                         {'U1415': False, 'U5110': True, 'U8409': False, 'U5209': False, 'U5210': False})
        self.assertFalse(any(fails.get(a) for a in S.TESTS_ROWS), fails)

    def field_links(self, f):
        return {k: sorted((tuple(r), lab) for r, lab in v.items) for k, v in f.links.items()}

    def test_m10_wrapper_identity(self):
        w = self.w
        self.assertIs(p2.Field, S.FrontFaceField)
        base = self.field_links(S._BASE_FIELD(w.ctx, w.inp, w.base_out, set()))
        S.HOOK = []
        try:
            w.rows_only(w.base_out)
            via_replace = S.HOOK[0]
            s = w.s
            old = s.rows, s.out
            s.rows, s.out = w.base_rows, w.base_out
            try:
                via_build = s.build_field()
            finally:
                s.rows, s.out = old
        finally:
            S.HOOK = None
        self.assertEqual(self.field_links(via_replace), base)
        self.assertEqual(self.field_links(via_build), base)

    def test_m11_front_face_keepouts(self):
        w = self.w
        lid = 'P-K-P-L12.02.01.02'
        rec = w.byid[lid]
        d = S.DIRV[rec['direction']]
        fc = rec['geometry']['front_connector']
        win = S.windows(rec['cable_length_mm'], self.prm)
        c = S.candidate(self.env, w, lid, 'A', 'U', 0.0, S.opening_of(fc, d), d, win, S.scene_placed(w, {}, lid), [], fc)
        out = S.scene_out(w, {lid: c})
        S.HOOK = []
        try:
            w.rows_only(out)
            fields = [S.HOOK[0]]
            s = w.s
            old = s.rows, s.out
            s.rows, s.out = w.base_rows, out
            try:
                fields.append(s.build_field())
            finally:
                s.rows, s.out = old
        finally:
            S.HOOK = None
        for f in fields:
            labs = {k: [lab for _, lab in v.items if lab.endswith(' of ' + lid)] for k, v in f.links.items()}
            self.assertEqual(labs.get(('K', 'B'), []), [])
            self.assertFalse([x for v in labs.values() for x in v if x.startswith('slot')])
            self.assertEqual(sorted(labs[('K', 'F')]), sorted(['KF field of ' + lid, 'KF run of ' + lid,
                                                               'KF latch margin of ' + lid]))
            self.assertEqual(sorted(labs[('P', 'B')]), sorted(['front field of ' + lid, 'front run of ' + lid]))

    def test_m31_census_deadline(self):
        res, full = S.census_b(self.env, self.w, 'P-K-P-L07', time.time() - 1.0)
        self.assertFalse(res['tally']['complete'])
        self.assertEqual(res['tally']['openings_done'], 0)
        self.assertEqual(full, [])
        b = S.census_bound('P-K-P-L07', res['tally'])
        self.assertTrue(b.startswith('P-K-P-L07 ARM B CENSUS INCOMPLETE (TIME)'))
        sc = [{'id': 'X', 'stage': 2, 'kind': 'per-IC', 'replayed': True, 'rows_pass': False, 'ics': ['U1415'],
               'a0': {ic: False for ic in S.FIVE}}]
        per, run = S.verdicts(sc, {}, {ic: True for ic in S.FIVE}, {'U1415': [b]})
        self.assertTrue(run['verdict'].endswith('(BOUNDED)'), run)
        self.assertEqual(per['U1415']['verdict'], 'COVER CLEARED, STILL BLOCKED (BOUNDED)')


class Verdicts(unittest.TestCase):
    def sc(self, sid, stage, kind, ic, rows_pass):
        return {'id': sid, 'stage': stage, 'kind': kind, 'replayed': True, 'rows_pass': rows_pass, 'ics': [ic],
                'a0': {x: (x == ic and rows_pass) for x in S.FIVE}}

    def test_m25_verdicts_and_trigger(self):
        scenes = [self.sc('S2-001', 2, 'per-IC', 'U5110', True), self.sc('S3-1-001', 3, 'joint', 'U5110', False)]
        legal = {ic: True for ic in S.FIVE}
        per, run = S.verdicts(scenes, {'S2-001': 'pass'}, legal, {})
        self.assertIn('0 OF FIVE FREED TOGETHER (JOINT)', run['verdict'])
        self.assertIn('1 MORE FREED ONLY IN PER-IC SCENES', run['verdict'])
        self.assertEqual(per['U5110']['verdict'], 'FREED AT ROWS LEVEL')
        trig = S.stage4_trigger(scenes)
        self.assertNotIn('U5110', trig)
        self.assertIn('U8409', trig)
        scenes2 = [self.sc('S2-002', 2, 'per-IC', 'U8409', True)]
        per, run = S.verdicts(scenes2, {'S2-002': 'cap'}, legal, {})
        self.assertEqual(per['U8409']['verdict'], 'ROWS PASS, STAGE 3 INCOMPLETE (CAP)')
        self.assertTrue(run['verdict'].endswith('(BOUNDED)'), run)


class Records(unittest.TestCase):
    def test_m15_killed_process_acceptance(self):
        base = {'tool_limit_s': 120, 'wrapper_rc': -9, 'wrapper_s': 120.0, 'heartbeat_lines': 300,
                'heartbeat_lines_after_wrapper_end': 180, 'guard_samples': 60, 'guard_samples_after_wrapper_end': 36,
                'guard_finished': True, 'child_returncode': 0}
        self.assertTrue(S.c3_accept(base))
        self.assertTrue(S.c3_accept(dict(base, wrapper_rc=137)))
        for case in ({'wrapper_rc': 0}, {'wrapper_rc': 124}, {'wrapper_rc': -15}, {'wrapper_s': 60.0},
                     {'heartbeat_lines_after_wrapper_end': 149}, {'guard_finished': False}, {'child_returncode': 1},
                     {'guard_samples_after_wrapper_end': 0}):
            self.assertFalse(S.c3_accept(dict(base, **case)), case)

    def test_m17_overlay_cap_and_lite(self):
        d = Path(tempfile.mkdtemp(prefix='s17-m17-'))
        try:
            p = d / 'overlay-count.json'
            S.write_json(p, {'cap': 10, 'count': 6, 'before_each': [{'count_before': i} for i in range(6)]})
            ran = []
            c = S.OverlayCounter(p)
            search = c.wrap(lambda f, b, ic: ran.append(ic) or ([], None, None))

            def scene():
                for i in range(6):
                    search(None, 'K', 'U%d' % i)
                return {'fails': {}}
            g = S.judge_full_guarded(scene)
            self.assertEqual(g['status'], 'STAGE 3 INCOMPLETE (CAP)')
            self.assertEqual(len(ran), 4)
            self.assertFalse(issubclass(S.OverlayCap, TypeError))
            st = S.read_json(p)
            self.assertEqual(st['count'], 10)
            self.assertEqual([x['count_before'] for x in st['before_each']], list(range(10)))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        notrun = "overlay search not run for [('K', 'U4213')]"
        self.assertEqual(S.classify_lite({'A8': [notrun]}), 'pass')
        self.assertEqual(S.classify_lite({'A8': [notrun], 'A5': ['L G1: beyond']}), 'final')
        f = {'A8': [notrun], 'A9': ['R_ISO R7213 farther from U7204 than at the base']}
        self.assertEqual(S.classify_lite(f), 'undecided')
        f['A8'].append("('K', 'U8413'): a decoupler row breaks the block rule while the IC row is unchanged "
                       "(stricter reading: no knock-on exemption)")
        self.assertEqual(S.classify_lite(f), 'final')

    def env_for(self, d, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith('S17_')}
        env.update({'PYTHONDONTWRITEBYTECODE': '1'}, **extra)
        return env

    def gate(self, d):
        env = self.env_for(d, S17_GATE_CK=str(d / 'checkpoints'), S17_GATE_STOPS=str(d / 'durable' / 'stops') + '/',
                           S17_GATE_DECISIONS=str(d / 'decisions.md'))
        p = subprocess.run([sys.executable, str(HERE / 's17.py'), '--gate'], capture_output=True, text=True, env=env)
        return p.returncode, p.stdout

    def test_m14_stop_tripwire(self):
        d = Path(tempfile.mkdtemp(prefix='s17-m14-'))
        try:
            self.assertFalse(str(d).startswith('/mnt/project-files'))
            paths = S.StopPaths(d / 'checkpoints', str(d / 'durable' / 'stops') + '/', d / 'decisions.md')
            (d / 'checkpoints').mkdir()
            self.assertEqual(self.gate(d)[0], 0)
            h, ok = S.record_stop('STOP 1: synthetic', paths=paths)
            self.assertTrue(ok)
            self.assertEqual(S.durable_stops(paths), ['stop-%s.json' % h])
            self.assertNotEqual(self.gate(d)[0], 0)
            (d / 'checkpoints' / 'stop.json').unlink()
            self.assertNotEqual(self.gate(d)[0], 0)
            rec = S.read_json(paths.run_json)
            rec['stop'] = None
            S.write_json(paths.run_json, rec)
            self.assertNotEqual(self.gate(d)[0], 0)
            S.write_json(paths.ruling, {'decision_row': 'DS-999', 'stop_sha256': h})
            (d / 'decisions.md').write_text('| ID | Date |\n| DS-998 | x %s |\n' % h)
            self.assertNotEqual(self.gate(d)[0], 0)
            S.write_json(paths.ruling, {'decision_row': 'DS-998', 'stop_sha256': '0' * 64})
            self.assertNotEqual(self.gate(d)[0], 0)
            S.write_json(paths.ruling, {'decision_row': 'DS-998', 'stop_sha256': h})
            rc, out = self.gate(d)
            self.assertEqual(rc, 0, out)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_m16_digests(self):
        d = Path(tempfile.mkdtemp(prefix='s17-m16-'))
        try:
            S.write_json(d / 'checkpoints' / 'guard' / 'driver.json', {'finished': False})
            S.write_json(d / 'checkpoints' / 'stage2' / 'state.json', {'done': {}})
            S.write_json(d / 'checkpoints' / 'run.json', {'clock_s': 1})
            dig = S.checkpoint_digests(d)
            self.assertEqual(sorted(dig), ['checkpoints/stage2/state.json'])
            S.write_json(d / 'checkpoints' / 'guard' / 'driver.json', {'finished': True, 'returncode': 0})
            S.write_json(d / 'checkpoints' / 'run.json', {'clock_s': 2})
            self.assertEqual(S.digest_problems(d, dig), [])
            S.write_json(d / 'checkpoints' / 'stage2' / 'state.json', {'done': {'x': 1}})
            self.assertEqual(S.digest_problems(d, dig), ['digest of checkpoints/stage2/state.json differs'])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_m18_pins_and_cache(self):
        d = Path(tempfile.mkdtemp(prefix='s17-m18-'))
        try:
            pins = S.compute_pins()
            b = bytearray((S.ROOT / S.PIN_FILES[0]).read_bytes())
            b[-2] ^= 1
            bad = dict(pins)
            bad[S.PIN_FILES[0]] = hashlib.sha256(bytes(b)).hexdigest()
            S.write_json(d / 'pins.json', {'files': bad})
            env = self.env_for(d, S17_DEV_OUT=str(d))
            p = subprocess.run([sys.executable, str(HERE / 's17.py'), '--run'], capture_output=True, text=True, env=env)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('the driver does not start', p.stderr + p.stdout)
            self.assertFalse((d / 'checkpoints' / 'run.json').exists())
            S.write_json(d / 'pins.json', {'files': pins})
            cache = d / 'cache'
            for i in range(3):
                S.write_json(cache / ('x%d.json' % i), {'i': i})
            S.write_json(d / 'bulk-manifest.json', {'files': {r: {'sha256': S.sha_file(cache / r),
                                                                  'bytes': (cache / r).stat().st_size}
                                                              for r in S.bulk_files(cache)}})
            S.write_json(d / 'result.json', {'digests': {}})
            S.write_json(cache / 'x1.json', {'i': 'altered'})
            p = subprocess.run([sys.executable, str(HERE / 's17.py'), '--check'], capture_output=True, text=True, env=env)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('CHECK FAILED', p.stderr + p.stdout)
            shutil.rmtree(cache)
            p = subprocess.run([sys.executable, str(HERE / 's17.py'), '--check'], capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn('PARTIAL CHECK', p.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
