import unittest
from pathlib import Path
from scripts.pcbgen.prerequisite_package_fields import project
from scripts.pcbgen.core_package_fields import native_field_projection
from scripts.pcbgen.definition import load_definition,load_lock,selected_hardware
from scripts.pcbgen.netlist import read_netlist


class PrerequisitePackageFieldsTests(unittest.TestCase):
    def test_control_all_packages_units_and_fixed_panel_hardware(self):
        result=project('schematic/boards/osc-control.net','boards/osc-control')
        # DS-362 (1) rebind at FA stage 1c. Packages: old 418; new 341 = 418 - 127 GH headers BM03B-GHS-TBT
        # + 48 flat-link parts (42 FH12, 6 TW-04-02 stackers, DS-359) + SW201 and SW401 moved to P (DS-365).
        packages={r['ref']:r for r in result['packages']};self.assertEqual(len(packages),341)
        hardware=selected_hardware(load_definition(Path('design/boards/osc-control.json')),load_lock(Path('design/grid/placements.lock.json')))
        # Fixed hardware: old 139; new 141, SW201 and SW401 on P (DS-365), rotation by lock exception (DS-355, DS-375).
        self.assertEqual(len(hardware),141)
        for h in hardware:
            fields=packages[h['ref']]['source_properties']
            self.assertEqual(list(map(float,fields['FootprintOriginMm'].split(','))),[h['x_mm'],h['y_mm']])
            self.assertEqual(float(fields['KiCadOrientationDeg']),h['rot_deg'])
            self.assertEqual(fields['BoardSide'],'F.Cu')
        missing=[r['ref'] for r in result['packages'] if not r['source_properties'].get('KiCadOrientationDeg')]
        # old: the six TP990025..TP990035 only; new: plus the 48 flat-link parts, whose pose comes from the retained
        # placement and which carry no source angle (DS-350, DS-359).
        components,_=read_netlist(Path('schematic/boards/osc-control.net'))
        flat=sorted(c.ref for c in components if 'FH12' in c.footprint or 'TW-04-02' in c.value+c.footprint)
        self.assertEqual(len(flat),48)
        self.assertEqual(sorted(missing),sorted(['TP990025','TP990027','TP990029','TP990031','TP990033','TP990035']+flat))
        self.assertTrue(all(any(u['ref']==ref for u in result['all_original_source_units']) for ref in packages))

    def test_same_K_native_field_values_as_reviewed_historical_projection(self):
        old=native_field_projection('schematic/boards/osc-core.net')
        new=project('schematic/boards/osc-core.net','boards/osc-core')
        self.assertEqual(new['packages'],old['packages'])
        normalize=lambda rows:[{**r,'source':str(Path(r['source']).resolve())} for r in rows]
        self.assertEqual(new['all_original_source_units'],normalize(old['all_original_source_units']))
        self.assertEqual(new['source_sheet_sha256'],{str(Path(p).resolve()):h for p,h in old['source_sheet_sha256'].items()})


if __name__=='__main__':unittest.main()
