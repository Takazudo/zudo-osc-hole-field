#!/usr/bin/env python3
"""DS-378 (1), re-review of list_split: the physical test uses the gate's obstacle model, tests the latch band, and a
lock-placed physical case is a STOP. Fixtures only; no board is read."""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import list_split as ls  # noqa: E402

sg = ls.sg

GEO = {'front_connector': [0, 0, 10, 4], 'front_tail': [2, 4, 8, 20], 'slot': [2, 20, 8, 22],
       'K_connector': [0, 30, 10, 34], 'K_tail': [2, 22, 8, 30]}
LINK = {'id': 'X-K-X-L01', 'placed': True, 'front_board': 'P', 'geometry': GEO,
        'displaced': {'front B': ['R1']}, 'under_tails': {'front tail': [], 'K tail': []}}


def model(parts, panel=()):
    """parts: (board, face, ref, rect) as the gate model holds them (already grown)."""
    m = types.SimpleNamespace(disp={}, forb={}, lib={})
    for key in ('P', 'K'):
        for face in 'FB':
            m.disp[(key, face)] = sg.RectIndex()
            m.forb[(key, face)] = sg.RectIndex()
    for key, face, ref, rect in parts:
        m.disp[(key, face)].add(rect, (ref, 'courtyard'))
        m.lib[ref] = 'R0805'
    for key, face, ref, rect in panel:
        m.forb[(key, face)].add(rect, ('rect', rect, 'panel hardware ' + ref))
    return m


class Physical(unittest.TestCase):
    def test_a_known_overlap_is_physical(self):
        m = model([('P', 'B', 'R2', [9, 3, 12, 6])])
        hits = ls.physical(LINK, m, {'R2'}, latch=None)
        self.assertEqual([(h['part'], h['meets'], h['overlap_mm']) for h in hits],
                         [('R2', 'front connector field', [1, 1])])

    def test_the_latch_band_is_tested_and_exempt_packages_are_not(self):
        m = model([('K', 'B', 'U9', [11, 31, 13, 33]), ('K', 'B', 'R9', [11, 31, 13, 33])])
        m.lib['R9'] = 'R0603'
        hits = ls.physical(LINK, m, {'U9', 'R9'}, latch=2.0)
        self.assertEqual([(h['part'], h['meets']) for h in hits], [('U9', 'K latch band')])


class Classify(unittest.TestCase):
    def run_classify(self, m, recomputed, locked=None, listed=()):
        ctx = types.SimpleNamespace(latch=None, model=m)
        with mock.patch.object(ls.lg, 'displaced', return_value=recomputed), \
                mock.patch.object(ls.links, 'under_tails', return_value={'front tail': [], 'K tail': []}):
            return ls.classify({'links': [LINK]}, m, ctx, locked or {}, set(listed))

    def test_a_pure_rename_is_a_name_difference(self):
        m = model([('P', 'B', 'R1-NEW', [40, 40, 42, 42])])
        errors, names, rows, stop = self.run_classify(m, {'front B': ['R1-NEW']})
        self.assertEqual(errors, {'displaced': 1, 'under_tails': 0})
        self.assertEqual((len(rows), stop), (0, []))
        self.assertEqual(sorted(d['part'] for d in names[0]['differences']), ['R1', 'R1-NEW'])

    def test_a_lock_placed_physical_case_is_a_stop(self):
        m = model([], panel=[('P', 'B', 'J101', [9, 3, 12, 6])])
        errors, names, rows, stop = self.run_classify(m, {'front B': ['J101']}, locked={'J101': 'jack (P)'})
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(stop), 1)
        self.assertIn('J101', stop[0])

    def test_a_listed_open_finding_is_no_stop(self):
        m = model([], panel=[('P', 'B', 'J101', [9, 3, 12, 6])])
        _, _, rows, stop = self.run_classify(m, {'front B': ['J101']}, locked={'J101': 'jack (P)'},
                                             listed=[('X-K-X-L01', 'J101')])
        self.assertEqual((len(rows), stop), (1, []))


if __name__ == '__main__':
    unittest.main()
