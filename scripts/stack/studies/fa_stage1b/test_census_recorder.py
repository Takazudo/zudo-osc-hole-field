"""DS-374: census.Recorder records subtests and keeps every event; pinned on a fixture module."""
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import census  # noqa: E402

FIXTURE = '''
import unittest
class Sub(unittest.TestCase):
    def test_one_failing_subtest(self):
        for i in range(3):
            with self.subTest(i=i):
                self.assertNotEqual(i, 1)
    def test_erroring_subtest(self):
        with self.subTest('m', k='v'):
            raise KeyError('x')
    def test_skipped_subtest(self):
        with self.subTest(i=0):
            self.skipTest('why')
    def test_passing_subtests(self):
        for i in range(2):
            with self.subTest(i=i):
                pass
class Other(unittest.TestCase):
    @unittest.expectedFailure
    def test_expected_failure(self):
        raise ValueError('reason')
    def test_failure_then_cleanup_error(self):
        self.addCleanup(lambda: 1 / 0)
        self.fail('primary')
    def test_pass(self):
        pass
'''

# The rows the recorder wrote before DS-374 for FIXTURE plus a module that fails to import.
BEFORE = {
    'test_fixture.Sub.test_passing_subtests': {'outcome': 'pass'},
    'test_fixture.Sub.test_skipped_subtest (i=0)': {'outcome': 'skip', 'signature': 'skip: why'},
    'test_fixture.Other.test_expected_failure': {'outcome': 'expected_failure'},
    'test_fixture.Other.test_failure_then_cleanup_error': {'outcome': 'error',
                                                            'signature': 'ZeroDivisionError: division by zero'},
    'test_fixture.Other.test_pass': {'outcome': 'pass'},
    'unittest.loader._FailedTest.test_noimport': {'outcome': 'error',
                                                   'signature': 'ImportError: Failed to import test module: test_noimport'},
}


class RecorderFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'test_fixture.py').write_text(textwrap.dedent(FIXTURE))
            Path(tmp, 'test_noimport.py').write_text('import module_that_does_not_exist_ds374\n')
            suite = unittest.TestLoader().discover(tmp, pattern='test_*.py', top_level_dir=tmp)
            cls.result = census.Recorder()
            suite.run(cls.result)
            sys.modules.pop('test_fixture', None)
        cls.rows = cls.result.rows

    def test_one_failing_subtest_is_reported_as_failed(self):
        self.assertEqual(self.rows['test_fixture.Sub.test_one_failing_subtest'],
                         {'outcome': 'fail', 'signature': 'AssertionError: 1 == 1', 'from_subtests': 1})
        self.assertEqual(self.rows['test_fixture.Sub.test_one_failing_subtest[i=1]'],
                         {'outcome': 'fail', 'signature': 'AssertionError: 1 == 1',
                          'subtest_of': 'test_fixture.Sub.test_one_failing_subtest'})
        self.assertEqual(self.rows['test_fixture.Sub.test_one_failing_subtest[i=0]']['outcome'], 'pass')

    def test_erroring_subtest_counts_the_test_as_failed(self):
        self.assertEqual(self.rows["test_fixture.Sub.test_erroring_subtest[m k='v']"]['outcome'], 'error')
        self.assertEqual(self.rows['test_fixture.Sub.test_erroring_subtest']['outcome'], 'fail')

    def test_passing_subtests_leave_the_test_passing(self):
        self.assertEqual(self.rows['test_fixture.Sub.test_passing_subtests'], {'outcome': 'pass'})

    def test_second_event_is_kept(self):
        row = self.rows['test_fixture.Other.test_failure_then_cleanup_error']
        self.assertEqual((row['outcome'], row['signature']), ('fail', 'AssertionError: primary'))
        self.assertEqual(row['also'], [{'outcome': 'error', 'signature': 'ZeroDivisionError: division by zero'}])

    def test_expected_failure_and_import_cause_are_kept(self):
        self.assertEqual(self.rows['test_fixture.Other.test_expected_failure']['signature'], 'ValueError: reason')
        self.assertEqual(self.rows['unittest.loader._FailedTest.test_noimport']['cause'],
                         "ModuleNotFoundError: No module named 'module_that_does_not_exist_ds374'")

    def test_before_ds374_rebuilds_the_earlier_rows(self):
        self.assertEqual(census.before_ds374(self.rows), BEFORE)


if __name__ == '__main__':
    unittest.main()


class BridgeClasses(unittest.TestCase):
    def test_newly_visible_rows_are_classified(self):
        import bridge
        parent = {'outcome': 'fail', 'signature': 'AssertionError: x', 'from_subtests': 1}
        sub = {'outcome': 'fail', 'signature': 'AssertionError: x', 'subtest_of': 'm.C.test_a'}
        head = {'commit': 'h', 'results': {'current': {'d': {
            'm.C.test_a': parent, 'm.C.test_a[i=1]': sub,
            'm.C.test_a[i=0]': {'outcome': 'pass', 'subtest_of': 'm.C.test_a'},
            'm.C.test_b': parent, 'm.C.test_b[i=1]': dict(sub, subtest_of='m.C.test_b'),
            'm.C.test_c': {'outcome': 'pass'}}}}}
        pre = {'commit': 'p', 'results': {'current': {'d': {'m.C.test_a': parent, 'm.C.test_a[i=1]': sub}}}}
        out = bridge.bridge(head, pre, {'m.C.test_b': {'class': 'FA cause', 'cause': 'step'}})
        self.assertEqual(out['passing_subtests_newly_listed'], 1)
        self.assertEqual({r['test']: r['class'] for r in out['rows']},
                         {'m.C.test_a': 'baseline at ff82869c', 'm.C.test_a[i=1]': 'baseline at ff82869c',
                          'm.C.test_b': 'FA cause', 'm.C.test_b[i=1]': 'UNCLASSIFIED'})


class PathNormalization(unittest.TestCase):
    def test_root_and_tempfile_paths_are_normalized(self):
        import census
        root = '/tmp/claude-0/x/scratchpad/wt-head'
        rows = {"m.C.test_a[out=PosixPath('/tmp/tmpf82ikmr1/repo')]": {
            'outcome': 'fail', 'signature': 'ValueError: source drift: %s/design/a.json' % root,
            'subtest_of': 'm.C.test_a', 'also': [{'outcome': 'error', 'signature': 'OSError: %s/b' % root}]}}
        out = census.normalize_rows(rows, root)
        self.assertEqual(out, {"m.C.test_a[out=PosixPath('<TMP>/repo')]": {
            'outcome': 'fail', 'signature': 'ValueError: source drift: <ROOT>/design/a.json',
            'subtest_of': 'm.C.test_a', 'also': [{'outcome': 'error', 'signature': 'OSError: <ROOT>/b'}]}})
