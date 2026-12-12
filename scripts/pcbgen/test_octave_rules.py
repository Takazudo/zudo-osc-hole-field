"""Pure tests of the octave adapter gate's board loop, footprint inventory and declared custom rules (DS-386, DS-388)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import octave_rules as orules  # noqa: E402


def dru(rules):
    return '(version 1)\n# BEGIN generated rules\n# comment\n' + '\n'.join(rules) + '\n# END generated rules\n'


class BoardLoop(unittest.TestCase):
    def test_active_boards_exclude_retired(self):
        self.assertEqual(orules.active_boards(), ['osc-octave-1', 'osc-octave-3', 'osc-octave-5'])
        retired = json.loads(orules.LINK_FAMILY.read_text())['projection']['retired_boards']
        self.assertEqual(sorted(retired), ['O2', 'O4'])
        for bid in ('osc-octave-2', 'osc-octave-4'):
            self.assertNotIn(bid, orules.active_boards())

    def test_loop_follows_the_register(self):
        data = json.loads(orules.LINK_FAMILY.read_text())
        data['projection']['retired_boards'] = ['O2']
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'link-family.json'
            p.write_text(json.dumps(data))
            self.assertIn('osc-octave-4', orules.active_boards(p))

    def test_inventory_has_two_named_parts_per_active_board(self):
        self.assertEqual(sorted(orules.FOOTPRINTS), orules.active_boards())
        for bid, refs in orules.FOOTPRINTS.items():
            self.assertEqual(len(refs), 2, bid)
            self.assertEqual(tuple(sorted(refs)), refs, bid)
            self.assertTrue(refs[0].startswith('J7') and len(refs[0]) == 7, bid)


B = 'osc-octave-1'
NAMES = ['fh12 same-footprint lands', 'fh12 land to track', 'fh12 escape neck-down width', 'track width outside fh12 escape']


class DeclaredRules(unittest.TestCase):
    def test_tracked_rule_files_hold_exactly_the_declared_rules(self):
        for bid in orules.active_boards():
            text = (ROOT / 'boards' / bid / (bid + '.kicad_dru')).read_text()
            self.assertEqual(orules.verify_rules(text, bid), NAMES, bid)

    def test_declared_rules_match_the_tracked_rule_list(self):
        data = json.loads((ROOT / 'design/rules/board-dru-rules.json').read_text())
        self.assertEqual(data['rule_sets']['fh12-lands']['rules'], orules.declared_rule_lines(B)[:2])
        self.assertEqual([r.replace('{board}', B) for r in data['rule_sets']['fh12-escape-neckdown']['rules']],
                         orules.declared_rule_lines(B)[2:])
        for bid in orules.active_boards():
            self.assertEqual(data['assignments'][bid], ['fh12-lands', 'fh12-escape-neckdown'], bid)
        for name, cond, kind, value in orules.DECLARED_RULES:
            self.assertIn("memberOfFootprint('J7?????')", cond, name)
            self.assertEqual((kind, value), ('clearance', '0.20mm'), name)

    def test_escape_rules_keep_0_20_outside_and_neck_only_default_inside(self):
        # DS-388 step B: old board minimum 0.2 mm, new 0.15 mm, only for Default-class tracks enclosed by the area.
        (n1, c1, k1, v1), (n2, c2, k2, v2) = orules.declared_rules(B)[2:]
        self.assertEqual((k1, v1, k2, v2), ('track_width', '0.15mm', 'track_width', '0.20mm'))
        area = "A.enclosedByArea('pcbgen:osc-octave-1:fh12-neckdown')"
        self.assertIn("A.NetClass == 'Default' && " + area, c1)
        self.assertIn("!(A.NetClass == 'Default' && " + area + ')', c2)
        spec = json.loads((ROOT / 'design/partition/neckdown-areas.json').read_text())['fh12_escape']
        self.assertEqual(spec['boards'], {b: [orules.FOOTPRINTS[b][0]] for b in orules.active_boards()})
        self.assertEqual((spec['track_width_mm'], spec['outside_track_width_mm'], spec['courtyard_growth_mm']), (0.15, 0.20, 0.5))
        self.assertEqual(spec['board_min_track_width_mm']['old'], 0.2)
        self.assertEqual(spec['board_min_track_width_mm']['new'], 0.15)
        self.assertIn('e968a533fbf4aaadd2ac86f1db320a09eda3b1f86ed8fd20b95a42e81267a2bb', spec['fabricator_basis'])
        for bid in orules.active_boards():
            d = json.loads((ROOT / 'design/boards' / (bid + '.json')).read_text())
            self.assertEqual(d['routing']['min_track_width_mm'], 0.15, bid)
            self.assertEqual((d['layers'], {r['copper_oz'] for r in d['stackup']}), (2, {1}), bid)

    def test_changed_escape_rule_values_rejected(self):
        for i, (old, new) in ((2, ('0.15mm', '0.10mm')), (3, ('0.20mm', '0.15mm'))):
            lines = orules.declared_rule_lines(B)
            lines[i] = lines[i].replace(old, new)
            with self.assertRaises(ValueError):
                orules.verify_rules(dru(lines), B)

    def test_other_boards_area_rejected(self):
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(orules.declared_rule_lines('osc-octave-3')), B)

    def test_third_rule_rejected(self):
        lines = orules.declared_rule_lines(B) + ['(rule "x" (condition "A.Type == \'Pad\'") (constraint clearance (min 0.1mm)))']
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines), B)

    def test_changed_value_rejected(self):
        lines = [l.replace('0.20mm', '0.15mm') for l in orules.declared_rule_lines(B)]
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines), B)

    def test_changed_severity_rejected(self):
        lines = orules.declared_rule_lines(B)
        lines[1] = lines[1][:-1] + ' (severity ignore))'
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines), B)

    def test_changed_scope_and_missing_rule_rejected(self):
        lines = [l.replace('J7?????', 'J?????') for l in orules.declared_rule_lines(B)]
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines), B)
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(orules.declared_rule_lines(B)[:1]), B)
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(orules.declared_rule_lines(B)).replace('(version 1)', '(version 2)'), B)


if __name__ == '__main__':
    unittest.main()
