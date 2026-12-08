"""DS-362 (1): each test registered in design/partition/fa-test-register.json fails in exactly its pinned way and no
other, and every other test of its module passes. No registered expectation is changed here."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / 'design/partition/fa-test-register.json'
sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fa_stage1b'))
import census  # noqa: E402


def outcomes(module):
    suite = unittest.defaultTestLoader.loadTestsFromName(module)
    result = census.Recorder()
    suite.run(result)
    return result.rows


class FaTestRegister(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.register = json.loads(REGISTER.read_text())
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))

    def test_register_terms(self):
        self.assertEqual(self.register['decision'], 'DS-362 (1)')
        rows = [r for m in self.register['modules'] for r in m['expected'].values()]
        self.assertEqual(sum(r['row'] == 'superseded' for r in rows), 4)
        for r in rows:
            self.assertIn(r['row'], ('superseded', 'baseline', 'baseline_unchanged'))
            if r['row'] == 'superseded':
                self.assertEqual(r['pre_fa'], {'outcome': 'pass'})
                self.assertTrue(r['cause'].strip() and r['closes'].startswith('stage 1c'))
            if r['row'] == 'baseline':
                self.assertNotEqual(r['pre_fa']['signature'], r['signature'])
            if r['row'] == 'baseline_unchanged':
                self.assertEqual(r['pre_fa']['signature'], r['signature'])
        cross = [r for r in rows if 'ground contacts' in r['signature']]
        self.assertEqual([r['decisions'] for r in cross], [['DS-362', 'DS-361']])

    def test_each_module_fails_exactly_as_registered(self):
        for module in self.register['modules']:
            with self.subTest(module=module['module']):
                got = outcomes(module['module'])
                for test_id, row in module['expected'].items():
                    self.assertEqual({k: got.get(test_id, {}).get(k) for k in ('outcome', 'signature')},
                                     {'outcome': row['outcome'], 'signature': row['signature']}, test_id)
                others = {t: r for t, r in got.items() if t not in module['expected']}
                self.assertTrue(others)
                self.assertEqual({t: r['outcome'] for t, r in others.items() if r['outcome'] != 'pass'}, {})

    def test_by_construction_modules_pass_unchanged(self):
        rows = self.register['passes_by_construction']
        self.assertEqual([r['module'] for r in rows], ['scripts.checks.test_gh_stable'])
        got = outcomes(rows[0]['module'])
        self.assertTrue(got)
        self.assertEqual({t: r for t, r in got.items() if r['outcome'] != 'pass'}, {})

    def test_control_package_gap_is_gh_headers_only(self):
        from scripts.pcbgen.prerequisite_package_fields import project
        row = next(r for m in self.register['modules'] for r in m['expected'].values() if 'control_packages' in r)
        gap = row['control_packages']
        packages = {p['ref']: p['native_fields'] for p in
                    project('schematic/boards/osc-control.net', 'boards/osc-control')['packages']}
        self.assertEqual(len(packages), gap['now'])
        self.assertEqual(gap['pre_fa'] - len(gap['removed_gh_headers']) + len(gap['added_flat_link_parts']), gap['now'])
        self.assertEqual(set(gap['removed_gh_headers']) & set(packages), set())
        self.assertEqual({r: packages[r]['MPN'] for r in gap['added_flat_link_parts']}, gap['added_flat_link_parts'])
        self.assertTrue(all(m.startswith(('FH12-', 'TW-04-')) for m in gap['added_flat_link_parts'].values()))
        self.assertFalse([r for r, f in packages.items() if 'GHS' in f['MPN']])


if __name__ == '__main__':
    unittest.main()
