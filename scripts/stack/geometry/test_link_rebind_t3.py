"""Addendum 11 T3 (DS-389 option (a), DS-390): the rebind of JL-K-JL-L03, JL-K-JL-L08 and P-K-P-L06.01.01 on the ruled
gate record, with no search. The current c6 geometry and output pins are the T3 record's; every other link keeps its
digest; the all-links disqualifier and the L07 row expectation hold; a second run reproduces every file (no KiCad, no
network)."""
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

REC = json.loads(t3.RECORD.read_text())
GATE = json.loads(t3.GATE.read_text())
FA = json.loads((ROOT / 'scripts/stack/studies/fa_stage1b/records/c6-rebind.json').read_text())


class Record(unittest.TestCase):
    def test_applied_and_ruled(self):
        self.assertEqual(REC['applied'], ['JL-K-JL-L03', 'JL-K-JL-L08', 'P-K-P-L06.01.01'])
        self.assertEqual(list(REC['not_yet_applied']), ['JL-K-JL-L07'])

    def test_follows_the_fa_rebind(self):
        self.assertEqual(REC['old_pins'], {'geometry': FA['new_source_pins']['geometry'],
                                           'output_links': FA['new_output_links_sha256']})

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
            self.assertNotEqual(row['link_geometry_digest']['old'], row['link_geometry_digest']['new'], lid)
            self.assertTrue(row['cause'].startswith('DS-383'), lid)
            self.assertTrue(row['signals_and_contacts_unchanged'], lid)
            self.assertTrue(row['all_links']['passed'], lid)
            self.assertEqual(row['new']['gate_screens'], [], lid)

    def test_other_links_and_checks(self):
        self.assertTrue(REC['other_links']['digests_byte_equal'])
        self.assertEqual(REC['other_links']['compared'], len(GATE['links']) - 3)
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

    def test_closed_rows(self):
        self.assertEqual(REC['open_findings']['listed_for_the_applied'], [])
        self.assertEqual(len(REC['open_findings']['removed']), 7)
        self.assertEqual(REC['open_findings']['total_rows'], 3)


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
        self.assertEqual(t3.L07_ROW_STATUS, 'pad measurement pending (T4, oracle, real pad copper)')

    def test_k_slot_list(self):
        slots = json.loads(t3.K_SLOTS.read_text())
        self.assertEqual(slots['counts'], {'slots': 61, 'notches': 1})
        self.assertEqual(slots, json.loads(json.dumps(dict(t3.k_slots(GATE), source_sha256=slots['source_sha256']))))
        notch = [i for i in slots['items'] if i['kind'] == 'notch']
        self.assertEqual([(i['id'], i['open_side']) for i in notch], [('JL-K-JL-L05', '-x')])


class FixedPoint(unittest.TestCase):
    def test_second_run_reproduces_every_file(self):
        self.assertEqual(t3.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
