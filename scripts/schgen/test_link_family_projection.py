"""FA stage 1b step 4b.2 (DS-359): the boards are projected in the family declared by design/partition/link-family.json."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.schgen import project_boards as pb  # noqa: E402
from scripts.schgen import check_board_erc as cbe  # noqa: E402


class LinkFamilyProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chosen = pb.board_partition()

    def test_flat_link_family_projects_the_flat_link_partition(self):
        c = self.chosen
        self.assertEqual(c['family'], 'fh12_flat_link')
        self.assertEqual(c['partition']['harnesses'], [])
        self.assertEqual(sorted(c['partition']['retired']['boards']), ['O2', 'O4'])
        self.assertEqual(sorted(b['board_key'] for b in c['partition']['boards']), ['EL', 'JL', 'JR', 'K', 'O1', 'O3', 'O5', 'P'])
        kinds = [x['kind'] for x in c['partition']['connectors']]
        self.assertEqual((kinds.count('fh12'), kinds.count('joint')), (124, 12))
        self.assertTrue(all(c['connector_style'](x)['footprint'] for x in c['partition']['connectors']))
        self.assertNotIn('JST_GH8_BM', c['interface_symbols'])

    def test_partition_json_is_unchanged_demand(self):
        part = pb.load_partition()
        self.assertEqual(len(part['harnesses']), 200)
        self.assertEqual(len(part['connectors']), 400)

    def test_projected_netlists_hold_no_gh_header(self):
        for b in self.chosen['partition']['boards']:
            text = (ROOT / 'schematic/boards' / f'{b["id"]}.net').read_text()
            self.assertNotIn('JST_GH', text, b['id'])
            self.assertNotRegex(text, r'\(ref "J9\d{5}"\)')

    def test_mounting_tabs_on_agnd(self):
        tabs = [x for x in self.chosen['partition']['connectors'] if x['kind'] == 'fh12']
        self.assertEqual(sum(x['pin_map'][m] == 'AGND' for x in tabs for m in ('MP1', 'MP2')), 248)

    def test_erc_interface_pattern(self):
        for ref in ('J700101', 'J706202', 'J60101', 'J60602'):
            self.assertRegex(ref, cbe.FLAT_LINK_REF)
        self.assertNotRegex('J900001', cbe.FLAT_LINK_REF)
        report = json.loads((ROOT / 'design/reports/board-erc.json').read_text())
        self.assertEqual(report['link_family'], 'fh12_flat_link')
        self.assertEqual(report['errors'], 0)

    def test_k_definition_has_no_service_apertures(self):
        d = json.loads((ROOT / 'design/boards/osc-core.json').read_text())
        self.assertFalse([h for h in d['mounting_holes'] if 'SERVICE' in h['id']])

    def test_board_partition_reads_the_given_root(self):
        # Review of 975c483a: the root is passed through to link_family and the partition read.
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'design/partition').mkdir(parents=True)
            fam = json.loads((ROOT / pb.LINK_FAMILY).read_text())
            fam['family'] = 'gh_wire_harness'
            (root / pb.LINK_FAMILY).write_text(json.dumps(fam))
            (root / 'design/partition/partition.json').write_text(json.dumps({'boards': [], 'marker': 'tmp'}))
            chosen = pb.board_partition(root)
            self.assertEqual(chosen['family'], 'gh_wire_harness')
            self.assertEqual(chosen['partition']['marker'], 'tmp')

    def test_family_defaults_refuse_caller_overrides(self):
        # Review of 975c483a: the family no longer silently replaces retired_refs, connector_style or interface_symbols.
        for kw in ({'retired_refs': frozenset()}, {'connector_style': pb.gh_header_style},
                   {'interface_symbols': pb.INTERFACE_SYMBOLS}):
            with self.assertRaisesRegex(ValueError, 'declared link family sets'):
                pb.main(**kw)

    def test_erc_pattern_follows_the_family_unless_given(self):
        # Review of 975c483a: no identity check on the default pattern.
        self.assertIs(cbe.header_pattern('fh12_flat_link'), cbe.FLAT_LINK_REF)
        self.assertIs(cbe.header_pattern('gh_wire_harness'), cbe.HEADER_REF)
        import re
        mine = re.compile(r'^J9\d{5}$')
        self.assertIs(cbe.header_pattern('fh12_flat_link', mine), mine)

    def test_side_map_marks_flat_link_entries_without_a_source_pose(self):
        side = json.loads((ROOT / 'design/reports/board-side-map.json').read_text())
        refs = {x['pcb_reference'] for x in self.chosen['partition']['connectors']}
        for r in refs:
            self.assertNotIn('footprint_origin_mm', side[r], r)
            self.assertIn('retained PCB placement', side[r]['pose_source'], r)

    def test_readiness_inputs_cover_the_flat_link_reads(self):
        # Review of 975c483a: freshness inputs derive from the flat_links and fa_contact_bounds constants.
        from scripts.partition import flat_links
        from scripts.stack.link_electrical import fa_contact_bounds
        recorded = json.loads((ROOT / 'design/reports/instrument-readiness.json').read_text())['source_sha256']
        for rel in [*flat_links.inputs(self.chosen['allocation']), *fa_contact_bounds.inputs()]:
            self.assertIn(rel, recorded)


if __name__ == '__main__':
    unittest.main()
