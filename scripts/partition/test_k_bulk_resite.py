"""DS-377 (1): UNSELECTED-BULK-1 and -3 are re-sited, not cut, to free K sites within 10 mm; the power figures hold."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.partition import k_bulk_resite as kb  # noqa: E402


class KBulkResite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(kb.INPUT.read_text())
        cls.receipt = json.loads(kb.RECEIPT.read_text())

    def test_stored_sites_and_receipt_are_current(self):
        self.assertEqual(kb.main(['--check']), 0)

    def test_sites_keep_size_within_the_limit(self):
        self.assertEqual(self.receipt['stop'], [])
        self.assertEqual([s['id'] for s in self.receipt['sites']], list(kb.RESITE))
        for s in self.receipt['sites']:
            a, b = s['from_rect'], s['to_rect']
            self.assertAlmostEqual(b[2] - b[0], a[2] - a[0])
            self.assertAlmostEqual(b[3] - b[1], a[3] - a[1])
            self.assertTrue(s['within_limit'])
            self.assertLessEqual(s['distance_mm'], kb.LIMIT_MM)

    def test_new_sites_are_free(self):
        board = self.doc['boards']['K']
        gate = json.loads(kb.GATE.read_text())
        for s in self.receipt['sites']:
            obs = kb.obstacles(board, gate, 'B.Cu', {s['id']}, self.doc)
            self.assertTrue(kb.inside_outline(s['to_rect'], board['outline']))
            self.assertEqual([o['by'] for o in obs if kb.overlaps(s['to_rect'], o['rect'])], [], s['id'])

    def test_power_rectangles_follow_and_figures_hold(self):
        board = self.doc['boards']['K']
        rects = {r['id']: r['rect'] for r in board['reserves']}
        slots = board['board_bulk_reserve']
        self.assertEqual([s['rect'] for s in slots], [rects[f'UNSELECTED-BULK-{i}'] for i in (1, 2, 3)])
        self.assertEqual([(s['net'], s['nominal_uF'], s['maximum_height_mm'], s['side']) for s in slots],
                         [('+12V', 4.7, 5, 'B.Cu'), ('-12V', 4.7, 5, 'B.Cu'), ('+5V', 4.7, 5, 'B.Cu')])
        cap = json.loads((ROOT / 'design/partition/partition.json').read_text())['power']['capacitance_uF']
        self.assertEqual(cap['new_reserved_board_bulk'], {'+12V': 23.5, '-12V': 23.5, '+5V': 23.5})
        self.assertEqual(cap['after_reserved_bulk'], {'+12V': 73.4, '-12V': 66.2, '+5V': 48.6})
        self.assertEqual(cap['finite_bulk_reservations']['K'], slots)

    def test_service_apertures_are_report_only_under_flat_link(self):
        # DS-378 (2): no aperture is an obstacle under fh12_flat_link; the receipt lists those a site meets
        self.assertTrue(kb.flat_link())
        self.assertFalse(any(o['by'].startswith('service ') for o in kb.mechanical_boxes(self.doc)))
        self.assertEqual(self.receipt['service_apertures'], 'report-only (fh12_flat_link)')
        for s in self.receipt['sites']:
            met = sorted(a['by'] for a in kb.aperture_boxes() if kb.overlaps(s['to_rect'], a['rect']))
            self.assertEqual(s['service_apertures_met_report_only'], met)

    def test_a_blocked_start_moves_to_the_nearest_free_site(self):
        outline = [[0, 0], [20, 0], [20, 20], [0, 20]]
        obs = [{'by': 'x', 'rect': [4, 4, 10, 8]}]
        d, cy, cx, rect = kb.search([5, 5, 10, 8], outline, obs)
        self.assertFalse(kb.overlaps(rect, obs[0]['rect']))
        self.assertAlmostEqual(d, 3.0)  # down 3 mm clears the obstacle; left 6, up 4 and right 5 are farther


if __name__ == '__main__':
    unittest.main()
