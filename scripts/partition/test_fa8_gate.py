"""DS-361: partition.json differs from the pinned pre-FA file only in tier A and tier B paths, and every changed path
is listed with its cause in the step records of design/partition/fa8-gate.json."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/partition'))
import fa8_gate as g  # noqa: E402


class Fa8Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = json.loads((ROOT / g.GATE).read_text())
        cls.pinned = cls.gate['pre_fa']['path_digests']
        cls.current = g.paths(json.loads((ROOT / g.PARTITION).read_text()))
        cls.changed = g.changed(cls.current, cls.pinned)

    def test_gate_record_names_the_pre_fa_file(self):
        self.assertEqual(self.gate['decision'], 'DS-361')
        self.assertEqual(self.gate['pre_fa']['commit'], g.PRE_FA_COMMIT)
        self.assertEqual(len(self.gate['pre_fa']['sha256']), 64)
        self.assertEqual((self.gate['tier_A'], self.gate['tier_B']), (list(g.TIER_A), list(g.TIER_B)))

    def test_no_tier_c_path_changed(self):
        self.assertEqual([p for p in self.changed if g.tier(p) == 'C'], [])

    def test_every_changed_path_is_listed_with_its_cause(self):
        listed = {}
        for step in self.gate['steps']:
            for p, cause in step['changed_paths'].items():
                self.assertTrue(cause.strip(), p)
                listed[p] = step['step']
        self.assertEqual(sorted(set(self.changed) - set(listed)), [])

    def test_tier_b_changes_name_a_tier_a_cause(self):
        for step in self.gate['steps']:
            for p, cause in step['changed_paths'].items():
                if g.tier(p) == 'B':
                    self.assertIn('tier A', cause, p)

    def test_a_tier_c_change_is_caught(self):
        doc = json.loads((ROOT / g.PARTITION).read_text())
        doc['harnesses'][0]['id'] = 'probe'
        doc['boards'][0]['face_z_mm'] = -1
        bad = [p for p in g.changed(g.paths(doc), self.pinned) if g.tier(p) == 'C']
        self.assertIn('harnesses', bad)
        self.assertIn(f"boards/{doc['boards'][0]['board_key']}/face_z_mm", bad)

    def test_tiers(self):
        self.assertEqual(g.tier('assignment/components/SW201'), 'A')
        self.assertEqual(g.tier('boards/K/outline'), 'A')
        self.assertEqual(g.tier('boards/JL/outline'), 'C')
        self.assertEqual(g.tier('supports/COLLAR-K-SUP-1'), 'A')
        self.assertEqual(g.tier('counts/fitted_rows'), 'B')
        self.assertEqual(g.tier('counts/header_contacts'), 'C')
        self.assertEqual(g.tier('assignment/rule'), 'C')
        self.assertEqual(g.tier('K_service_apertures'), 'C')


if __name__ == '__main__':
    unittest.main()
