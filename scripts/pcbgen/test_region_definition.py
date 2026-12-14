"""Host-side validation of optional placement region definitions."""
import json
import tempfile
import unittest
from pathlib import Path
from scripts.pcbgen.definition import load_definition

ROOT=Path(__file__).resolve().parents[2]

class RegionDefinitionTest(unittest.TestCase):
    def test_existing_definition_without_regions(self):
        self.assertEqual(load_definition(ROOT/'design/boards/fixture-jacks.json').regions,())

    def test_placement_fixtures_have_valid_regions(self):
        for case,count in (('one',1),('six',6),('island',1),('overflow',1)):
            with self.subTest(case=case):
                definition=load_definition(ROOT/'design/boards'/f'fixture-place-{case}.json')
                self.assertEqual(len(definition.regions),count)
                self.assertEqual({r['side'] for r in definition.regions},{'B.Cu'})

    def test_invalid_region_rejected(self):
        original=json.loads((ROOT/'design/boards/fixture-place-one.json').read_text())
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'fixture-place-one.json'
            for change in ({'rect':[7,43,7,76]},{'side':'Internal.Cu'},{'edge_clearance_mm':-1}):
                data=json.loads(json.dumps(original));data['regions'][0].update(change)
                path.write_text(json.dumps(data))
                with self.subTest(change=change),self.assertRaises(ValueError):load_definition(path)

    def test_keepout_allow_is_an_optional_subset(self):
        # DS-376 (2): a keep-out may name the items it admits; anything else is rejected.
        original=json.loads((ROOT/'design/boards/fixture-place-one.json').read_text())
        if not original['keepouts']:original['keepouts']=[{'id':'K1','polygon':[[1,1],[2,1],[2,2]],'layers':['B.Cu']}]
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'fixture-place-one.json'
            for allow,ok in ((['vias','pads','footprints'],True),(['vias'],True),([],False),(['tracks'],False),
                             (['vias','vias'],False),('vias',False)):
                data=json.loads(json.dumps(original));data['keepouts'][0]['allow']=allow
                path.write_text(json.dumps(data))
                with self.subTest(allow=allow):
                    if ok:self.assertEqual(load_definition(path).keepouts[0]['allow'],allow)
                    else:
                        with self.assertRaises(ValueError):load_definition(path)

    def test_stackup_layer_type_is_an_inner_signal_or_power(self):
        # DS-403: an inner copper row may name layer_type power or signal; an outer row or any other value is rejected.
        original=json.loads((ROOT/'design/boards/osc-stage-optical.json').read_text())
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'osc-stage-optical.json'
            for layer,value,ok in (('In1.Cu','power',True),('In2.Cu','signal',True),('In1.Cu','plane',False),('F.Cu','power',False),('B.Cu','signal',False)):
                data=json.loads(json.dumps(original))
                for row in data['stackup']:
                    row.pop('layer_type',None)
                    if row['layer']==layer:row['layer_type']=value
                path.write_text(json.dumps(data))
                with self.subTest(layer=layer,value=value):
                    if ok:self.assertEqual([r.get('layer_type') for r in load_definition(path).stackup if r['layer']==layer],[value])
                    else:
                        with self.assertRaises(ValueError):load_definition(path)

    def test_sync_keeps_tracks_and_fills_out_of_every_keepout(self):
        source=(ROOT/'scripts/pcbgen/sync.py').read_text()
        self.assertIn('zone.SetDoNotAllowTracks(True)',source)
        self.assertIn('zone.SetDoNotAllowZoneFills(True)',source)
        for item,setter in (('vias','Vias'),('pads','Pads'),('footprints','Footprints')):
            self.assertIn(f"zone.SetDoNotAllow{setter}('{item}' not in allow)",source)

if __name__=='__main__':unittest.main()
