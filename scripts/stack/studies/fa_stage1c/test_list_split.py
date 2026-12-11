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


def model(parts, panel=(), holes=()):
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
    for key, ref, rect in holes:
        for face in 'FB':
            m.forb[(key, face)].add(rect, ('rect', rect, 'hole ' + ref))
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


    def test_a_hole_is_tested(self):
        m = model([], holes=[('K', 'MH_K-SUP-9', [7, 19, 9, 21])])
        hits = ls.physical(LINK, m, {'MH_K-SUP-9'}, latch=None)
        self.assertEqual(sorted((h['face'], h['meets'], h['by']) for h in hits),
                         [('B', 'slot', 'hole'), ('F', 'slot', 'hole')])

    def test_a_k_front_slot_case(self):
        m = model([('K', 'F', 'C7', [1, 21, 3, 23])])
        hits = ls.physical(LINK, m, {'C7'}, latch=None)
        self.assertEqual([(h['face'], h['meets'], h['overlap_mm']) for h in hits], [('F', 'slot', [1, 1])])


class RealModel(unittest.TestCase):
    def test_main_builds_the_gate_model_with_the_real_growth(self):
        # the physical test must run on lg.cached_model over the repository inputs, whose obstacle model carries the
        # growth of design/stack/geometry/parameters.json (0.35 mm courtyards, 0.3 mm pads and holes)
        import json
        want = json.loads((ls.ROOT / 'design/stack/geometry/parameters.json').read_text())['obstacle_model']
        seen = {}

        class Stop(Exception):
            pass

        def capture(inp, sites, flags):
            seen['obstacle_model'] = inp['ci']['parameters']['obstacle_model']
            raise Stop
        with mock.patch.object(ls.lg, 'cached_model', side_effect=capture):
            with self.assertRaises(Stop):
                ls.main(['/nonexistent/out.json'])
        got = seen['obstacle_model']
        for k in ('own_face_courtyard_growth_mm', 'opposite_face_through_hole_pad_growth_mm', 'hole_growth_mm'):
            self.assertEqual(got[k], want[k])
        self.assertEqual((got['own_face_courtyard_growth_mm'], got['opposite_face_through_hole_pad_growth_mm'],
                          got['hole_growth_mm']), (0.35, 0.3, 0.3))
        self.assertTrue(issubclass(ls.lg.GateModel, ls.links.Model))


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
