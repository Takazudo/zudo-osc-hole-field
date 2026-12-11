"""Tests of the Addendum 11 T1 site plan: the recorded sites are recomputed with the gate's own code, the record pins
its inputs, and the rules the record applies are checked on its rows. The full search is not rerun here
(`site_plan.py --check` does that, about ten minutes).

    .circuit-cache/ground-solver-venv/bin/python -m unittest discover -s scripts/stack/studies/a11_site_plan -p 'test_*.py'
"""
import hashlib
import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import resite  # noqa: E402
import site_plan  # noqa: E402

HAVE_SCIPY = importlib.util.find_spec('scipy') is not None
DOC = json.loads(site_plan.OUT.read_text())


def setUpModule():
    global GATE
    GATE = resite.Gate(ROOT)


class Record(unittest.TestCase):
    def test_inputs_are_current(self):
        for path, digest in DOC['provenance']['inputs_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)
        for path, digest in DOC['provenance']['program_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)
        for key, digest in DOC['provenance']['boards_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / resite.sg.BOARD_FILES[key]).read_bytes()).hexdigest(), digest, key)

    def test_lock_is_byte_equal(self):
        digest = hashlib.sha256((ROOT / site_plan.LOCK).read_bytes()).hexdigest()
        self.assertTrue(digest.startswith('297300b0'))
        self.assertEqual(DOC['lock']['sha256'], digest)

    def test_one_row_per_item(self):
        self.assertEqual([r['item'] for r in DOC['links']], list(resite.LINKS))
        self.assertEqual(sorted(r['id'] for r in DOC['posts']),
                         sorted(['POWER-P-+12V', 'POWER-P--12V', 'POWER-P-+5V', 'POWER-P-AGND1', 'POWER-JR-+5V',
                                 'POWER-JR-AGND1', 'POWER-JR-AGND2', 'POWER-JR-AGND3', 'POWER-P-AGND2', 'POWER-P-AGND3']))
        for r in DOC['links']:
            self.assertIn(r['status'], ('R5 site', 'R6 return'))
            if r['status'] == 'R6 return':
                self.assertIsNotNone(r['best'])
                self.assertGreater(r['best']['remaining_conflict_mm'], 0)

    def test_no_lock_row_displaced(self):
        self.assertEqual(DOC['gate_S']['lock_rows_displaced'], [])

    def test_finger_access_unsourced(self):
        fa = DOC['finger_access']
        self.assertFalse(fa['drawing_found'])
        self.assertEqual((fa['status'], fa['check']), ('UNSOURCED', 'NOT RUN'))
        self.assertTrue(fa['release_gate'])


class Candidates(unittest.TestCase):
    def test_nearest_first_and_distance(self):
        rec = GATE.by['P-K-P-L06.01.01']
        cands = GATE.candidates(rec)
        self.assertEqual([c[0] for c in cands], sorted(c[0] for c in cands))
        self.assertLessEqual(cands[-1][0], resite.LIMIT_MM + 1e-9)
        g0 = rec['geometry']
        for c in cands[:200]:
            geo = GATE.geometry(rec, c[4], c[5], c[6], c[7])
            f = math.dist(resite.centre(geo['front_connector']), resite.centre(g0['front_connector']))
            k = math.dist(resite.centre(geo['K_connector']), resite.centre(g0['K_connector']))
            self.assertAlmostEqual(max(f, k), c[0], places=3)

    def test_turned_link_keeps_its_shape(self):
        rec = GATE.by['JL-K-JL-L07']
        turned = [c for c in GATE.candidates(rec) if c[5] != (0, 1)]
        self.assertTrue(turned)
        c = turned[0]
        geo = GATE.geometry(rec, c[4], c[5], c[6], c[7])
        g0 = rec['geometry']
        span = lambda g: math.dist(resite.centre(g['front_connector']), resite.centre(g['K_connector']))  # noqa: E731
        self.assertAlmostEqual(span(geo), span(g0), places=3)


class LinkSites(unittest.TestCase):
    def test_recorded_sites_rebuild_and_pass(self):
        for r in DOC['links']:
            if r['status'] != 'R5 site':
                continue
            rec = GATE.by[r['item']]
            n = r['new']
            d = {v: k for k, v in resite.links.DIR_NAMES.items()}[n['direction']]
            geo = GATE.geometry(rec, n['slot_centre'], d, n['front_extension_mm'], n['K_extension_mm'])
            self.assertEqual(geo, n['geometry'], r['item'])
            ok, detail = GATE.gate_screens(rec, geo)
            self.assertTrue(ok, (r['item'], detail))
            self.assertTrue(all(c['passed'] for c in r['checks'].values()), r['item'])
            self.assertLessEqual(r['distance_mm'], resite.LIMIT_MM)
            self.assertEqual(r['checks']['panel_hardware_screens']['value'], 0)
            self.assertLessEqual(r['checks']['gate_check_4_ratio']['value'], 1.0)
            self.assertTrue(all(p['free_shift_mm'] is not None for p in r['parts_displaced']), r['item'])

    def test_current_sites_carry_the_listed_findings(self):
        listed = json.loads((ROOT / site_plan.FINDINGS).read_text())['links']
        for r in DOC['links']:
            rows = {(f['screen'], f['depth_mm']) for f in listed if f['link'] == r['item']}
            self.assertEqual({(s, d) for s, d in r['current']['gate_screens']}, rows, r['item'])

    def test_r6_best_site_conflict(self):
        for r in DOC['links']:
            if r['status'] != 'R6 return':
                continue
            b = r['best']
            rec = GATE.by[r['item']]
            d = {v: k for k, v in resite.links.DIR_NAMES.items()}[b['direction']]
            geo = GATE.geometry(rec, b['slot_centre'], d, b['front_extension_mm'], b['K_extension_mm'])
            c = GATE.conflict(rec, geo)
            self.assertIsNotNone(c)
            self.assertAlmostEqual(c[0], b['remaining_conflict_mm'], places=4)

    def test_fillet_rule(self):
        rec = GATE.by['JL-K-JL-L03']
        f = GATE.fillet(rec, rec['geometry'])
        self.assertEqual(f['slot_width_mm'], 1.5)
        self.assertTrue(f['passed'])
        self.assertAlmostEqual(f['straight_run_mm'], f['tail_width_mm'], places=4)


class Posts(unittest.TestCase):
    def rows(self):
        return {r['id']: r for r in DOC['posts']}

    def test_tab_power_lands_on_one_axis(self):
        for pid in ('POWER-P-+12V', 'POWER-P--12V', 'POWER-P-+5V', 'POWER-P-AGND1'):
            r = self.rows()[pid]
            self.assertEqual(r['new']['K'], r['current']['K'])
            self.assertLessEqual(r['checks']['lands_on_one_axis_mm']['value'], 0.05)
            self.assertEqual(r['new']['P'][1], 175.0)
            self.assertTrue(r['checks']['P_site']['passed'], pid)
            self.assertEqual(r['checks']['link_fields'], [], pid)

    def test_jr_reason_measured(self):
        for pid in ('POWER-JR-+5V', 'POWER-JR-AGND1', 'POWER-JR-AGND2', 'POWER-JR-AGND3'):
            t = self.rows()[pid]['reason_test']
            holds = t['at_target']['nearest_panel_courtyard_mm'] < t['panel_head_radius_mm']
            self.assertEqual(t['reason_holds'], holds)
            if holds:
                self.assertGreaterEqual(t['at_list']['nearest_panel_courtyard_mm'], t['panel_head_radius_mm'])

    def test_item_6_sites(self):
        a2, a3 = self.rows()['POWER-P-AGND2'], self.rows()['POWER-P-AGND3']
        self.assertEqual(a2['new']['P'], [98.5, 175.0])
        self.assertIsNotNone(a3['new'])
        self.assertEqual(a3['new']['K'], a3['new']['P'])
        self.assertEqual(a3['new']['P'][1], 175.0)
        for r in (a2, a3):
            self.assertTrue(r['checks']['site']['passed'])

    def test_return_figures_within_limits(self):
        f = DOC['post_return_figures']
        self.assertTrue(f['P_main_return']['passed'])
        self.assertTrue(f['P_spreading']['passed'])
        self.assertTrue(f['flat_link_contact_bound']['passed'])
        self.assertFalse(f['P_main_return']['position_dependent'])


class Sleeves(unittest.TestCase):
    def test_accepted_set(self):
        s = DOC['sleeves']
        if s['accepted'] is None:
            self.assertTrue(s['returns_for_ruling'])
            return
        chosen = next(x for x in s['sets'] if x['label'] == s['accepted'])
        self.assertLessEqual(chosen['count'], 4)
        self.assertTrue(chosen['st08_passed'])
        self.assertTrue(chosen['st03']['passed'])
        for x in chosen['sleeves']:
            self.assertGreaterEqual(min(x['edge_distance_mm'].values()), 3.8 - 1e-9, x['id'])
            self.assertTrue(all(x['on_material'].values()), x['id'])
            self.assertGreaterEqual(x['nearest_other_fixing']['distance_mm'], 70.0 - 1e-9, x['id'])

    def test_ruled_u1_has_no_material(self):
        u1 = DOC['sleeves']['ruled_SLV-U1_on_cut_K']
        self.assertFalse(u1['st08_passed'])
        self.assertTrue(any('board edge of K' in f for f in u1['findings']))

    @unittest.skipUnless(HAVE_SCIPY, 'the ST-03 grillage needs scipy (scripts/pcbgen/numerical-requirements.txt)')
    def test_st03_figures_recompute(self):
        import fixings_plan as fp
        mech = fp.mechanics()
        for chosen in DOC['sleeves']['sets']:
            m = fp.st03(mech, chosen['st03']['fixings_xy'], chosen['sleeves'])
            self.assertAlmostEqual(m['max_movement_mm'], chosen['st03']['max_movement_mm'], places=3)
            self.assertAlmostEqual(m['strain_microstrain'], chosen['st03']['strain_microstrain'], places=1)

    def test_upper_left_return_carries_evidence(self):
        s = DOC['sleeves']
        if s['accepted'] is not None:
            return
        self.assertIn('STOP', s['returns_for_ruling'])
        c = s['corner_site']
        self.assertFalse(c['st08_passed'])
        self.assertGreater(c['sites_tried'], 0)
        self.assertIsNotNone(c['best_site'])
        for st in s['sets']:
            self.assertFalse(st['passed'])
            self.assertTrue(any(not x['st08_passed'] for x in st['sleeves']) or not st['st03']['passed'])


if __name__ == '__main__':
    unittest.main()
