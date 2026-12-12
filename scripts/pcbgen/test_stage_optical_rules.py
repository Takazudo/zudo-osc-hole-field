"""DS-392 (2): the stage-optical board carries exactly the declared custom rules; each added rule rejects a change."""
import json
import unittest
from pathlib import Path
from scripts.pcbgen import stage_optical_rules as sor

ROOT=Path(__file__).resolve().parents[2]
DRU=ROOT/'boards/osc-stage-optical/osc-stage-optical.kicad_dru'


class StageOpticalRules(unittest.TestCase):
    def test_tracked_rule_file_holds_exactly_the_declared_rules(self):
        self.assertEqual(sor.verify_rules(DRU.read_text()),['clt socket pad to own npth','socket neck-down width',
                                                          'track width outside socket areas','socket default-to-default clearance'])

    def test_each_added_rule_rejects_a_changed_value(self):
        text=DRU.read_text()
        for name,old,new in (('socket neck-down width','(min 0.15mm)','(min 0.10mm)'),
                             ('track width outside socket areas','(min 0.20mm)','(min 0.15mm)'),
                             ('socket default-to-default clearance','(min 0.15mm)','(min 0.10mm)')):
            line=next(l for l in text.splitlines() if l.startswith(f'(rule "{name}"'))
            with self.subTest(rule=name),self.assertRaisesRegex(ValueError,'undeclared or changed'):
                sor.verify_rules(text.replace(line,line.replace(old,new)))

    def test_rails_and_ground_never_neck(self):
        for name,cond,kind,value in sor.declared_rules():
            if kind=='track_width' and value=='0.15mm':
                self.assertIn("A.NetClass == 'Default'",cond)
        classes={c['name'] for c in json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())['routing']['net_classes']}
        self.assertEqual(classes,{'Default','Rails','Ground'})

    def test_spec_and_definition(self):
        spec=sor.socket_spec()
        self.assertEqual((spec['track_width_mm'],spec['outside_track_width_mm'],spec['inside_clearance_mm'],spec['courtyard_growth_mm']),(0.15,0.2,0.15,0.5))
        self.assertEqual(spec['boards'],{'osc-stage-optical':['J60101','J60201','J60301','J60401','J60501','J60601']})
        d=json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())
        self.assertEqual((d['layers'],[r['copper_oz'] for r in d['stackup']],d['routing']['min_track_width_mm']),(2,[1,1],0.15))


if __name__=='__main__':unittest.main()
