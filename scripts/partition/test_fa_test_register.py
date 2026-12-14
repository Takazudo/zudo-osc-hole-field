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
        # FA stage 1b steps 2 and 3 (DS-363). Old value: 4 superseded rows. New value: 8. Reason: the three live GH
        # packer tests of test_connector_packing35 and the test_gh_stable class now stop at the SUB crossing set.
        # FA stage 1c (DS-362 (1), DS-375). Old value: 8. New value: 6. Reason: the K source-rotation and the P
        # package-count tests are rebound to FH12 values and pass (old rows kept in history).
        # FA stage 1c (DS-376 (4)). Old value: 6. New value: 0. Reason: the two test_peripheral_ground_source rows and
        # the four DS-363 packer rows are retired as historical (wire-harness design) and replayed at their pins.
        self.assertEqual(sum(r['row'] == 'superseded' for r in rows), 0)
        for r in rows:
            self.assertIn(r['row'], ('superseded', 'baseline', 'baseline_unchanged'))
            if r['row'] == 'superseded':
                self.assertEqual(r['pre_fa'], {'outcome': 'pass'})
                self.assertTrue(r['cause'].strip() and r['closes'].startswith('stage 1c'))
            if r['row'] == 'baseline':
                self.assertNotEqual(r['pre_fa']['signature'], r['signature'])
            if r['row'] == 'baseline_unchanged':
                self.assertEqual(r['pre_fa']['signature'], r['signature'])
        # DS-376 (4). Old: the cross-source row was read from the open module rows. New: from the open rows or the
        # retired history rows. Reason: the row is retired with its module; the decisions it records are unchanged.
        cross = [r for r in rows + [h['old'] for h in self.register['history'] if h['decision'] == 'DS-376 (4)']
                 if 'ground contacts' in r['signature']]
        self.assertEqual([r['decisions'] for r in cross], [['DS-362', 'DS-361']])

    def test_each_module_fails_exactly_as_registered(self):
        for module in self.register['modules']:
            with self.subTest(module=module['module']):
                got = outcomes(module['module'])
                for test_id, row in module['expected'].items():
                    self.assertEqual({k: got.get(test_id, {}).get(k) for k in ('outcome', 'signature')},
                                     {'outcome': row['outcome'], 'signature': row['signature']}, test_id)
                # DS-376 (4). Old: every other test of the module passes. New: every other test except the module's
                # `retired_tests`. Reason: those are retired rows (history), replayed at their pin by frozen_studies.py.
                others = {t: r for t, r in got.items()
                          if t not in module['expected'] and t not in module.get('retired_tests', ())}
                if module.get('whole_module'):
                    self.assertEqual(set(got), set(module['expected']))
                    continue
                self.assertTrue(others)
                self.assertEqual({t: r['outcome'] for t, r in others.items() if r['outcome'] != 'pass'}, {})

    def test_stale_after_cutout_fails_exactly_as_registered(self):
        """DS-372: each registered stale test fails in exactly its pinned way and every other test of its module passes;
        the mechanics module needs scipy (throwaway uv environment) and is skipped without it."""
        import importlib.util
        for module in self.register['stale_after_cutout']['modules']:
            with self.subTest(module=module['module']):
                self.assertEqual(module['pre_fa'], {'outcome': 'pass'})
                self.assertTrue(module['cause'].strip() and module['closes'].strip())
                name = module['module']
                if name == 'test_stack_mechanics':
                    if importlib.util.find_spec('scipy') is None:
                        continue
                    sys.path.insert(0, str(ROOT / 'scripts/stack/mechanics'))
                got = outcomes(name)
                prefix = '' if name == 'test_stack_mechanics' else name + '.'
                exp = {prefix + k if not k.startswith(prefix) else k: v for k, v in module['expected'].items()}
                self.assertEqual({t: got.get(t) for t in exp}, exp)
                self.assertEqual({t: r['outcome'] for t, r in got.items() if t not in exp and r['outcome'] != 'pass'}, {})

    def test_joint_design_pins_fail_exactly_as_registered(self):
        """DS-362 (3): joint-design.json is not refreshed; its source-pin test fails in exactly the pinned subtests."""
        section = self.register['stale_pending_reevaluation']
        self.assertEqual(section['decision'], 'DS-362 (3)')
        for row in section['rows']:
            self.assertTrue(row['cause'].strip() and row['closes'].strip())
            self.assertEqual(set(row['source_changes']), set(row['subtest_signatures']))
            sys.path.insert(0, str(ROOT / row['directory']))
            got = outcomes(row['module'])
            # DS-374: the recorder now lists each subtest as `test_id[source='S-...']`.
            failed = {t: r for t, r in got.items() if r['outcome'] != 'pass'}
            subs = {f"{row['test']}[source={s!r}]": {'outcome': 'fail', 'signature': g, 'subtest_of': row['test']}
                    for s, g in row['subtest_signatures'].items()}
            parent = {'outcome': 'fail', 'signature': next(iter(row['subtest_signatures'].values())),
                      'from_subtests': len(subs)}
            self.assertEqual(failed, {**subs, row['test']: parent})

    def test_gh_stable_left_passes_by_construction_at_step_2(self):
        # FA stage 1b steps 2 and 3 (DS-363). Old: test_gh_stable registered as passing by construction (DS-362 (4)).
        # New: a superseded row with its step 2 signature. Reason: DS-363 registers it so; the test itself is unchanged.
        self.assertNotIn('passes_by_construction', self.register)
        moved = [h for h in self.register['history'] if h['decision'] == 'DS-363' and 'test' not in h]
        self.assertEqual([r['module'] for h in moved for r in h['old']], ['scripts.checks.test_gh_stable'])
        # DS-376 (4). Old: read from the open module row. New: read from its retired history row. Same checks.
        self.assertNotIn('scripts.checks.test_gh_stable', [m['module'] for m in self.register['modules']])
        old = [h['old'] for h in self.register['history'] if h['decision'] == 'DS-376 (4)' and 'module_row' in h['old']]
        self.assertEqual([o['module_row']['module'] for o in old], ['scripts.checks.test_gh_stable'])
        self.assertTrue(old[0]['module_row']['whole_module'])
        self.assertEqual({o['signature'] for o in old}, {'ValueError: GH header slots run short for /O2/SUB_SEL_A'})

    def test_retired_rows_replay_at_their_pins_and_no_gate_reads_them(self):
        """DS-376 (4): each retired row is closed, labelled, and pinned in frozen-studies.json, which current-tree
        discovery leaves out; the replay itself is scripts/checks/frozen_studies.py replay."""
        studies = {s['path']: s for s in json.loads((ROOT / 'scripts/checks/frozen-studies.json').read_text())['studies']}
        retired = [h for h in self.register['history'] if h['decision'] == 'DS-376 (4)']
        self.assertEqual(len(retired), 6)
        open_ids = {t for m in self.register['modules'] for t in m['expected']}
        for h in retired:
            with self.subTest(h['test']):
                new = h['new']
                self.assertEqual((new['row'], new['status'], new['label']),
                                 ('retired', 'retired, historical, DS-376', 'historical, wire-harness design'))
                study = studies[new['replay']['path']]
                self.assertEqual((study['commit'], study['superseded_by']),
                                 (new['replay']['commit'], new['replay']['superseded_by']))
                self.assertNotIn(h['test'], open_ids)

    def test_ci_baseline_rows_have_cause_owner_and_closing_step(self):
        """DS-398 (5): every failing row of the R10 baseline census has a cause, an owner task and a closing step, and
        the count rise from running every discovery root is recorded once as made visible, not as a regression."""
        section = self.register['ci_baseline_rows']
        self.assertEqual(section['decision'], 'DS-398 (5)')
        record = json.loads((ROOT / section['baseline_census']).read_text())
        self.assertEqual(section['made_visible'], record['made_visible'])
        rows = section['rows']
        self.assertEqual(len(rows), record['failing_rows']['current'])
        self.assertEqual(len({(r['directory'], r['test']) for r in rows}), len(rows))
        self.assertEqual(sum(r['visibility'] == 'made visible by DS-398 (5)' for r in rows),
                         record['made_visible']['rows_made_visible'])
        for r in rows:
            with self.subTest(r['test']):
                self.assertIn(r['outcome'], ('fail', 'error'))
                self.assertIn(r['owner'], section['owners'])
                self.assertIn(r['visibility'], ('visible before DS-398 (5)', 'made visible by DS-398 (5)'))
                self.assertIn(r['status'], ('open', 'closed'))
                self.assertTrue(r['cause'].strip() and r['closes'].strip() and r['signature'].strip())

    def test_ds398_retired_rows_replay_at_their_pins(self):
        """DS-398 (2), (4): each retired CI baseline row is closed, labelled historical and pinned in
        frozen-studies.json at the parent of the commit that superseded it; current-tree discovery leaves it out."""
        studies = {s['path']: s for s in json.loads((ROOT / 'scripts/checks/frozen-studies.json').read_text())['studies']}
        retired = [h for h in self.register['history'] if h['decision'] in ('DS-398 (2)', 'DS-398 (4)')]
        rows = {r['directory'] + ': ' + r['test']: r for r in self.register['ci_baseline_rows']['rows']}
        for h in retired:
            with self.subTest(h['test']):
                new = h['new']
                self.assertEqual((new['row'], new['status']), ('retired', 'retired, historical, ' + h['decision']))
                self.assertTrue(new['label'].startswith('historical, '))
                study = studies[new['replay']['path']]
                self.assertEqual((study['commit'], study['superseded_by']),
                                 (new['replay']['commit'], new['replay']['superseded_by']))
                self.assertEqual(rows[h['test']]['status'], 'closed')

    def test_ds407_fixings_rows_are_closed_with_history(self):
        """DS-407 (4): the four test_fixings rows that pass after 5c047746 are closed, each with one history entry."""
        names = {'test_fixings.PlantedFindings.test_ceramic_without_listed_move',
                 'test_fixings.RuledList.test_the_ruled_list_passes_the_checker',
                 'test_fixings.Staleness.test_regenerated_json_equals_the_retained_file',
                 'test_fixings.Staleness.test_regenerated_readme_equals_the_retained_file'}
        rows = {r['test']: r for r in self.register['ci_baseline_rows']['rows']
                if r['directory'] == 'scripts/stack/fixings'}
        self.assertTrue(names <= set(rows))
        self.assertEqual({t for t in names if rows[t]['status'] != 'closed'}, set())
        history = [h for h in self.register['history'] if h['decision'] == 'DS-407' and h.get('field') == 'status']
        self.assertEqual(sorted(h['test'] for h in history), sorted('scripts/stack/fixings: ' + t for t in names))
        for h in history:
            self.assertEqual((h['old'], h['new']), ('open', 'closed'))
            self.assertEqual(h['reason'], 'fixed on wt-b by 5c047746 (fixings.py and procedure.py regenerated)')

    def test_control_package_gap_is_gh_headers_only(self):
        from scripts.pcbgen.prerequisite_package_fields import project
        # FA stage 1c (DS-362 (1), DS-375): the row is closed by its rebind and kept in history; the gap is read there.
        # Old: read from the open module row. New: read from the module row or the history row. Same checks.
        rows = [r for m in self.register['modules'] for r in m['expected'].values()] + \
            [h['old'] for h in self.register['history'] if isinstance(h.get('old'), dict)]
        row = next(r for r in rows if 'control_packages' in r)
        gap = row['control_packages']
        packages = {p['ref']: p['native_fields'] for p in
                    project('schematic/boards/osc-control.net', 'boards/osc-control')['packages']}
        self.assertEqual(len(packages), gap['now'])
        # FA stage 1b steps 2 and 3 (DS-363). Old: pre_fa - GH headers + flat-link parts == now. New: plus the two SUB
        # toggles that the step assigns to P. Reason: SW201 and SW401 move from the retired O2/O4 boards to P.
        self.assertEqual(gap['pre_fa'] - len(gap['removed_gh_headers']) + len(gap['added_flat_link_parts'])
                         + len(gap['added_sub_toggles']), gap['now'])
        self.assertEqual({r: packages[r]['MPN'] for r in gap['added_sub_toggles']}, gap['added_sub_toggles'])
        self.assertEqual(set(gap['removed_gh_headers']) & set(packages), set())
        self.assertEqual({r: packages[r]['MPN'] for r in gap['added_flat_link_parts']}, gap['added_flat_link_parts'])
        self.assertTrue(all(m.startswith(('FH12-', 'TW-04-')) for m in gap['added_flat_link_parts'].values()))
        self.assertFalse([r for r, f in packages.items() if 'GHS' in f['MPN']])


if __name__ == '__main__':
    unittest.main()
