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
        self.assertEqual(ids, {'O-K-O1', 'O-K-O3', 'O-K-O5'} | {f'EL-P-E{i}:{b}' for i in range(1, 7) for b in ('EL', 'P')})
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


if __name__ == '__main__':
    unittest.main()
