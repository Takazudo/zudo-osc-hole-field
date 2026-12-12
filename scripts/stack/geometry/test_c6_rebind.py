"""MC04-S6 revision 4 and MC04-S7 revision 2: each c6 rebind changed only the geometry and output pins. MC04-S7
revision 11: a fresh c6 attempt on the stage 7 gate re-pins the signal and positions too, and c6's own eight links keep
their output and riders. MC04-S10 Revision 1: the four slot holds rebind the geometry and output pins only (no KiCad,
no network)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import links_gate as lg  # noqa: E402
import links_gate_c6 as c6  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
RECORD = ROOT / 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-s7-c6-rebind-check-20261122.json'
R11 = ROOT / 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-s7-r11-c6-check-20261122.json'
R13 = ROOT / 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-s7-r13-c6-rebind-check-20261122.json'
S10 = ROOT / 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-s10-c6-rebind-check-20261122.json'


class C6Rebind(unittest.TestCase):
    def test_revision_2_rebind_kept_the_signal_and_positions_pins(self):
        rec = json.loads(RECORD.read_text())
        self.assertEqual(rec['old_source_pins']['signal'], rec['new_source_pins']['signal'])
        self.assertEqual(rec['old_source_pins']['positions'], rec['new_source_pins']['positions'])
        self.assertTrue(rec['riders_identical'])

    def test_revision_11_attempt_follows_revision_2(self):
        r2, r11 = json.loads(RECORD.read_text()), json.loads(R11.read_text())
        self.assertEqual(r11['old_source_pins'], r2['new_source_pins'])
        self.assertEqual(r11['old_output_links_sha256'], r2['new_output_links_sha256'])

    def test_revision_13_rebind_follows_revision_11(self):
        r11, r13 = json.loads(R11.read_text()), json.loads(R13.read_text())
        # Revision 13 (JR step 7 redo) rebinds the geometry and output pins only
        self.assertEqual(r13['old_source_pins'], r11['new_source_pins'])
        self.assertEqual(r13['old_output_links_sha256'], r11['new_output_links_sha256'])
        self.assertEqual(r13['new_source_pins']['signal'], r11['new_source_pins']['signal'])
        self.assertEqual(r13['new_source_pins']['positions'], r11['new_source_pins']['positions'])
        for rec in (r11, r13):
            self.assertEqual(rec['historical_source'], {'source_sha256': c6.SOURCE_SHA256,
                                                        'source_object_sha256': c6.SOURCE_OBJECT_SHA256})
        for name, row in r13['c6_links'].items():
            self.assertTrue(all(row.values()), name)
        self.assertEqual(r13['hold_errors'], [])

    def test_s10_rebind_follows_revision_13(self):
        # the current pins moved to FaStep6Rebind (DS-369), as each earlier rebind's pin check moved to its successor
        r13, s10 = json.loads(R13.read_text()), json.loads(S10.read_text())
        # MC04-S10 Revision 1 (DS-148, four slot holds) rebinds the geometry and output pins only
        self.assertEqual(s10['old_source_pins'], r13['new_source_pins'])
        self.assertEqual(s10['old_output_links_sha256'], r13['new_output_links_sha256'])
        self.assertTrue(s10['signal_and_positions_unchanged'])
        self.assertEqual(s10['new_source_pins']['signal'], c6.SOURCE_SIGNAL_SHA256)
        self.assertEqual(s10['new_source_pins']['positions'], c6.SOURCE_POSITIONS_SHA256)
        self.assertEqual(s10['historical_source'], {'source_sha256': c6.SOURCE_SHA256, 'source_object_sha256': c6.SOURCE_OBJECT_SHA256})
        for name, row in s10['c6_links'].items():
            self.assertTrue(all(row.values()), name)
        for k in ('unheld_live_links_unchanged', 'rider_hosts_identical', 'rider_distance_changes_only_through_holds',
                  'ways_out_equal', 'consolidation_dissolved_equal'):
            self.assertTrue(s10[k], k)
        self.assertEqual(s10['hold_errors'], [])

    def test_revision_11_c6_links_keep_their_output_and_riders(self):
        rec = json.loads(R11.read_text())
        self.assertEqual(len(rec['c6_links']), 8)
        for name, row in rec['c6_links'].items():
            self.assertEqual(row, {'pre_c6_positions_equal_retained_source': True,
                                   'output_positions_equal_previous': True, 'riders_equal_previous': True}, name)
        self.assertTrue(rec['riders_identical'])
        self.assertEqual(rec['hold_errors'], [])

    def test_committed_gate_record_is_the_c6_output(self):
        doc = json.loads(lg.LINK_GATE.read_text())
        self.assertTrue(c6.valid_record(doc))
        self.assertEqual(doc['c6']['signal_sha256'], c6.SOURCE_SIGNAL_SHA256)
        self.assertEqual(c6.digest(doc['links']), c6.OUTPUT_LINKS_SHA256)


if __name__ == '__main__':
    unittest.main()


FA = ROOT / 'scripts/stack/studies/fa_stage1b/records/c6-rebind.json'
GATE = ROOT / 'design/stack/geometry/links/link-gate.json'
T3 = ROOT / 'scripts/stack/studies/a11_t3_5b/records/link-rebind.json'
T3_L07 = ROOT / 'scripts/stack/studies/a11_t3_5b/records/link-rebind-l07.json'


class FaStep6Rebind(unittest.TestCase):
    """DS-369: the FA step 6 rebind follows the S10 rebind; its pins are copied from the replay record, which is
    recomputed here from link-gate.json (link by link and in whole)."""

    def test_follows_s10_and_keeps_signal_and_positions(self):
        s10, fa = json.loads(S10.read_text()), json.loads(FA.read_text())
        self.assertEqual(fa['old_source_pins'], s10['new_source_pins'])
        self.assertEqual(fa['old_output_links_sha256'], s10['new_output_links_sha256'])
        self.assertTrue(fa['signal_and_positions_unchanged'])
        for name, row in fa['c6_links'].items():
            self.assertTrue(all(row.values()), name)

    def test_pins_equal_the_record_and_the_gate(self):
        # Addendum 11 T3 (DS-389, DS-390): the current geometry and output pins moved to the T3 rebind record
        # (test_link_rebind_t3.py); this record's new pins are the T3 record's old pins, and signal and positions stay.
        fa, t3 = json.loads(FA.read_text()), json.loads(T3.read_text())
        self.assertEqual(t3['old_pins'], {'geometry': fa['new_source_pins']['geometry'],
                                          'output_links': fa['new_output_links_sha256']})
        self.assertEqual(fa['new_source_pins']['signal'], c6.SOURCE_SIGNAL_SHA256)
        self.assertEqual(fa['new_source_pins']['positions'], c6.SOURCE_POSITIONS_SHA256)
        self.assertTrue(c6.valid_record(json.loads(GATE.read_text())))

    def test_per_link_digests_recompute(self):
        sys.path.insert(0, str(ROOT / 'scripts/stack/studies/fa_stage1b'))
        import c6_rebind as cr
        fa, gate = json.loads(FA.read_text()), json.loads(GATE.read_text())
        by = {x['id']: x for x in gate['links']}
        rows = dict(fa['rebound_links'], **fa['other_links_changed'])
        self.assertEqual(len(fa['rebound_links']), 13)
        t3 = json.loads(T3.read_text())['rebound_links']
        l07 = json.loads(T3_L07.read_text())['rebound_links']['JL-K-JL-L07']
        for lid, row in rows.items():
            # T3 (DS-390) moved three of these links on, and its second run moved JL-K-JL-L07; their FA digest is the
            # old digest of the record that first moved them (old: T3 record only; reason: the L07 second run)
            if lid in t3:
                now = t3[lid]['link_geometry_digest']['old']
            elif lid == 'JL-K-JL-L07':
                now = l07['link_geometry_digest']['old']
            else:
                now = cr.link_digest(by[lid])
            self.assertEqual(now, row['link_geometry_digest']['new'], lid)
            self.assertNotEqual(row['link_geometry_digest']['old'], row['link_geometry_digest']['new'], lid)
            self.assertTrue(row['cause'], lid)
