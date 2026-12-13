"""Adversarial package, net, geometry and power-budget gates for the draft."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from scripts.checks import partition35
from scripts.checks.connector_packing35 import rect_collision
from scripts.checks.partition35_floorplan import Grid
ROOT=Path(__file__).resolve().parents[2]


class PartitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.io=json.loads((ROOT/'design/reports/io-partition.json').read_text())
        cls.parts=cls.io['physical_packages']
        cls.rows=json.loads((ROOT/'design/partition/partition.json').read_text())['assignment']['components']

    def test_manifest_numeric_family_keys_remain_valid_json(self):
        from scripts.checks.partition35_json import dumps
        self.assertEqual(json.loads(dumps({'families':{3:{'pins':3}}})),{'families':{'3':{'pins':3}}})

    def test_split_counts_and_all_nearby_bypasses(self):
        report=partition35.read('design/partition/partition.json')
        counts={b['board_key']:b['physical_package_count'] for b in report['boards']}
        # E13/E14 S2b adoption (2026-11-01): the 9 precision-variant D_BOOT clamps raise JL from 1060 to 1069
        # MC04-S7: the K block move takes 29 JL and 44 JR packages to K (design/partition/k-block-relocation.json)
        # Addendum 11 T2 (DS-387 (1)). Old value: JR 987. New value: 630. Reason: the S3 move takes 357 JR parts to K.
        self.assertEqual((counts['JL'],counts['JR']),(1040,630))
        self.assertEqual((report['counts']['boards'],report['counts']['factory_load_side_wires'],report['counts']['load_side_copper_terminals']),(10,18,36))
        floor=partition35.read('design/partition/floorplan-candidate.json')
        # MC04-S7: the 12 bypass pairs of the moved K blocks stay in the check (k_moved_ics)
        self.assertEqual(len(floor['bypass_proximity']['pairs']),414)
        self.assertLessEqual(floor['bypass_proximity']['maximum_supply_pad_distance_mm'],3)
        self.assertTrue(all(r['same_face'] for r in floor['bypass_proximity']['pairs']))

    def test_displaced_bypass_cannot_pass_geometry_gate(self):
        from collections import defaultdict
        from scripts.checks.partition35_floorplan import check_bypasses
        floor=partition35.read('design/partition/floorplan-candidate.json')
        nets=defaultdict(dict)
        for unit in self.io['package_units']:nets[unit['ref']].update(unit['pins'])
        cap=floor['bypass_proximity']['pairs'][0]['capacitor']
        next(r for r in floor['placements'] if r['ref']==cap)['x_mm']+=20
        _,errors=check_bypasses(self.parts,floor['placements'],nets)
        self.assertIn('bypass supply-pad proximity failed '+cap,errors)

    def test_missing_duplicate_unknown_package_rejected(self):
        for rows in (self.rows[:-1],self.rows+[self.rows[0]],self.rows+[{'ref':'FICTION','board':'J'}]):
            self.assertTrue(partition35.validate_assignment(self.parts,rows,self.io))

    def test_sensitive_component_move_rejected(self):
        net=next(r for r in self.io['local_raw_sensitive_nets'] if r['net']=='/H1/SLEW_STORAGE')
        ref=next(r for r in net['refs'] if r.startswith('C'))
        rows=[{**r,'board':'K'} if r['ref']==ref else r for r in self.rows]
        self.assertTrue(any('sensitive' in e for e in partition35.validate_assignment(self.parts,rows,self.io)))

    def test_package_bypass_move_rejected(self):
        cap=next(p for p in self.parts if p['decouples_ref'] and p['regions']==['stage_optical'])
        rows=[{**r,'board':'K'} if r['ref']==cap['ref'] else r for r in self.rows]
        self.assertTrue(any('bypass' in e for e in partition35.validate_assignment(self.parts,rows,self.io)))

    def test_wire_loss_overrun_cannot_pass(self):
        original=partition35.read
        def altered(path):
            row=original(path)
            if path=='design/partition/partition-input.json':row['load_distribution']['max_wire_length_mm']=1000
            return row
        with patch.object(partition35,'read',altered):report,_=partition35.build()
        self.assertIn('load distribution exceeds 20 mV',report['checks']['errors'])

    def test_shared_ground_neck_requires_extra_dedicated_returns(self):
        original=partition35.read
        def altered(path):
            row=original(path)
            if path=='design/partition/partition-input.json':
                row['load_distribution']['net_order']=['+12V','-12V','+5V','AGND']
            return row
        with patch.object(partition35,'read',altered):report,_=partition35.build()
        self.assertIn('GH return derating exceeded P',report['checks']['errors'])
        self.assertIn('GH return derating exceeded JL',report['checks']['errors'])

    def test_capacitance_is_consumed_from_current_report(self):
        original=partition35.read
        def altered(path):
            row=original(path)
            if path=='design/power/supply-architecture.json':row['implementation']['actual_fitted_capacitor_inventory']['+12V']['captured_fitted_nominal_uF']=140
            return row
        with patch.object(partition35,'read',altered):report,_=partition35.build()
        self.assertIn('bulk capacitance exceeds rail ceiling',report['checks']['errors'])

    def test_j_bulk_reserve_duplicate_source_geometry_must_match(self):
        board=partition35.read('design/partition/partition-input.json')['boards']['JL']
        self.assertEqual(partition35.bulk_reserve_source_errors(board),[])
        board['board_bulk_reserve'][0]['rect'][0]+=.5
        self.assertIn('UNSELECTED-BULK-1 geometry differs between reserves and board_bulk_reserve',partition35.bulk_reserve_source_errors(board))

    def test_jr_native_fixed_led_and_header_exclusions(self):
        report,definitions=partition35.build()
        receipts=report['jack_reservation_receipt']['JR']
        power={r['reserve_id']:r for r in receipts if r['side']=='F.Cu'}
        for index,ref in enumerate(('D13101','D14101','D15101','D16101'),3):
            self.assertIn(ref,{s['ref'] for s in power[f'POWER-JR-{index}']['subtractions']})
        protection=next(r for r in receipts if r['reserve_id']=='future-output-protection' and r['side']=='B.Cu')
        self.assertEqual(protection['original_area_mm2'],2385)
        # DS-382. Old value: 494.28. New value: 415.94. Reason: under fh12_flat_link the reserve is also cut around the
        # front connector and tail (grown 0.3 mm) of the placed JR links; L05, L06 and L07 remove 78.34 mm2.
        self.assertEqual(protection['remaining_area_mm2'],415.94)
        # MC04-S7 Revision 9: site-stable refdes, so the y = 150 row keeps its baseline references
        self.assertTrue({'J900101','J900103','J900105','J900107','J900109','J900111'} <= {s['ref'] for s in protection['subtractions']})
        self.assertEqual(len([r for r in definitions['osc-jack-right']['keepouts'] if r['id'].startswith('UNSELECTED-BULK-')]),3)
        for board_id in ('osc-jack-left','osc-jack-right'):
            for keepout in definitions[board_id]['keepouts']:
                points=keepout['polygon']
                self.assertGreater(max(p[0] for p in points)-min(p[0] for p in points),1e-7,keepout['id'])
                self.assertGreater(max(p[1] for p in points)-min(p[1] for p in points),1e-7,keepout['id'])

    def test_jr_link_fields_cut_the_protection_reserve(self):
        """DS-382: the FH12 front connectors and tails of the placed JR links are receipted subtractions; JL is unchanged."""
        report,definitions=partition35.build()
        receipts=report['jack_reservation_receipt']
        jr=next(r for r in receipts['JR'] if r['reserve_id']=='future-output-protection' and r['side']=='B.Cu')
        cuts=[s for s in jr['subtractions'] if 'link' in s]
        self.assertEqual(sorted({s['link'] for s in cuts}),['JR-K-JR-L05','JR-K-JR-L06','JR-K-JR-L07'])
        self.assertEqual({s['field'] for s in cuts},{'front_connector','front_tail'})
        self.assertAlmostEqual(sum(s['area_removed_mm2'] for s in cuts),78.34,places=6)
        self.assertEqual(len([k for k in definitions['osc-jack-right']['keepouts'] if k['id'].startswith('future-output-protection')]),42)
        jl=next(r for r in receipts['JL'] if r['reserve_id']=='future-output-protection' and r['side']=='B.Cu')
        self.assertEqual((jl['remaining_area_mm2'],[s for s in jl['subtractions'] if 'link' in s]),(330.6,[]))
        for board_id in ('osc-jack-left','osc-jack-right'):
            text=(ROOT/'boards'/board_id/f'{board_id}.kicad_pcb').read_text()
            for block in text.split('\n\t(footprint "')[1:]:
                head=block.split('\n\t\t(pad ',1)[0]
                if '(property "LinkId"' in head:
                    self.assertIn(f'(layer "{partition35.JACK_LINK_SIDE}")',head,board_id)

    def test_exact_selector_contact_choice(self):
        gh=json.loads((ROOT/'design/connectors/jst-gh.json').read_text())
        bounds={p['positions']:p['header_courtyard_xy_mm'][2] for p in gh['sizes']}
        self.assertAlmostEqual(6.7-bounds[7],.35)
        self.assertAlmostEqual(bounds[8]-6.7,.27)

    def test_asymmetric_back_face_origin_is_mirrored(self):
        grid=Grid('K','B.Cu',[])
        row=grid.place([1,2,3,5])
        self.assertIsNotNone(row)
        self.assertAlmostEqual(row['x_mm']-3,row['courtyard_mm'][0])
        self.assertAlmostEqual(row['x_mm']-1,row['courtyard_mm'][2])

    def test_fixed_coordinate_drift_rejected(self):
        original=partition35.read
        def altered(path):
            row=original(path)
            if path=='design/grid/placements.lock.json':row['placements'][0]['x_mm']+=.01
            return row
        with patch.object(partition35,'read',altered):report,_=partition35.build()
        self.assertIn('fixed UID/XY source digest drift',report['checks']['errors'])


if __name__=='__main__':unittest.main()


class SleeveHolesAndSlots(unittest.TestCase):
    """Addendum 11 T3 (DS-389): the definition writer reads the sleeve holes from fixing-sites.json and the K slots
    from the slot list of the link rebind; each slot's met keep-outs are its listed exceptions."""

    def test_sleeve_holes_follow_the_fixing_list(self):
        sites=partition35.read(partition35.FIXING_SITES)
        active={f['id']:f for f in sites['fixings'] if f['active'] and f['kind']=='sleeve added'}
        self.assertEqual(sorted(active),['SLV-L1','SLV-L2','SLV-R1','SLV-U2'])
        for name,b in (('osc-core','K'),('osc-jack-left','JL'),('osc-jack-right','JR'),('osc-control','P')):
            d=partition35.read(f'design/boards/{name}.json')
            holes={h['id']:h for h in d['mounting_holes']}
            want={b+'-'+i:f for i,f in active.items() if b in f['boards']}
            self.assertEqual(sorted(h for h in holes if '-SLV-' in h),sorted(want),name)
            keep={k['id']:k for k in d['keepouts']}
            for hid,f in want.items():
                self.assertEqual(holes[hid]['center'],f['xy'])
                self.assertEqual(holes[hid]['diameter_mm'],sites['parameters']['sleeve_bore_mm']['value'])
                xs=[p[0] for p in keep['COLLAR-'+hid]['polygon']]
                # DS-405 (1). Old: half the x extent equals the radius to 7 places (square, side 2r). New: it equals
                # the radius within 0.01 mm and is not below it. Reason: the sleeve collar is a 128-gon circumscribed on
                # the ruled circle with a 2 nm outward margin for the board writer's nm conversion.
                half=(max(xs)-min(xs))/2
                self.assertGreaterEqual(half,f['keepout_radius_mm'][b])
                self.assertLessEqual(half-f['keepout_radius_mm'][b],0.01)
                self.assertGreaterEqual(len(keep['COLLAR-'+hid]['polygon']),64)
        self.assertIn('COLLAR-K-SUP-1',{k['id'] for k in partition35.read('design/boards/osc-core.json')['keepouts']})
        self.assertFalse([s for s in partition35.read('design/partition/partition.json')['supports'] if '-SLV-' in s['id']])

    def test_sleeve_holes_of_a_planted_list(self):
        sites={'parameters':{'sleeve_bore_mm':{'value':3.4}},'fixings':[
            {'id':'SLV-X','kind':'sleeve added','active':True,'xy':[1,2],'boards':['K','P'],'keepout_radius_mm':{'K':4.05,'P':3.75}},
            {'id':'SLV-Y','kind':'sleeve added','active':False,'xy':[3,4],'boards':['K'],'keepout_radius_mm':{'K':4.05}},
            {'id':'POWER-Z','kind':'post','active':True,'xy':[5,6],'boards':['K'],'keepout_radius_mm':{'K':4.05}}]}
        self.assertEqual(partition35.sleeve_holes(sites,'K'),[({'id':'K-SLV-X','center':[1,2],'diameter_mm':3.4},4.05)])
        self.assertEqual(partition35.sleeve_holes(sites,'EL'),[])

    def test_k_slots_are_the_rebind_slot_list(self):
        d=partition35.read('design/boards/osc-core.json');lst=partition35.read(partition35.K_SLOTS)
        self.assertEqual([i['id'] for i in d['slots']['items']],[i['id'] for i in lst['items']])
        self.assertEqual((sum(i['kind']=='slot' for i in d['slots']['items']),sum(i['kind']=='notch' for i in d['slots']['items'])),(61,1))
        from scripts.pcbgen.definition import load_definition
        self.assertIsNotNone(load_definition(ROOT/'design/boards/osc-core.json').slots)

    def test_a_slot_meeting_a_keepout_lists_it(self):
        lst=partition35.read(partition35.K_SLOTS);d=partition35.read('design/boards/osc-core.json')
        it=lst['items'][0];x0,y0,x1,y1=it['rect']
        probe={'id':'PROBE','polygon':[[x0,y0],[x1,y0],[x1,y1],[x0,y1]],'layers':['F.Cu']}
        field=partition35.k_slots_field(dict(lst,items=[it]),d['outline'],[probe])
        self.assertEqual(field['items'][0]['keepout_exceptions'],['PROBE'])
