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
                    # DS-382. Old: every tier B cause names a tier A cause. New: jack_reservation_receipt may instead
                    # name DS-382. Reason: it follows the placed FH12 link fields of link-gate.json, not a tier A path.
                    if p == 'jack_reservation_receipt':
                        self.assertIn('DS-382', cause, p)
                    else:
                        self.assertIn('tier A', cause, p)

    def test_a_tier_c_change_is_caught(self):
        doc = json.loads((ROOT / g.PARTITION).read_text())
        doc['harnesses'][0]['id'] = 'probe'
        doc['boards'][0]['face_z_mm'] = -1
        bad = [p for p in g.changed(g.paths(doc), self.pinned) if g.tier(p) == 'C']
        self.assertIn('harnesses', bad)
        self.assertIn(f"boards/{doc['boards'][0]['board_key']}/face_z_mm", bad)

    def test_k_cutout_placements_are_registered(self):
        """DS-363 STOP 3: the K parts whose floorplan courtyards meet the K cut-out are the registered set."""
        import hashlib
        reg = [s['cutout_placements'] for s in self.gate['steps'] if 'cutout_placements' in s]
        self.assertEqual(len(reg), 1)
        reg = reg[0]
        doc = json.loads((ROOT / g.PARTITION).read_text())
        outline = [b for b in doc['boards'] if b['board_key'] == 'K'][0]['outline']
        self.assertEqual(outline[:3], [[4, 118.5], [98, 118.5], [98, 8]])
        cut = [4, 8, 98, 118.5]
        floor = json.loads((ROOT / 'design/partition/floorplan-candidate.json').read_text())
        refs = sorted(p['ref'] for p in floor['placements'] if p['board'] == 'K'
                      and p['courtyard_mm'][0] < cut[2] and cut[0] < p['courtyard_mm'][2]
                      and p['courtyard_mm'][1] < cut[3] and cut[1] < p['courtyard_mm'][3])
        self.assertEqual(len(refs), reg['count'])
        self.assertEqual(hashlib.sha256('\n'.join(refs).encode()).hexdigest(), reg['refs_sha256'])
        self.assertEqual(reg['stage_1c_gate'], 0)

    def test_load_side_terminals_change_only_the_ten_posts_positions(self):
        # DS-391 (1): load_side_terminals is tier A only for center_mm of the ten re-sited posts, both ends.
        rec = [s['load_side_terminals_rows'] for s in self.gate['steps'] if 'load_side_terminals_rows' in s]
        self.assertEqual(len(rec), 1)
        rec = rec[0]
        rows = json.loads((ROOT / g.PARTITION).read_text())['load_side_terminals']
        self.assertEqual(len(rows), len(rec['pre_fa_row_sha256']))
        self.assertEqual(len(rec['moved_rows']), 20)
        for i, row in enumerate(rows):
            if i in rec['moved_rows']:
                rest = {k: v for k, v in row.items() if k != rec['position_field']}
                self.assertEqual(g.canonical(rest), rec['pre_fa_row_without_position_sha256'][i], i)
            else:
                self.assertEqual(g.canonical(row), rec['pre_fa_row_sha256'][i], i)

    def test_tiers(self):
        self.assertEqual(g.tier('assignment/components/SW201'), 'A')
        self.assertEqual(g.tier('boards/K/outline'), 'A')
        self.assertEqual(g.tier('boards/JL/outline'), 'C')
        self.assertEqual(g.tier('supports/COLLAR-K-SUP-1'), 'A')
        self.assertEqual(g.tier('counts/fitted_rows'), 'B')
        self.assertEqual(g.tier('counts/header_contacts'), 'C')
        self.assertEqual(g.tier('assignment/rule'), 'C')
        self.assertEqual(g.tier('K_service_apertures'), 'C')
        # DS-382. Old value: C (DS-361). New value: B. Reason: the receipt follows the FH12 link cut of the JR reserve.
        self.assertEqual(g.tier('jack_reservation_receipt'), 'B')
        self.assertEqual(g.tier('jack_split'), 'C')
        # DS-387. Old value: C (DS-361). New value: A. Reason: the Addendum 11 T2 S3 move takes 357 parts JR to K.
        self.assertEqual(g.tier('boards/JR/physical_package_count'), 'A')
        self.assertEqual(g.tier('boards/JR/fitted_package_count'), 'A')
        self.assertEqual(g.tier('boards/JR/outline'), 'C')
        self.assertEqual(g.tier('boards/JL/physical_package_count'), 'C')


if __name__ == '__main__':
    unittest.main()
