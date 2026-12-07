"""Pose source for existing footprints (DS-346): absent file is a no-op, every malformed row refuses."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.pcbgen.pose_file import (check_pose_orientation, check_pose_refs, check_pose_side, default_path,
                                      load_pose_file)


def write(d, body):
    path = Path(d) / 'p.json'
    path.write_text(json.dumps(body))
    return path


GOOD = {'schema_version': 1, 'board_id': 'osc-jack-right',
        'poses': {'R1': {'x_mm': 10, 'y_mm': 20.5, 'side': 'B.Cu', 'kicad_orientation_deg': 90}}}


class PoseFile(unittest.TestCase):
    def test_absent_default_is_empty_and_explicit_absent_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load_pose_file(Path(d) / 'none.json', 'osc-jack-right'), {})
            with self.assertRaises(FileNotFoundError):
                load_pose_file(Path(d) / 'none.json', 'osc-jack-right', required=True)

    def test_default_path_is_per_board_and_absent_in_the_tree(self):
        self.assertEqual(default_path('osc-core').parts[-2:], ('poses', 'osc-core.json'))
        for board in ('osc-core', 'osc-jack-right', 'osc-jack-left', 'osc-control'):
            self.assertFalse(default_path(board).exists(), 'a tracked pose file changes sync output: ' + board)

    def test_good_row(self):
        with tempfile.TemporaryDirectory() as d:
            rows = load_pose_file(write(d, GOOD), 'osc-jack-right')
        self.assertEqual(rows, {'R1': {'x_mm': 10.0, 'y_mm': 20.5, 'side': 'B.Cu', 'kicad_orientation_deg': 90.0}})

    def test_malformed_rows_refuse(self):
        bad = [
            {**GOOD, 'board_id': 'osc-core'},
            {**GOOD, 'schema_version': 2},
            {**GOOD, 'poses': []},
            {**GOOD, 'poses': {'R1': {'x_mm': 1, 'y_mm': 2, 'side': 'In1.Cu'}}},
            {**GOOD, 'poses': {'R1': {'x_mm': float('nan'), 'y_mm': 2, 'side': 'F.Cu'}}},
            {**GOOD, 'poses': {'R1': {'x_mm': True, 'y_mm': 2, 'side': 'F.Cu'}}},
            {**GOOD, 'poses': {'R1': {'x_mm': 1, 'y_mm': 2, 'side': 'F.Cu', 'locked': True}}},
        ]
        for body in bad:
            with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError, msg=json.dumps(body, default=str)):
                load_pose_file(write(d, body), 'osc-jack-right')

    def test_refs_must_be_netlisted_free_and_existing(self):
        rows = {'R1': GOOD['poses']['R1']}
        check_pose_refs(rows, {'R1'}, set(), {'R1'})
        for comps, fixed, existing in (({'R2'}, set(), {'R1'}), ({'R1'}, {'R1'}, {'R1'}), ({'R1'}, set(), set())):
            with self.assertRaises(ValueError):
                check_pose_refs(rows, comps, fixed, existing)

    def test_side_must_agree_with_source_side(self):
        check_pose_side('R1', {'side': 'B.Cu'}, None)
        check_pose_side('R1', {'side': 'B.Cu'}, 'B.Cu')
        with self.assertRaises(ValueError):
            check_pose_side('R1', {'side': 'B.Cu'}, 'F.Cu')


class ReviewFindings(unittest.TestCase):
    """Code review of step 5a: findings 3 and 4."""

    def test_default_file_skips_refs_not_yet_on_the_board(self):
        rows = {'R1': GOOD['poses']['R1'], 'R2': GOOD['poses']['R1']}
        kept = check_pose_refs(rows, {'R1', 'R2'}, set(), {'R1'}, strict=False)
        self.assertEqual(set(kept), {'R1'})
        with self.assertRaises(ValueError):
            check_pose_refs(rows, {'R1', 'R2'}, set(), {'R1'}, strict=True)
        for comps, fixed in (({'R1'}, set()), ({'R1', 'R2'}, {'R2'})):
            with self.assertRaises(ValueError):
                check_pose_refs(rows, comps, fixed, {'R1', 'R2'}, strict=False)

    def test_pose_orientation_must_agree_with_a_set_source_orientation(self):
        check_pose_orientation('R1', {'kicad_orientation_deg': 90.0}, None)
        check_pose_orientation('R1', {'kicad_orientation_deg': None}, 180.0)
        check_pose_orientation('R1', {'kicad_orientation_deg': 450.0}, 90.0)
        check_pose_orientation('R1', {'kicad_orientation_deg': -90.0}, 270.0)
        with self.assertRaises(ValueError):
            check_pose_orientation('R1', {'kicad_orientation_deg': 90.0}, 0.0)


if __name__ == '__main__':
    unittest.main()
