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
        self.assertEqual(sorted((r['link'], r['screen'], r['panel_part'], r['depth_mm']) for r in self.doc['links']),
                         sorted((f['link'], f['screen'], f['pad'], f['depth_mm']) for f in listed))
        self.assertEqual(len(self.doc['links']), 10)

    def test_sleeve_rows_are_the_absent_sleeves(self):
        self.assertEqual(sorted(r['id'] for r in self.doc['fixings']['rows']), sorted(self.cmp['sleeves_absent']))
        self.assertEqual(self.cmp['counts'], {'present': 8, 'displaced': 10, 'absent': 4})
        fix = load('design/stack/fixings/fixing-sites.json')
        self.assertEqual(fix['verdict'], 'NEEDS_DESIGN')
        self.assertEqual(fix['ruled_findings'], [['SLV-U1', 'board edge of K within 3.80 mm']])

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
        for branch, b in d['branches'].items():
            for i, x in enumerate(b['x_mm']):
                per = self.cmp_rows['POWER-%s-%s' % (branch, net[i])]['per_board']
                front = per[branch].get('target_xy', self.cmp_rows['POWER-%s-%s' % (branch, net[i])]['xy'])
                k = per['K'].get('target_xy', self.cmp_rows['POWER-%s-%s' % (branch, net[i])]['xy'])
                self.assertEqual(front, [x, b['pad_y_mm']], (branch, i))
                self.assertEqual(k, [x, b['core_pad_y_mm'][i]], (branch, i))


if __name__ == '__main__':
    unittest.main()
