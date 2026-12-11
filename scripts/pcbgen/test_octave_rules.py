"""Pure tests of the octave adapter gate's board loop, footprint inventory and declared custom rules (DS-386, T11)."""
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


class DeclaredRules(unittest.TestCase):
    def test_tracked_rule_files_hold_exactly_the_declared_rules(self):
        for bid in orules.active_boards():
            text = (ROOT / 'boards' / bid / (bid + '.kicad_dru')).read_text()
            self.assertEqual(orules.verify_rules(text), ['fh12 same-footprint lands', 'fh12 land to track'], bid)

    def test_declared_rules_match_the_tracked_rule_list(self):
        data = json.loads((ROOT / 'design/rules/board-dru-rules.json').read_text())
        self.assertEqual(data['rule_sets']['fh12-lands']['rules'], orules.declared_rule_lines())
        for name, cond, kind, value in orules.DECLARED_RULES:
            self.assertIn("memberOfFootprint('J7?????')", cond, name)
            self.assertEqual((kind, value), ('clearance', '0.20mm'), name)

    def test_third_rule_rejected(self):
        lines = orules.declared_rule_lines() + ['(rule "x" (condition "A.Type == \'Pad\'") (constraint clearance (min 0.1mm)))']
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines))

    def test_changed_value_rejected(self):
        lines = [l.replace('0.20mm', '0.15mm') for l in orules.declared_rule_lines()]
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines))

    def test_changed_severity_rejected(self):
        lines = orules.declared_rule_lines()
        lines[1] = lines[1][:-1] + ' (severity ignore))'
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines))

    def test_changed_scope_and_missing_rule_rejected(self):
        lines = [l.replace('J7?????', 'J?????') for l in orules.declared_rule_lines()]
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(lines))
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(orules.declared_rule_lines()[:1]))
        with self.assertRaises(ValueError):
            orules.verify_rules(dru(orules.declared_rule_lines()).replace('(version 1)', '(version 2)'))


if __name__ == '__main__':
    unittest.main()
