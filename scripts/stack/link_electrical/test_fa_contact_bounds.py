"""FA step 4c (DS-359, DS-360): the retained contact bounds equal a fresh run, cover every O-K link and EL-P joint, and
stay within their limits."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fa_contact_bounds as fcb  # noqa: E402


class FaContactBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = fcb.text()
        cls.r = json.loads(cls.text)

    def test_retained_equals_fresh(self):
        self.assertEqual(fcb.OUT.read_text(), self.text)

    def test_covers_every_o_link_and_joint_part(self):
        ids = {c['id'] for c in self.r['single_contact']}
        # FA stage 1b steps 2 and 3 (DS-364 (e)). Old value: the O-K links and EL-P joint parts. New value: plus
        # P-K-P-L08, the link that carries the four SUB toggle nets (DS-358).
        self.assertEqual(ids, {'O-K-O1', 'O-K-O3', 'O-K-O5', 'P-K-P-L08'} | {f'EL-P-E{i}:{b}' for i in range(1, 7) for b in ('EL', 'P')})
        self.assertEqual({(x['branch'], x['case']) for x in self.r['branch_return']['rows']},
                         {(b, c) for b in ('JL', 'JR', 'P') for c in ('normal', 'one_post_open', 'all_posts_open')})

    def test_no_bound_over_its_limit(self):
        self.assertEqual(self.r['over_limit'], [])
        for c in self.r['single_contact']:
            self.assertLessEqual(c['worst_contact_A'], c['limit_A'], c['id'])
        self.assertTrue(all(x['within'] for x in self.r['branch_return']['rows']))

    def test_fh12_limit_is_the_derated_rating(self):
        self.assertAlmostEqual(self.r['fh12_rating']['limit_used_A'], 0.35)

    def test_joint_parts_keep_their_release_gate(self):
        for c in self.r['single_contact']:
            if c['id'].startswith('EL-P'):
                self.assertIn('bench item', c['release_gate'])

    def test_el_p_agnd_carries_the_site_signal_returns(self):
        # Review of 975c483a: the EL-P AGND bound adds the site's own signal returns, as the O-K branch does.
        ret = json.loads((fcb.ROOT / fcb.PARTITION).read_text())['power']['EL_return_sum_bound_mA'] / 1000
        for c in self.r['single_contact']:
            if not c['id'].startswith('EL-P'):
                continue
            agnd = next(r for r in c['rows'] if r['net'] == 'AGND')
            signals = [r['bound_A'] for r in c['rows'] if r['contact'] == 'signal']
            self.assertTrue(signals, c['id'])
            self.assertAlmostEqual(agnd['bound_A'], ret + sum(signals), places=6, msg=c['id'])
            self.assertGreater(agnd['bound_A'], ret, c['id'])

    def test_readme_quotes_the_summary(self):
        # Review of 975c483a: the study README quoted a branch-return figure that the record does not give.
        readme = (fcb.ROOT / 'scripts/stack/studies/fa_stage1b/README.md').read_text()
        s = self.r['summary']
        w = s['branch_return_worst']
        self.assertIn(f"worst {w['worst_contact_A']} A ({w['branch']}, {w['case'].replace('_', ' ')})", readme)
        self.assertIn(f"O-K links {s['O_K_link_worst_contact_A']} A", readme)
        self.assertIn(f"EL-P joints {s['EL_P_joint_worst_contact_A']} A", readme)

    def test_inputs_are_tracked_files(self):
        for rel in fcb.inputs():
            self.assertTrue((fcb.ROOT / rel).is_file(), rel)


if __name__ == '__main__':
    unittest.main()
