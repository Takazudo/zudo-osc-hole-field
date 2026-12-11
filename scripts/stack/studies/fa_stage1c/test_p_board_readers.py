"""Review of e1b21029, item A (DS-350 (3)): no code reads the P routed draft as the FA board unless it is registered
with its cause in records/p-board-readers.json."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RECORD = json.loads((ROOT / 'scripts/stack/studies/fa_stage1c/records/p-board-readers.json').read_text())
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))


class PBoardReaders(unittest.TestCase):
    def test_every_code_reference_is_registered(self):
        found = subprocess.run(['git', 'grep', '-l', 'routed-draft', '--', '*.py', '*.sh'], cwd=ROOT,
                               capture_output=True, text=True).stdout.split()
        paths = {s['path'] for s in RECORD['stays'] if 'path' in s}
        prefixes = [s for s in RECORD['stays'] if 'prefix' in s]
        own = {'scripts/stack/studies/fa_stage1c/test_p_board_readers.py'}

        def listed(f):
            return f in paths or f in own or any(f.startswith(p['prefix']) and not any(f.startswith(e) for e in p['except'])
                                                 for p in prefixes)
        self.assertEqual([f for f in found if not listed(f)], [])

    def test_live_readers_point_at_the_layout_board(self):
        import stackgeom as sg
        import link_net_allocation as lna
        import links_gate as lg
        fa = RECORD['fa_board']
        self.assertEqual((sg.BOARD_FILES['P'], lna.FRONT['P']), (fa, fa))
        self.assertIn(fa, lg.REQUIRED_INPUTS)
        self.assertNotIn(RECORD['superseded_board'], lg.REQUIRED_INPUTS)
        self.assertGreater(len(sg.link_part_refs(ROOT / fa)), 0)
        self.assertEqual(sg.board_files(ROOT), sg.BOARD_FILES)
        self.assertEqual(lg.input_board_files(ROOT)['P'], fa)

    def test_a_pre_sync_snapshot_reads_the_routed_draft(self):
        import tempfile
        import stackgeom as sg
        import links_gate as lg
        fa, draft = RECORD['fa_board'], RECORD['superseded_board']
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / fa).parent.mkdir(parents=True)
            self.assertEqual(sg.board_files(d)['P'], draft)  # no layout board in the snapshot
            (Path(d) / fa).write_text('(kicad_pcb\n\t(footprint "X"\n\t\t(property "Reference" "J1")\n\t)\n)\n')
            self.assertEqual(sg.board_files(d)['P'], draft)  # a layout board without LinkId parts (pre-sync)
            self.assertEqual(lg.input_board_files(d)['P'], draft)
            self.assertIn(draft, lg.load_input_files(d))
            self.assertEqual({k: v for k, v in sg.board_files(d).items() if k != 'P'},
                             {k: v for k, v in sg.BOARD_FILES.items() if k != 'P'})


if __name__ == '__main__':
    unittest.main()
