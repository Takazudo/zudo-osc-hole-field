"""DS-406 (1): the floorplan report's guard for access_hole_reseat locality acceptances. One test per condition, each
with a failing mutation of the tracked D4225 entry."""
import copy
import json
import unittest
from pathlib import Path

from scripts.checks import partition35_floorplan as F

ROOT = Path(__file__).resolve().parents[2]


class AccessHoleReseatGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads(F.ACCEPTANCES.read_text())['acceptances']
        (cls.entry,) = [r for r in rows if r.get('kind') == 'access_hole_reseat']
        cls.holes = {h['id']: h for h in json.loads(F.FIXING_SITES.read_text())['access_holes']}
        placements = json.loads((ROOT / 'design/partition/floorplan-candidate.json').read_text())['placements']
        cls.placements = placements
        cls.placement = next(p for p in placements if p['ref'] == cls.entry['ref'])

    def errors(self, entry):
        return F.access_hole_reseat_errors(entry, copy.deepcopy(self.placement), self.holes)

    def test_tracked_entry_passes(self):
        self.assertEqual(self.entry['ref'], 'D4225')
        self.assertEqual(self.errors(self.entry), [])

    def test_entry_must_name_an_access_hole_of_fixing_sites(self):
        for hole in (None, 'EL-ACCESS-NONE'):
            bad = dict(self.entry, access_hole=hole)
            self.assertRegex(' '.join(self.errors(bad)), 'names no EL access hole')
        bad = dict(self.entry, board='O')
        self.assertRegex(' '.join(self.errors(bad)), 'names no O access hole')

    def test_pre_move_courtyard_must_intersect_the_placement_keep_out(self):
        bad = copy.deepcopy(self.entry)
        bad['pre_move_pose'][0] -= 8.0
        self.assertRegex(' '.join(self.errors(bad)), 'pre-move courtyard does not intersect the EL-ACCESS-SLV-L2')
        bad = dict(self.entry, pose=[self.entry['pose'][0] + 1, *self.entry['pose'][1:]])
        self.assertRegex(' '.join(self.errors(bad)), 'recorded pose differs')

    def test_every_capped_pair_must_be_met_or_not_grown(self):
        grown = copy.deepcopy(self.entry)
        grown['capped_pairs'][0]['new_mm'] = grown['capped_pairs'][0]['base_mm'] + 0.001
        self.assertRegex(' '.join(self.errors(grown)), 'capped pair D4225.2-U4242.6 grew')
        for new in (self.entry['capped_pairs'][0]['cap_mm'], self.entry['capped_pairs'][0]['base_mm']):
            held = copy.deepcopy(self.entry)
            held['capped_pairs'][0]['new_mm'] = new
            self.assertEqual(self.errors(held), [])
        self.assertRegex(' '.join(self.errors(dict(self.entry, capped_pairs=[]))), 'no capped pair')

    def test_floorplan_report_raises_the_guard_errors(self):
        errors = []
        F.locality_acceptances(self.placements, errors)
        self.assertEqual(errors, [])
        rows = json.loads(F.ACCEPTANCES.read_text())
        for r in rows['acceptances']:
            if r.get('kind') == 'access_hole_reseat':
                r['access_hole'] = 'EL-ACCESS-NONE'
        original = F.ACCEPTANCES
        tmp = ROOT / '.circuit-cache' / 'test-locality-acceptances.json'
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(json.dumps(rows))
        try:
            F.ACCEPTANCES = tmp
            errors = []
            F.locality_acceptances(self.placements, errors)
        finally:
            F.ACCEPTANCES = original
            tmp.unlink()
        self.assertRegex(' '.join(errors), 'access_hole_reseat D4225: names no EL access hole')

    def test_entry_cites_ds406_is_not_interim_and_sits_in_the_e20_package(self):
        self.assertTrue(self.entry['ruling'].startswith('DS-406'))
        self.assertIn('design authority', self.entry['ruling'])
        self.assertNotIn('coordinator', self.entry['ruling'])
        self.assertNotIn('interim', self.entry['state'].replace('not interim', ''))
        gate_a = (ROOT / 'design/stack/gate-a-open-items.json').read_text()
        self.assertNotIn('D4225', gate_a)
        note = json.loads((ROOT / 'scripts/stack/studies/el_four_layer/e20-desk-note.json').read_text())
        self.assertIn('D4225', [r['ref'] for r in note['locality_acceptances']])
        role = self.entry['pad_1_net_role']
        self.assertEqual(role['pins'], ['D4225.1 (K)', 'Q4209.1 (B)', 'RB4224.2'])
        self.assertIn('Not a high-impedance node and not a timing node', role['role'])


if __name__ == '__main__':
    unittest.main()
