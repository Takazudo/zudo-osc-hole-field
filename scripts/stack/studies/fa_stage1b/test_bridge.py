#!/usr/bin/env python3
"""Review of e1b21029 item D: the bridge classifies a row as registered only by full test id and registered outcome."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402

REGISTER = {
    'modules': [{'module': 'scripts.pcbgen.test_a', 'discovery': 'current (scripts/pcbgen)',
                 'expected': {'scripts.pcbgen.test_a.Same.test_x': {'outcome': 'fail', 'signature': 'AssertionError: 1 != 2'}}}],
    'stale_after_cutout': {'modules': [{'module': 'test_mech', 'discovery': 'scripts/stack/mechanics as working directory, uv',
                                        'expected': {'setUpClass (test_mech.A6)': {'outcome': 'error', 'signature': 'ValueError: v'}}}]},
    'stale_pending_reevaluation': {'rows': [{'directory': 'scripts/stack/power_posts', 'test': 'test_pp.A2.test_src',
                                             'subtest_signatures': {'S-PART': 'AssertionError: a != b'}}]},
    'history': []}


class Classifier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Path(self.tmp.name) / 'register.json'
        self.reg.write_text(json.dumps(REGISTER))

    def tearDown(self):
        self.tmp.cleanup()

    def classes(self, rows):
        """The 'registered' decision of bridge.bridge for each row (the other classes need full census runs)."""
        reg = bridge.registered_rows(self.reg)
        return {t: 'registered' if bridge.registered_match(reg.get(bridge.full_id(d, t), []), row) else 'UNCLASSIFIED'
                for d, rows_ in rows.items() for t, row in rows_.items()}

    def test_registered_id_and_signature(self):
        got = self.classes({'scripts/pcbgen': {'test_a.Same.test_x': {'outcome': 'fail', 'signature': 'AssertionError: 1 != 2'}}})
        self.assertEqual(got, {'test_a.Same.test_x': 'registered'})

    def test_same_class_and_method_in_another_module_collides_no_more(self):
        got = self.classes({'scripts/checks': {'test_b.Same.test_x': {'outcome': 'fail', 'signature': 'AssertionError: 1 != 2'}}})
        self.assertEqual(got, {'test_b.Same.test_x': 'UNCLASSIFIED'})

    def test_a_changed_signature_is_unclassified(self):
        got = self.classes({'scripts/pcbgen': {'test_a.Same.test_x': {'outcome': 'fail', 'signature': 'AssertionError: 1 != 3'}}})
        self.assertEqual(got, {'test_a.Same.test_x': 'UNCLASSIFIED'})

    def test_working_directory_module_and_class_fixture(self):
        got = self.classes({'scripts/stack/mechanics': {'setUpClass (test_mech.A6)': {'outcome': 'error', 'signature': 'ValueError: v'}}})
        self.assertEqual(got, {'setUpClass (test_mech.A6)': 'registered'})

    def test_subtest_signature(self):
        sub = "test_pp.A2.test_src[source='S-PART']"
        ok = self.classes({'scripts/stack/power_posts': {sub: {'outcome': 'fail', 'signature': 'AssertionError: a != b', 'subtest_of': 'test_pp.A2.test_src'}}})
        self.assertEqual(ok, {sub: 'registered'})
        bad = self.classes({'scripts/stack/power_posts': {sub: {'outcome': 'fail', 'signature': 'AssertionError: c != b', 'subtest_of': 'test_pp.A2.test_src'}}})
        self.assertEqual(bad, {sub: 'UNCLASSIFIED'})


class CommitBoundHistory(unittest.TestCase):
    def test_a_history_entry_matches_its_commit_only(self):
        # DS-379 (a): a commit-bound history entry must not widen what the current row accepts at another commit
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / 'register.json'
            reg.write_text(json.dumps({'history': [{'commit': 'aaaa', 'test': 'scripts.x.test_a.C.test_y',
                                                    'outcome': 'fail', 'signature': 'AssertionError: s'}]}))
            row = {'outcome': 'fail', 'signature': 'AssertionError: s'}
            here = bridge.history_rows(reg, 'aaaa')
            self.assertTrue(bridge.registered_match(here.get(bridge.full_id('scripts/x', 'test_a.C.test_y'), []), row))
            self.assertEqual(bridge.history_rows(reg, 'bbbb'), {})
            self.assertEqual(bridge.history_rows(reg, 'aa'), {})


if __name__ == '__main__':
    unittest.main()
