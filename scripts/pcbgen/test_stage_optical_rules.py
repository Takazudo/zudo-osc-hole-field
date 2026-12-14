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

    @staticmethod
    def necking_classes(rules):
        # The classes a relaxing socket rule (a track width under 0.20 mm or the socket clearance) names.
        import re
        out=set()
        for name,cond,kind,value in rules:
            if (kind=='track_width' and float(value[:-2])<0.2) or kind=='clearance':
                out|=set(re.findall(r"NetClass == '([^']+)'",cond))
                if '!=' in cond or not re.search(r"NetClass == '",cond):out.add('unrestricted')
        return out

    def test_rails_and_ground_never_neck(self):
        # Restored (review of f8b20d85): whenever socket neck-down rules are emitted (a board listed in
        # el_socket_neckdown), they relax the Default class only, never Rails or Ground.
        spec=dict(sor.socket_spec(),boards={'osc-stage-optical':['J60101']})
        with mock.patch.object(sor,'socket_spec',return_value=spec):
            rules=sor.declared_rules()
            self.assertEqual(self.necking_classes(rules),{'Default'})
            outside=[r for r in rules if r[0]=='track width outside socket areas']
            self.assertEqual([(k,v) for _,_,k,v in outside],[('track_width','0.20mm')])
            for bad in ('Rails','Ground'):
                mutated=[(n,c.replace("A.NetClass == 'Default'","A.NetClass == '"+bad+"'"),k,v) for n,c,k,v in rules]
                self.assertIn(bad,self.necking_classes(mutated))
        self.assertEqual(self.necking_classes(sor.declared_rules()),set())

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

    def test_access_collar_is_drawn_by_the_sleeve_collar_writer(self):
        # DS-405, DS-406 (4): after the wt-b merge the EL-ACCESS-SLV-L2 keep-out is written by partition35.sleeve_collar
        # (the one collar writer; circumscribed_collar is deleted) on every copper layer, and each zone on the EL board
        # contains the ruled circle with at most 0.01 mm excess, the limits of scripts/checks/test_sleeve_collars.py.
        import math,re
        from scripts.checks.partition35 import sleeve_collar
        from scripts.checks.test_sleeve_collars import EXCESS_MM,FLOAT_MM,OFFSET,edge_dist
        d,hole,collar,ruled=self.collar()
        r=ruled['keepout_radius_mm'];self.assertEqual(r,3.75);(x,y)=hole['center']
        self.assertEqual(collar['polygon'],sleeve_collar(x,y,r))
        self.assertGreaterEqual(len(collar['polygon']),64)
        self.assertEqual(collar['layers'],['F.Cu','In1.Cu','In2.Cu','B.Cu'])
        text=(ROOT/'boards/osc-stage-optical/osc-stage-optical.kicad_pcb').read_text();c=(x+OFFSET[0],y+OFFSET[1]);faces=[]
        for m in re.finditer(r'\(name "pcbgen:osc-stage-optical:keepout:COLLAR-EL-ACCESS-SLV-L2:([^"]+)"\)',text):
            start=text.index('(pts',m.end());end=text.index(')\n',text.index('\t\t\t)',start))
            pts=[(float(a),float(b)) for a,b in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)',text[start:end])]
            self.assertGreaterEqual(min(edge_dist(c,a,b) for a,b in zip(pts,pts[1:]+pts[:1])),r-FLOAT_MM,m.group(1))
            self.assertLessEqual(max(math.dist(c,q) for q in pts)-r,EXCESS_MM,m.group(1))
            faces.append(m.group(1))
        self.assertEqual(sorted(faces),['B.Cu','F.Cu','In1.Cu','In2.Cu'])

    def collar(self):
        d=json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())
        (hole,)=[h for h in d['mounting_holes'] if h['id']=='EL-ACCESS-SLV-L2']
        (collar,)=[k for k in d['keepouts'] if k['id']=='COLLAR-EL-ACCESS-SLV-L2']
        sites=json.loads((ROOT/'design/stack/fixings/fixing-sites.json').read_text())
        (ruled,)=[h for h in sites['access_holes'] if h['id']=='EL-ACCESS-SLV-L2']
        return d,hole,collar,ruled

    @staticmethod
    def edge_gap(centre,pts):
        # Smallest distance from the hole centre to any polygon edge segment (not only edge midpoints).
        import math
        (x,y)=centre;gap=math.inf
        for i,(ax,ay) in enumerate(pts):
            bx,by=pts[(i+1)%len(pts)];dx,dy=bx-ax,by-ay
            t=max(0.0,min(1.0,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
            gap=min(gap,math.hypot(ax+t*dx-x,ay+t*dy-y))
        return gap

    def test_collar_holds_the_ds405_containment_rule(self):
        # DS-405, DS-406 (4): the EL polygon from the sleeve collar writer contains the ruled circle (every edge segment
        # outside it) and exceeds it by at most 0.01 mm, the limit of scripts/checks/test_sleeve_collars.py.
        import math
        from scripts.checks.test_sleeve_collars import EXCESS_MM
        _,hole,collar,ruled=self.collar();r=ruled['keepout_radius_mm'];c=hole['center'];pts=collar['polygon']
        def excess(pts):return max(math.hypot(px-c[0],py-c[1]) for px,py in pts)-r
        self.assertGreater(self.edge_gap(c,pts),r)
        self.assertLessEqual(excess(pts),EXCESS_MM)
        # Mutations: a polygon pulled 0.01 mm inside fails containment; one pushed 0.02 mm out fails the excess bound.
        shrink=[[c[0]+(px-c[0])*(r-.01)/r,c[1]+(py-c[1])*(r-.01)/r] for px,py in pts]
        self.assertLessEqual(self.edge_gap(c,shrink),r)
        grow=[[c[0]+(px-c[0])*(r+.02)/r,c[1]+(py-c[1])*(r+.02)/r] for px,py in pts]
        self.assertGreater(excess(grow),EXCESS_MM)

    def test_placement_region_contains_the_collar_zone_which_contains_the_circle(self):
        # DS-406 (2): the region scripts/pcbgen/place.py refuses on each face (the mounting-hole square of hole/2 plus
        # the region's mounting clearance, and the bounding box of each keep-out on that face) contains the drawn collar
        # zone, which contains the ruled circle; stage_optical35's re-seat square contains the zone as well.
        # place.py's square test itself is unchanged here (box-to-circle is T6).
        from scripts.checks.stage_optical35 import collar_distance
        d,hole,collar,ruled=self.collar();(x,y)=hole['center'];pts=collar['polygon']
        def region(side,mounting,keepout):
            h=hole['diameter_mm']/2+mounting;rects=[(x-h,y-h,x+h,y+h)]
            if side in keepout['layers']:
                xs=[p[0] for p in keepout['polygon']];ys=[p[1] for p in keepout['polygon']]
                rects.append((min(xs),min(ys),max(xs),max(ys)))
            return rects
        def inside(p,rects):return any(a-1e-9<=p[0]<=c+1e-9 and b-1e-9<=p[1]<=e+1e-9 for a,b,c,e in rects)
        for reg in d['regions']:
            rects=region(reg['side'],reg['mounting_clearance_mm'],collar)
            self.assertTrue(all(inside(p,rects) for p in pts),reg['instance'])
        self.assertGreater(self.edge_gap(hole['center'],pts),ruled['keepout_radius_mm'])
        self.assertEqual(ruled['xy'],hole['center'])
        self.assertTrue(all(collar_distance([px,py,px,py],ruled)<=0 for px,py in pts))
        # Mutation: a collar that leaves the copper faces is no longer inside place.py's region on F.Cu.
        bare=dict(collar,layers=['In1.Cu','In2.Cu'])
        self.assertFalse(all(inside(p,region('F.Cu',.25,bare)) for p in pts))

    def test_no_el_track_is_under_0_20_mm(self):
        # DS-406 (3): the neck-down withdrawal is a tightening, old 0.15 mm, new 0.20 mm; every EL track and arc keeps
        # the class width or wider.
        import re
        text=(ROOT/'boards/osc-stage-optical/osc-stage-optical.kicad_pcb').read_text()
        widths=[float(w) for w in re.findall(r'\(\s*(?:segment|arc)\b[^()]*(?:\([^()]*\)[^()]*)*?\(width ([\d.]+)\)',text)]
        self.assertGreater(len(widths),1000)
        self.assertGreaterEqual(min(widths),0.2-1e-9)
        spec=sor.socket_spec()['withdrawn']
        self.assertEqual((spec['minimum_track_width_mm'],spec['reason']),({'old':0.15,'new':0.2},'four-layer EL routes at class widths'))
        self.assertTrue(spec['decision'].startswith('DS-406'))

if __name__=='__main__':unittest.main()
