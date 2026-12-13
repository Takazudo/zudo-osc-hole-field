"""Addendum 11 (DS-389 option (a), DS-390): the rebind of the ruled links on the gate record, with no search.
First run (T3): JL-K-JL-L03, JL-K-JL-L08 and P-K-P-L06.01.01. Second run (after the T4 scratch JL feasibility check
passed): all four, adding JL-K-JL-L07 at the 20.48 mm site with exactly two rows at 0.045 mm. The current c6 geometry
and output pins are the second run's; every other link keeps its digest; the all-links disqualifier holds; a rerun
reproduces every file (no KiCad, no network)."""
import copy
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import links_gate_c6 as c6  # noqa: E402
import link_rebind_t3 as t3  # noqa: E402

T3 = json.loads(t3.T3_RECORD.read_text())
REC = json.loads(t3.RECORD.read_text())
GATE = json.loads(t3.GATE.read_text())
FA = json.loads((ROOT / 'scripts/stack/studies/fa_stage1b/records/c6-rebind.json').read_text())


class FirstRun(unittest.TestCase):
    def test_applied_and_ruled(self):
        self.assertEqual(T3['applied'], ['JL-K-JL-L03', 'JL-K-JL-L08', 'P-K-P-L06.01.01'])
        self.assertEqual(list(T3['not_yet_applied']), ['JL-K-JL-L07'])

    def test_follows_the_fa_rebind(self):
        self.assertEqual(T3['old_pins'], {'geometry': FA['new_source_pins']['geometry'],
                                          'output_links': FA['new_output_links_sha256']})

    def test_closed_rows(self):
        self.assertEqual(T3['open_findings']['listed_for_the_applied'], [])
        self.assertEqual(len(T3['open_findings']['removed']), 7)
        self.assertEqual(T3['open_findings']['total_rows'], 3)


class SecondRun(unittest.TestCase):
    def test_applied_and_ruled(self):
        self.assertEqual(REC['applied'], ['JL-K-JL-L03', 'JL-K-JL-L07', 'JL-K-JL-L08', 'P-K-P-L06.01.01'])
        self.assertEqual(REC['not_yet_applied'], {})
        self.assertEqual(t3.APPLIED, t3.RULED)

    def test_follows_the_first_run(self):
        self.assertEqual(REC['old_pins'], T3['new_pins'])
        self.assertTrue(REC['first_run']['new_pins_are_this_run_old_pins'])

    def test_feasibility_passed_first(self):
        f = json.loads(t3.FEASIBILITY.read_text())
        self.assertEqual(f['verdict'], 'PASS')
        self.assertEqual(REC['feasibility']['verdict'], 'PASS')
        self.assertEqual(REC['feasibility']['seven_seated'], sorted(['U109', 'U3201', 'U3202', 'C118', 'C3204', 'C3206', 'C3207']))
        self.assertEqual(REC['feasibility']['scratch_gate'], {'errors': 0, 'schematic_parity': 0})

    def test_pins_equal_the_record_and_the_gate(self):
        self.assertEqual(REC['new_pins'], {'geometry': c6.SOURCE_GEOMETRY_SHA256, 'output_links': c6.OUTPUT_LINKS_SHA256})
        self.assertEqual(c6.geometry_digest(GATE), c6.SOURCE_GEOMETRY_SHA256)
        self.assertEqual(c6.digest(GATE['links']), c6.OUTPUT_LINKS_SHA256)
        self.assertTrue(c6.valid_record(GATE))
        self.assertEqual(GATE['c6']['signal_sha256'], c6.SOURCE_SIGNAL_SHA256)

    def test_per_link_digests_recompute(self):
        by = {x['id']: x for x in GATE['links']}
        for lid, row in REC['rebound_links'].items():
            self.assertEqual(t3.link_digest(by[lid]), row['link_geometry_digest']['new'], lid)
            self.assertTrue(row['signals_and_contacts_unchanged'], lid)
            self.assertTrue(row['all_links']['passed'], lid)
            if lid == 'JL-K-JL-L07':
                self.assertNotEqual(row['link_geometry_digest']['old'], row['link_geometry_digest']['new'])
                self.assertTrue(row['cause'].startswith('DS-390'))
                self.assertEqual(row['new']['slot_centre'], [64.42, 131.61])
                self.assertEqual(row['new']['direction'], '-x')
                self.assertEqual({tuple(x) for x in row['new']['gate_screens']}, t3.L07_ROWS)
            else:
                # already rebound by the first run: the second run reproduces it
                self.assertEqual(row['link_geometry_digest']['new'], T3['rebound_links'][lid]['link_geometry_digest']['new'], lid)
                self.assertEqual(row['link_geometry_digest']['old'], row['link_geometry_digest']['new'], lid)
                self.assertEqual(row['new']['gate_screens'], [], lid)

    def test_other_links_and_checks(self):
        self.assertTrue(REC['other_links']['digests_byte_equal'])
        self.assertEqual(REC['other_links']['compared'], len(GATE['links']) - 4)
        self.assertTrue(REC['signal_and_positions_unchanged']['signal_digest_equal'])
        self.assertTrue(REC['signal_and_positions_unchanged']['positions_equal'])
        self.assertEqual(REC['links_gate_check']['on_the_applied_links'], [])
        self.assertEqual(REC['links_gate_check']['new_on_other_links'], [])
        for lid, row in REC['gate_check_4'].items():
            self.assertLessEqual(row['ratio'], 1.0, lid)
        for lid, row in REC['k_outline'].items():
            self.assertGreaterEqual(min(row['field_margin_mm'].values()), 0.3 - 1e-9, lid)
            self.assertGreaterEqual(row['slot_web_mm'], 2.0 - 1e-9, lid)
            self.assertTrue(row['slot_fillet']['passed'], lid)

    def test_l07_rows(self):
        got = {(x['screen'], x['depth_mm']) for x in REC['open_findings']['listed_for_the_applied']}
        self.assertEqual(got, t3.L07_ROWS)
        self.assertEqual(REC['open_findings']['total_rows'], 2)
        self.assertEqual(sorted((x['screen'][-4:], x['depth_mm']) for x in REC['open_findings']['removed']),
                         [('J407', 0.275), ('J407', 2.475), ('J408', 1.505)])
        opts = json.loads(t3.OPTIONS.read_text())['position_rebinds']['open_findings']
        self.assertEqual({f['status'] for f in opts}, {t3.L07_ROW_STATUS})

    def test_k_reseat_list(self):
        k = REC['k_reseat']
        self.assertIn('C2125', k['by_link']['JL-K-JL-L07'])
        self.assertEqual(k['no_ds339_position_in_T1'], ['C2125'])
        self.assertEqual(k['all'], sorted({x for v in k['by_link'].values() for x in v}))


class Guards(unittest.TestCase):
    def test_mutation_outside_the_rebinds_fails(self):
        by = {x['id']: x for x in GATE['links']}
        bad = copy.deepcopy(by)
        lid = 'JL-K-JL-L04'
        bad[lid]['geometry']['slot'] = [v + 0.1 for v in bad[lid]['geometry']['slot']]
        with self.assertRaises(ValueError):
            t3.guard_others(by, bad)
        self.assertTrue(all(t3.guard_others(by, copy.deepcopy(by)).values()))

    def test_rebinds_outside_applied_refused(self):
        rb = {lid: {} for lid in t3.APPLIED + ('JL-K-JL-L04',)}
        with self.assertRaises(ValueError):
            t3.rebuild(None, GATE, rb)

    def test_l07_expectation_is_two_rows_at_0045(self):
        self.assertEqual(t3.L07_ROWS, {('first 4.0 mm of the front tail on panel hardware J408', 0.045),
                                       ('first 4.0 mm of the front tail on panel hardware J409', 0.045)})
        # DS-392 (3): old 'pad measurement pending (T4, oracle, real pad copper)'; new: the recorded-compromise text;
        # reason: the oracle measured 0.255 mm to pad copper against the 0.3 mm screen margin.
        self.assertEqual(t3.L07_ROW_STATUS, 'recorded compromise: 0.255 mm measured to pad copper against the 0.3 mm screen margin, short by 0.045 mm (DS-392)')
        self.assertEqual((t3.L07_COMPROMISE['measured_gap_mm'], t3.L07_COMPROMISE['screen_margin_mm'],
                          t3.L07_COMPROMISE['short_by_mm'], t3.L07_COMPROMISE['package']), (0.255, 0.3, 0.045, 'E20'))

    def test_k_slot_list(self):
        slots = json.loads(t3.K_SLOTS.read_text())
        self.assertEqual(slots['counts'], {'slots': 61, 'notches': 1})
        self.assertEqual(slots, json.loads(json.dumps(dict(t3.k_slots(GATE), source_sha256=slots['source_sha256']))))
        notch = [i for i in slots['items'] if i['kind'] == 'notch']
        self.assertEqual([(i['id'], i['open_side']) for i in notch], [('JL-K-JL-L05', '-x')])


# DS-397: the board-derived link fields; the rebuilt record is compared with exactly these held at their stored values.
BOARD_DERIVED = ('displaced', 'cost', 'under_tails')


class FixedPoint(unittest.TestCase):
    """DS-396 (2), DS-397. Old: one test, `link_rebind_t3.py --check` reproduces every file byte for byte. New: three
    parts. The from/to history of link-rebind-l07.json is an event record and is never rewritten (--check skips it);
    positions, signals, slots, options and the c6 pins are a fixed point on the current boards with the three
    board-derived fields held; those fields are listed as a difference. Reason: after the T4 JL re-seat the boards
    moved, and the c6 geometry and output-link digests hash the board-derived fields (T7 splits them, DS-378)."""

    @classmethod
    def setUpClass(cls):
        cls.doc, cls.gopts, _, cls.slots, cls.pins = t3.build_from_rebound()
        cls.stored = json.loads(t3.GATE.read_text())

    def held(self):
        doc = copy.deepcopy(self.doc)
        for old, new in zip(self.stored['links'], doc['links']):
            self.assertEqual(old['id'], new['id'])
            for key in BOARD_DERIVED:
                if key in old or key in new:
                    new[key] = old.get(key)
        return doc

    def test_signal_and_position_pins_hold_with_nothing_held(self):
        self.assertEqual(c6.signal_digest(self.doc), c6.SOURCE_SIGNAL_SHA256)
        # SOURCE_POSITIONS_SHA256 pins the positions of the source record before the c6 pass (links_gate_c6.apply);
        # the rebound record is after it, so its positions are compared with the stored record's, nothing held.
        self.assertEqual(c6.digest([x['positions'] for x in self.doc['links']]),
                         c6.digest([x['positions'] for x in self.stored['links']]))
        self.assertEqual(c6.SOURCE_POSITIONS_SHA256, 'f1d03b6ab6aadfc2530d6e22b0596598d51a468bdcaff978152f5ec85acd94a6')

    def test_c6_pins_hold_with_exactly_the_board_derived_fields_held(self):
        doc = self.held()
        self.assertEqual(c6.geometry_digest(doc), c6.SOURCE_GEOMETRY_SHA256)
        self.assertEqual(c6.digest(doc['links']), c6.OUTPUT_LINKS_SHA256)
        # every other field of every link is byte-equal: a fourth field that would need holding fails here (STOP)
        self.assertEqual([[k for k in set(a) | set(b) if a.get(k) != b.get(k)] for a, b in zip(self.stored['links'], doc['links'])
                          if a != b], [])

    def test_options_and_slots_are_a_fixed_point(self):
        self.assertEqual(t3.OPTIONS.read_text(), json.dumps(self.gopts, indent=1, ensure_ascii=False) + '\n')
        stored = json.loads(t3.K_SLOTS.read_text())
        self.assertEqual({k: v for k, v in self.slots.items() if k != 'source_sha256'},
                         {k: v for k, v in stored.items() if k != 'source_sha256'})

    def test_board_derived_differences_are_listed(self):
        diff = {}
        for old, new in zip(self.stored['links'], self.doc['links']):
            changed = {k: {'old': old.get(k), 'new': new.get(k), 'cause': 'boards moved in T4 and T5'}
                       for k in BOARD_DERIVED if old.get(k) != new.get(k)}
            if changed:
                diff[old['id']] = changed
        # listed, not a failure until T7 regenerates the gate once (DS-378, DS-397); T5 changes the cause and the set
        print('board-derived differences:', json.dumps(diff, sort_keys=True))
        self.assertTrue(all(set(v) <= set(BOARD_DERIVED) for v in diff.values()))


if __name__ == '__main__':
    unittest.main()
