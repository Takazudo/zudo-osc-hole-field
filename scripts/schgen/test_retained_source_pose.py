"""DS-384: on the O and EL boards a flat-link or joint part carries its retained pose as its netlist source pose."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.schgen import project_boards as pb  # noqa: E402
from scripts.pcbgen.netlist import read_netlist  # noqa: E402


def base_style(c):
    return {'symbol': 's', 'footprint': 'f', 'value': 'v', 'in_bom': True, 'on_board': True,
            'attributes': {'BoardSide': c['side']}}


class RetainedSourcePose(unittest.TestCase):
    def test_other_boards_keep_the_style(self):
        for board_id in ('osc-core', 'osc-jack-left', 'osc-jack-right', 'osc-control'):
            self.assertIs(pb.with_retained_pose(base_style, board_id), base_style)

    def test_tracked_netlists_carry_the_retained_pose(self):
        for board_id in pb.SOURCE_POSE_BOARDS:
            poses = json.loads((ROOT / 'design/partition/retained-placement' / f'{board_id}.json').read_text())['poses']
            components, _ = read_netlist(ROOT / 'schematic/boards' / f'{board_id}.net')
            linked = {c.ref: dict(c.fields) for c in components if dict(c.fields).get('LinkId') or dict(c.fields).get('JointSite')}
            self.assertEqual(sorted(linked), sorted(poses), board_id)
            for ref, pose in poses.items():
                fields = linked[ref]
                self.assertEqual(fields['BoardSide'], pose['side'], ref)
                self.assertEqual(float(fields['KiCadOrientationDeg']), pose['kicad_orientation_deg'], ref)
                self.assertEqual(tuple(map(float, fields['FootprintOriginMm'].split(','))), (pose['x_mm'], pose['y_mm']), ref)
                self.assertNotIn('BoardRegion', fields, ref)

    def test_style_adds_exact_pose_and_rejects_a_face_conflict(self):
        pose = {'x_mm': 218.5125, 'y_mm': 172.0, 'side': 'B.Cu', 'kicad_orientation_deg': 180.0}
        with patch('scripts.pcbgen.retained_placement.load', return_value={'J1': pose}):
            style = pb.with_retained_pose(base_style, 'osc-octave-1')
            attrs = style({'pcb_reference': 'J1', 'side': 'B.Cu'})['attributes']
            self.assertEqual((attrs['FootprintOriginMm'], attrs['KiCadOrientationDeg']), ('218.5125,172', '180'))
            self.assertEqual(style({'pcb_reference': 'J2', 'side': 'B.Cu'})['attributes'], {'BoardSide': 'B.Cu'})
            with self.assertRaisesRegex(ValueError, 'retained face B.Cu differs'):
                style({'pcb_reference': 'J1', 'side': 'F.Cu'})


if __name__ == '__main__':
    unittest.main()
