"""Addendum 11 T2 (DS-387 (3)): the relocated references are withdrawn from the retained placement, nothing else."""
import json
import unittest

from scripts.pcbgen import retained_placement as rp
from scripts.pcbgen import retained_reseat as rs
from scripts.pcbgen import retained_withdraw as rw

# DS-344: the S3 move takes 357 parts from JR to K.
JR_WITHDRAWN = 357


class Withdraw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reloc = json.loads(rw.RELOCATION.read_text())
        # DS-391 (2), DS-393. Old: the tracked JR file. New: the tracked JR file before the recorded re-seat steps
        # (retained_reseat.unseat). Reason: the T4 post-land step moves four JR posts after the withdrawal; the
        # withdrawal itself is unchanged.
        cls.jr = rs.unseat(json.loads((rw.ROOT / 'design/partition/retained-placement/osc-jack-right.json').read_text()))

    def test_files_are_fresh(self):
        for path, text in rw.plan().items():
            self.assertEqual(path.read_text(), text, path.name)

    def test_357_removed_from_jr_and_remaining_poses_byte_equal(self):
        w = self.jr['withdrawn']
        self.assertEqual(w['count'], JR_WITHDRAWN)
        self.assertEqual(len(w['poses']), JR_WITHDRAWN)
        moved = rw.moved_off(self.reloc)['JR']
        self.assertLessEqual(set(w['poses']), moved)
        self.assertEqual(set(self.jr['poses']) & moved, set())
        self.assertEqual(w['refs_sha256'], rw.refs_sha256(w['poses']))
        # the remaining poses with the withdrawn ones are the pre-withdrawal (v8 origin) poses, byte for byte
        self.assertEqual(rw.canonical({**self.jr['poses'], **w['poses']}), w['poses_sha256_before'])
        self.assertEqual(rw.canonical(self.jr['poses']), w['poses_sha256_after'])
        self.assertEqual(len(self.jr['poses']) + JR_WITHDRAWN, 861)

    def test_withdrawn_refs_are_the_staged_s3_set(self):
        staged = {m for b in self.reloc['blocks'] if b.get('panel_tie') for m in b['members']}
        staged |= {m for b in self.reloc['blocks'] for m in b.get('staged_members', ())}
        self.assertEqual(set(self.jr['withdrawn']['poses']), staged)

    def test_source_provenance_is_kept_and_the_file_still_loads(self):
        self.assertTrue(self.jr['source']['path'].startswith('eight-layer/boards/v8r2-osc-jack-right/'))
        self.assertEqual(len(rp.load('osc-jack-right')), len(self.jr['poses']))

    def test_check_refs_stays_strict(self):
        poses = {**self.jr['poses'], **self.jr['withdrawn']['poses']}
        with self.assertRaisesRegex(ValueError, 'not in the board netlist'):
            rp.check_refs(poses, set(self.jr['poses']), set())

    def test_withdraw_is_idempotent_and_touches_nothing_else(self):
        self.assertEqual(rw.withdraw(self.jr, rw.moved_off(self.reloc)['JR']), self.jr)
        doc = {'schema_version': 1, 'poses': {'A': {'x_mm': 1}, 'B': {'x_mm': 2}}}
        out = rw.withdraw(doc, {'B', 'Z'})
        self.assertEqual(out['poses'], {'A': {'x_mm': 1}})
        self.assertEqual(out['withdrawn']['poses'], {'B': {'x_mm': 2}})
        self.assertEqual(rw.withdraw(doc, {'Z'}), doc)


if __name__ == '__main__':
    unittest.main()
