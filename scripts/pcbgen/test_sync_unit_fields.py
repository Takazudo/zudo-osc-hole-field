"""Native netlist fields that sync must carry from the representative unit (FA4 parity, DS-375 stage 1c)."""
import ast
import json
import unittest
from pathlib import Path

from scripts.pcbgen.netlist import TOKEN, many, one, parse, read_netlist

ROOT = Path(__file__).resolve().parents[2]
SKIP = {'Reference', 'Value', 'Footprint', 'Datasheet', 'Sheetname', 'Sheetfile', 'Description'}


def sync_constant(name):
    tree = ast.parse((ROOT / 'scripts/pcbgen/sync.py').read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def native_fields(path):
    root, _ = parse(TOKEN.findall(Path(path).read_text()))
    return {one(c, 'ref')[1]: {one(f, 'name')[1] for f in many(one(c, 'fields'), 'field')}
            for c in many(one(root, 'components'), 'comp')}


class SyncUnitFieldTests(unittest.TestCase):
    def test_every_native_field_missing_from_the_package_is_a_unit_field(self):
        unit = set(sync_constant('UNIT_FIELDS'))
        for board in sorted(sync_constant('NATIVE_UNIT_FIELD_BOARDS')):
            path = ROOT / json.loads((ROOT / 'design/boards' / f'{board}.json').read_text())['netlist']
            components, _ = read_netlist(path)
            package = {c.ref: {k for k, _ in c.fields} for c in components}
            native = native_fields(path)
            missing = {(ref, f) for ref, names in native.items() for f in names
                       if f not in SKIP and not f.startswith('ki_') and f not in package.get(ref, set()) and f not in unit}
            self.assertEqual(missing, set(), board)

    def test_sub_variant_is_carried_for_the_five_core_packages(self):
        # Before this fix the K run had 5 footprint_symbol_field_mismatch parity rows (SubVariant) the target lacks.
        self.assertIn('SubVariant', sync_constant('UNIT_FIELDS'))
        path = ROOT / 'schematic/boards/osc-core.net'
        components, _ = read_netlist(path)
        package = {c.ref: {k for k, _ in c.fields} for c in components}
        native = native_fields(path)
        refs = sorted(r for r, names in native.items() if 'SubVariant' in names and 'SubVariant' not in package[r])
        self.assertEqual(refs, ['U1208', 'U1214', 'U1407', 'U1408', 'U1414'])

    def test_control_takes_the_representative_unit_fields(self):
        # FA stage 1c: the P run had 12 footprint_symbol_field_mismatch parity rows (Role, LogicalCellKey) that the
        # target lacks; they are the P packages whose representative unit differs from the package properties.
        self.assertIn('osc-control', sync_constant('NATIVE_UNIT_FIELD_BOARDS'))
        path = ROOT / 'schematic/boards/osc-control.net'
        root, _ = parse(TOKEN.findall(path.read_text()))
        nat = {one(c, 'ref')[1]: {one(f, 'name')[1]: (f[2] if len(f) == 3 else '') for f in many(one(c, 'fields'), 'field')}
               for c in many(one(root, 'components'), 'comp')}
        components, _ = read_netlist(path)
        unit = sync_constant('UNIT_FIELDS')
        refs = sorted(c.ref for c in components
                      if any(k in nat[c.ref] and dict(c.fields).get(k) != nat[c.ref][k] for k in unit))
        self.assertEqual(refs, ['U102', 'U108', 'U202', 'U208', 'U3303', 'U3403', 'U4111', 'U4211', 'U4311',
                                'U4411', 'U4511', 'U4611'])


if __name__ == '__main__':
    unittest.main()
