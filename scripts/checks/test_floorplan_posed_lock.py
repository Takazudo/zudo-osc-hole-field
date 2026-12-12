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


if __name__ == '__main__':
    unittest.main()
