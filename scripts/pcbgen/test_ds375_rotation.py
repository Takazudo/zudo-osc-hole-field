"""DS-375: lock-exceptions.json is the single source of the DS-355 rotation of SW201 and SW401, without KiCad."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import lock_exceptions as le  # noqa: E402
from scripts.pcbgen.definition import load_definition, load_lock, selected_hardware  # noqa: E402
from scripts.pcbgen.netlist import read_netlist  # noqa: E402
from scripts.pcbgen.pose import source_pose  # noqa: E402

LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'
P_TARGET = Path('/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-control/osc-control.kicad_pcb')


class Ds375Rotation(unittest.TestCase):
    def setUp(self):
        self.lock = load_lock(le.LOCK)
        self.definition = load_definition(ROOT / 'design/boards/osc-control.json')
        comps, _ = read_netlist(ROOT / self.definition.netlist)
        self.fields = {c.ref: dict(c.fields) for c in comps}

    def write(self, tmp, edit):
        data = json.loads(le.PATH.read_text())
        edit(data)
        path = Path(tmp) / 'lock-exceptions.json'
        path.write_text(json.dumps(data))
        return path

    def test_list_holds_exactly_the_two_ds355_rotation_rows(self):
        self.assertEqual(hashlib.sha256(le.LOCK.read_bytes()).hexdigest(), LOCK_SHA)
        rows = [e for e in le.load() if e['field'] == 'rot_deg']
        self.assertEqual(sorted((e['ref'], e['lock_value'], e['value'], e['decision']) for e in rows),
                         [('SW201', 180, 0, 'DS-355'), ('SW401', 180, 0, 'DS-355')])

    def test_netlist_carries_the_listed_value_and_sync_accepts_it(self):
        hw = {p['ref']: p for p in selected_hardware(self.definition, self.lock)}
        for ref in ('SW201', 'SW401'):
            self.assertEqual(self.fields[ref]['KiCadOrientationDeg'], '0')
            self.assertEqual(source_pose(self.fields[ref], hw[ref]['rot_deg']).orientation, 0.0)

    def test_values_equal_the_p_target(self):
        if not P_TARGET.exists():
            self.skipTest('durable P target not mounted')
        from scripts.pcbgen.extract_retained_placement import read_poses
        poses = read_poses(P_TARGET)
        for e in le.load():
            if e['field'] == 'rot_deg':
                self.assertEqual(poses[e['ref']]['kicad_orientation_deg'] % 360, e['value'])

    def test_any_other_reference_fails(self):
        other = next(p for p in self.lock.values() if p['ref'] == 'RV1001')
        row = {'ref': 'RV1001', 'uid': other['uid'], 'board_id': 'osc-control', 'field': 'rot_deg',
               'lock_value': other['rot_deg'], 'value': (other['rot_deg'] + 180) % 360, 'decision': 'DS-355',
               'reason': 'test'}
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, lambda d: d['exceptions'].append(row))
            with self.assertRaises(ValueError):
                selected_hardware(self.definition, self.lock, path)

    def test_removing_a_row_makes_the_p_sync_fail(self):
        for ref in ('SW201', 'SW401'):
            with tempfile.TemporaryDirectory() as tmp:
                path = self.write(tmp, lambda d: d.__setitem__('exceptions', [
                    e for e in d['exceptions'] if not (e['ref'] == ref and e['field'] == 'rot_deg')]))
                hw = {p['ref']: p for p in selected_hardware(self.definition, self.lock, path)}
                self.assertEqual(hw[ref]['rot_deg'], 180)
                with self.assertRaisesRegex(ValueError, 'conflicts with lockfile rotation'):
                    source_pose(self.fields[ref], hw[ref]['rot_deg'])


if __name__ == '__main__':
    unittest.main()
