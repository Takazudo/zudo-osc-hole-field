import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import t6_prep as t6  # noqa: E402


class Growth(unittest.TestCase):
    def rows(self, a, b, sb='RUN'):
        return [{'grid_mm': 0.5, 'status': 'RUN', 'strain_microstrain': a, 'strain_at': [98.0, 118.5]},
                {'grid_mm': 0.25, 'status': sb, 'strain_microstrain': b, 'strain_at': [98.0, 118.5]}]

    def test_growth_over_ten_percent_returns(self):
        v = t6.growth_verdict(self.rows(400.0, 441.0))
        self.assertEqual(v['verdict'], 'RETURNS')
        self.assertIn('inner corner radius', v['returns_for_ruling'])

    def test_growth_at_ten_percent_is_within(self):
        self.assertEqual(t6.growth_verdict(self.rows(400.0, 440.0))['verdict'], 'WITHIN')

    def test_missing_fine_grid_is_not_run(self):
        v = t6.growth_verdict(self.rows(400.0, None, sb='NOT RUN'))
        self.assertEqual(v['verdict'], 'NOT RUN')
        self.assertIsNone(v['growth'])


class HoleTable(unittest.TestCase):
    SITES = {'fixings': [{'id': 'SLV-L2', 'xy': [244.0, 230.0], 'boards': ['K', 'P', 'EL']},
                         {'id': 'SLV-R1', 'xy': [159.0, 38.0], 'boards': ['K', 'JL']}],
             'access_holes': [{'id': 'EL-ACCESS-SLV-L2', 'board': 'EL', 'for': 'SLV-L2', 'xy': [244, 230]}]}

    def test_access_hole_board_needs_no_sleeve_hole(self):
        rows = {r['id']: r for r in t6.hole_table({'SLV-L2': {'K': [244.0, 230.0], 'P': [244.0, 230.0]}}, self.SITES)}
        self.assertTrue(rows['SLV-L2']['all_boards_have_a_hole'])
        self.assertEqual(rows['SLV-L2']['boards_by_access_hole'], ['EL'])

    def test_missing_or_offset_hole_is_listed(self):
        rows = {r['id']: r for r in t6.hole_table({'SLV-R1': {'K': [159.0, 38.0], 'JL': [159.5, 38.0]}}, self.SITES)}
        self.assertFalse(rows['SLV-R1']['holes_coincide'])
        self.assertIsNone(rows['SLV-R1']['xy'])
        rows = {r['id']: r for r in t6.hole_table({'SLV-R1': {'K': [159.0, 38.0]}}, self.SITES)}
        self.assertFalse(rows['SLV-R1']['all_boards_have_a_hole'])


class ClosingPlan(unittest.TestCase):
    def test_every_open_t6_register_row_has_a_planned_step(self):
        reg = json.loads((ROOT / 'design/partition/fa-test-register.json').read_text())
        plan = json.loads((HERE / 'closing-plan.json').read_text())
        planned = {}
        for g in plan['groups']:
            for t in g['tests']:
                planned[(g['directory'], t)] = g
        counts = {}
        for r in reg['ci_baseline_rows']['rows']:
            if r.get('owner') != 'T6' or r.get('status') != 'open':
                continue
            test = r['test']
            key = (r['directory'], test if test.startswith('setUpClass') else '.'.join(test.split('.')[:2]))
            self.assertIn(key, planned, key)
            counts[id(planned[key])] = counts.get(id(planned[key]), 0) + 1
        for g in plan['groups']:
            self.assertEqual(counts.get(id(g), 0), g['rows'], g['directory'])
            self.assertTrue(g['closing_step'])


class DryRunRecord(unittest.TestCase):
    def test_record_states_the_fine_grid_as_not_run(self):
        rec = json.loads((HERE / 'records/dry-run-wtb-0d6ef329.json').read_text())
        self.assertEqual(rec['target']['commit'][:8], '0d6ef329')
        rows = {r['grid_mm']: r for r in rec['convergence']['rows']}
        self.assertEqual(rows[0.5]['strain_microstrain'], t6.REFERENCE_05['strain_microstrain'])
        self.assertEqual(rows[0.25]['status'], 'NOT RUN')
        self.assertEqual(rec['convergence']['verdict'], 'NOT RUN')


if __name__ == '__main__':
    unittest.main()
