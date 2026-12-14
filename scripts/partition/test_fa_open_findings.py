"""FA10 open findings (DS-369 to DS-373): the register equals its sources, so no row can change silently."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(rel):
    return json.loads((ROOT / rel).read_text())


class FaOpenFindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load('design/partition/fa-open-findings.json')
        cls.cmp = load('scripts/stack/studies/fa_stage1b/records/ds76-comparison.json')
        cls.cmp_rows = {r['id']: r for r in cls.cmp['rows']}

    def test_link_rows_are_the_listed_open_findings(self):
        listed = load('design/stack/geometry/links/link-gate-options.json')['position_rebinds']['open_findings']
        listed_rows = self.doc['links'] + self.doc.get('links_recorded_compromises', [])
        self.assertEqual(sorted((r['link'], r['screen'], r['panel_part'], r['depth_mm']) for r in listed_rows),
                         sorted((f['link'], f['screen'], f['pad'], f['depth_mm']) for f in listed))
        # Addendum 11 T3 (DS-389, DS-390): old 10 rows, new 3; the rebind of JL-K-JL-L03, JL-K-JL-L08 and
        # P-K-P-L06.01.01 closes their seven rows, listed in links_closed with the record that closed them.
        # Second run (DS-390): old 3 rows, new 2; JL-K-JL-L07 at the 20.48 mm site closes tail J407 and field J407 and
        # keeps tail J408 open at 0.045 mm (it names the 1.505 mm it replaces, R4) and adds tail J409 at 0.045 mm; closed rows 7 -> 9.
        # DS-392 (3): old links == [J408, J409 at 0.045 mm] as open findings; new links == [] and the two rows are recorded
        # compromises (links_recorded_compromises), still listed by the gate at exactly 0.045 mm; reason: the oracle
        # measured 0.255 mm to pad copper against the 0.3 mm screen margin; they go to the E20 package.
        self.assertEqual(self.doc['links'], [])
        comp = self.doc['links_recorded_compromises']
        self.assertEqual(sorted((r['panel_part'], r['depth_mm'], r['kind'], r['package']) for r in comp),
                         [('J408', 0.045, 'recorded compromise', 'E20'), ('J409', 0.045, 'recorded compromise', 'E20')])
        self.assertTrue(all(r['first_article_item'] and r['status'] == 'recorded compromise: 0.255 mm measured to pad copper against the 0.3 mm screen margin, short by 0.045 mm (DS-392)' for r in comp))
        self.assertEqual({r['id'] for r in comp} & {r['id'] for r in self.doc['links_closed']}, set())
        closed = {r['id'] for r in self.doc['links_closed']}
        self.assertEqual(len(closed), 9)
        self.assertEqual({r['link'] for r in self.doc['links_closed']},
                         {'JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01'})
        self.assertTrue(all(r['closed_by'] for r in self.doc['links_closed']))

    def test_sleeve_rows_are_the_absent_sleeves(self):
        self.assertEqual(sorted(r['id'] for r in self.doc['fixings']['rows']), sorted(self.cmp['sleeves_absent']))
        self.assertEqual(self.cmp['counts'], {'present': 8, 'displaced': 10, 'absent': 4})
        fix = load('design/stack/fixings/fixing-sites.json')
        # Addendum 11 T5 (DS-401 (4), DS-403). Old: verdict NEEDS_DESIGN with SLV-R1 move findings. New: verdict DONE
        # with no move finding. Reason: step 05 re-seats the parts of the SLV-R1 keep-out on K and of the SLV-L1/SLV-L2
        # keep-outs on P; fixings.py shows 0 checker findings (R4).
        self.assertEqual(fix['verdict'], 'DONE')
        # Addendum 11 T3 (DS-385, DS-389): old [['SLV-U1', 'board edge of K within 3.80 mm']], new []; SLV-U1 is
        # retired for SLV-R1.
        self.assertEqual(fix['ruled_findings'], [])
        self.assertEqual(fix['ruled_move_findings'], [])

    def test_t6_rows_are_the_p_collar_errors_and_c4410(self):
        """DS-404 (4): the four P collar rows equal the measured courtyard overlaps; C4410 stays listed for T6."""
        t6 = self.doc['t6_open']
        overlap = {r['part']: r for r in load(t6['source']['overlap'])}
        # DS-405 (1). Old: four open P collar rows. New: J702501 (support collar COLLAR-P-OPT-17) open; the three sleeve
        # rows closed. Reason: the sleeve zones are now the ruled keep-out circle, which those courtyards clear.
        collar = [r for r in t6['rows'] if r['id'].startswith('T6-COLLAR-')]
        self.assertEqual([(r['part'], r['zone']) for r in collar], [('J702501', 'COLLAR-P-OPT-17')])
        closed = t6['closed']
        self.assertEqual(sorted((r['part'], r['zone']) for r in closed),
                         [('J703001', 'COLLAR-P-SLV-L2'), ('J703201', 'COLLAR-P-SLV-L2'), ('SW607', 'COLLAR-P-SLV-L1')])
        self.assertTrue(all('DS-405' in r['closed_by'] for r in closed))
        for r in collar + closed:
            self.assertEqual((r['overlap_mm'], r['face']), (overlap[r['part']]['overlap_mm'], overlap[r['part']]['face']))
            self.assertTrue(r['drc_rule'].startswith('items_not_allowed') and r['fixing'] and r['closes'] == 'T6')
        rec = load('scripts/stack/studies/a11_t5_k/records/ds405-collars.json')
        self.assertEqual(rec['counts']['drc_errors_in_sleeve_zones'], 0)
        fix = load('design/stack/fixings/fixing-sites.json')
        moves = [m['ref'] for f in fix['fixings'] for m in f.get('part_moves', ())]
        self.assertIn('C4410', moves)
        self.assertIn('T6-FIXING-C4410', {r['id'] for r in t6['rows']})
        # DS-405 (5): the trimmers whose face changed in step 05, listed NOT RUN for T6
        trim = next(r for r in t6['rows'] if r['id'] == 'T6-TRIMMER-ACCESS')
        self.assertEqual((trim['status'], trim['parts']), ('NOT RUN', ['RV2207', 'RV2308', 'RV4404', 'RV5105', 'RVO1406']))

    def test_t9_via_in_pad_row(self):
        """DS-405 review: the C2143 via at 0.25 mm offset is effectively a via-in-pad; listed NOT RUN for T9."""
        (row,) = self.doc['t9_open']['rows']
        self.assertEqual((row['id'], row['status'], row['closes']), ('T9-VIA-IN-PAD-U2115', 'NOT RUN', 'T9'))

    def test_t7_link_gate_stale_rows(self):
        """DS-408: the T7 row names the setUpGate defect, the regeneration order and the stale_until_t7 gate."""
        (row,) = self.doc['t7_open']['rows']
        self.assertEqual((row['id'], row['status'], row['closes']), ('T7-LINK-GATE-STALE-ROWS', 'NOT RUN', 'T7'))
        self.assertEqual(self.doc['t7_open']['decision'], 'DS-407, DS-408')
        self.assertIn('setUpGate', row['finding'])
        self.assertEqual(len(row['order']), 3)
        self.assertTrue(row['order'][0].startswith('regenerate the link-gate record'))
        self.assertIn('old and new sha256', row['order'][1])
        self.assertIn('regen-all', row['order'][2])
        self.assertIn('stale_until_t7 is empty', row['gate'])

    def test_post_rows_compare_against_the_target_lands(self):
        rows = self.doc['power_posts']['rows']
        self.assertEqual(sorted(r['id'] for r in rows), sorted(self.cmp['posts_absent_or_displaced']))
        for r in rows:
            self.assertEqual(r['kind'], 'accepted, not applied')
            per = self.cmp_rows[r['id']]['per_board']
            for b, xy in r['target_xy'].items():
                self.assertEqual(per[b].get('target_xy', xy), xy, (r['id'], b))
            self.assertEqual(r['list_xy'], self.cmp_rows[r['id']]['xy'])
        flagged = sorted(r['id'] for r in rows if r.get('flag') == 'lands 4.0 mm off axis, blocks assembly')
        self.assertEqual(flagged, ['POWER-P-+12V', 'POWER-P-+5V', 'POWER-P--12V', 'POWER-P-AGND1'])
        jr = next(r for r in rows if r['id'] == 'POWER-JR-+5V')
        self.assertEqual((jr['target_xy']['JR'][0], jr['list_xy'][0], jr['proposal_xy'][0]), (227, 227.5, 228))

    def test_gating_load_distribution_reads_the_target_lands(self):
        """DS-373: gating checks read the target value; partition35 load distribution equals the target lands."""
        d = load('design/partition/partition-input.json')['load_distribution']
        net = ('+12V', '-12V', '+5V', 'AGND1', 'AGND2', 'AGND3')
        # DS-391 (1), DS-393 (1). Old: every land equals its DS-76 target. New: the ten re-sited posts equal their T1
        # site-plan land (site-plan.json posts[].new), the rest their DS-76 target. Reason: T4 applies TAB-POWER and
        # ST-04 items 4 and 6.
        resited = {p['id']: p['new'] for p in load('scripts/stack/studies/a11_site_plan/site-plan.json')['posts']}
        for branch, b in d['branches'].items():
            for i, x in enumerate(b['x_mm']):
                pid = 'POWER-%s-%s' % (branch, net[i])
                per = self.cmp_rows[pid]['per_board']
                front = per[branch].get('target_xy', self.cmp_rows[pid]['xy'])
                k = per['K'].get('target_xy', self.cmp_rows[pid]['xy'])
                if pid in resited:
                    front, k = resited[pid][branch], resited[pid]['K']
                self.assertEqual(front, [x, b['pad_y_mm']], (branch, i))
                self.assertEqual(k, [x, b['core_pad_y_mm'][i]], (branch, i))


if __name__ == '__main__':
    unittest.main()
