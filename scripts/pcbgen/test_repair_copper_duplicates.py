import unittest
from scripts.pcbgen.copper_identity import copper_objects,duplicate_groups
from scripts.pcbgen.repair_copper_duplicates import repair,repaired_uuid
from scripts.pcbgen.test_copper_identity import U,board,seg,via


class RepairCopperDuplicatesTests(unittest.TestCase):
    def test_exact_copy_is_removed_and_nothing_else_changes(self):
        text=board(seg(U[0]),seg(U[1],x=5),seg(U[0]))
        report,out=repair(text)
        self.assertEqual(out,board(seg(U[0]),seg(U[1],x=5)))
        self.assertEqual([c['action'].split(':')[0] for c in report['cases']],['removed'])

    def test_uuid_only_share_keeps_copper_and_gets_a_derived_uuid(self):
        text=board(seg(U[0]),via(U[2]),seg(U[0],x=2),via(U[2],x=4))
        report,out=repair(text)
        self.assertEqual(out,board(seg(U[0]),via(U[2]),seg(repaired_uuid(U[0],1),x=2),via(repaired_uuid(U[2],1),x=4)))
        self.assertEqual(len(copper_objects(out)),4);self.assertEqual(duplicate_groups(copper_objects(out)),[])
        self.assertEqual(sorted(c['new_uuid'] for c in report['cases']),sorted([repaired_uuid(U[0],1),repaired_uuid(U[2],1)]))

    def test_differing_layer_or_net_or_width_is_not_an_exact_copy(self):
        for other in (seg(U[0],layer='B.Cu'),seg(U[0],net='B'),seg(U[0],width=0.3)):
            with self.subTest(other=other):
                report,out=repair(board(seg(U[0]),other))
                self.assertEqual(report['cases'][0]['action'].split(':')[0],'re-identified')
                self.assertEqual(len(copper_objects(out)),2)

    def test_mixed_group_removes_the_copy_and_renames_by_file_ordinal(self):
        report,out=repair(board(seg(U[0]),seg(U[0],x=2),seg(U[0]),seg(U[0],x=2)))
        self.assertEqual(out,board(seg(U[0]),seg(repaired_uuid(U[0],1),x=2)))
        self.assertEqual([c['action'].split(':')[0] for c in report['cases']],['re-identified','removed','removed'])

    def test_idempotent_and_unique_board_untouched(self):
        clean=board(seg(U[0]),seg(U[1],x=2),via(U[2]))
        self.assertEqual(repair(clean)[1],clean)
        once=repair(board(seg(U[0]),seg(U[0],x=2),seg(U[0])))[1]
        report,twice=repair(once)
        self.assertEqual(twice,once);self.assertEqual(report['cases'],[])

    def test_foreign_reference_refuses(self):
        text=board(seg(U[0]),seg(U[0],x=2))[:-2]+f'\t(group "g" (uuid "{U[8]}") (members "{U[0]}"))\n)\n'
        with self.assertRaises(ValueError):repair(text)


if __name__=='__main__':unittest.main()
