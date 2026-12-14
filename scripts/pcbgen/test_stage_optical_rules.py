"""DS-392 (2), DS-403: the stage-optical board carries exactly the declared custom rules; each declared rule rejects a
change. DS-403 withdrew the CLT socket neck-down: EL keeps only the DS-308 socket pad-to-NPTH rule."""
import json
import unittest
from pathlib import Path
from unittest import mock
from scripts.pcbgen import stage_optical_rules as sor

ROOT=Path(__file__).resolve().parents[2]
DRU=ROOT/'boards/osc-stage-optical/osc-stage-optical.kicad_dru'


class StageOpticalRules(unittest.TestCase):
    def test_tracked_rule_file_holds_exactly_the_declared_rules(self):
        # DS-403. Old: the NPTH rule plus the three DS-392 socket rules. New: the NPTH rule alone.
        # Reason: four-layer EL routes at 0.20 mm without the socket neck-down areas.
        self.assertEqual(sor.verify_rules(DRU.read_text()),['clt socket pad to own npth'])

    def test_each_declared_rule_rejects_a_changed_value(self):
        text=DRU.read_text()
        line=next(l for l in text.splitlines() if l.startswith('(rule "clt socket pad to own npth"'))
        with self.assertRaisesRegex(ValueError,'undeclared or changed'):
            sor.verify_rules(text.replace(line,line.replace('(min 0.2mm)','(min 0.1mm)')))

    def test_a_withdrawn_socket_rule_is_refused(self):
        extra='(rule "socket neck-down width" (condition "A.NetClass == \'Default\'") (constraint track_width (min 0.15mm)))'
        with self.assertRaisesRegex(ValueError,'undeclared or changed'):
            sor.verify_rules(DRU.read_text()+extra+'\n')

    def test_socket_rules_return_only_with_a_listed_board(self):
        spec=dict(sor.socket_spec(),boards={'osc-stage-optical':['J60101']})
        with mock.patch.object(sor,'socket_spec',return_value=spec):
            self.assertEqual([r[0] for r in sor.declared_rules()],['clt socket pad to own npth','socket neck-down width',
                                                                  'track width outside socket areas','socket default-to-default clearance'])

    def test_rails_and_ground_keep_their_classes(self):
        classes={c['name'] for c in json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())['routing']['net_classes']}
        self.assertEqual(classes,{'Default','Rails','Ground'})

    def test_spec_and_definition(self):
        # DS-403. Old: 2 layers, [1, 1] oz, board minimum 0.15 mm, six listed sockets. New: 4 layers, [1, 0.5, 0.5, 1]
        # oz, board minimum 0.2 mm, no listed board. Reason: owner decision for four layers (inner 0.5 oz capture
        # default row) and the withdrawn neck-down.
        spec=sor.socket_spec()
        self.assertEqual(spec['boards'],{})
        self.assertIn('withdrawn',spec)
        d=json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())
        self.assertEqual((d['layers'],[r['copper_oz'] for r in d['stackup']],d['routing']['min_track_width_mm']),(4,[1,0.5,0.5,1],0.2))
        self.assertEqual([r['layer'] for r in d['stackup']],['F.Cu','In1.Cu','In2.Cu','B.Cu'])
        self.assertEqual({z['name']:z['layers'] for z in d['routing']['zones']},
                         {'optical_agnd':['F.Cu','B.Cu'],'optical_agnd_plane':['In1.Cu']})
        # In1.Cu carries the plane only: a power layer (no tracks, vias pass); the other layers keep the default type.
        self.assertEqual([r.get('layer_type') for r in d['stackup']],[None,'power',None,None])

    def test_access_collar_is_a_circumscribed_polygon(self):
        # DS-405: the EL-ACCESS-SLV-L2 keep-out is a regular polygon of at least 64 sides circumscribed on the ruled
        # circle (r 3.75 mm on EL): no edge inside the circle, no vertex more than 0.005 mm beyond it.
        import math
        d=json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())
        (hole,)=[h for h in d['mounting_holes'] if h['id']=='EL-ACCESS-SLV-L2']
        (collar,)=[k for k in d['keepouts'] if k['id']=='COLLAR-EL-ACCESS-SLV-L2']
        sites=json.loads((ROOT/'design/stack/fixings/fixing-sites.json').read_text())
        (ruled,)=[h for h in sites['access_holes'] if h['id']=='EL-ACCESS-SLV-L2']
        r=ruled['keepout_radius_mm'];self.assertEqual(r,3.75);(x,y)=hole['center'];pts=collar['polygon']
        self.assertGreaterEqual(len(pts),64)
        self.assertEqual(collar['layers'],['F.Cu','In1.Cu','In2.Cu','B.Cu'])
        for i,(px,py) in enumerate(pts):
            qx,qy=pts[(i+1)%len(pts)]
            self.assertLessEqual(math.hypot(px-x,py-y)-r,.005)
            self.assertGreater(math.hypot((px+qx)/2-x,(py+qy)/2-y),r)
        from scripts.checks.partition35 import circumscribed_collar
        with self.assertRaises(ValueError):circumscribed_collar((0,0),r,32)


if __name__=='__main__':unittest.main()
