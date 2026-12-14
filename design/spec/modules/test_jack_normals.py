"""Addendum 11 T2 (DS-356, DS-357): TN to AGND on exactly the 22 S3 jack inputs; every other jack keeps TN open."""
import unittest
from dataclasses import replace

from design.spec.instrument import specification
from design.spec.modules import jack_normals as jn
from scripts.schgen.core import Family, Instance, Part


def jack_tn(families, instances):
    byname = {f.name: f for f in families}
    out = {}
    for inst in instances:
        for p in byname[inst.family].parts:
            if 'TN' in p.pins and p.attributes.get('PanelUid'):
                out[p.attributes['PanelUid'].replace('${SHEETNAME}', inst.name)] = p.pins['TN']
    return out


class JackNormals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tn = jack_tn(*specification())

    def test_exactly_the_22_s3_inputs_are_grounded(self):
        grounded = sorted(uid for uid, net in self.tn.items() if net is not None)
        self.assertEqual(grounded, sorted(jn.GROUNDED_TN))
        self.assertEqual(len(grounded), 22)
        self.assertEqual({self.tn[uid] for uid in grounded}, {'AGND'})

    def test_every_other_jack_keeps_tn_open(self):
        others = [uid for uid in self.tn if uid not in jn.GROUNDED_TN]
        self.assertEqual(len(others), 158)
        self.assertTrue(all(self.tn[uid] is None for uid in others))

    def test_a_shared_family_or_missing_jack_is_refused(self):
        jack = Part('J_IN.1', 'lib:WQP518MA', 'J', 1, 1, 0, 0, {'T': 'IN_TIP', 'S': 'AGND', 'TN': None},
                    attributes={'PanelUid': 'J:${SHEETNAME}.IN'})
        fam = Family('wf', (jack,))
        with self.assertRaisesRegex(ValueError, 'shared'):
            jn.ground_tip_normals((fam,), (Instance('wf', 'W1', 1), Instance('wf', 'W2', 2)), ('J:W1.IN',))
        with self.assertRaisesRegex(ValueError, '0 jacks'):
            jn.ground_tip_normals((fam,), (Instance('wf', 'W1', 1),), ('J:W1.FOLD',))
        fs, _ = jn.ground_tip_normals((fam,), (Instance('wf', 'W1', 1),), ('J:W1.IN',))
        self.assertEqual(fs[0].parts[0].pins['TN'], 'AGND')
        tied = replace(fam, parts=(replace(jack, pins={**jack.pins, 'TN': 'X'}),))
        with self.assertRaisesRegex(ValueError, 'TN is'):
            jn.ground_tip_normals((tied,), (Instance('wf', 'W1', 1),), ('J:W1.IN',))


if __name__ == '__main__':
    unittest.main()
