"""Tests of the Addendum 11 T1 site plan: the recorded sites are recomputed with the gate's own code, the record pins
its inputs, and the rules the record applies are checked on its rows. The full search is not rerun here
(`site_plan.py --check` does that, several minutes).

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


# DS-396: git blobs of the five boards at the record's provenance boards_sha256 (pre-T4 syncs), read from history.
PINNED_BOARD_BLOBS = {'EL': 'd6fd02baf26b72506313e6c158cc42ba10264c05', 'JL': 'fc5dd70cfa904e12bac97290e228179e468d9631',
                      'JR': 'a811459f8b6afb442ee782793ce93a24f01c0d39', 'K': 'ed3cd1b49d7048c177b358835f3b36ad230433ea',
                      'P': '0540fa144d89497d622d4b3db5f1cf4c1e010f08'}


def pinned_board_root(tmp):
    """A tree that links every path of ROOT except the five board files, written from their pinned blobs."""
    import os
    import subprocess
    files = {resite.sg.BOARD_FILES[k]: k for k in PINNED_BOARD_BLOBS}

    def mirror(rel):
        (tmp / rel).mkdir()
        for entry in (ROOT / rel).iterdir():
            path = rel + '/' + entry.name
            if path in files:
                data = subprocess.check_output(['git', '-C', str(ROOT), 'cat-file', 'blob', PINNED_BOARD_BLOBS[files[path]]])
                if hashlib.sha256(data).hexdigest() != DOC['provenance']['boards_sha256'][files[path]]:
                    raise AssertionError('pinned blob does not match boards_sha256 ' + files[path])
                (tmp / path).write_bytes(data)
            elif any(f.startswith(path + '/') for f in files):
                mirror(path)
            else:
                os.symlink(entry, tmp / path)
    for entry in ROOT.iterdir():
        if entry.name == 'boards':
            mirror('boards')
        else:
            os.symlink(entry, tmp / entry.name)
    return tmp


def pinned_gate(root):
    """resite.Gate on the pinned tree; the specification is the same linked files, read from ROOT (led_identity)."""
    lg = resite.lg
    original = lg.led_identity
    lg.led_identity = lambda names, spec_nets=None, root=None: original(names, spec_nets, root=ROOT)
    try:
        return resite.Gate(root)
    finally:
        lg.led_identity = original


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
            if r['item'] in site_plan.PENDING_T4:
                self.assertEqual(r['status'], site_plan.PENDING_T4[r['item']]['status'])
            else:
                self.assertIn(r['status'], ('R5 site', 'R6 return'))
            if r['status'] != 'R5 site':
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
        self.assertGreater(cands[-1][0], resite.LIMIT_MM - 1)
        g0 = rec['geometry']
        for c in cands[:200]:
            geo = GATE.geometry(rec, c[4], c[5], c[6], c[7])
            f = math.dist(resite.centre(geo['front_connector']), resite.centre(g0['front_connector']))
            k = math.dist(resite.centre(geo['K_connector']), resite.centre(g0['K_connector']))
            self.assertAlmostEqual(max(f, k), c[0], places=3)

    def test_l07_searches_to_30_mm(self):
        rec = GATE.by['JL-K-JL-L07']
        self.assertEqual(GATE.limit(rec), 30.0)
        row = next(r for r in DOC['links'] if r['item'] == 'JL-K-JL-L07')
        self.assertEqual(row['search_space']['limit_mm'], 30.0)
        if row['status'] != 'R5 site':
            self.assertEqual(row['candidates_screened'], len(GATE.candidates(rec)))

    def test_cached_free_positions_equal_direct_search(self):
        rec = GATE.by['JL-K-JL-L08']
        row = next(r for r in DOC['links'] if r['item'] == 'JL-K-JL-L08')
        geo = row['new']['geometry'] if row['status'] == 'R5 site' else rec['geometry']
        disp = GATE.displaced(rec, geo)
        fields, taken = GATE.fields_with(rec, geo), []
        direct = []
        for key, ref in sorted({(rec['front_board'], p) for p in disp['front B']} |
                               {('K', p) for k in resite.lg.K_KEYS if k in disp for p in disp[k]}):
            st, sh, off, fa = GATE.free_position(key, ref, fields, taken)
            direct.append((key, ref, st, sh, off, fa))
            if sh is not None:
                flip = fa != ''.join(sorted({f for f, _ in GATE.part_rects(key, ref)}))
                for face, r in GATE.part_rects(key, ref):
                    face = {'F': 'B', 'B': 'F'}[face] if flip else face
                    taken.append((key, face, [r[0] + off[0], r[1] + off[1], r[2] + off[0], r[3] + off[1]]))
        cached = [(r['board'], r['ref'], r['free_stage'], r['free_shift_mm'], r['free_offset_mm'], r['free_faces'])
                  for r in GATE.free_positions(rec, geo, disp)]
        self.assertTrue(direct)
        self.assertEqual(cached, direct)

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
            self.assertLessEqual(r['distance_mm'], GATE.limit(rec))
            self.assertEqual(r['checks']['panel_hardware_screens']['value'], 0)
            self.assertLessEqual(r['checks']['gate_check_4_ratio']['value'], 1.0)
            self.assertTrue(all(p['free_shift_mm'] is not None for p in r['parts_displaced']), r['item'])

    def test_current_sites_carry_the_listed_findings(self):
        # The T1 rows are rebuilt from the register: old, the live open rows; new, the open rows from before the rebind
        # plus the rows the rebind closed (old depth) or replaced (the depth named in 'replaces'); reason: the DS-389/
        # DS-390 rebind closes and replaces rows after the T1 snapshot (link_rebind_t3.py).
        # DS-392 (3): old, the rows of doc['links']; new, doc['links'] plus doc['links_recorded_compromises']; reason: the
        # L07 rows (J408, J409) move from the open findings to the recorded compromises with their 'replaces' entries.
        doc = json.loads((ROOT / site_plan.FINDINGS).read_text())
        rows_of = doc['links'] + doc.get('links_recorded_compromises', [])
        listed = [(f['link'], f['screen'], f['replaces']['depth_mm']) for f in rows_of if f.get('replaces')]
        listed += [(f['link'], f['screen'], f['depth_mm']) for f in rows_of
                   if not f.get('replaces') and 'DS-390' not in f['decision']]
        listed += [(f['link'], f['screen'], f['old_depth_mm']) for f in doc.get('links_closed', [])]
        for r in DOC['links']:
            rows = {(s, d) for l, s, d in listed if l == r['item']}
            self.assertEqual({(s, d) for s, d in r['current']['gate_screens']}, rows, r['item'])

    def test_l07_plan_site_rebuilds(self):
        r = next(r for r in DOC['links'] if r['item'] == 'JL-K-JL-L07')
        if r['status'] == 'R5 site':
            return
        ps, chk = r['plan_site'], r['plan_site_check']
        self.assertEqual(chk['slot_centre'], ps['slot_centre'])
        self.assertAlmostEqual(chk['remaining_conflict_mm'], ps['remaining_conflict_mm'], places=3)
        self.assertEqual(sorted({s[0].split('panel hardware ')[-1] for s in chk['remaining_screens']}), ['J408', 'J409'])

    def test_r6_best_site_conflict(self):
        for r in DOC['links']:
            if r['status'] == 'R5 site':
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


class L07Choice(unittest.TestCase):
    def row(self):
        return next(r for r in DOC['links'] if r['item'] == 'JL-K-JL-L07')

    def test_choice_follows_ds385(self):
        r = self.row()
        if r['status'] == 'R5 site':
            return
        c = r['site_comparison']
        n = {k: v['no_position_count'] for k, v in c['sites'].items()}
        self.assertEqual(c['chosen'], 'plan' if n['plan'] < n['alternative'] else 'alternative')
        self.assertEqual(r['chosen_site']['which'], c['chosen'])
        self.assertEqual(r['chosen_site']['status'], 'pending T4 oracle pad-copper measurement vs J408/J409 (DS-383)')
        for v in c['sites'].values():
            self.assertEqual(v['no_position_count'], len(v['no_position']))

    def test_comparison_recomputes(self):
        # DS-396. Old: the comparison recomputed on the current boards and expected 'plan'. New: it recomputes on the
        # boards at the record's pinned pre-T4 hashes (provenance boards_sha256) and checks the recorded counts, plan 2
        # and alternative 8. Reason: after the T4 JL re-seat the synced JL board gives 2 against 2 and the tie picks the
        # alternative, the site DS-390 already took (64.42, 131.61); the record carries that as its DS-396 correction.
        import tempfile
        import fixings_plan as fp
        import l07_compare as lc
        r = self.row()
        if r['status'] == 'R5 site':
            return
        sites = {k: {x: v[x] for x in ('slot_centre', 'direction', 'distance_mm', 'remaining_conflict_mm')}
                 for k, v in r['site_comparison']['sites'].items()}
        with tempfile.TemporaryDirectory() as tmp:
            root = pinned_board_root(Path(tmp))
            again = lc.compare(pinned_gate(root), fp.Screens(root), 'JL-K-JL-L07', sites)
        recorded = {k: v['no_position_count'] for k, v in r['site_comparison']['sites'].items()}
        self.assertEqual(recorded, {'plan': 2, 'alternative': 8})
        self.assertEqual({k: v['no_position_count'] for k, v in again['sites'].items()}, recorded)
        self.assertEqual(again['chosen'], r['site_comparison']['chosen'])
        self.assertEqual(DOC['corrections'][-1]['what'], 'plan site disqualified by DS-390; alternative taken; after '
                         'the JL re-seat the count on the synced board is 2 against 2')
        for k in sites:
            self.assertEqual(again['sites'][k]['no_position'], r['site_comparison']['sites'][k]['no_position'], k)

    def test_t5_reseat_list(self):
        r = self.row()
        if r['status'] == 'R5 site':
            return
        t5 = r['T5_reseat']
        refs = [x['ref'] for x in t5['parts']]
        chosen = r['site_comparison']['sites'][r['site_comparison']['chosen']]
        self.assertEqual(sorted(refs), sorted(x['ref'] for x in chosen['rows'] if x['board'] == 'K'))
        if r['chosen_site']['which'] == 'plan':
            self.assertIn('U2115', refs)
            self.assertIn('U2210', refs)
        self.assertEqual(t5['within_K1'], len(t5['unseated_under_DS339']) <= 3)

    def test_gate_s_deferrals(self):
        gs = DOC['gate_S']
        self.assertEqual([d['deferred_to'] for d in gs['deferrals']], ['T4', 'T5'])
        if gs['passed']:
            self.assertEqual(gs['status'], 'passes with two named deferrals')

    def test_tightest_margin(self):
        t = DOC['tightest_margin']
        self.assertGreaterEqual(t['margin_mm'], t['rule_mm'] - 1e-9)
        for r in DOC['links']:
            fm = r['checks']['field_margin_mm']['value'] if r['status'] == 'R5 site' else \
                r['chosen_site_check']['other_R5_checks']['field_margin_mm']['value']
            self.assertGreaterEqual(min(fm.values()), t['margin_mm'] - 1e-9, r['item'])


class DS390Correction(unittest.TestCase):
    """DS-390: the plan site of L07 fails the all-links check; the 20.48 mm site is ruled with two pending rows."""

    def row(self):
        return next(r for r in DOC['links'] if r['item'] == 'JL-K-JL-L07')

    def test_plan_site_disqualified_by_l01(self):
        c = self.row()['ds390']
        self.assertTrue(c['plan_site']['disqualified'])
        self.assertEqual([x['other_link'] for x in c['plan_site']['all_links']['contacts']], ['JL-P-K-JL-L01'])
        self.assertIn('JL-P-K-JL-L01', c['plan_site']['all_links']['other_links_screens_changed'])

    def test_ruled_site_and_rows(self):
        c = self.row()['ds390']
        self.assertEqual((c['ruled_site']['slot_centre'], c['ruled_site']['direction']), ([64.42, 131.61], '-x'))
        self.assertTrue(c['ruled_site_all_links']['passed'])
        self.assertEqual(sorted((x['pad'], x['depth_mm'], x['status']) for x in c['ruled_site_open_findings']),
                         [('J408', 0.045, site_plan.DS390_PENDING), ('J409', 0.045, site_plan.DS390_PENDING)])

    def test_other_three_pass_all_links(self):
        for r in DOC['links']:
            if r['status'] == 'R5 site':
                self.assertTrue(r['ds390_all_links']['passed'], r['item'])

    def test_contact_rule(self):
        self.assertTrue(resite.rects_meet([0, 0, 1, 1], [1, 0, 2, 1]))
        self.assertFalse(resite.rects_meet([0, 0, 1, 1], [1.01, 0, 2, 1]))
        rec = GATE.by['JL-K-JL-L07']
        d = {v: k for k, v in resite.links.DIR_NAMES.items()}['+x']
        geo = GATE.geometry(rec, (66.62, 131.61), d, 0.0, 0.0)
        self.assertIn('JL-P-K-JL-L01', {x['other_link'] for x in resite.link_contacts(GATE.out, rec['id'], geo)})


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
    def test_st03_grid_covers_cut_outline(self):
        for st in DOC['sleeves']['sets']:
            self.assertTrue(st['st03']['grid_covers_outline'], st['label'])
            self.assertLessEqual(st['st03']['grid_mm'], st['st03']['grid_of_record_mm'])

    def test_covering_step(self):
        import fixings_plan as fp
        outline = ((4, 118.5), (98, 118.5), (98, 8), (314, 8), (314, 246), (258, 246), (258, 292), (4, 292))
        self.assertEqual(fp.covering_step(outline, 2.0), 0.5)
        self.assertEqual(fp.covering_step(((0, 0), (4, 0), (4, 6), (0, 6)), 2.0), 2.0)

    def test_three_sleeve_set_first(self):
        s = DOC['sleeves']
        three = s['sets'][0]
        self.assertEqual([x['id'] for x in three['sleeves']], ['SLV-U2', 'SLV-L1', 'SLV-L2'])
        self.assertEqual(len(three['st03']['fixings_xy']), 18 + 3)
        if three['passed']:
            self.assertEqual(s['accepted'], three['label'])
            self.assertEqual(s['retired']['cause'], 'DS-256 cut-out; ST-03 passes on three')
            self.assertEqual(s['reserve']['xy'], [159, 38])

    def test_accepted_set(self):
        s = DOC['sleeves']
        if s['accepted'] is None:
            self.assertIn('STOP', s['returns_for_ruling'])
            self.assertFalse(any(x['passed'] for x in s['sets']))
            return
        chosen = next(x for x in s['sets'] if x['label'] == s['accepted'])
        self.assertLessEqual(chosen['count'], 4)
        self.assertTrue(chosen['st08_passed'])
        self.assertTrue(chosen['st03']['passed'])
        for x in chosen['sleeves']:
            self.assertGreaterEqual(min(x['edge_distance_mm'].values()), 3.8 - 1e-9, x['id'])
            self.assertTrue(all(x['on_material'].values()), x['id'])
            self.assertGreaterEqual(x['nearest_other_fixing']['distance_mm'], 70.0 - 1e-9, x['id'])

    def test_u8103_move_keeps_region_and_m1(self):
        u = DOC['sleeves'].get('U8103_in_own_region')
        if not u or not u['found']:
            return
        self.assertEqual(u['instance'], 'M5A')
        self.assertTrue(u['m1_passed'])
        for c, v in u['m1_after'].items():
            self.assertLessEqual(v['mm'], 3.0 + 1e-9, c)
            self.assertTrue(v['same_face'], c)
        for ref, xy in u['new_origins'].items():
            self.assertTrue(any(r[0] <= xy[0] <= r[2] and r[1] <= xy[1] <= r[3] for r in u['region_rects']), ref)

    def test_ruled_u1_has_no_material(self):
        u1 = DOC['sleeves']['ruled_SLV-U1_on_cut_K']
        self.assertFalse(u1['st08_passed'])
        self.assertTrue(any('board edge of K' in f for f in u1['findings']))

    @unittest.skipUnless(HAVE_SCIPY, 'the ST-03 grillage needs scipy (scripts/pcbgen/numerical-requirements.txt)')
    def test_st03_figures_recompute(self):
        import fixings_plan as fp
        mech = fp.mechanics()
        st = DOC['sleeves']['sets'][0]
        m = fp.st03(mech, st['st03']['fixings_xy'], st['sleeves'])
        self.assertAlmostEqual(m['max_movement_mm'], st['st03']['max_movement_mm'], places=3)
        self.assertAlmostEqual(m['strain_microstrain'], st['st03']['strain_microstrain'], places=1)


if __name__ == '__main__':
    unittest.main()
