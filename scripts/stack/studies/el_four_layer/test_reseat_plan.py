import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts.checks import stage_optical35 as S  # noqa: E402


class ReseatPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((HERE / 'reseat-plan.json').read_text())
        cls.source = json.loads((ROOT / 'design/partition/stage-optical-input.json').read_text())
        cls.cand = json.loads((ROOT / 'design/partition/stage-optical-candidate.json').read_text())

    def test_source_poses_equal_the_plan(self):
        planned = [(m['ref'], m['x_mm'], m['y_mm'], m['rotation_deg']) for m in self.plan['moves']]
        source = [(r['ref'], r['x_mm'], r['y_mm'], r['rotation_deg']) for r in self.source['placement_proposal']['reseat']]
        self.assertEqual(planned, source)

    def test_no_lock_row_moves(self):
        lock = json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']
        refs = {m['ref'] for m in self.plan['moves']}
        self.assertFalse(refs & {p.get('ref') for p in lock})

    def test_inverting_node_pair_within_cap(self):
        pairs = [p for m in self.plan['moves'] for p in m['capped_pairs']]
        self.assertEqual([(p['pad'], p['to'], p['class']) for p in pairs], [('D4225.2', 'U4242.6', 'C2')])
        self.assertTrue(all(p['met'] and p['new_mm'] <= 5.0 for p in pairs))

    def test_candidate_clear_of_access_keepout(self):
        access = S.access_holes()
        self.assertEqual([h['id'] for h in access], ['EL-ACCESS-SLV-L2'])
        worst = min(S.collar_distance(p['courtyard_mm'], h) for p in self.cand['placement_proposal'] for h in access)
        self.assertGreaterEqual(worst, 0)
        self.assertEqual([r['ref'] for r in self.cand['reseated']], ['D4225', 'RB4220', 'RB4221', 'RB4222'])

    def test_other_parts_keep_packed_poses(self):
        packed = {p['ref']: p for p in json.loads(S.build(apply_reseat=False)[0])['placement_proposal']}
        moved = {p['ref'] for p in self.cand['placement_proposal']
                 if (p['x_mm'], p['y_mm']) != (packed[p['ref']]['x_mm'], packed[p['ref']]['y_mm'])}
        self.assertEqual(moved, {'D4225', 'RB4220', 'RB4221', 'RB4222'})

    def test_illegal_reseat_is_refused(self):
        bad = json.loads(json.dumps(self.source))
        bad['placement_proposal']['reseat'][0].update(x_mm=243.61, y_mm=231.25)
        original = Path.read_text

        def fake(path, *a, **k):
            if path.name == 'stage-optical-input.json':
                return json.dumps(bad)
            return original(path, *a, **k)
        Path.read_text = fake
        try:
            with self.assertRaises(ValueError):
                S.build()
        finally:
            Path.read_text = original


if __name__ == '__main__':
    unittest.main()
