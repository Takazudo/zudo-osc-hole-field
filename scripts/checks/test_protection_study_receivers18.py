"""The 18-receiver protection revision records true values, refuses unreviewed changes and keeps the gate OPEN."""
import contextlib
import copy
import io
import json
import unittest
from unittest import mock

from scripts.checks import protection_study_receivers18 as study


def current(path):
    return (study.ROOT / path).read_bytes()


def replaced(target, raw):
    return lambda path: raw if path == target else current(path)


def json_bytes(value):
    return (json.dumps(value, indent=2) + '\n').encode()


# Every boolean or window whose value changed, at its old and new value (DS-399 (3)).
CHANGED = {
    study.REPORTS['fast']: {
        '/hybrid_power_sensitivity/sixteen_precision_at_current_ramp/strict_limiter_window_mA/+12V': (100, 0),
        '/hybrid_power_sensitivity/sixteen_precision_at_future_slower_ramp/strict_limiter_window_mA/+12V': (200, 100),
        '/hybrid_power_sensitivity/all_82_drive_contacts_at_future_slower_ramp/strict_limiter_window_mA/+12V': (-200, -300),
    },
    study.REPORTS['integrated']: {
        '/population_and_budget/cases/4/strict_limiter_window_mA/-12V': (100, 0),
        '/population_and_budget/cases/4/arithmetic_windows_positive': (True, False),
        '/population_and_budget/cases/5/strict_limiter_window_mA/-12V': (200, 100),
    },
    study.REPORTS['precision']: {
        '/full_population_LED_screen/precision_paired_LED_load_alone_exceeds_entire_rail_maximum': (True, False),
        **{f'/mixed_LED_and_input_switch_sensitivity/{case}/{field}': value
           for case in ('without_input_switch_substitution', 'with_conditioned_exact_110_input_switch_substitution')
           for field, value in (('physical_ceiling_minus_unrounded_demand_mA/-12V', (152.33999999999992, 52.33999999999992)),
                                ('positive_limiter_window_mA/-12V', (100, 0)),
                                ('original_strict_limiter_windows_met_arithmetically', (True, False)))},
    },
}


class ProtectionStudyReceivers18(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(study.RECORD.read_text())

    def test_record_equals_a_fresh_derivation(self):
        self.assertEqual(self.record, json.loads(study.body(study.derive())))

    def test_protection_gate_is_open_and_nothing_is_release_ready(self):
        gate = self.record['gate']
        self.assertEqual((gate['protection_gate'], gate['release_ready']), ('OPEN', False))
        self.assertIsNone(gate['audit_selected_topology'])
        self.assertTrue(gate['audit_status'].startswith('BLOCKED'))
        self.assertGreater(gate['audit_open_gates'], 0)
        self.assertFalse(any(gate['protection_implemented'].values()))
        text = study.body(self.record).lower()
        for word in ('validated', 'qualified', 'released', 'order-ready'):
            self.assertNotIn(word, text)

    def test_every_changed_boolean_and_window_is_pinned_with_its_reason(self):
        for report, rows in self.record['values'].items():
            changed = {r['pointer']: (r['old'], r['new']) for r in rows if r['old'] != r['new']}
            self.assertEqual(changed, CHANGED[report], report)
            for row in rows:
                self.assertEqual(row['reason'] == 'unchanged', row['old'] == row['new'], row)

    def test_unchanged_windows_stay_at_their_values(self):
        rows = {r['pointer']: r for r in self.record['values'][study.REPORTS['fast']]}
        self.assertEqual(rows['/hybrid_power_sensitivity/sixteen_precision_at_current_ramp/strict_limiter_window_mA/-12V']['new'], 0)
        self.assertEqual(rows['/hybrid_power_sensitivity/sixteen_resistive_pullups_at_negative_signal_sensitivity/'
                              'strict_limiter_window_mA/+12V']['new'], -100)

    def test_failing_candidate_cases_fail_the_instrument_source_acceptance(self):
        verdicts = {row['case']: row['verdict'] for rows in self.record['candidate_acceptance'].values() for row in rows}
        failing = {case for case, verdict in verdicts.items() if verdict == study.FAILS}
        self.assertEqual(failing, {'fast sixteen_precision_at_current_ramp', 'fast all_82_drive_contacts_at_future_slower_ramp',
                                   'fast sixteen_resistive_pullups_at_negative_signal_sensitivity',
                                   'integrated 100 packages at 10 ms',
                                   'precision mixed LED without_input_switch_substitution',
                                   'precision mixed LED with_conditioned_exact_110_input_switch_substitution'})
        self.assertEqual(study.FAILS, "fails the instrument's source acceptance (current_limit_contract) in this case")
        self.assertNotIn('not a requirement', study.body(self.record))

    def test_adopted_design_meets_the_contract_and_a_zero_window_is_a_stop(self):
        adopted = self.record['adopted_design']
        self.assertEqual(adopted['strict_window_mA'], {'+12V': 100, '-12V': 100, '+5V': 100})
        self.assertEqual(adopted['headroom_to_physical_ceiling_mA'], {'+12V': 150.36, '-12V': 152.34, '+5V': 137.6})
        supply = json.loads(current(study.SUPPLY))
        supply['selected_requirement']['minimum_transient_mA']['-12V'] = 2000
        with self.assertRaisesRegex(ValueError, 'STOP: the adopted design has no strict window'):
            study.adopted_design(supply)

    def test_definitions_quote_the_study_and_the_contract(self):
        contract = json.loads(current(study.SUPPLY))['contract']['source_requirement']['current_limit_contract']
        self.assertIn(study.DEFINITIONS['strict_window']['meaning_quote'], contract)
        note = current('design/power/precision-output-cell-work-note.md').decode()
        first, last = study.DEFINITIONS['physical_ceiling']['meaning_quote'].split(' ... ')
        self.assertIn(first, note)
        self.assertIn(last, note)
        self.assertIn('physical_ceiling_minus_unrounded_demand_mA', current('scripts/checks/precision_output_cell.py').decode())

    def test_standing_headroom_check_is_pinned_and_negative_headroom_is_a_stop(self):
        standing = self.record['standing_headroom_check']
        self.assertEqual(standing['by_rail_minimum_mA'], {'+12V': 50.36, '-12V': 52.34, '+5V': 137.6})
        self.assertEqual((standing['minimum']['case'], standing['minimum']['rail']),
                         ('fast sixteen_precision_at_current_ramp', '+12V'))
        self.assertEqual({(e['case'], e['rail']) for e in standing['negative_at_study_base']},
                         {('fast all_82_drive_contacts_at_future_slower_ramp', '+12V'),
                          ('fast all_82_drive_contacts_at_future_slower_ramp', '-12V'),
                          ('fast sixteen_resistive_pullups_at_negative_signal_sensitivity', '+12V'),
                          ('fast sixteen_resistive_pullups_at_negative_signal_sensitivity', '-12V')})
        base = {n: json.loads(study.at(study.BASE, p)) for n, p in study.REPORTS.items()}
        now = {n: json.loads(current(p)) for n, p in study.REPORTS.items()}
        maximum = json.loads(current(study.SUPPLY))['contract']['source_requirement']['maximum_delivered_current_mA']
        for added, stop in ((40, False), (60, True)):
            more = copy.deepcopy(now)
            more['fast']['hybrid_power_sensitivity']['sixteen_precision_at_current_ramp']['unrounded_transient_mA']['+12V'] += added
            result = study.headroom(base, more, maximum, maximum)
            self.assertEqual(bool(result['stops']), stop, added)
            self.assertAlmostEqual(result['by_rail_minimum_mA']['+12V'], 50.36 - added, places=6)

    def test_e20_open_items(self):
        items = [row['item'] for row in self.record['e20_open_items']]
        self.assertEqual(items[:3], ['±12 V strict limiter window 0 mA for the current candidates',
                                     'headroom to the physical ceiling 50 mA', 'all_82 case at −300 mA'])
        by_item = {row['item']: row for row in self.record['e20_open_items']}
        self.assertEqual(by_item['headroom to the physical ceiling 50 mA']['value_mA'],
                         {k: v for k, v in self.record['standing_headroom_check']['by_rail_minimum_mA'].items() if k != '+5V'})
        all_82 = next(r for r in self.record['candidate_acceptance'][study.REPORTS['fast']]
                      if r['case'] == 'fast all_82_drive_contacts_at_future_slower_ramp')
        self.assertEqual(by_item['all_82 case at −300 mA']['strict_window_mA'], all_82['strict_window_mA']['+12V'])
        self.assertEqual(by_item['all_82 case at −300 mA']['headroom_to_physical_ceiling_mA'],
                         all_82['headroom_to_physical_ceiling_mA']['+12V'])

    def test_population_change_names_the_twelve_selector_receivers(self):
        removed = self.record['population_change']['removed_receivers']
        self.assertEqual(sorted(removed), sorted(study.REMOVED_RECEIVERS))
        self.assertEqual({tuple(v) for v in removed.values()},
                         {(f'SW{n}01.{pin}',) for n in (2, 4) for pin in range(2, 8)})
        self.assertEqual(self.record['population_change']['reference_receivers'], {'old': 30, 'new': 18})

    def test_unreviewed_bound_input_change_is_rejected(self):
        raw = current('design/power/protection59-sources.json') + b'\n'
        with self.assertRaisesRegex(ValueError, 'Unreviewed bound input change; a new study is required'):
            study.derive(current_bytes=replaced('design/power/protection59-sources.json', raw))

    def test_reviewed_set_must_equal_the_observed_change_set(self):
        extra = dict(study.REVIEWED, **{'scripts/kicad/run.sh': 'not changed'})
        with mock.patch.object(study, 'REVIEWED', extra):
            with self.assertRaisesRegex(ValueError, 'Recorded revision inputs differ'):
                study.derive()

    def test_receiver_change_beyond_the_twelve_is_rejected(self):
        audit = json.loads(current(study.AUDIT))
        audit['reference_receivers'] = audit['reference_receivers'][1:]
        with self.assertRaisesRegex(ValueError, 'Reference receivers changed beyond'):
            study.derive(current_bytes=replaced(study.AUDIT, json_bytes(audit)))

    def test_consumed_standard_field_change_is_rejected(self):
        standard = json.loads(current('design/standard/electrical-standard.json'))
        standard['signals']['output_series_ohm'] = 999
        with self.assertRaisesRegex(ValueError, 'Consumed standard field changed: signals'):
            study.derive(current_bytes=replaced('design/standard/electrical-standard.json', json_bytes(standard)))

    def test_stale_producer_report_is_rejected(self):
        report = json.loads(current(study.REPORTS['integrated']))
        report['population_and_budget']['reference_connections'] = 30
        with self.assertRaisesRegex(ValueError, 'Producer report is not a fresh derivation'):
            study.derive(current_bytes=replaced(study.REPORTS['integrated'], json_bytes(report)))

    def test_headroom_command_reports_both_values_and_no_stop(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = study.main(['--headroom'])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertNotIn('STOP', text)
        self.assertIn("by rail {'+12V': 50.36, '-12V': 52.34, '+5V': 137.6}", text)
        self.assertIn('Candidate headroom to the physical ceiling: 50.36 mA (fast sixteen_precision_at_current_ramp, +12V)',
                      text)
        adopted = self.record['adopted_design']
        self.assertIn(f"Adopted design headroom to the physical ceiling (mA): {adopted['headroom_to_physical_ceiling_mA']}",
                      text)
        self.assertIn(f"strict window (mA): {adopted['strict_window_mA']}", text)
        self.assertIn('Protection gate OPEN; nothing release-ready; physical qualification NOT RUN', text)

    def test_study_base_is_scored_against_the_study_base_maximum(self):
        base = {n: json.loads(study.at(study.BASE, p)) for n, p in study.REPORTS.items()}
        now = {n: json.loads(current(p)) for n, p in study.REPORTS.items()}
        maximum = json.loads(current(study.SUPPLY))['contract']['source_requirement']['maximum_delivered_current_mA']
        self.assertEqual(study.base_maximum(lambda p: study.at(study.BASE, p)), maximum)
        lower = dict(maximum, **{'+12V': maximum['+12V'] - 1000})
        result = study.headroom(base, now, maximum, lower)
        self.assertIn(('fast sixteen_precision_at_current_ramp', '+12V'),
                      {(e['case'], e['rail']) for e in result['negative_at_study_base']})
        self.assertEqual(result['stops'], [])

    def test_e20_pullup_headroom_equals_its_derivation(self):
        row = next(r for r in self.record['candidate_acceptance'][study.REPORTS['fast']]
                   if r['case'] == 'fast sixteen_resistive_pullups_at_negative_signal_sensitivity')
        item = next(r for r in self.record['e20_open_items'] if r['item'].startswith('sixteen_resistive_pullups'))
        self.assertEqual(item['headroom_to_physical_ceiling_mA'], {'+12V': -74.76, '-12V': -73.44})
        self.assertEqual({r: round(v, 2) for r, v in row['headroom_to_physical_ceiling_mA'].items() if r != '+5V'},
                         item['headroom_to_physical_ceiling_mA'])
        report = json.loads(current(study.REPORTS['fast']))['hybrid_power_sensitivity'][
            'sixteen_resistive_pullups_at_negative_signal_sensitivity']
        maximum = json.loads(current(study.SUPPLY))['contract']['source_requirement']['maximum_delivered_current_mA']
        for rail, value in item['headroom_to_physical_ceiling_mA'].items():
            self.assertAlmostEqual(maximum[rail] - report['unrounded_transient_mA'][rail], value, places=2)
        self.assertEqual(item['strict_window_mA'], report['strict_limiter_window_mA']['+12V'])
        self.assertEqual(report['strict_limiter_window_mA']['-12V'], item['strict_window_mA'])

    def test_adopted_switch_population_change_is_rejected(self):
        audit = json.loads(current(study.AUDIT))
        self.assertEqual(study.switch_population(audit), {'TMUX7412FRRPR': 98, 'TMUX6112PWR': 12})
        for mpn, count in (('TMUX7412FRRPR', 97), ('TMUX6112PWR', 13)):
            mutated = copy.deepcopy(audit)
            next(g for g in mutated['current_switch_population']['groups'] if g['mpn'] == mpn)['count'] = count
            with self.assertRaisesRegex(ValueError, 'Adopted switch population changed'):
                study.derive(current_bytes=replaced(study.AUDIT, json_bytes(mutated)))


if __name__ == '__main__':
    unittest.main()
