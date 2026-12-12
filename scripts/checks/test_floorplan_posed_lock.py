"""Addendum 11 T4 (DS-393 (1)): a part with a retained pose keeps its floorplan side when the load lands change."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts/checks'))
from scripts.checks import floorplan_posed_lock as fpl  # noqa: E402

SOURCE = 'design/partition/partition-input.json'


def power_reservations(text):
    """Sorted (id, rect) of every POWER-* reservation in a partition-input.json text, one per occurrence."""
    out = []

    def walk(node):
        if isinstance(node, dict):
            if str(node.get('id', '')).startswith('POWER-') and isinstance(node.get('rect'), list):
                out.append((node['id'], tuple(node['rect'])))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(text))
    return sorted(out)


class PosedLock(unittest.TestCase):
    def test_lock_covers_the_posed_parts(self):
        lock = fpl.load(ROOT)
        posed = fpl.posed_refs(ROOT)
        self.assertEqual({row['board'] for row in lock.values()}, set(fpl.BOARDS))
        for ref, row in lock.items():
            self.assertIn(ref, posed[row['board']])

    def test_a_land_change_leaves_every_posed_side_unchanged(self):
        # The lock holds the floorplan rows of the commit it records; the tracked source carries the T4 post lands.
        import partition35_floorplan as fp
        commit = json.loads(fpl.LOCK.read_text())['source']['commit']
        before = subprocess.run(['git', 'show', f'{commit}:{SOURCE}'], cwd=ROOT, check=True, capture_output=True,
                                text=True).stdout
        self.assertNotEqual(power_reservations(before), power_reservations((ROOT / SOURCE).read_text()),
                            'the source must carry a land change against the lock commit')
        report = fp.build()
        lock = fpl.load(ROOT)
        rows = {row['ref']: row for row in report['placements']}
        changed_side = sorted(ref for ref, row in lock.items() if rows[ref]['side'] != row['side'])
        changed_row = sorted(ref for ref, row in lock.items() if rows[ref] != row)
        self.assertEqual(changed_side, [])
        self.assertEqual(changed_row, [])
        self.assertEqual(report['posed_lock']['overridden_after_passes'], [])
        # P has no part without a pose, so no P row changes at all.
        self.assertEqual([r for r in report['placements'] if r['board'] == 'P' and r['ref'] not in lock and not r.get('fixed')], [])


class ReseatFaces(unittest.TestCase):
    """DS-395 (2): a re-seat step that changes a part's face writes that face into partition.json (Tier A,
    assignment.components[].side); the floorplan lock file is not edited."""

    def test_every_reseated_part_has_its_pose_face_as_side(self):
        side = {(c['board'], c['ref']): c['side'] for c in json.loads((ROOT / 'design/partition/partition.json').read_text())['assignment']['components']}
        checked = 0
        for key, bid in fpl.BOARDS.items():
            data = json.loads((ROOT / 'design/partition/retained-placement' / f'{bid}.json').read_text())
            for step in (data.get('reseated') or {}).get('steps', []):
                for ref in step['refs']:
                    if (key, ref) in side:
                        checked += 1
                        self.assertEqual(side[(key, ref)], data['poses'][ref]['side'], (key, ref, step['file']))
        self.assertGreater(checked, 0)

    def test_the_face_changes_are_the_six_of_step_02_and_two_of_step_04(self):
        # step 02 (L07 re-seat): six posed parts B -> F; step 04 (SLV-R1 hole, DS-395 (1)): R8105 and R8106 F -> B, their
        # nearer passing face in M5A. No other re-seated part changes face.
        self.assertEqual(sorted(fpl.face_changes(ROOT)),
                         ['DH117', 'R3201', 'R3206', 'R3208', 'R8105', 'R8106', 'RB1406', 'RB1408'])

    def test_lock_file_keeps_the_old_face_of_each_change(self):
        rows = json.loads((ROOT / 'design/partition/floorplan-posed-lock.json').read_text())['rows']
        changes = fpl.face_changes(ROOT)
        self.assertEqual({r: rows[r]['side'] for r in changes}, {r: ('F.Cu' if side == 'B.Cu' else 'B.Cu') for r, (_, side) in changes.items()})

    def test_a_face_outside_assembly_sides_stops(self):
        from unittest import mock
        real = json.loads((ROOT / SOURCE).read_text())
        real['boards']['JL']['assembly_sides'] = ['B.Cu']
        orig = Path.read_text
        def fake(self, *a, **k):
            if self.name == 'partition-input.json':
                return json.dumps(real)
            return orig(self, *a, **k)
        with mock.patch.object(Path, 'read_text', fake):
            with self.assertRaises(ValueError):
                fpl.face_changes(ROOT)


if __name__ == '__main__':
    unittest.main()
