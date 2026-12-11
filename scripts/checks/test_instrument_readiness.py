"""Negative controls for actual membership, identity and stale native evidence risks."""
import json
import re
from pathlib import Path
import tempfile
import unittest

from scripts.checks import instrument_readiness as readiness
from scripts.checks.bom_readiness import build as historical_build


# FA stage 1b steps 2 and 3 (DS-363): parts not yet in a retained PCB, and the retired O2/O4 netlists' selector fields.
# FA stage 1c tracked sync (DS-376). Old value: K lists its 34 SUB parts (C/RB/U 12xx and 14xx). New value: K lists none.
# Reason: the synced K PCB places them from its netlist. P keeps SW201/SW401: its readiness PCB is the routed draft.
SUB_NOT_IN_PCB = {
    'P': ['SW201', 'SW401'],
}
SELECTOR_FIELDS = ('MPN', 'Manufacturer', 'value', 'footprint', 'supplier_code')


class ReadinessTests(unittest.TestCase):
    def test_dual_transistor_units_count_as_one_physical_package(self):
        packages, excluded = readiness.physical_source()
        # FA stage 1b steps 2 and 3 (DS-354, DS-358). Old values: 6106 packages, 6098 fitted. New values: 6140 and
        # 6132. Reason: the SUB port adds 17 K parts to each of O2 and O4 (34); the toggle keeps the selector's ref.
        self.assertEqual(len(packages), 6140)
        self.assertEqual(sum(not p['dnp'] and p['in_bom'] for p in packages.values()), 6132)
        self.assertEqual(historical_build()['placements_per_unit'], 6132)
        self.assertEqual(excluded['abstract_boundary'], ['CN301', 'XB301'])

    def test_membership_preserves_missing_and_unexpected_references(self):
        self.assertEqual(readiness.membership({'U1','R1'}, {'U1','R2'}),
                         {'missing':['R1'], 'unexpected':['R2']})

    def test_duplicate_native_reference_rejected(self):
        footprint = '(footprint "lib:part" (property "Reference" "U1"))'
        with self.assertRaisesRegex(ValueError, 'duplicate footprint reference'):
            readiness.footprints('(kicad_pcb ' + footprint + footprint + ')')

    def test_quoted_parentheses_do_not_hide_membership(self):
        board = '(kicad_pcb (footprint "lib:(part)" (property "Reference" "R1") (property "Value" "a(b)")))'
        self.assertEqual(set(readiness.footprints(board)), {'R1'})
        with self.assertRaisesRegex(ValueError, 'unbalanced'):
            readiness.footprints(board[:-1])

    def test_geometry_and_dnp_are_not_procurement_counts(self):
        self.assertEqual(readiness.classify({'Manufacturer':'Project CAD feature','MPN':'TEST_PAD_D1.5MM'}), 'non_procured_geometry')
        self.assertEqual(readiness.classify({'dnp':'','MPN':'x','Manufacturer':'y'}), 'dnp')
        self.assertEqual(readiness.classify({'exclude_from_bom':''}), 'non_procured_geometry')
        self.assertEqual(readiness.classify({'MPN':'x'}), 'fitted_identity_incomplete')

    def test_stale_board_cannot_inherit_zero_open_edges_acceptance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'board').write_text('original')
            report = {'native_board_sha256':readiness.digest(root/'board'), 'native_unconnected_edge_count':0}
            (root/'report').write_text(json.dumps(report))
            self.assertEqual(readiness.retained_connectivity(root,'board','report')['status'], 'MATCHED BOARD BYTES')
            (root/'board').write_text('changed copper')
            self.assertEqual(readiness.retained_connectivity(root,'board','report')['status'], 'STALE OR UNBOUND')

    def test_metadata_successor_binds_only_its_own_adopted_bytes(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'board').write_text('successor')
            (root/'report').write_text(json.dumps({'native_board_sha256': 'a'*64, 'native_unconnected_edge_count': 0}))
            successor = {'adopted': {'sha256': 'a'*64}, 'path': 'r.json', 'receipt_sha256': 'b'*64}
            with mock.patch.object(readiness, 'successor_for', return_value=successor):
                result = readiness.retained_connectivity(root, 'board', 'report')
            self.assertEqual(result['status'], 'MATCHED ADOPTED BYTES VIA METADATA-ONLY SUCCESSOR')
            self.assertEqual(result['metadata_successor'], {'path': 'r.json', 'sha256': 'b'*64})
            with mock.patch.object(readiness, 'successor_for', return_value={**successor, 'adopted': {'sha256': 'c'*64}}):
                self.assertEqual(readiness.retained_connectivity(root, 'board', 'report')['status'], 'STALE OR UNBOUND')
            with mock.patch.object(readiness, 'successor_for', return_value=None):
                self.assertEqual(readiness.retained_connectivity(root, 'board', 'report')['status'], 'STALE OR UNBOUND')

    def test_current_state_uses_complete_edges_not_capped_drc(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'board').write_text('board')
            report = {'schema':'osc-current-native-state-1', 'source':{'input_board_sha256':readiness.digest(root/'board')},
                      'native':{'open_edges':2518,'drc_unconnected_items_listed':499}}
            (root/'report').write_text(json.dumps(report))
            self.assertEqual(readiness.retained_connectivity(root,'board','report')['complete_native_open_edges'], 2518)

    def test_saved_report_hashes_detect_input_drift(self):
        report = json.loads((readiness.ROOT/readiness.OUTPUT).read_text())
        self.assertIn('design/standard/electrical-standard.json', report['source_sha256'])
        self.assertIn('design/standard/parts-shortlist.json', report['source_sha256'])
        self.assertIn('scripts/schgen/project_boards.py', report['source_sha256'])
        # FA stage 1b step 4b.2 (DS-359). Old value: 0 discrepancies. New value: 532, every one an interface swap that
        # waits for stage 1c: the netlists carry the FH12 ends and joint parts while the retained PCBs still hold the
        # GH headers. The per-unit check below pins each of them to that cause.
        # FA stage 1b steps 2 and 3 (DS-363). Old value: 532. New value: 580. Reason: 34 SUB K parts and SW201/SW401
        # on P are not yet in a retained PCB (36), and the retired O2/O4 board netlists keep the SRBV160803 selector,
        # so SW201 and SW401 each differ from the specification in 5 fields (10) and stay there although the partition
        # now assigns them to P (2).
        # FA stage 1c tracked sync (DS-376, 6e131406). Old value: 580. New value: 189. Reason: K, JL, JR, EL, O1, O3 and
        # O5 are synced from their netlists (0 membership or field differences each); what stays is P, whose readiness
        # PCB is the routed draft that still holds the GH headers (50 missing, 127 unexpected), the O2/O4 selector
        # fields (10) and the two retired-selector partition rows (2). The per-unit checks below are unchanged.
        self.assertEqual(report['reconciliation']['discrepancy_count'], 189)
        for path, digest in report['source_sha256'].items():
            self.assertEqual(readiness.digest(readiness.ROOT/path), digest, path)
        self.assertEqual(set(u['key'] for u in report['units']), {'JL','JR','K','P','EL','O1','O2','O3','O4','O5'})
        self.assertIn('candidate', next(u for u in report['units'] if u['key']=='P')['adoption'])
        for unit in report['units']:
            retired_selector = ['SW%s01' % unit['key'][1]] if unit['key'] in ('O2', 'O4') else []
            self.assertEqual(unit['partition_netlist_membership'], {'missing':[], 'unexpected':retired_selector})
            missing, unexpected = unit['netlist_pcb_membership']['missing'], unit['netlist_pcb_membership']['unexpected']
            if unit['key'] in ('O2', 'O4'):
                self.assertEqual((missing, unexpected), ([], []))   # retired boards keep their GH projection
            else:
                interface = [r for r in missing if re.fullmatch(r'J7\d{5}|J6\d{4}', r)]
                self.assertEqual(sorted(set(missing) - set(interface)), SUB_NOT_IN_PCB.get(unit['key'], []), unit['key'])
                self.assertTrue(all(re.fullmatch(r'J9\d{5}', r) for r in unexpected), unit['key'])
            if unit['key'] in ('O2', 'O4'):
                ref = 'SW%s01' % unit['key'][1]
                self.assertEqual(sorted((d['ref'], d['field']) for d in unit['field_discrepancies']),
                                 sorted((ref, f) for f in SELECTOR_FIELDS), unit['key'])
            else:
                self.assertEqual(unit['field_discrepancies'], [])


if __name__ == '__main__':
    unittest.main()
