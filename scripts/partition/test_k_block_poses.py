"""MC04-S7: the K poses of the moved function blocks; Addendum 11 T2: the staged S3 blocks."""
import copy
import json
import math
import unittest

from scripts.partition import k_block_poses as kb

# Addendum 11 T2 (DS-344, DS-387 (4)): the S3 move stages 357 parts on K until the T5 re-seat.
S3_STAGED = 357


class Poses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reloc, cls.out = kb.poses()
        # DS-387 (4). Old: every block carries k_poses. New: a block without k_poses is staged. Reason: the S3 blocks
        # take their K poses at the T5 re-seat.
        cls.committed = {b['ic']: b['k_poses'] for b in json.loads(kb.RELOCATION.read_text())['blocks'] if 'k_poses' in b}

    def test_committed_poses_are_fresh(self):
        self.assertEqual(self.committed, self.out)

    def test_every_member_has_a_pose_on_one_face_near_its_ic(self):
        for b in self.reloc['blocks']:
            if b['ic'] not in self.out:
                continue
            poses = self.out[b['ic']]
            self.assertEqual(set(poses), set(b['members']) - set(b.get('staged_members', ())))
            self.assertEqual(len({p['side'] for p in poses.values()}), 1, b['ic'])
            ic = poses[b['ic']]
            far = max(math.hypot(p['x_mm'] - ic['x_mm'], p['y_mm'] - ic['y_mm']) for p in poses.values())
            self.assertLessEqual(far, 16.0, b['ic'])

    def test_staged_list_is_the_relocation_set_until_t5(self):
        """Until T5 the staged list is the S3 set of the relocation file (357 parts); every block without poses is
        an S3 block."""
        s3 = {m for b in self.reloc['blocks'] if b.get('panel_tie') for m in b['members']}
        s3 |= {m for b in self.reloc['blocks'] for m in b.get('staged_members', ())}
        self.assertEqual(kb.staged(self.reloc), sorted(s3))
        self.assertEqual(len(kb.staged(self.reloc)), S3_STAGED)
        self.assertEqual({b['ic'] for b in self.reloc['blocks'] if b['ic'] not in self.out},
                         {b['ic'] for b in self.reloc['blocks'] if b.get('panel_tie')})

    def test_every_relocated_part_has_exactly_one_pose_in_the_pose_chain_after_t5(self):
        """DS-387 (4), DS-404 (3). Old: after T5 the staged list is empty (a synthetic copy of the relocation file with
        panel_tie and staged_members removed). New: after T5 every relocated part has exactly one pose, in the pose
        chain (design/partition/retained-placement/osc-core.json); each staged S3 part is seated by exactly one
        re-seat step, and k_poses is not a pose source for S3 parts. Reason: T5 seats the S3 parts through the pose
        chain (step 05) and leaves the relocation file unchanged, so the staged list still names the 357 parts."""
        chain = json.loads((kb.ROOT / 'design/partition/retained-placement/osc-core.json').read_text())
        members = {m for b in self.reloc['blocks'] for m in b['members']}
        self.assertEqual(members - set(chain['poses']), set())
        staged = set(kb.staged(self.reloc))
        self.assertEqual(set(chain['reseated']['seated_refs']), staged)
        seats = [r for step in chain['reseated']['steps'] for r in step.get('seats', ())]
        self.assertEqual(sorted(seats), sorted(staged))
        k_poses = {r for b in self.reloc['blocks'] for r in b.get('k_poses', {})}
        self.assertEqual(staged & k_poses, set())

    def test_staged_list_is_empty_once_the_relocation_file_drops_the_stages(self):
        after = copy.deepcopy(self.reloc)
        for b in after['blocks']:
            b.pop('panel_tie', None)
            b.pop('staged_members', None)
        self.assertEqual(kb.staged(after), [])

    def test_a_full_board_fails_clearly(self):
        real = kb.nearest
        kb.nearest = lambda grid, masks, target: None
        try:
            with self.assertRaisesRegex(ValueError, 'no room for the IC on K'):
                kb.poses()
        finally:
            kb.nearest = real


if __name__ == '__main__':
    unittest.main()
