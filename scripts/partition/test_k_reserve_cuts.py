"""DS-376 (1): the K reserve cuts are current, cover the 16 K-side links, and never remove more than half a reserve."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.partition import k_reserve_cuts as krc  # noqa: E402


class KReserveCuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(krc.INPUT.read_text())
        cls.gate = json.loads(krc.GATE.read_text())
        cls.reserves, cls.receipt = krc.compute(cls.doc, cls.gate)

    def test_stored_cuts_and_receipt_are_current(self):
        self.assertEqual(krc.main(['--check']), 0)

    def test_fifteen_links_and_the_collar(self):
        links = {l for row in self.receipt['reserves'] for l in row['links']}
        # DS-377 (1). Old value: 16 links. New value: 15. Reason: UNSELECTED-BULK-1 and -3 are re-sited clear of
        # P-K-P-L14.01.01.02 and P-K-P-L14.01.02.01; L14.01.01.02 still cuts BULK-2, L14.01.02.01 no reserve.
        self.assertEqual(len(links), 15)
        self.assertIn('COLLAR-K-SUP-8', {c for row in self.receipt['reserves'] for c in row['collars']})

    def test_no_reserve_loses_more_than_half(self):
        for row in self.receipt['reserves']:
            with self.subTest(row['id']):
                if row['status'] == 'cut':
                    self.assertLessEqual(row['lost_mm2'], row['area_mm2'] / 2)
                # DS-377 (1). Old: every non-cut status was a STOP with lost > half. New: a 'clear' status (no field
                # overlaps the reserve) has lost 0 and is not stopped. Reason: BULK-1/3 are re-sited, not cut.
                elif row['status'].startswith('clear'):
                    self.assertEqual(row['lost_mm2'], 0)
                    self.assertNotIn(row['id'], self.receipt['stop'])
                else:
                    self.assertGreater(row['lost_mm2'], row['area_mm2'] / 2)
                    self.assertIn(row['id'], self.receipt['stop'])

    def test_stopped_reserves_carry_no_cuts(self):
        stored = {r['id']: r for r in self.doc['boards']['K']['reserves']}
        # DS-377 (1). Old value: stop lists UNSELECTED-BULK-1 and -3. New value: no stop, both clear. Reason: they are
        # re-sited (scripts/partition/k_bulk_resite.py), not cut.
        self.assertEqual(self.receipt['stop'], [])
        for rid in ('UNSELECTED-BULK-1', 'UNSELECTED-BULK-3'):
            self.assertNotIn('cuts', stored[rid])
            self.assertEqual(next(r for r in self.receipt['reserves'] if r['id'] == rid)['lost_mm2'], 0)
        for rid in self.reserves:
            self.assertEqual(stored[rid]['cuts'], self.reserves[rid])

    def test_half_rule_refuses_a_large_cut(self):
        doc = {'boards': {'K': {'supports_mm': [], 'reserves': [{'id': 'UNSELECTED-BULK-2', 'rect': [0, 0, 4, 1]}]}}}
        gate = {'links': [{'id': 'X', 'placed': True, 'geometry': {'slot': [0, -1, 2.5, 2]}}]}
        reserves, receipt = krc.compute(doc, gate)
        self.assertEqual((reserves, receipt['stop']), ({}, ['UNSELECTED-BULK-2']))
        gate['links'][0]['geometry']['slot'] = [0, -1, 1.5, 2]
        reserves, receipt = krc.compute(doc, gate)
        self.assertEqual((list(reserves), receipt['stop']), (['UNSELECTED-BULK-2'], []))

    def test_definition_pieces_avoid_every_cut(self):
        defn = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
        ids = {k['id'] for k in defn['keepouts']}
        self.assertFalse(ids & set(self.reserves))
        pieces = [k for k in defn['keepouts'] if k['id'].startswith(tuple(self.reserves))]
        self.assertTrue(pieces)
        cuts = [c['rect'] for rid in self.reserves for c in self.reserves[rid]]
        for k in pieces:
            xs, ys = [p[0] for p in k['polygon']], [p[1] for p in k['polygon']]
            r = [min(xs), min(ys), max(xs), max(ys)]
            self.assertEqual(len(k['polygon']), 4)
            for c in cuts:
                self.assertFalse(krc.overlaps(r, c), (k['id'], c))


if __name__ == '__main__':
    unittest.main()
