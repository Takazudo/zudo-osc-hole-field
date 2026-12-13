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
# A11 T5 (DS-401 (4), DS-403): the posed parts whose step 05 pose face differs from their locked floorplan row, 276
# on K (re-seated parts and seated S3 parts) and one on JR
T5_FACE_CHANGES = (
    'C1116', 'C1118', 'C128', 'C129', 'C1519', 'C1520', 'C205', 'C2125', 'C2126', 'C2131', 'C2132', 'C2331', 'C2332',
    'C242', 'C243', 'C4230', 'C4257', 'C4301', 'C4372', 'C4373', 'C4435', 'C4572', 'C4573', 'C4574', 'C4575',
    'C4619', 'C4620', 'C4672', 'C4673', 'C4676', 'C4677', 'C5213', 'C5216', 'C5222', 'C5223', 'C5240', 'C5241',
    'C8320', 'C8321', 'C8322', 'C8323', 'C8328', 'C8329', 'C8330', 'C8331', 'C8350', 'C8351', 'C8416', 'C8417',
    'C8422', 'C8423', 'C8428', 'C8429', 'C8444', 'C8445', 'C8446', 'C8447', 'C8450', 'C8451', 'D2106', 'D2116',
    'D4301', 'D4418', 'D4434', 'D4501', 'D4503', 'D4507', 'D4509', 'D4510', 'D4512', 'D4514', 'D4515', 'D4518',
    'D4520', 'D4601', 'D4602', 'D4607', 'D4608', 'D4610', 'D4612', 'D4617', 'D4620', 'D5201', 'D5214', 'D5216',
    'D5222', 'D8310', 'D8312', 'D8316', 'D8319', 'D8320', 'D8322', 'D8408', 'D8412', 'D8414', 'D8415', 'D8417',
    'D8419', 'D8421', 'D8422', 'D8425', 'D8427', 'D8428', 'D8430', 'D8431', 'D8434', 'D8435', 'Q4103', 'Q4503',
    'R1137', 'R1195', 'R1196', 'R1255', 'R1263', 'R1448', 'R2164', 'R2169', 'R2184', 'R2202', 'R2237', 'R2249',
    'R2253', 'R2256', 'R2257', 'R2270', 'R4163', 'R4164', 'R4165', 'R4176', 'R4194', 'R4295', 'R4297', 'R4299',
    'R4305', 'R4307', 'R4308', 'R4310', 'R4312', 'R4316', 'R4461', 'R4505', 'R4507', 'R4508', 'R4509', 'R4511',
    'R4513', 'R4565', 'R4598', 'R4605', 'R4606', 'R4607', 'R4608', 'R4610', 'R4611', 'R4613', 'R4615', 'R4616',
    'R4620', 'R4621', 'R4684', 'R5145', 'R5205', 'R5207', 'R5209', 'R5210', 'R5211', 'R5212', 'R5213', 'R5215',
    'R5271', 'R5275', 'R7304', 'R7324', 'R7503', 'R8150', 'R8152', 'R8158', 'R8306', 'R8308', 'R8326', 'R8335',
    'R8336', 'R8337', 'R8352', 'R8382', 'R8383', 'R8389', 'R8390', 'R8391', 'R8407', 'R8408', 'R8417', 'R8418',
    'R8425', 'R8426', 'R8428', 'R8436', 'R8452', 'R8453', 'R8481', 'R8482', 'R8487', 'R8489', 'RB1111', 'RB1113',
    'RB1114', 'RB1115', 'RB1117', 'RB1321', 'RB1518', 'RB1532', 'RB4128', 'RB4130', 'RB4305', 'RB4307', 'RB4309',
    'RB4310', 'RB4311', 'RB4312', 'RB4505', 'RB4507', 'RB4508', 'RB4509', 'RB4511', 'RB4514', 'RB4515', 'RB4604',
    'RB4605', 'RB4607', 'RB4608', 'RB4611', 'RB4612', 'RB4613', 'RB4614', 'RB4615', 'RB4631', 'RV2207', 'RV2308',
    'RV4404', 'RV5105', 'RVO1406', 'U116', 'U1421', 'U2101', 'U2106', 'U2109', 'U2113', 'U213', 'U2309', 'U4205',
    'U4217', 'U4225', 'U4230', 'U4327', 'U4329', 'U4346', 'U4418', 'U4546', 'U4547', 'U4604', 'U4616', 'U4625',
    'U4646', 'U4648', 'U5203', 'U5212', 'U8304', 'U8305', 'U8315', 'U8316', 'U8319', 'U8402', 'U8405', 'U8414',
    'U8415', 'U8417', 'U8419',
)
# A11 T5 (DS-404 (1), (2)): the step 06 face changes: the U2115 bypass capacitors on the face opposite the IC (K) and
# D4415 on F.Cu (JR)
DS404_FACE_CHANGES = ('C2143', 'C2144', 'D4415')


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

    def test_lock_states_its_scope_and_land_baseline(self):
        # DS-404 (3): the lock is the floorplan's posed-part lock, not design/grid/placements.lock.json
        doc = json.loads((ROOT / 'design/partition/floorplan-posed-lock.json').read_text())
        self.assertIn('not design/grid/placements.lock.json', doc['scope'])
        self.assertEqual(doc['land_change_baseline']['commit'], '0c1a20381afa')
        self.assertEqual(set(doc['land_change_baseline']), {'commit', 'old', 'new', 'reason'})

    def test_a_land_change_leaves_every_posed_side_unchanged(self):
        # The lock holds the floorplan rows of the commit it records; the tracked source carries the T4 post lands.
        # Expectation change (A11 T5, DS-401 (4)): old, the land comparison used the lock's own commit; new, it uses
        # 0c1a20381afa, the commit the T4 lock recorded before the post lands. Reason: T5 rewrote the lock at 1d9e05c8
        # to add the 357 seated S3 rows, and that commit already carries the T4 lands; the old rows and their order
        # are unchanged, so the land change is still measured against the rows the T4 lock first held.
        import partition35_floorplan as fp
        commit = '0c1a20381afa'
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

    def test_the_face_changes_are_the_eight_of_steps_02_04_and_those_of_steps_05_06(self):
        # step 02 (L07 re-seat): six posed parts B -> F; step 04 (SLV-R1 hole, DS-395 (1)): R8105 and R8106 F -> B, their
        # nearer passing face in M5A. Expectation change (A11 T5): old, exactly these eight; new, these eight plus the
        # 277 of T5_FACE_CHANGES. Reason: step 05 (DS-401 (4), DS-403) re-seats K and JR parts on either face and seats
        # the staged S3 parts, whose floorplan rows were planned without the board poses; the floorplan rows and the
        # lock keep their planned face (DS-395 (2)). Expectation change (DS-404): old, the eight plus the 277; new, also
        # the three of DS404_FACE_CHANGES (288 in all). Reason: step 06 poses C2143 and C2144 on F.Cu, opposite U2115,
        # and D4415 on F.Cu; their floorplan rows are planned on B.Cu.
        self.assertEqual(sorted(fpl.face_changes(ROOT)),
                         sorted(['DH117', 'R3201', 'R3206', 'R3208', 'R8105', 'R8106', 'RB1406', 'RB1408', *T5_FACE_CHANGES,
                                 *DS404_FACE_CHANGES]))
        self.assertEqual(len(fpl.face_changes(ROOT)), 288)
        self.assertEqual(len(T5_FACE_CHANGES), 277)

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
